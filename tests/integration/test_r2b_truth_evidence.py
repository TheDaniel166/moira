"""Bounded R2B evidence for additive time, frame, and kernel truth surfaces.

Authority comparisons use ERFA, the independently maintained implementation of
the IAU SOFA standards algorithms.  Kernel tests use the admitted DE441 reader
and independently assemble the governing geometry from public NAIF routes.
They are geometric invariants, not a second ephemeris or a Horizons residual.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone, tzinfo
from importlib import import_module
import json
import math
from unittest.mock import Mock

import pytest

from moira.constants import Body, EARTH_ROUTE, NAIF_ROUTES
from moira.coordinates import transform_ecliptic_equatorial_with_truth
from moira.dispatch import MoiraBackend, settings
from moira.facade import (
    datetime_from_jd,
    datetime_from_jd_with_truth,
    delta_t_from_jd_with_truth,
    ecliptic_to_equatorial,
    ecliptic_to_equatorial_with_truth,
    equatorial_to_horizontal,
    equatorial_to_horizontal_with_truth,
    jd_from_datetime,
    jd_from_datetime_with_truth,
    local_sidereal_time,
    local_sidereal_time_with_truth,
    planet_relative_to_with_truth,
    true_lilith_with_truth,
    true_obliquity,
    true_obliquity_with_truth,
    utc_to_tt_with_truth,
    utc_to_ut1_with_truth,
)
from moira.julian import ut_to_tt
from scripts.replay_lightbox_receipts import (
    CALENDAR_BACKENDS,
    CALENDAR_FORWARD_CASES,
    CALENDAR_FORWARD_SAMPLE_PROPERTY,
    CALENDAR_FORWARD_TOLERANCE_SECONDS,
    CALENDAR_INVERSE_CASES,
    CALENDAR_INVERSE_SAMPLE_PROPERTY,
    CALENDAR_INVERSE_TOLERANCE_SECONDS,
    ECLIPTIC_CASES,
    ECLIPTIC_REGRESSION_CASES,
    ECLIPTIC_REGRESSION_TOLERANCE_ARCSEC,
    ECLIPTIC_SAMPLE_PROPERTY,
    FRAME_TOLERANCE_ARCSEC,
    HORIZONTAL_CASES,
    HORIZONTAL_SAMPLE_PROPERTY,
    HORIZONTAL_TOLERANCE_ARCSEC,
    HORIZONTAL_VALUE_SAMPLE_PROPERTY,
    OBLIQUITY_CASES,
    OBLIQUITY_SAMPLE_PROPERTY,
    SIDEREAL_CASES,
    SIDEREAL_EXPLICIT_TT_OFFSET_DAYS,
    SIDEREAL_JD_UT1,
    SIDEREAL_LONGITUDES_DEG_EAST,
    SIDEREAL_SAMPLE_PROPERTY,
    SIDEREAL_TOLERANCE_ARCSEC,
    SIDEREAL_VALUE_CASES,
    SIDEREAL_VALUE_NUTATION_DEG,
    SIDEREAL_VALUE_SAMPLE_PROPERTY,
)

erfa = pytest.importorskip("erfa")
np = pytest.importorskip("numpy")


ARCSEC_PER_DEGREE = 3600.0
SECONDS_PER_DAY = 86400.0
SOFA_ANGULAR_THRESHOLD_ARCSEC = 0.001
JULIAN_DATE_THRESHOLD_DAYS = 1.0e-9
GM_EARTH_MOON_KM3_S2 = 403503.236


def _split_jd(jd: float) -> tuple[float, float]:
    integer = float(math.floor(jd))
    return integer, jd - integer


def _wrapped_arcsec(first_deg: float, second_deg: float) -> float:
    return abs((first_deg - second_deg + 180.0) % 360.0 - 180.0) * ARCSEC_PER_DEGREE


def _erfa_horizon_angles(ra: float, dec: float, lst: float, latitude: float) -> tuple[float, float]:
    azimuth, altitude = erfa.hd2ae(
        math.radians(math.remainder(lst - ra, 360.0)), math.radians(dec), math.radians(latitude),
    )
    return math.degrees(azimuth), math.degrees(altitude)


def _vector_norm(vector: tuple[float, float, float]) -> float:
    return math.sqrt(sum(component * component for component in vector))


def _cross(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
) -> tuple[float, float, float]:
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


def _subtract(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
) -> tuple[float, float, float]:
    return tuple(a - b for a, b in zip(first, second))  # type: ignore[return-value]


def _route_position(reader, route, jd_tt: float) -> tuple[float, float, float]:
    result = [0.0, 0.0, 0.0]
    for center, target in route:
        vector = reader.position(center, target, jd_tt)
        for index in range(3):
            result[index] += vector[index]
    return result[0], result[1], result[2]


def _body_barycentric(reader, body: str, jd_tt: float) -> tuple[float, float, float]:
    if body == Body.EARTH:
        return _route_position(reader, EARTH_ROUTE, jd_tt)
    if body == Body.MOON:
        emb = _route_position(reader, ((0, 3),), jd_tt)
        moon_from_emb = _route_position(reader, NAIF_ROUTES[Body.MOON], jd_tt)
        return tuple(a + b for a, b in zip(emb, moon_from_emb))  # type: ignore[return-value]
    return _route_position(reader, NAIF_ROUTES[body], jd_tt)


def _true_ecliptic_from_icrf_erfa(
    vector: tuple[float, float, float],
    jd_tt: float,
) -> tuple[float, float, float]:
    """Rotate one ICRF vector with the ERFA IAU 2006/2000A matrix stack."""

    date1, date2 = _split_jd(jd_tt)
    matrix = erfa.pnm06a(date1, date2)
    true_equatorial = tuple(
        sum(float(matrix[row][column]) * vector[column] for column in range(3))
        for row in range(3)
    )
    _dpsi, deps = erfa.nut06a(date1, date2)
    true_obliquity = erfa.obl06(date1, date2) + deps
    x, y, z = true_equatorial
    cos_eps = math.cos(true_obliquity)
    sin_eps = math.sin(true_obliquity)
    ecliptic = (
        x,
        y * cos_eps + z * sin_eps,
        -y * sin_eps + z * cos_eps,
    )
    distance = _vector_norm(ecliptic)
    longitude = math.degrees(math.atan2(ecliptic[1], ecliptic[0])) % 360.0
    latitude = math.degrees(math.asin(ecliptic[2] / distance))
    return longitude, latitude, distance


def _true_lilith_longitude_from_state_erfa(reader, jd_tt: float) -> float:
    moon_position, moon_velocity_per_day = reader.position_and_velocity(3, 301, jd_tt)
    earth_position, earth_velocity_per_day = reader.position_and_velocity(3, 399, jd_tt)
    position = _subtract(moon_position, earth_position)
    velocity = tuple(
        component / SECONDS_PER_DAY
        for component in _subtract(moon_velocity_per_day, earth_velocity_per_day)
    )
    angular_momentum = _cross(position, velocity)
    velocity_cross_momentum = _cross(velocity, angular_momentum)
    radius = _vector_norm(position)
    eccentricity = tuple(
        velocity_cross_momentum[index] / GM_EARTH_MOON_KM3_S2
        - position[index] / radius
        for index in range(3)
    )
    apogee = tuple(-component for component in eccentricity)
    longitude, _latitude, _distance = _true_ecliptic_from_icrf_erfa(apogee, jd_tt)
    return longitude


class _UnspecifiedUTCOffset(tzinfo):
    """Represent a time zone that supplies no UTC offset."""

    def utcoffset(self, _dt):
        return None


@pytest.mark.integration
class TestR2BTimeTruthEvidence:
    """Authority and branch evidence for the additive civil/time truth APIs."""

    @pytest.fixture(params=CALENDAR_BACKENDS)
    def calendar_backend(self, request, monkeypatch) -> str:
        monkeypatch.setattr(settings, "_default_backend", MoiraBackend(request.param))
        return request.param

    @pytest.mark.parametrize("case", CALENDAR_FORWARD_CASES)
    def test_public_datetime_to_jd_matches_erfa(self, case, calendar_backend, monkeypatch, record_property) -> None:
        source = datetime.fromisoformat(CALENDAR_FORWARD_CASES[case])
        # Normalize via the explicit operand rather than the implementation's astimezone call.
        civil_wall_clock = source.replace(tzinfo=None)
        normalized = civil_wall_clock - source.utcoffset()
        midnight = normalized.replace(hour=0, minute=0, second=0, microsecond=0)
        elapsed = (normalized - midnight).total_seconds()
        date1, date2 = erfa.cal2jd(normalized.year, normalized.month, normalized.day)

        native = import_module("moira.moira_native")
        native_jd = Mock(wraps=native.julian_day)
        monkeypatch.setattr(native, "julian_day", native_jd)
        observed = jd_from_datetime(source)
        assert native_jd.called == (calendar_backend == "native")
        assert type(observed) is float

        residual = math.fsum([observed, -date1, -date2, -elapsed / SECONDS_PER_DAY]) * SECONDS_PER_DAY
        assert abs(residual) < CALENDAR_FORWARD_TOLERANCE_SECONDS
        record_property(CALENDAR_FORWARD_SAMPLE_PROPERTY, json.dumps({
            "case": case, "backend": calendar_backend,
            "residual_seconds": residual, "pyerfa_version": erfa.__version__,
        }))

    @pytest.mark.parametrize("case", CALENDAR_INVERSE_CASES)
    def test_public_jd_to_datetime_matches_erfa(self, case, calendar_backend, monkeypatch, record_property) -> None:
        jd = CALENDAR_INVERSE_CASES[case]
        year, month, day, fraction = erfa.jd2cal(*_split_jd(jd))
        midnight = datetime(int(year), int(month), int(day), tzinfo=timezone.utc)
        native = import_module("moira.moira_native")
        native_calendar = Mock(wraps=native.calendar_from_jd)
        monkeypatch.setattr(native, "calendar_from_jd", native_calendar)
        observed = datetime_from_jd(jd)
        assert native_calendar.called == (calendar_backend == "native")
        assert observed.tzinfo is timezone.utc
        assert observed.date() == midnight.date()

        residual = (observed - midnight).total_seconds() - float(fraction) * SECONDS_PER_DAY
        assert abs(residual) < CALENDAR_INVERSE_TOLERANCE_SECONDS
        record_property(CALENDAR_INVERSE_SAMPLE_PROPERTY, json.dumps({
            "case": case, "backend": calendar_backend,
            "residual_seconds": residual, "pyerfa_version": erfa.__version__,
        }))

    @pytest.mark.parametrize("zone", [None, _UnspecifiedUTCOffset()], ids=["naive", "undefined-offset"])
    def test_public_datetime_to_jd_requires_defined_utc_offset(self, zone) -> None:
        with pytest.raises(ValueError, match="requires a timezone-aware datetime"):
            jd_from_datetime(datetime(2000, 1, 1, tzinfo=zone))

    @pytest.mark.parametrize("source", [
        datetime.fromisoformat("0001-01-01T00:00:00+01:00"),
        datetime.fromisoformat("9999-12-31T23:59:59-01:00"),
    ])
    def test_public_datetime_to_jd_refuses_unrepresentable_utc_normalization(self, source) -> None:
        with pytest.raises(OverflowError):
            jd_from_datetime(source)

    @pytest.mark.parametrize(("jd", "message"), [
        (math.nan, "jd must be finite"), (math.inf, "jd must be finite"), (-math.inf, "jd must be finite"),
        (1e300, "representable time-transform domain"), (-1e300, "representable time-transform domain"),
        (math.nextafter(1721425.5, -math.inf), "astronomical year 0"),
        (5373484.5, "astronomical year 10000"),
    ])
    def test_public_jd_to_datetime_refuses_invalid_dates(self, jd, message, calendar_backend) -> None:
        with pytest.raises(ValueError, match=message):
            datetime_from_jd(jd)

    @pytest.mark.parametrize(
        "source",
        [
            pytest.param(datetime(1972, 1, 1, tzinfo=timezone.utc), id="utc-era-start"),
            pytest.param(datetime(2000, 1, 1, 12, tzinfo=timezone.utc), id="j2000-noon"),
            pytest.param(
                datetime(
                    2024,
                    4,
                    8,
                    18,
                    17,
                    30,
                    123456,
                    tzinfo=timezone(timedelta(hours=-4)),
                ),
                id="offset-and-microseconds",
            ),
        ],
    )
    def test_civil_datetime_to_jd_matches_erfa_calendar(self, source: datetime) -> None:
        truth = jd_from_datetime_with_truth(source)
        normalized = source.astimezone(timezone.utc)
        date1, date2 = erfa.cal2jd(
            normalized.year,
            normalized.month,
            normalized.day,
        )
        fraction = (
            normalized.hour
            + normalized.minute / 60.0
            + normalized.second / 3600.0
            + normalized.microsecond / 3_600_000_000.0
        ) / 24.0

        assert abs(truth.jd_utc - float(date1 + date2 + fraction)) < (
            JULIAN_DATE_THRESHOLD_DAYS
        )
        assert truth.normalized_datetime_utc == normalized
        assert truth.source_scale == "civil_datetime_with_explicit_offset"
        assert truth.target_scale == "UTC_coded_civil_JD"

    @pytest.mark.parametrize(
        "jd",
        [
            pytest.param(2441317.5, id="1972-midnight"),
            pytest.param(2451545.0, id="j2000-noon"),
            pytest.param(2460409.928821, id="2024-fraction"),
        ],
    )
    def test_jd_calendar_decomposition_matches_erfa(self, jd: float) -> None:
        truth = datetime_from_jd_with_truth(jd, input_scale="caller_named_test_scale")
        year, month, day, fraction = erfa.jd2cal(*_split_jd(jd))
        expected_seconds = float(fraction) * SECONDS_PER_DAY
        observed_seconds = (
            truth.calendar_datetime.hour * 3600.0
            + truth.calendar_datetime.minute * 60.0
            + truth.calendar_datetime.second
            + truth.calendar_datetime.microsecond / 1_000_000.0
        )

        assert (
            truth.calendar_datetime.year,
            truth.calendar_datetime.month,
            truth.calendar_datetime.day,
        ) == (int(year), int(month), int(day))
        assert abs(observed_seconds - expected_seconds) < 5.0e-5
        assert truth.scale_conversion_applied is False
        assert truth.input_scale == "caller_named_test_scale"

    @pytest.mark.parametrize(
        "jd_utc",
        [
            pytest.param(2441317.5, id="1972-era-start"),
            pytest.param(2451545.0, id="j2000"),
            pytest.param(2460409.5, id="2024-eop-era"),
        ],
    )
    def test_atomic_utc_adapters_match_erfa(self, jd_utc: float) -> None:
        utc1, utc2 = _split_jd(jd_utc)
        truth_tt = utc_to_tt_with_truth(jd_utc)
        tai1, tai2 = erfa.utctai(utc1, utc2)
        tt1, tt2 = erfa.taitt(tai1, tai2)
        truth_ut1 = utc_to_ut1_with_truth(jd_utc)
        ut11, ut12 = erfa.utcut1(utc1, utc2, truth_ut1.dut1_seconds)

        assert abs(truth_tt.jd_tt - float(tt1 + tt2)) < JULIAN_DATE_THRESHOLD_DAYS
        assert abs(truth_ut1.jd_ut1 - float(ut11 + ut12)) < (
            JULIAN_DATE_THRESHOLD_DAYS
        )
        assert truth_tt.conversion_mode == "atomic_UTC_to_TAI_to_TT"
        assert truth_tt.tai_minus_utc_seconds is not None
        assert truth_tt.delta_t_applied_to_tt_conversion is False

    @pytest.mark.parametrize(
        ("jd_ut1", "expected_source"),
        [
            pytest.param(2378496.5, "hpiers_de430_le430", id="historical-table"),
            pytest.param(2460310.5, "iers_eop_direct", id="iers-eop"),
            pytest.param(2469807.5, "future_scenario", id="future-scenario"),
        ],
    )
    def test_delta_t_truth_names_each_admitted_source_branch(
        self,
        jd_ut1: float,
        expected_source: str,
    ) -> None:
        truth = delta_t_from_jd_with_truth(jd_ut1)

        assert truth.source_product == expected_source
        assert truth.input_timescale == "UT1"
        assert truth.output_quantity == "TT_minus_UT1_seconds"
        assert math.isfinite(truth.seconds)
        assert all(math.isfinite(term.coefficient) for term in truth.tidal_terms)

    @pytest.mark.parametrize(
        "jd_ut1",
        SIDEREAL_JD_UT1,
        ids=["j1500", "j1800", "j2000", "j2024", "j2100"],
    )
    @pytest.mark.parametrize(("mode", "tt_source", "corrections"), SIDEREAL_CASES)
    def test_local_sidereal_time_matches_erfa_sofa(
        self,
        jd_ut1: float,
        mode: str,
        tt_source: str,
        corrections: str,
        record_property,
    ) -> None:
        longitude = SIDEREAL_LONGITUDES_DEG_EAST[jd_ut1]
        supplied_tt = jd_ut1 + SIDEREAL_EXPLICIT_TT_OFFSET_DAYS if tt_source == "explicit" else None
        supplied_dpsi = 0.01 if corrections in {"nutation_only", "both_supplied"} else None
        supplied_obliquity = 19.0 if corrections in {"obliquity_only", "both_supplied"} else None
        call_mode = {} if (mode, tt_source, corrections) == ("apparent", "derived", "derived") else {"mode": mode}
        truth = local_sidereal_time_with_truth(
            jd_ut1, longitude, **call_mode, jd_tt=supplied_tt,
            nutation_longitude=supplied_dpsi, obliquity=supplied_obliquity,
        )
        expected_tt = ut_to_tt(jd_ut1) if supplied_tt is None else supplied_tt
        assert truth.jd_tt == expected_tt
        assert truth.jd_ut1 == jd_ut1
        assert truth.longitude_deg_east == longitude
        assert truth.effective_mode == truth.requested_mode == mode
        assert 0.0 <= truth.local_sidereal_time_deg < 360.0

        ut1 = _split_jd(jd_ut1)
        tt = _split_jd(expected_tt)
        gmst = math.degrees(erfa.gmst06(*ut1, *tt))
        assert _wrapped_arcsec(truth.greenwich_mean_sidereal_time_deg, gmst) < SIDEREAL_TOLERANCE_ARCSEC
        if mode == "mean":
            assert truth.nutation_source == "not_applied"
            assert truth.equation_of_equinoxes_deg == 0.0
            assert truth.nutation_longitude_deg is None
            assert truth.equation_of_equinoxes_obliquity_deg is None
            reference = gmst
        else:
            dpsi = math.degrees(erfa.nut06a(*tt)[0]) if supplied_dpsi is None else supplied_dpsi
            obliquity = math.degrees(erfa.obl06(*tt)) if supplied_obliquity is None else supplied_obliquity
            expected_ee = math.degrees(erfa.ee00(*tt, math.radians(obliquity), math.radians(dpsi)))
            assert abs(truth.equation_of_equinoxes_deg - expected_ee) * ARCSEC_PER_DEGREE < SIDEREAL_TOLERANCE_ARCSEC
            assert abs(truth.nutation_longitude_deg - dpsi) * ARCSEC_PER_DEGREE < SIDEREAL_TOLERANCE_ARCSEC
            assert abs(truth.equation_of_equinoxes_obliquity_deg - obliquity) * ARCSEC_PER_DEGREE < SIDEREAL_TOLERANCE_ARCSEC
            if supplied_dpsi is not None:
                assert truth.nutation_longitude_deg == supplied_dpsi
            if supplied_obliquity is not None:
                assert truth.equation_of_equinoxes_obliquity_deg == supplied_obliquity
            if corrections == "derived":
                assert truth.nutation_source == "derived_IAU_2000A_and_IAU_2006"
                reference = math.degrees(erfa.gst06a(*ut1, *tt))
            else:
                expected_source = "caller_supplied" if corrections == "both_supplied" else "mixed_caller_and_derived"
                assert truth.nutation_source == expected_source
                reference = gmst + expected_ee

        expected = (reference + longitude) % 360.0

        residual = ((truth.local_sidereal_time_deg - expected + 180.0) % 360.0 - 180.0)
        residual *= ARCSEC_PER_DEGREE
        assert abs(residual) < SIDEREAL_TOLERANCE_ARCSEC
        record_property(
            SIDEREAL_SAMPLE_PROPERTY,
            json.dumps({
                "jd_ut1": truth.jd_ut1,
                "jd_tt": truth.jd_tt,
                "mode": mode,
                "tt_source": tt_source,
                "corrections": corrections,
                "longitude_deg_east": longitude,
                "residual_arcsec": residual,
                "pyerfa_version": erfa.__version__,
            }),
        )

    @pytest.mark.parametrize(
        ("overrides", "error"),
        [
            ({"mode": "mean", "nutation_longitude": 0.0}, "mean sidereal time does not accept"),
            ({"mode": "mean", "obliquity": 0.0}, "mean sidereal time does not accept"),
            ({"mode": "sidereal"}, "mode must be"),
            ({"longitude": math.nan}, "longitude"),
            ({"jd_ut": math.inf}, "jd_ut"),
            ({"jd_tt": math.nan}, "jd_tt"),
            ({"nutation_longitude": math.nan}, "nutation_longitude"),
            ({"obliquity": math.inf}, "obliquity"),
        ],
    )
    def test_local_sidereal_time_refuses_invalid_inputs(self, overrides, error: str) -> None:
        request = {"jd_ut": 2451545.0, "longitude": 0.0, **overrides}
        with pytest.raises(ValueError, match=error):
            local_sidereal_time_with_truth(**request)

    @pytest.mark.parametrize("jd_ut1", SIDEREAL_JD_UT1)
    @pytest.mark.parametrize(("tt_source", "nutation", "backend"), SIDEREAL_VALUE_CASES)
    def test_local_sidereal_time_value_matches_erfa(
        self, jd_ut1: float, tt_source: str, nutation: str, backend: str, monkeypatch, record_property,
    ) -> None:
        native = import_module("moira.moira_native")
        native_gast = Mock(wraps=native.apparent_sidereal_time)
        monkeypatch.setattr(native, "apparent_sidereal_time", native_gast)
        monkeypatch.setattr(settings, "_default_backend", MoiraBackend(backend))
        longitude = SIDEREAL_LONGITUDES_DEG_EAST[jd_ut1]
        dpsi = SIDEREAL_VALUE_NUTATION_DEG[nutation]
        operands = {}
        if nutation != "default":
            operands["nutation_longitude"] = dpsi
        if tt_source == "explicit":
            operands["jd_tt"] = jd_ut1 + SIDEREAL_EXPLICIT_TT_OFFSET_DAYS
            jd_tt = operands["jd_tt"]
        else:
            jd_tt = ut_to_tt(jd_ut1)

        tt = _split_jd(jd_tt)
        gmst = erfa.gmst06(*_split_jd(jd_ut1), *tt)
        equinoxes = erfa.ee00(*tt, erfa.obl06(*tt), math.radians(dpsi))
        if jd_ut1 == 2451545.0 and nutation == "default":
            assert abs(math.degrees(equinoxes)) * ARCSEC_PER_DEGREE > 2 * SIDEREAL_TOLERANCE_ARCSEC
        expected = (math.degrees(gmst + equinoxes) + longitude) % 360.0

        result = local_sidereal_time(jd_ut1, longitude, **operands)
        if backend == "native":
            native_gast.assert_called_once_with(jd_ut1, jd_tt, dpsi)
        else:
            native_gast.assert_not_called()
        assert 0.0 <= result < 360.0
        assert local_sidereal_time(jd_ut1, longitude, obliquity=19.0, **operands) == result
        wrapped_result = local_sidereal_time(jd_ut1, longitude + 360.0, **operands)
        assert 0.0 <= wrapped_result < 360.0
        assert _wrapped_arcsec(wrapped_result, result) < 1e-8
        if nutation == "default":
            assert local_sidereal_time(jd_ut1, longitude, nutation_longitude=0.0, **operands) == result

        residual = math.remainder(result - expected, 360.0) * ARCSEC_PER_DEGREE
        assert abs(residual) < SIDEREAL_TOLERANCE_ARCSEC
        record_property(SIDEREAL_VALUE_SAMPLE_PROPERTY, json.dumps({
            "jd_ut1": jd_ut1, "jd_tt": jd_tt, "longitude_deg_east": longitude,
            "tt_source": tt_source, "nutation": nutation, "backend": backend,
            "residual_arcsec": residual, "pyerfa_version": erfa.__version__,
        }))

    @pytest.mark.parametrize(("argument", "invalid"), [
        ("jd_ut", math.inf), ("jd_tt", math.nan), ("longitude", math.nan),
        ("nutation_longitude", math.nan), ("obliquity", math.inf),
    ])
    def test_local_sidereal_time_value_refuses_invalid_input(self, argument: str, invalid: float) -> None:
        inputs = {"jd_ut": 2451545.0, "longitude": 0.0, argument: invalid}
        with pytest.raises(ValueError, match=argument):
            local_sidereal_time(**inputs)


@pytest.mark.integration
class TestR2BFrameTruthEvidence:
    """SOFA and geometric evidence for frame and singularity truth."""

    @pytest.mark.parametrize("case", OBLIQUITY_CASES)
    def test_true_obliquity_surfaces_match_erfa(self, case, monkeypatch, request, record_property) -> None:
        fixture = OBLIQUITY_CASES[case]
        jd_tt = fixture["jd_tt"]
        nutation = import_module("moira.nutation_2000a")
        nutation._ensure_tables_loaded()
        if fixture["nutation_backend"] == "python":
            monkeypatch.setattr(nutation, "_moira_native", None)
        else:
            assert nutation._moira_native is not None and nutation._NATIVE_TABLES_REGISTERED
        nutation.nutation_2000a.cache_clear()
        request.addfinalizer(nutation.nutation_2000a.cache_clear)

        date1, date2 = _split_jd(jd_tt)
        _dpsi, deps = erfa.nut06a(date1, date2)
        mean = erfa.obl06(date1, date2)
        truth = true_obliquity_with_truth(jd_tt)
        scalar = true_obliquity(jd_tt)
        assert truth.jd_tt == jd_tt and truth.input_timescale == "TT"
        assert truth.true_obliquity_deg == truth.mean_obliquity_deg + truth.nutation_in_obliquity_deg
        assert scalar == truth.true_obliquity_deg
        assert truth.mean_model == "IAU_2006_P03"
        assert truth.nutation_model == "IAU_2000A_adjusted_for_IAU_2006"
        residuals = {
            "mean_arcsec": (truth.mean_obliquity_deg - math.degrees(mean)) * ARCSEC_PER_DEGREE,
            "nutation_arcsec": (truth.nutation_in_obliquity_deg - math.degrees(deps)) * ARCSEC_PER_DEGREE,
            "true_arcsec": (truth.true_obliquity_deg - math.degrees(mean + deps)) * ARCSEC_PER_DEGREE,
            "scalar_arcsec": (scalar - math.degrees(mean + deps)) * ARCSEC_PER_DEGREE,
        }
        assert all(abs(value) < FRAME_TOLERANCE_ARCSEC for value in residuals.values())
        record_property(OBLIQUITY_SAMPLE_PROPERTY, json.dumps({"case": case, "pyerfa_version": erfa.__version__, **residuals}))

    @pytest.mark.parametrize("invalid", [math.nan, math.inf, -math.inf])
    def test_true_obliquity_surfaces_refuse_nonfinite_tt(self, invalid: float) -> None:
        for calculate in (true_obliquity, true_obliquity_with_truth):
            with pytest.raises(ValueError, match="jd_tt must be finite"):
                calculate(invalid)

    @pytest.mark.parametrize("case", HORIZONTAL_CASES)
    def test_horizontal_truth_matches_erfa_or_singularity_invariant(self, case: str, record_property) -> None:
        ra_deg, dec_deg, lst_deg, latitude_deg, analytic_altitude = HORIZONTAL_CASES[case]
        truth = equatorial_to_horizontal_with_truth(ra_deg, dec_deg, lst_deg, latitude_deg)
        assert (truth.right_ascension_deg, truth.declination_deg) == (ra_deg, dec_deg)
        assert (truth.local_sidereal_time_deg, truth.observer_latitude_deg) == (lst_deg, latitude_deg)
        assert 0.0 <= truth.hour_angle_deg < 360.0
        assert _wrapped_arcsec(truth.hour_angle_deg, lst_deg - ra_deg) < 1e-8
        assert -90.0 <= truth.altitude_deg <= 90.0

        if analytic_altitude is None:
            azimuth, expected_altitude = _erfa_horizon_angles(ra_deg, dec_deg, lst_deg, latitude_deg)
            assert truth.azimuth_defined is True
            assert 0.0 <= truth.azimuth_deg < 360.0
            azimuth_residual = math.remainder(truth.azimuth_deg - azimuth, 360.0) * ARCSEC_PER_DEGREE
            assert abs(azimuth_residual) < HORIZONTAL_TOLERANCE_ARCSEC
        else:
            assert truth.azimuth_defined is False
            assert truth.azimuth_deg == 0.0
            azimuth_residual = None
            expected_altitude = analytic_altitude
        altitude_residual = (truth.altitude_deg - expected_altitude) * ARCSEC_PER_DEGREE
        assert abs(altitude_residual) < HORIZONTAL_TOLERANCE_ARCSEC
        record_property(HORIZONTAL_SAMPLE_PROPERTY, json.dumps({
            "case": case,
            "altitude_residual_arcsec": altitude_residual,
            "azimuth_residual_arcsec": azimuth_residual,
            "pyerfa_version": erfa.__version__,
        }))

    @pytest.mark.parametrize("case", HORIZONTAL_CASES)
    def test_horizontal_angle_pair_matches_erfa_or_singularity_invariant(self, case: str, record_property) -> None:
        ra, dec, lst, latitude, analytic_altitude = HORIZONTAL_CASES[case]
        result = equatorial_to_horizontal(ra, dec, lst, latitude)
        assert isinstance(result, tuple)
        azimuth, altitude = result
        assert 0.0 <= azimuth < 360.0
        assert -90.0 <= altitude <= 90.0
        if analytic_altitude is None:
            expected_azimuth, expected_altitude = _erfa_horizon_angles(ra, dec, lst, latitude)
            azimuth_residual = math.remainder(azimuth - expected_azimuth, 360.0) * ARCSEC_PER_DEGREE
            assert abs(azimuth_residual) < HORIZONTAL_TOLERANCE_ARCSEC
        else:
            assert azimuth == 0.0
            expected_altitude = analytic_altitude
            azimuth_residual = None
        altitude_residual = (altitude - expected_altitude) * ARCSEC_PER_DEGREE
        assert abs(altitude_residual) < HORIZONTAL_TOLERANCE_ARCSEC
        record_property(HORIZONTAL_VALUE_SAMPLE_PROPERTY, json.dumps({
            "case": case, "altitude_residual_arcsec": altitude_residual,
            "azimuth_residual_arcsec": azimuth_residual, "pyerfa_version": erfa.__version__,
        }))

    @pytest.mark.parametrize("case", ECLIPTIC_CASES)
    def test_ecliptic_surfaces_match_erfa_rotation(self, case: str, record_property) -> None:
        longitude, latitude, obliquity, defined = ECLIPTIC_CASES[case]
        truth = ecliptic_to_equatorial_with_truth(longitude, latitude, obliquity)
        legacy = ecliptic_to_equatorial(longitude, latitude, obliquity)
        assert legacy == (truth.right_ascension_deg, truth.declination_deg)
        assert (truth.ecliptic_longitude_deg, truth.ecliptic_latitude_deg, truth.obliquity_deg) == (longitude, latitude, obliquity)
        assert truth.source_frame == "ecliptic_spherical_caller_epoch"
        assert truth.target_frame == "equatorial_spherical_same_epoch"
        assert truth.transform_method == "spherical_rotation_about_x_axis"
        direction = erfa.s2c(math.radians(longitude), math.radians(latitude))
        # ERFA's Rx is passive. Negating the angle gives the active +obliquity rotation.
        reference = erfa.rxp(erfa.rx(-math.radians(obliquity), np.eye(3)), direction)
        expected_ra, expected_dec = map(math.degrees, erfa.c2s(reference))
        assert float(np.linalg.norm(reference)) == pytest.approx(1.0, abs=1e-15)
        assert bool(np.linalg.norm(reference[:2]) > 1e-14) is defined

        residuals = {}
        for prefix, (ra, dec) in (("", (truth.right_ascension_deg, truth.declination_deg)), ("tuple_", legacy)):
            assert 0.0 <= ra < 360.0 and -90.0 <= dec <= 90.0
            vector = erfa.s2c(math.radians(ra), math.radians(dec))
            separation = math.atan2(float(np.linalg.norm(np.cross(reference, vector))), float(np.dot(reference, vector)))
            residuals[f"{prefix}direction_arcsec"] = math.degrees(separation) * ARCSEC_PER_DEGREE
            residuals[f"{prefix}declination_arcsec"] = (dec - expected_dec) * ARCSEC_PER_DEGREE
            if defined:
                residuals[f"{prefix}ra_arcsec"] = math.remainder(ra - expected_ra, 360.0) * ARCSEC_PER_DEGREE
            else:
                assert ra == 0.0 and abs(dec) == 90.0
                residuals[f"{prefix}ra_arcsec"] = None
        if not defined:
            nullable = transform_ecliptic_equatorial_with_truth(longitude, latitude, obliquity, transform="ecliptic_to_equatorial")
            assert nullable.right_ascension_deg is None
            assert nullable.declination_deg == truth.declination_deg
        tolerance = ECLIPTIC_REGRESSION_TOLERANCE_ARCSEC if case in ECLIPTIC_REGRESSION_CASES else FRAME_TOLERANCE_ARCSEC
        assert all(abs(value) < tolerance for value in residuals.values() if value is not None)
        record_property(ECLIPTIC_SAMPLE_PROPERTY, json.dumps({"case": case, "pyerfa_version": erfa.__version__, **residuals}))

    @pytest.mark.parametrize(("argument", "invalid"), [
        ("lon_deg", math.nan), ("lat_deg", math.inf), ("obliquity_deg", -math.inf),
        ("lat_deg", -90.0001), ("lat_deg", 90.0001),
    ])
    def test_ecliptic_surfaces_refuse_invalid_input(self, argument: str, invalid: float) -> None:
        inputs = {"lon_deg": 0.0, "lat_deg": 0.0, "obliquity_deg": 23.4, argument: invalid}
        for calculate in (ecliptic_to_equatorial, ecliptic_to_equatorial_with_truth):
            with pytest.raises(ValueError, match=argument):
                calculate(**inputs)

    @pytest.mark.parametrize(("argument", "invalid"), [
        ("ra_deg", math.inf), ("dec_deg", math.nan), ("lst_deg", math.inf), ("lat_deg", math.nan),
        ("dec_deg", -91.0), ("lat_deg", 91.0),
    ])
    def test_horizontal_surfaces_refuse_invalid_input(self, argument: str, invalid: float) -> None:
        inputs = dict.fromkeys(("ra_deg", "dec_deg", "lst_deg", "lat_deg"), 0.0)
        inputs[argument] = invalid
        for calculate in (equatorial_to_horizontal, equatorial_to_horizontal_with_truth):
            with pytest.raises(ValueError, match=argument):
                calculate(**inputs)


@pytest.mark.integration
@pytest.mark.requires_ephemeris
class TestR2BKernelTruthEvidence:
    """DE441-bound geometric invariants for centers and lunar apogee."""

    @pytest.mark.parametrize(
        ("body", "center", "jd_ut1"),
        [
            pytest.param(Body.MARS, Body.SUN, 2451545.0, id="mars-from-sun-j2000"),
            pytest.param(Body.MARS, Body.JUPITER, 2460310.5, id="mars-from-jupiter-2024"),
            pytest.param(Body.VENUS, Body.EARTH, 2460409.5, id="venus-from-earth-2024"),
        ],
    )
    def test_relative_planet_truth_matches_direct_spk_vector_geometry(
        self,
        reader,
        body: str,
        center: str,
        jd_ut1: float,
    ) -> None:
        wrapped = planet_relative_to_with_truth(
            body,
            center,
            jd_ut1,
            reader=reader,
        )
        body_ssb = _body_barycentric(reader, body, wrapped.truth.jd_tt)
        center_ssb = _body_barycentric(reader, center, wrapped.truth.jd_tt)
        expected = _true_ecliptic_from_icrf_erfa(
            _subtract(body_ssb, center_ssb),
            wrapped.truth.jd_tt,
        )

        assert _wrapped_arcsec(wrapped.result.longitude, expected[0]) < (
            SOFA_ANGULAR_THRESHOLD_ARCSEC
        )
        assert abs(wrapped.result.latitude - expected[1]) * ARCSEC_PER_DEGREE < (
            SOFA_ANGULAR_THRESHOLD_ARCSEC
        )
        assert wrapped.result.distance == pytest.approx(expected[2], abs=1.0e-6)
        assert wrapped.truth.body == body
        assert wrapped.truth.center_body == center
        assert wrapped.truth.kernel_identity == "DE-0441LE-0441"
        assert wrapped.truth.position_mode == "geometric"
        assert wrapped.truth.light_time_applied is False
        assert wrapped.truth.aberration_applied is False

    @pytest.mark.parametrize(
        "jd_ut1",
        [
            pytest.param(2451545.0, id="j2000"),
            pytest.param(2461199.9375, id="2026"),
        ],
    )
    def test_true_lilith_truth_matches_independent_eccentricity_vector(
        self,
        reader,
        jd_ut1: float,
    ) -> None:
        wrapped = true_lilith_with_truth(jd_ut1, reader=reader)
        expected_longitude = _true_lilith_longitude_from_state_erfa(
            reader,
            wrapped.truth.jd_tt,
        )
        half_span = wrapped.truth.speed_sample_half_span_days
        before = _true_lilith_longitude_from_state_erfa(
            reader,
            wrapped.truth.jd_tt - half_span,
        )
        after = _true_lilith_longitude_from_state_erfa(
            reader,
            wrapped.truth.jd_tt + half_span,
        )
        expected_speed = (
            (after - before + 180.0) % 360.0 - 180.0
        ) / (2.0 * half_span)

        assert _wrapped_arcsec(wrapped.result.longitude, expected_longitude) < (
            SOFA_ANGULAR_THRESHOLD_ARCSEC
        )
        assert wrapped.result.speed == pytest.approx(expected_speed, abs=2.0e-6)
        assert wrapped.truth.center == "Earth_geocenter"
        assert wrapped.truth.method == "osculating_lunar_apogee_from_eccentricity_vector"
        assert wrapped.truth.gravitational_parameter_km3_s2 == GM_EARTH_MOON_KM3_S2
        assert wrapped.truth.kernel_identity == "DE-0441LE-0441"

    def test_relative_planet_rejects_a_zero_center_vector(self, reader) -> None:
        with pytest.raises(ValueError, match="must be different"):
            planet_relative_to_with_truth(
                Body.MARS,
                Body.MARS,
                2451545.0,
                reader=reader,
            )
