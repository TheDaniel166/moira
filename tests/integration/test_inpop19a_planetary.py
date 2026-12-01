"""INPOP19a admission, planetary routes, and the Miriade output projection."""

from __future__ import annotations

from datetime import datetime, timezone
from fractions import Fraction
from hashlib import sha256
import math
import os
from pathlib import Path

import pytest

from moira import Body, Moira
from moira._ephemeris_time import _EphemerisTimeBasisError, _ut1_to_ephemeris_tt
from moira._event_search.clocks import MarriageClockEnclosures
from moira._event_search.intervals import EnclosureUnavailable
from moira._lunar_orientation_resources import _INPOP19A_PCK, inpop19a_lunar_orientation_resources
from moira.constants import EARTH_RADIUS_KM, MOON_RADIUS_KM, SUN_RADIUS_KM
from moira.eclipse import EclipseCalculator
from moira.julian import DeltaTPolicy, jd_from_datetime, julian_day, tdb_to_tt, tt_to_tdb, utc_to_ut1
from moira.lunar_orientation import (
    LunarObserver, LunarOrientationResourceIdentityError, LunarOrientationResourceMissingError,
    lunar_orientation_at,
)
from moira.lunar_limb import _reader_bound_moon_light_cone, _reader_bound_observer_limb_context
from moira.nodes import true_lilith_with_truth
from moira.obliquity import mean_obliquity
from moira.phenomena import conjunctions_in_range_with_truth, moon_phases_in_range, next_conjunction
from moira.planets import (
    PLANET_LONGITUDE_RATE_SAMPLE_HALF_SPAN_DAYS,
    _apply_planetary_light_time,
    _barycentric,
    _earth_barycentric,
    _geocentric_state,
    planet_at,
)
from moira.polar_motion import PolarMotionRegistry
from moira.spk_reader import (
    KernelPool,
    OutOfRangeError,
    SpkReader,
    _ephemeris_kernel_identity_from_catalog,
)


_J2000 = 2451545.0
_J2000_UT1 = 2451544.99926
_DAY_SECONDS = 86400.0
_RELEASES = (
    ("MOIRA_INPOP19A_SHORT_BSP", 2414105.0, 2488985.0),
    ("MOIRA_INPOP19A_LONG_BSP", 2076601.0, 2826489.0),
)
_TARGETS = dict(zip(Body.ALL_PLANETS, (10, 301, 1, 2, 4, 5, 6, 7, 8, 9), strict=True))


@pytest.fixture(params=_RELEASES, ids=("short", "long"))
def release(request):
    """Use an official local release without downloading from the test suite."""
    variable, lower, upper = request.param
    configured = os.environ.get(variable)
    if not configured:
        pytest.skip(f"Set {variable} to test the official IMCCE kernel")
    file = Path(configured)
    assert file.is_file(), f"{variable} must point to the extracted SPK"
    return file, lower, upper


def _project(x, y, z, jd_tt):
    """Project the true-of-date equator onto the ecliptic using mean obliquity."""
    epsilon = math.radians(mean_obliquity(jd_tt))
    ecliptic_y = y * math.cos(epsilon) + z * math.sin(epsilon)
    ecliptic_z = -y * math.sin(epsilon) + z * math.cos(epsilon)
    return (
        math.degrees(math.atan2(ecliptic_y, x)) % 360,
        math.degrees(math.atan2(ecliptic_z, math.hypot(x, ecliptic_y))),
    )


def test_unpinned_mixed_summaries_do_not_admit_inpop19a():
    catalog = {"summaries": [
        {"name": "Mercury", "descriptor": (-86400.0, 86400.0, 1, 0, 1, 2, 641, 652)},
        {"name": "Venus", "descriptor": (-86400.0, 86400.0, 2, 0, 1, 2, 653, 664)},
    ]}
    with pytest.raises(ValueError, match="mixed ephemeris identity labels"):
        _ephemeris_kernel_identity_from_catalog(catalog, source_sha256=sha256(b"other").hexdigest())


