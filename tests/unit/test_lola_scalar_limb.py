"""Physical and coverage checks for the single-angle LOLA correction."""

from contextlib import nullcontext
import math
import random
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
    monkeypatch.setattr(
        limb, "_open_lola_region", lambda *_: nullcontext((None, None, [], len(points)))
    )
    monkeypatch.setattr(limb, "_scalar_lola_clouds", lambda *_: iter([cloud]))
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


@pytest.mark.parametrize("angle", [0.0, 90.0, 270.0, 359.98])
@pytest.mark.parametrize("distance", [330000.0, 360000.0, 384400.0, 410000.0])
@pytest.mark.parametrize("height_m", [-2500.0, 0.0, 3200.0])
def test_finite_distance_tangent_recovers_sphere(
    monkeypatch, angle, distance, height_m
):
    # A tangent at P is perpendicular to OP, so P dot observer = |P|**2.
    radius = MOON_RADIUS_KM + height_m / 1000
    depth = radius**2 / distance
    plane = math.sqrt(radius**2 - depth**2)
    points = [_point(angle + i * 0.1, plane, depth) for i in range(-99, 100)]
    actual = _adjustment(monkeypatch, points, angle=angle, distance=distance)
    expected = math.degrees(
        math.asin(radius / distance) - math.asin(MOON_RADIUS_KM / distance)
    )
    # Absolute degrees. At lunar distances this allows less than 1 micrometre
    # of roundoff. It is a synthetic identity, not a terrain accuracy claim.
    assert actual == pytest.approx(expected, abs=1e-13)


@pytest.mark.parametrize("angle", [0.0, 31.0, 270.0, 359.98])
@pytest.mark.parametrize("output_distance", [360000.0, 384400.0])
def test_unequal_depth_chord_in_observer_plane(monkeypatch, angle, output_distance):
    # Solve for the 3D point on the actual chord in the requested radial
    # half-plane. No 2D hull or perspective rescaling enters this construction.
    distance = 360000.0
    a, b = math.radians(-0.31), math.radians(0.84)
    r1, r2, t1, t2 = 1738.0, 1739.0, -55.0, 45.0
    points = [
        _point(angle - 0.31, r1, t1),
        _point(angle + 0.84, r2, t2),
        _point(angle, MOON_RADIUS_KM - 4, 0.0),  # a valley below this chord
    ]
    x1, x2 = r1 * math.sin(a), r2 * math.sin(b)
    f = -x1 / (x2 - x1)
    transverse = (1 - f) * r1 * math.cos(a) + f * r2 * math.cos(b)
    along = distance - ((1 - f) * t1 + f * t2)
    equivalent = distance * transverse / math.hypot(along, transverse)
    expected = math.degrees(
        math.asin(equivalent / output_distance)
        - math.asin(MOON_RADIUS_KM / output_distance)
    )
    actual = _adjustment(
        monkeypatch,
        points,
        angle=angle,
        distance=distance,
        output_distance=output_distance,
    )
    assert actual == pytest.approx(expected, abs=1e-13)


@pytest.mark.parametrize("distance", [0.0, MOON_RADIUS_KM, math.nan, math.inf])
def test_impossible_angular_distance_is_not_clamped(monkeypatch, distance):
    with pytest.raises(ValueError, match="moon_distance_km"):
        _adjustment(monkeypatch, [], output_distance=distance)


def test_observer_inside_equivalent_silhouette_is_rejected(monkeypatch):
    with pytest.raises(ValueError, match="equivalent limb radius"):
        _adjustment(
            monkeypatch,
            [(0, 0, MOON_RADIUS_KM + 2)],
            output_distance=MOON_RADIUS_KM + 1,
        )


def _cloud(points):
    return limb.moira_native.LolaPointCloud(*zip(*points))


def _basis():
    vector = limb.moira_native.Vec3
    return vector(1, 0, 0), vector(0, 1, 0), vector(0, 0, 1)


