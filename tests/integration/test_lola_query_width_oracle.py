"""Current DE441/LOLA envelope geometry on the eight historical input sites.

The captured NumPy outputs use a different sky basis and terrain filter. They
remain independently checked by tests/validate_lunar_limb_oracle.py.
"""

from __future__ import annotations

import math

import pytest

from moira import lunar_limb
from moira.constants import MOON_RADIUS_KM
from tests.validate_lunar_limb_oracle import (
    historical_cases,
    validate_historical_replay,
)


_CASE_INDICES = (0, 3, 7)
_QUERY_WIDTHS_KM = (250.0, 400.0)
_ORACLE_TOLERANCE_DEG = 1e-6


def _outer_chord_radius(samples, angle, distance):
    """Intersect every 3D chord with the radial half-plane, without a 2D hull."""
    sine, cosine = math.sin(math.radians(angle)), math.cos(math.radians(angle))
    left, right, candidates = [], [], []
    for radius, east, north, depth in samples:
        across = east * cosine - north * sine
        radial = east * sine + north * cosine
        axial = distance - depth
        theta = math.atan2(math.hypot(east, north), axial)
        assert radius == pytest.approx(distance * math.sin(theta), abs=1e-9)
        if abs(across) <= 1e-10:  # km, roundoff for a point exactly on the ray
            candidates.append(radial / axial)
        elif across < 0:
            left.append((across, radial, axial))
        else:
            right.append((across, radial, axial))
    for x, y, z in left:
        for u, v, w in right:
            # The chord crosses the radial plane at weights u and -x.
            # The normalization cancels in the tangent of the observer angle.
            candidates.append((u * y - x * v) / (u * z - x * w))
    assert candidates, "the selected terrain does not intersect the ray"
    slope = max(candidates)
    return distance * slope / math.hypot(1.0, slope)


def test_historical_lola_capture_is_intact():
    assert len(historical_cases()) == 8


def test_archived_comparison_rejects_incomplete_or_changed_replays():
    rows = [
        {"index": i, "calc": case["output"]}
        for i, case in enumerate(historical_cases())
    ]
    with pytest.raises(AssertionError, match="exactly one replay"):
        validate_historical_replay(rows[:-1] + rows[:1])
    for wrong in (math.nan, rows[3]["calc"] + 1.01e-6):
        rows[3]["calc"] = wrong
        with pytest.raises(AssertionError, match="Historical case 3"):
            validate_historical_replay(rows)


@pytest.mark.integration
@pytest.mark.slow
@pytest.mark.external_network
@pytest.mark.lola
@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.serial
@pytest.mark.parametrize("case_index", range(8))
def test_lola_query_width_policy_preserves_oracle_parity(
    case_index, planetary_reader, monkeypatch
):
    inp = historical_cases()[case_index]["input"]
    distance = inp["moon_distance_km"]
    reduce_bins = lunar_limb._scalar_limb_bin_maxima
    expected = []

    def witness(context, angle, *args, **kwargs):
        maxima = reduce_bins(context, angle, *args, **kwargs)
        assert 0 < len(maxima) <= 201
        radius = _outer_chord_radius(
            maxima.values(), angle, context.observer_distance_km
        )
        expected.append(
            math.degrees(
                math.asin(radius / distance) - math.asin(MOON_RADIUS_KM / distance)
            )
        )
        return maxima

    monkeypatch.setattr(lunar_limb, "_scalar_limb_bin_maxima", witness)
    widths = _QUERY_WIDTHS_KM if case_index in _CASE_INDICES else _QUERY_WIDTHS_KM[:1]
    results = []
    for width in widths:
        actual = lunar_limb.official_lunar_limb_profile_adjustment(
            **inp,
            lola_query_half_width_km=width,
            reader=planetary_reader,
        )
        # Geometry check in degrees on exactly the same terrain samples.
        assert actual == pytest.approx(expected.pop(), abs=1e-12)
        results.append(actual)
    if len(results) == 2:
        assert abs(results[0] - results[1]) <= _ORACLE_TOLERANCE_DEG