@pytest.mark.parametrize("overrides", [
    {"apparent": False}, {"nutation": False}, {"center": "barycentric"},
    {"obliquity": 23.4}, {"observer_lat": 45.0, "observer_lon": 2.0, "lst_deg": 50.0},
])
def test_miriade_projection_rejects_incompatible_products(overrides):
    with pytest.raises(ValueError, match="miriade_ecliptic requires"):
        planet_at(Body.MARS, _J2000_UT1, frame="miriade_ecliptic", **overrides)


def test_admitted_release_coverage_and_pool_exclusivity(release):
    file, lower, upper = release
    with SpkReader(file) as reader:
        assert reader.ephemeris == "INPOP19a"
        for route in ((0, 399), (399, 301), (0, 1), (0, 2), (0, 9)):
            assert reader.coverage_intervals_tdb(*route) == ((lower, upper),)
        assert reader._ephemeris_kernel_identity_at_tdb(lower) is not None
        assert reader._ephemeris_kernel_identity_at_tdb(upper) is not None
        assert reader._ephemeris_kernel_identity_at_tdb(lower - 0.001) is None
        assert reader._ephemeris_kernel_identity_at_tdb(upper + 0.001) is None
        with pytest.raises(ValueError, match="single-reader KernelPool"):
            KernelPool((reader, object()))
        pool = KernelPool((reader,))
        with pytest.raises(ValueError, match="single-reader KernelPool"):
            pool.add(object())
        assert planet_at(Body.MOON, _J2000_UT1, reader=pool, jd_tt=_J2000).ephemeris == "INPOP19a"


def test_geometric_states_against_cspice(release):
    """Check 40 Earth-centered ICRF states per official release at matched TDB."""
    spice = pytest.importorskip("spiceypy")
    file, lower, upper = release
    with SpkReader(file) as reader, spice.KernelPool(str(file)):
        for tdb in (lower + 0.5, _J2000, 2460676.5, upper - 0.5):
            tt = tdb_to_tt(tdb)
            et = (tt_to_tdb(tt) - _J2000) * _DAY_SECONDS
            for body, target in _TARGETS.items():
                state, _ = spice.spkgeo(target, et, "J2000", 399)
                position, velocity = _geocentric_state(body, tt, reader)
                # Independent Chebyshev evaluation and vector composition. The
                # absolute budgets are 5 mm and 1 cm/day across the target set.
                assert position == pytest.approx(state[:3], abs=5e-6, rel=0)
                assert velocity == pytest.approx(state[3:] * _DAY_SECONDS, abs=1e-5, rel=0)


def test_explicit_tt_and_retarded_coverage(release):
    file, lower, _ = release
    tt = tdb_to_tt(lower + 0.0001)
    with SpkReader(file) as reader:
        result = planet_at(Body.MARS, tt, jd_tt=tt, reader=reader, apparent=False)
        assert result.ephemeris == "INPOP19a"
        # Reception is in range. Mars's light left before the first SPK epoch.
        with pytest.raises(OutOfRangeError):
            planet_at(Body.MARS, tt, jd_tt=tt, reader=reader)
        historical_ut1 = 2415021.0
        with pytest.raises(_EphemerisTimeBasisError, match="INPOP19a"):
            planet_at(Body.MARS, historical_ut1, reader=reader)
        # A caller may supply a paired TT epoch or lock a caller-chosen Delta T.
        override = DeltaTPolicy(model="fixed", fixed_delta_t=-2.0)
        historical = planet_at(
            Body.MARS, historical_ut1, jd_tt=historical_ut1 - 2.0 / _DAY_SECONDS, reader=reader,
        )
        assert historical.ephemeris == "INPOP19a"
        assert planet_at(Body.MARS, historical_ut1, delta_t_policy=override, reader=reader) == historical


def test_inpop19a_rejects_de_small_body_manifests(release):
    file, _, _ = release
    manifest = (
        Path(__file__).resolve().parents[1] / "fixtures" / "small_body_release_manifests"
        / "asteroids-2026.11.10.2.json"
    )
    engine = Moira(kernel_path=str(file))
    try:
        with pytest.raises(ValueError, match="separate reader for small-body kernels"):
            engine.load_small_body_manifest(manifest)
        assert engine.planet_at(Body.MOON, _J2000_UT1, jd_tt=_J2000).ephemeris == "INPOP19a"
    finally:
        engine._reader.close()