@pytest.mark.parametrize("angle", [0.0, 0.03, 90.0, 270.0, 359.98])
@pytest.mark.parametrize("chunk_size", [17, 217, 10000])
def test_chunk_winners_exactly_match_stable_sort(
    monkeypatch, tmp_path, angle, chunk_size
):
    # A differential check of the old scalar selection rule, including the
    # half-bin boundaries, wrap, both sides of the Moon and later exact ties.
    native = limb.moira_native
    rng = random.Random(3310)
    offsets = [rng.uniform(-15, 15) for _ in range(2400)] + [
        i * 0.05 for i in range(-200, 201)
    ]
    points = [
        _point(angle + a, rng.uniform(1729, 1745), rng.uniform(-120, 120))
        for a in offsets
    ]
    points += points[:121] + [(10, 0, 0)]
    observer, east, north = _basis()
    cloud = _cloud(points).filter_by_position_angle(east, north, angle, 10.0)
    projection = cloud.project_to_sky_plane(observer, east, north, 360000.0)
    radii, e, n, depths = (
        projection.radius_km,
        projection.east_km,
        projection.north_km,
        cloud.get_x(),
    )
    bins = native.bin_by_position_angle(projection.pa_deg, angle, 0.1)
    expected = {
        bins[i]: (radii[i], e[i], n[i], depths[i])
        for i in native.lexsort_by_bin_and_radius(bins, radii)
    }

    def batches(*_):
        for start in range(0, len(points), chunk_size):
            yield _cloud(points[start : start + chunk_size])

    monkeypatch.setattr(
        limb, "_open_lola_region", lambda *_: nullcontext((None, None, [], len(points)))
    )
    monkeypatch.setattr(limb, "_scalar_lola_clouds", batches)
    context = SimpleNamespace(
        observer_distance_km=360000.0,
        observer_dir_moon=(1, 0, 0),
        sky_east_moon=(0, 1, 0),
        sky_north_moon=(0, 0, 1),
    )
    actual = limb._scalar_limb_bin_maxima(
        context, angle, tmp_path, limb._scalar_lola_bounds(0, 0, 250), ("tile",)
    )
    assert len(actual) <= 201
    assert actual == expected


def test_equal_radius_tie_follows_file_and_tile_order(monkeypatch, tmp_path):
    a, b = _point(-0.01, 1737.0, 0.0), _point(0.01, 1737.0, 0.0)
    winners = _cloud([a, b]).project_scalar_limb_bins(*_basis(), 360000, 0, 10, 0.1)
    assert len(winners) == 1
    assert winners[0][2] == b[1]
    monkeypatch.setattr(
        limb, "_open_lola_region", lambda url, *_: nullcontext((url, None, [], 1))
    )
    monkeypatch.setattr(
        limb, "_scalar_lola_clouds", lambda url, *_: iter([_cloud([url])])
    )
    context = SimpleNamespace(
        observer_distance_km=360000.0,
        observer_dir_moon=(1, 0, 0),
        sky_east_moon=(0, 1, 0),
        sky_north_moon=(0, 0, 1),
    )
    result = limb._scalar_limb_bin_maxima(
        context, 0, tmp_path, limb._scalar_lola_bounds(0, 0, 250), (b, a)
    )
    assert result[0][1] == a[1]


@pytest.mark.parametrize(
    "params",
    [
        (math.nan, 10, 0.1),
        (0, 180, 0.1),
        (0, 10, 0),
        (0, 10, 1e-310),
    ],
)
def test_native_scalar_rejects_invalid_bin_grids(params):
    with pytest.raises(ValueError):
        _cloud([(0, 0, 1737)]).project_scalar_limb_bins(*_basis(), 360000, *params)


