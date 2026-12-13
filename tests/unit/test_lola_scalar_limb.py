"""Physical and coverage checks for the single-angle LOLA correction."""

import math
from types import SimpleNamespace

import pytest

from moira import lunar_limb as limb
from moira.constants import MOON_RADIUS_KM


def _adjustment(
    monkeypatch, points, *, angle=0.0, distance=360000.0, output_distance=None
):
    """Exercise the public path with a known sky basis and (depth, east, north) samples."""
    context = SimpleNamespace(
        observer_distance_km=distance,
        observer_dir_moon=(1.0, 0.0, 0.0),
        sky_east_moon=(0.0, -1.0, 0.0),
        sky_north_moon=(0.0, 0.0, 1.0),
    )
    cloud = limb.moira_native.LolaPointCloud(
        [t for t, e, n in points], [-e for t, e, n in points], [n for t, e, n in points]
    )
    monkeypatch.setattr(
        limb, "_ensure_contact_orientation_kernels_loaded", lambda *_: ()
    )
    monkeypatch.setattr(
        limb,
        "_reader_bound_observer_limb_context",
        lambda *_: (context, "synthetic", 0.0),
    )
    monkeypatch.setattr(limb, "_lola_envelope_tile_urls", lambda *_: ("synthetic",))
    monkeypatch.setattr(limb, "_load_lola_tile_region", lambda *_: limb._LolaTile(cloud))
    return limb.official_lunar_limb_profile_adjustment(
        2451545.0,
        0.0,
        0.0,
        0.0,
        angle,
        distance if output_distance is None else output_distance,
        reader=object(),
    )


def _point(angle, radius, depth):
    a = math.radians(angle)
    return depth, radius * math.sin(a), radius * math.cos(a)


@pytest.mark.parametrize(
    "angles", [(3.0, 4.0, 5.0), (350.5, 355.0), (12.0, 13.0), (0.01,)]
)
def test_uncovered_ray_never_reports_zero_relief(monkeypatch, angles):
    with pytest.raises(limb.LunarLimbProfileCoverageError, match="position angle"):
        _adjustment(monkeypatch, [_point(a, MOON_RADIUS_KM, 0.0) for a in angles])


def test_single_on_ray_measurement_is_usable(monkeypatch):
    radius = MOON_RADIUS_KM + 1.0
    distance = 360000.0
    # Choose the depth so the plane radius also equals the perspective radius.
    depth = distance - math.sqrt(distance**2 - radius**2)
    expected = math.degrees(
        math.asin(radius / distance) - math.asin(MOON_RADIUS_KM / distance)
    )
    result = _adjustment(monkeypatch, [_point(270.0, radius, depth)], angle=270.0)
    assert result == pytest.approx(expected, abs=1e-13)