def test_historical_opale_eclipse_epoch_with_explicit_tt(release):
    file, lower, _ = release
    jd_ut1 = julian_day(1200, 1, 10, 5 + 28 / 60 + 38 / 3600)
    if jd_ut1 < lower:
        pytest.skip("The short INPOP19a archive does not cover the year 1200")
    # OPALE's recorded INPOP19A lunar maximum is UT1 and includes UT1-TT.
    # https://opale.imcce.fr/api/v1/phenomena/eclipses/301/gregorian,1200?theory=INPOP19A
    jd_tt = jd_ut1 + 914.515 / _DAY_SECONDS
    with SpkReader(file) as reader:
        with pytest.raises(_EphemerisTimeBasisError, match="INPOP19a"):
            planet_at(Body.MOON, jd_ut1, reader=reader)
        moon = planet_at(Body.MOON, jd_ut1, jd_tt=jd_tt, frame="cartesian", reader=reader)
    ra = math.degrees(math.atan2(moon.y, moon.x)) % 360.0
    dec = math.degrees(math.atan2(moon.z, math.hypot(moon.x, moon.y)))
    # The historical event epoch is printed to whole seconds, and OPALE
    # prints RA to five decimal hours. Use the reported coordinates as a check.
    assert (ra, dec) == pytest.approx((7.40728 * 15, 21.42778), abs=1.0 / 3600.0)


def test_facade_bulk_projection_rate_and_miriade_anchor(release):
    file, _, _ = release
    engine = Moira(kernel_path=str(file))
    opts = {"jd_tt": _J2000, "frame": "miriade_ecliptic"}
    result = engine.planet_at(Body.MARS, _J2000_UT1, **opts)
    bulk = engine.all_planets_at(_J2000_UT1, **opts)
    assert tuple(bulk) == tuple(Body.ALL_PLANETS)
    assert all(p.ephemeris == "INPOP19a" and p.frame == "miriade_ecliptic" for p in bulk.values())
    assert bulk[Body.MARS] == result

    equator = engine.planet_at(Body.MARS, _J2000_UT1, jd_tt=_J2000, frame="cartesian")
    assert equator.ephemeris == "INPOP19a"
    expected = _project(equator.x, equator.y, equator.z, _J2000)
    assert (result.longitude, result.latitude) == pytest.approx(expected, abs=5e-13, rel=0)
    standard = engine.planet_at(Body.MARS, _J2000_UT1, jd_tt=_J2000)
    assert standard.frame == "ecliptic"
    assert abs(standard.latitude - result.latitude) * 3600 > 3

    step = PLANET_LONGITUDE_RATE_SAMPLE_HALF_SPAN_DAYS
    longitudes = [engine.planet_at(Body.MARS, _J2000_UT1, frame="miriade_ecliptic",
                                  jd_tt=_J2000 + offset).longitude for offset in (-step, step)]
    rate = ((longitudes[1] - longitudes[0] + 180) % 360 - 180) / (2 * step)
    assert result.speed == pytest.approx(rate, abs=3e-10, rel=0)

    # LTE Miriade INPOP19, Mars, Earth center, exact J2000.0 TT, apparent
    # ecliptic rectangular AU response sampled on 2026-12-01.
    # https://ssp.imcce.fr/webservices/miriade/api/ephemcc.php?-name=p%3AMars&-ep=2451545.0&-tscale=TT&-theory=INPOP&-observer=500&-teph=2&-tcoor=2&-rplane=2&-mime=json&-output=--jd
    mx, my, mz = (1.5677106289952312, -0.9810338434850834, -0.034442256115609415)
    expected_lon = math.degrees(math.atan2(my, mx)) % 360
    expected_lat = math.degrees(math.atan2(mz, math.hypot(mx, my)))
    # A 1 mas per-coordinate allowance admits service correction differences
    # while detecting an accidental true-obliquity projection by a wide margin.
    assert abs(result.longitude - expected_lon) * 3600 < 0.001
    assert abs(result.latitude - expected_lat) * 3600 < 0.001