def test_bounded_nodes_in_file_order(monkeypatch):
    monkeypatch.setattr(limb, "_MAX_SCALAR_LOLA_BATCH_POINTS", 5)
    monkeypatch.setattr(limb, "_MAX_SCALAR_LOLA_BATCH_BYTES", 1000)

    def node(offset, count, size):
        return SimpleNamespace(offset=offset, point_count=count, byte_size=size)

    a, b, c, d = node(1, 2, 100), node(2, 3, 100), node(3, 1, 600), node(4, 1, 500)
    batches = limb._scalar_lola_node_batches([d, c, a, b, node(0, 0, 0)], 30)
    assert list(batches) == [[a, b], [c], [d]]
    for invalid, stride in [(node(0, 6, 100), 30), (node(0, 1, 1001), 30), (b, 400)]:
        with pytest.raises(limb.LunarLimbResourceError, match="decode limits"):
            list(limb._scalar_lola_node_batches([invalid], stride))


def test_copc_batch_clip_preserves_inclusive_integer_bounds():
    laspy = pytest.importorskip("laspy")
    header = laspy.LasHeader(point_format=6, version="1.4")
    header.scales[:] = (0.5, 1, 0.25)
    header.offsets[:] = (100, 200, 300)
    points = laspy.ScaleAwarePointRecord.zeros(5, header=header)
    points.X[:] = [-1, 0, 2, 1, 3]
    points.Y[:] = [0, 0, 2, 3, 1]
    points.Z[:] = [0, 1, 2, 2, 2]
    reader = SimpleNamespace(
        header=header, _fetch_and_decompress_points_of_nodes=lambda _: points
    )
    bounds = SimpleNamespace(mins=(100.25, 200, 300), maxs=(101.25, 202, 300.5))
    node = SimpleNamespace(offset=10, point_count=5, byte_size=90)
    (cloud,) = limb._scalar_lola_clouds(reader, bounds, [node])
    assert cloud.get_x() == [0.100, 0.101]
    assert cloud.get_y() == [0.200, 0.202]
    assert cloud.get_z() == [0.30025, 0.3005]
    node.point_count = 4
    with pytest.raises(limb.LunarLimbResourceError, match="point count"):
        list(limb._scalar_lola_clouds(reader, bounds, [node]))
    reader._fetch_and_decompress_points_of_nodes = lambda _: None
    with pytest.raises(limb.LunarLimbResourceError, match="invalid point collection"):
        list(limb._scalar_lola_clouds(reader, bounds, [node]))
    del reader._fetch_and_decompress_points_of_nodes
    with pytest.raises(limb.LunarLimbResourceError, match="unavailable"):
        list(limb._scalar_lola_clouds(reader, bounds, [node]))


def test_scalar_budget_counts_empty_regions_before_opening_another_tile(
    monkeypatch, tmp_path
):
    context = SimpleNamespace(
        observer_distance_km=360000.0,
        observer_dir_moon=(1, 0, 0),
        sky_east_moon=(0, 1, 0),
        sky_north_moon=(0, 0, 1),
    )
    admitted = []

    def open_region(url, root, bounds, identity, limit):
        admitted.append((url, limit))
        return nullcontext((None, None, [], limit))

    monkeypatch.setattr(limb, "_MAX_CONTACT_LOLA_POINTS_PER_TILE", 10)
    monkeypatch.setattr(limb, "_MAX_CONTACT_LOLA_NODE_POINTS_TOTAL", 12)
    monkeypatch.setattr(limb, "_open_lola_region", open_region)
    monkeypatch.setattr(limb, "_scalar_lola_clouds", lambda *_: iter(()))
    with pytest.raises(limb.LunarLimbResourceError, match="exhausted"):
        limb._scalar_limb_bin_maxima(
            context,
            0,
            tmp_path,
            limb._scalar_lola_bounds(0, 0, 250),
            ("first", "second", "third"),
        )
    assert admitted == [("first", 10), ("second", 2)]


def test_scalar_rejects_unpinned_tile_before_acquisition(monkeypatch, tmp_path):
    monkeypatch.setattr(
        limb, "_download_file", lambda *_: pytest.fail("unexpected acquisition")
    )
    with pytest.raises(limb.LunarLimbResourceError, match="resolved LOLA tile URL set"):
        limb._scalar_limb_bin_maxima(
            None, 0, tmp_path, limb._scalar_lola_bounds(0, 0, 250), ("unknown",), {}
        )