def test_mars_solar_occultation_preserves_the_planetary_reduction(release):
    """Replay the sampled Miriade apparent and astrometric Mars directions."""
    file, _, _ = release
    tt = 2460266.5  # 2023-11-18 00:00 TT
    # LTE Miriade INPOP19, geocenter, rectangular equatorial AU, teph=2 and 1.
    # https://ssp.imcce.fr/webservices/miriade/api/ephemcc.php?-name=p%3AMars&-ep=2460266.5&-tscale=TT&-theory=INPOP&-observer=500&-teph=2&-tcoor=2&-rplane=1&-mime=json&-output=--jd
    miriade_apparent = (-1.4330277789442603, -1.9070161708732367, -0.8321849465518437)
    miriade_astrometric = (-1.444830147867287, -1.8995480424986193, -0.8288511051563462)

    def separation_arcsec(a, b):
        norm_a, norm_b = math.hypot(*a), math.hypot(*b)
        chord = math.dist(tuple(x / norm_a for x in a), tuple(x / norm_b for x in b))
        return math.degrees(2 * math.asin(chord / 2)) * 3600

    with SpkReader(file) as reader:
        options = {"reader": reader, "jd_tt": tt, "frame": "cartesian"}
        full = planet_at(Body.MARS, tt, **options)
        unbent = planet_at(Body.MARS, tt, grav_deflection=False, **options)
        astrometric, _ = _apply_planetary_light_time(
            Body.MARS, tt, reader, _earth_barycentric(tt, reader), _barycentric,
        )
        assert separation_arcsec((full.x, full.y, full.z), miriade_apparent) == pytest.approx(
            2.146284, abs=0.001,
        )
        assert separation_arcsec((unbent.x, unbent.y, unbent.z), miriade_apparent) < 0.001
        assert separation_arcsec(astrometric, miriade_astrometric) < 0.00001

        # One-second sample pairs on either side of Miriade's external switch.
        # A normal second of Mars motion stays under 0.05 arcseconds here.
        for before, after in (
            (2460265.139953704, 2460265.139965278),
            (2460268.3133333335, 2460268.3133449075),
        ):
            first = planet_at(Body.MARS, before, reader=reader, jd_tt=before, frame="cartesian")
            second = planet_at(Body.MARS, after, reader=reader, jd_tt=after, frame="cartesian")
            assert 0.02 < separation_arcsec((first.x, first.y, first.z), (second.x, second.y, second.z)) < 0.05


def test_inpop19a_lunar_principal_axis_disc_matches_cspice(release):
    """Verify retarded lunar orientation against SPICE with the official ancillary files."""
    file, lower, upper = release
    spice = pytest.importorskip("spiceypy")
    with SpkReader(file) as reader:
        directory, span = reader._inpop19a_companion_location()
        stem = directory / f"inpop19a_TDB_{span}_spice"
        pck, frame = stem.with_suffix(".bpc"), stem.with_suffix(".tf")
        if not pck.is_file() or not frame.is_file():
            pytest.skip("Extract the matching official INPOP19a PCK and FK beside the SPK")
        with spice.KernelPool([str(file), str(pck), str(frame)]):
            for jd_tdb in (lower + 1.0, _J2000, 2460409.25, upper - 1.0):
                tt = tdb_to_tt(jd_tdb)
                et = (tt_to_tdb(tt) - _J2000) * _DAY_SECONDS
                moon, down_leg = spice.spkpos("MOON", et, "J2000", "CN", "EARTH")
                moon_epoch = et - down_leg
                rotation = spice.pxform("J2000", "MOON_PA_INPOP", moon_epoch)
                solar, _ = spice.spkpos("SUN", moon_epoch, "J2000", "CN+S", "MOON")
                expected_earth = spice.reclat(rotation @ -moon)[1:]
                expected_sun = spice.reclat(rotation @ solar)[1:]
                result = lunar_orientation_at(tt, jd_tt=tt, reader=reader)
                assert result.source.translation_model == "INPOP19a"
                assert result.source.body_fixed_frame == "MOON_PA_INPOP"
                assert result.source.pck_sha256 == _INPOP19A_PCK[span][1]
                assert (result.source.coverage_start_jd_tdb, result.source.coverage_end_jd_tdb) == (lower, upper)
                assert (
                    result.sub_observer_longitude_east_deg, result.sub_observer_latitude_deg,
                    result.sub_solar_longitude_east_deg, result.sub_solar_latitude_deg,
                ) == pytest.approx(tuple(map(math.degrees, (*expected_earth, *expected_sun))), abs=1e-5)


def test_inpop19a_topocentric_lunar_orientation_matches_erfa_and_cspice(release, monkeypatch, tmp_path):
    file, _, _ = release
    spice = pytest.importorskip("spiceypy")
    erfa = pytest.importorskip("erfa")
    observer = LunarObserver(32.78, -96.8, 131.0)
    jd_utc = jd_from_datetime(datetime(2024, 4, 8, 18, 17, 21, tzinfo=timezone.utc))
    jd_ut1 = utc_to_ut1(jd_utc)
    monkeypatch.chdir(file.parent)
    with SpkReader(file.name) as reader:
        monkeypatch.chdir(tmp_path)
        directory, span = reader._inpop19a_companion_location()
        stem = directory / f"inpop19a_TDB_{span}_spice"
        pck, frame = stem.with_suffix(".bpc"), stem.with_suffix(".tf")
        if not pck.is_file() or not frame.is_file():
            pytest.skip("Extract the matching official INPOP19a PCK and FK beside the SPK")
        apparent = lunar_orientation_at(jd_ut1, observer=observer, reader=reader)

        # TAI-UTC was 37 seconds; TT-TAI is exactly 32.184 seconds.
        tt = jd_utc - _J2000 + 69.184 / _DAY_SECONDS
        et = (tt_to_tdb(_J2000 + tt) - _J2000) * _DAY_SECONDS
        xp, yp = (math.radians(x / 3600.0) for x in PolarMotionRegistry.polar_motion_at(jd_ut1))
        fixed_rotation = erfa.c2t06a(_J2000, tt, _J2000, jd_ut1 - _J2000, xp, yp)
        station_itrf = erfa.gd2gc(
            1, math.radians(observer.longitude_deg), math.radians(observer.latitude_deg), observer.elevation_m,
        ) / 1000.0
        station_icrf = fixed_rotation.T @ station_itrf
        with spice.KernelPool([str(file), str(pck), str(frame)]):
            moon_state, light_time = spice.spkcpo(
                "MOON", et, "J2000", "OBSERVER", "CN", station_icrf, "EARTH", "J2000",
            )
            rotation = spice.pxform("J2000", "MOON_PA_INPOP", et - light_time)
            _, lon, lat = spice.reclat(rotation @ -moon_state[:3])
        assert apparent.observer == observer
        assert apparent.source.body_fixed_frame == "MOON_PA_INPOP"
        assert (
            apparent.sub_observer_longitude_east_deg, apparent.sub_observer_latitude_deg,
        ) == pytest.approx((math.degrees(lon), math.degrees(lat)), abs=1e-5)


def test_inpop19a_orientation_recognizes_missing_and_mismatched_companions(tmp_path):
    with pytest.raises(LunarOrientationResourceMissingError, match="m100_p100_spice.bpc"):
        inpop19a_lunar_orientation_resources(tmp_path, "m100_p100")
    (tmp_path / "inpop19a_TDB_m100_p100_spice.bpc").write_bytes(b"another binary kernel")
    with pytest.raises(LunarOrientationResourceIdentityError, match="byte length mismatch"):
        inpop19a_lunar_orientation_resources(tmp_path, "m100_p100")


def test_inpop19a_lola_ray_uses_published_de421_me_transform(release):
    file, _, _ = release
    spice = pytest.importorskip("spiceypy")
    ut1 = _civil_ut1(2024, 4, 8, 18, 17, 21)
    observer = (32.78, -96.8, 131.0)
    with SpkReader(file) as reader:
        directory, span = reader._inpop19a_companion_location()
        stem = directory / f"inpop19a_TDB_{span}_spice"
        pck, frame = stem.with_suffix(".bpc"), stem.with_suffix(".tf")
        if not pck.is_file() or not frame.is_file():
            pytest.skip("Extract the matching official INPOP19a PCK and FK beside the SPK")
        cone = _reader_bound_moon_light_cone(ut1, *observer, reader)
        context, translation, et = _reader_bound_observer_limb_context(ut1, *observer, reader)
    assert translation == "INPOP19a" and et == cone.et_emission
    # Independent CSPICE passive rotation construction from Eq. 10.
    fit = spice.eul2m(*(angle * spice.rpd() / 3600 for angle in (-0.2769, -78.6358, -67.7316)), 1, 2, 3)
    with spice.KernelPool([str(pck), str(frame)]):
        expected = fit @ spice.pxform("J2000", "MOON_PA_INPOP", et) @ spice.vminus(cone.observer_to_moon_icrf)
    assert context.observer_dir_moon == pytest.approx(expected, abs=1e-12)
    assert math.hypot(*context.sky_north_moon) == pytest.approx(1.0, abs=1e-14)
    assert math.hypot(*context.sky_east_moon) == pytest.approx(1.0, abs=1e-14)
    assert abs(spice.vdot(context.observer_dir_moon, context.sky_east_moon)) < 1e-12


def _civil_ut1(year, month, day, hour=0, minute=0, second=0):
    return utc_to_ut1(jd_from_datetime(datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)))


def _cspice_lunar_shadow_maximum_offset(spice, jd_utc):
    """Minimize lunar center distance from the retarded solar axis in CSPICE."""
    et = (tt_to_tdb(jd_utc + 69.184 / _DAY_SECONDS) - _J2000) * _DAY_SECONDS

    def axis_distance(seconds):
        sun, _ = spice.spkpos("SUN", et + seconds, "J2000", "CN", "EARTH")
        moon, _ = spice.spkpos("MOON", et + seconds, "J2000", "NONE", "EARTH")
        return math.hypot(*spice.vcrss(moon, spice.vhat(sun)))

    left, right = -120.0, 120.0
    for _ in range(33):
        first = left + (right - left) / 3.0
        second = right - (right - left) / 3.0
        if axis_distance(first) <= axis_distance(second):
            right = second
        else:
            left = first
    return (left + right) / 2.0


def test_inpop19a_eclipse_search_and_lunar_events(release):
    file, _, _ = release
    solar_start, solar_end = _civil_ut1(2024, 4, 7), _civil_ut1(2024, 4, 10)
    lunar_start, lunar_end = _civil_ut1(2025, 3, 13), _civil_ut1(2025, 3, 16)
    with SpkReader(file) as reader:
        calculator = EclipseCalculator(reader=reader)
        solar, = calculator.solar_eclipses_in_range(solar_start, solar_end)
        lunar, = calculator.lunar_eclipses_in_range(lunar_start, lunar_end)
        # LTE's published eclipse maxima in UTC.
        # https://promenade.imcce.fr/fr/images/pdf/eclsol-8avr2024.pdf
        # https://promenade.imcce.fr/en/images/pdf/elu-14mars2025.pdf
        assert solar.data.is_solar_eclipse and solar.data.eclipse_type.is_total
        assert lunar.data.is_lunar_eclipse and lunar.data.eclipse_type.is_total
        assert abs(solar.jd_ut - _civil_ut1(2024, 4, 8, 18, 17, 21)) * _DAY_SECONDS < 8.0
        reference_utc = jd_from_datetime(datetime(2025, 3, 14, 6, 58, 47, tzinfo=timezone.utc))
        reference_ut1 = utc_to_ut1(reference_utc)
        compatibility = calculator.analyze_lunar_eclipse(lunar_start, mode="nasa_compat")
        assert abs(compatibility.event.jd_ut - reference_ut1) * _DAY_SECONDS < 8.0

        phase, = moon_phases_in_range(solar_start, solar_end, reader=reader)
        # GSFC publishes the ecliptic conjunction at 18:22:00.4 TT.
        # https://eclipse.gsfc.nasa.gov/SEbeselm/SEbeselm2001/SE2024Apr08Tbeselm.html
        phase_tt = _ut1_to_ephemeris_tt(phase.jd_ut, reader)
        reference_phase_tt = julian_day(2024, 4, 8, 18 + 22 / 60 + 0.4 / 3600)
        assert abs(phase_tt - reference_phase_tt) * _DAY_SECONDS < 8.0
        conjunction = next_conjunction(Body.MARS, Body.SUN, _civil_ut1(2023, 11, 11), reader=reader)
        assert abs(conjunction.jd_ut - _civil_ut1(2023, 11, 18, 5, 42)) * _DAY_SECONDS < 120.0
        apogee = true_lilith_with_truth(solar.jd_ut, reader=reader)
        assert apogee.truth.planetary_ephemeris == "INPOP19a"
        assert apogee.truth.gravitational_parameter_km3_s2 == 403503.2356736422

        spice = pytest.importorskip("spiceypy")
        with spice.KernelPool(str(file)):
            expected_offset = _cspice_lunar_shadow_maximum_offset(spice, reference_utc)
        assert (lunar.jd_ut - reference_ut1) * _DAY_SECONDS == pytest.approx(expected_offset, abs=0.03)


def test_inpop19a_solar_local_search_matches_usno_dallas(release):
    file, _, _ = release
    with SpkReader(file) as reader:
        local = EclipseCalculator(reader=reader).next_solar_eclipse_at_location(
            _civil_ut1(2024, 4, 7), 32.78, -96.8, elevation_m=131.0, kind="total",
        )
    # USNO reports UT1 and uses a published Delta T of 72.8 seconds here.
    # https://aa.usno.navy.mil/api/eclipses/solar/date?date=2024-04-08&coords=32.78,-96.8&height=131
    maximum_ut1 = julian_day(2024, 4, 8, 18 + 42 / 60 + 33 / 3600)
    assert local.event.data.eclipse_type.is_total and local.topocentric_overlap
    assert abs(local.event.jd_ut - maximum_ut1) * _DAY_SECONDS < 10.0
    assert (local.sun.altitude, local.sun.azimuth) == pytest.approx((64.6, 188.0), abs=0.1)


def test_inpop19a_verified_conjunction_uses_the_serving_spk_and_eop(release):
    file, _, _ = release
    start_ut1 = julian_day(2024, 4, 8, 18.0)
    end_ut1 = julian_day(2024, 4, 8, 18.7)
    with SpkReader(file) as reader:
        result = conjunctions_in_range_with_truth(
            Body.SUN, Body.MOON, start_ut1, end_ut1, reader, verify_intervals=True,
        )
        event, = result.events
        witness, = result.resolution.witnesses
        assert not result.resolution.unresolved
        assert result.resolution.planetary_ephemeris == "INPOP19a"
        assert result.resolution.source_sha256 == (reader._source_identity.sha256,)
        assert witness.lower_jd_ut1 < event.jd_ut < witness.upper_jd_ut1
        assert witness.upper_offset_deg[1] < 0 < witness.lower_offset_deg[0]
        reference_tt = julian_day(2024, 4, 8, 18 + 22 / 60 + 0.4 / 3600)
        assert abs(_ut1_to_ephemeris_tt(event.jd_ut, reader) - reference_tt) * _DAY_SECONDS < 8.0


def test_inpop19a_bounded_event_clock_requires_complete_direct_eop(release):
    file, _, _ = release
    with SpkReader(file) as reader:
        clock = MarriageClockEnclosures(reader, reader._kernel_identity)
        modern = julian_day(2024, 4, 8)
        offsets = (-1e-4, 0.0, 1e-4)
        tt = clock.tt(modern + offsets[0], modern + offsets[-1])
        for offset in offsets:
            assert tt.lo <= _ut1_to_ephemeris_tt(modern + offset, reader) <= tt.hi
        with pytest.raises(EnclosureUnavailable, match="outside_direct_eop"):
            clock.tt(julian_day(1900, 1, 2), julian_day(1900, 1, 3))


@pytest.mark.slow
def test_inpop19a_bounded_lunar_evidence_encloses_a_cspice_contact(release):
    spice = pytest.importorskip("spiceypy")
    file, _, _ = release
    maximum_tt = julian_day(2025, 3, 14, 7.01)
    contact_tt = julian_day(2025, 3, 14, 5.18)
    with SpkReader(file) as reader:
        calculator = EclipseCalculator(reader=reader)
        maximum = calculator.lunar_evidence(
            maximum_tt, offset_days=(-0.001, 0.001), products=("occurrence", "extrema"),
            max_evaluations=128, tolerance_seconds=1.0,
        )
        pool = KernelPool((reader,))
        crossing = EclipseCalculator(reader=pool).lunar_evidence(
            contact_tt, offset_days=(-0.003, 0.003), products=("contacts",),
            max_evaluations=128, tolerance_seconds=1.0,
        )
        source_hash = reader._source_identity.sha256
    occurrence, _, extrema = maximum.products
    _, contacts, _ = crossing.products
    assert (occurrence.state, contacts.state, extrema.state) == ("proved", "proved", "bounded")
    for product in (occurrence, contacts, extrema):
        assert product.coverage_complete and product.source.raw_record_words_verified
        assert product.source.kernel_sha256 == source_hash
    assert contacts.source.reader_route == "unambiguous_pool_snapshot"
    root, = (cell for cell in contacts.cells if cell.state == "unique")
    assert root.partition == "umbral"

    def umbral_margin(jd_tt):
        et = (tt_to_tdb(jd_tt) - _J2000) * _DAY_SECONDS
        sun, _ = spice.spkpos("SUN", et, "J2000", "CN", "EARTH")
        moon, _ = spice.spkpos("MOON", et, "J2000", "NONE", "EARTH")
        ds, dm = math.hypot(*sun), math.hypot(*moon)
        return (1.01 * math.asin(EARTH_RADIUS_KM / dm) - math.asin(SUN_RADIUS_KM / ds)
                + math.asin(EARTH_RADIUS_KM / ds) + math.asin(MOON_RADIUS_KM / dm)
                - spice.vsep(spice.vminus(sun), moon))

    with spice.KernelPool(str(file)):
        # Margin signs at the two reported bounds independently bracket U1.
        assert umbral_margin(contact_tt + float(Fraction(root.domain.lower_exact))) < 0.0
        assert umbral_margin(contact_tt + float(Fraction(root.domain.upper_exact))) > 0.0


@pytest.mark.slow
def test_inpop19a_bounded_solar_occurrence_and_width(release):
    file, _, _ = release
    with SpkReader(file) as reader:
        calculator = EclipseCalculator(reader=reader)
        result = calculator.solar_evidence(
            julian_day(2024, 4, 8, 18.29), offset_days=(-0.001, 0.001),
            products=("occurrence", "surface_topology", "geographic_width"),
            max_evaluations=256, tolerance_seconds=1.0,
        )
        source_hash = reader._source_identity.sha256
    occurrence, _, topology, _, width = result.products
    assert occurrence.state == "proved" and occurrence.witnesses
    assert topology.state == "proved" and topology.topology.complete
    assert width.state == "bounded" and width.coverage_complete and width.precision_met
    estimate = next(q.bound for q in width.values if q.name == "geographic_width")
    assert 190.0 < estimate.lower < estimate.upper < 205.0
    assert Fraction(estimate.upper_exact) - Fraction(estimate.lower_exact) <= 1
    for product in (occurrence, width):
        assert product.source.clock_policy == "direct_eop"
        assert product.source.raw_record_words_verified and product.source.kernel_sha256 == source_hash
