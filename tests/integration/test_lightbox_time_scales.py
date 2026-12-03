"""Independent source and policy comparisons for the three public clock reductions."""

from __future__ import annotations

from datetime import date
import json
import math

import pytest

from moira import julian
from moira.facade import delta_t_from_jd, utc_to_tt, utc_to_ut1
from scripts.replay_lightbox_receipts import (
    TIME_SCALE_EOP_CASES,
    TIME_SCALE_GAP_CASES,
    TIME_SCALE_HISTORICAL_YEARS,
    TIME_SCALE_MODEL_CASES,
    TIME_SCALE_TOLERANCE_SECONDS,
    TIME_SCALE_UTC_HANDOFF_CASES,
    time_scale_reference_cases,
)


erfa = pytest.importorskip("erfa")
pytestmark = pytest.mark.integration
DAY = 86400.0
MJD_ZERO = 2400000.5

# Bulletin A UT1-UTC column of USNO finals2000A.all, checked against the
# admitted IERS CSV-derived snapshot. Use TAI offsets from ERFA, not Moira.
RAPID_DUT1 = {
    41684: 0.8084178,
    51544: 0.3554779,
    51545: 0.3546013,
    57753: -0.4077601,
    57754: 0.5912821,
    60408: -0.0158724,
    60409: -0.0167880,
}
# HPIERS/HMNAO historical table, with the documented later-row choice at
# duplicate -1600 and 1850 knots. These are published fitted values.
HPIERS_SECONDS = {-2000: 46800.0, -1600: 37800.0, -720: 20550.0, -700: 20170.0, 1850: 9.32, 1965: 35.09}
# USNO deltat.data first-of-month samples, before rounding the aggregate.
USNO_2015 = (67.6439, 67.6765, 67.7117, 67.7591, 67.8012, 67.8402, 67.8606, 67.8822, 67.9120, 67.9546, 68.0055, 68.0514)
USNO_2026 = (69.1099, 69.1133, 69.1168, 69.1330)


def _calendar_jd(year: int, month: int = 1, day: int = 1) -> float:
    return float(sum(erfa.cal2jd(year, month, day)))


def _seconds_from_pair(pair, jd: float) -> float:
    return float(math.fsum([*pair, -jd]) * DAY)


def _record(record_property, surface: str, case: str, jd: float, observed: float, reference: float) -> None:
    reviewed = time_scale_reference_cases(surface)[case]
    assert jd == reviewed["jd_input"]
    # Allow sub-nanosecond arithmetic variation in the independent
    # reconstruction. Receipts always carry the exact reviewed reference.
    assert math.isclose(reference, reviewed["reference_offset_seconds"], rel_tol=0.0, abs_tol=1e-9)
    residual = observed - reviewed["reference_offset_seconds"]
    assert abs(residual) < TIME_SCALE_TOLERANCE_SECONDS[surface]
    record_property(f"lightbox_{surface}", json.dumps({
        "case": case, **reviewed, "residual_seconds": residual,
        "pyerfa_version": erfa.__version__,
    }))


def _record_conversion(record_property, surface: str, case: str, jd: float, converted: float, reference: float) -> None:
    _record(record_property, surface, case, jd, (converted - jd) * DAY, reference)


def _ut1_minus_tai_at_midnight(mjd: int) -> float:
    year, month, day, _ = erfa.jd2cal(MJD_ZERO, mjd)
    return RAPID_DUT1[mjd] - float(erfa.dat(year, month, day, 0.0))


@pytest.mark.parametrize("case", TIME_SCALE_EOP_CASES)
def test_public_scales_against_erfa_and_sampled_iers_rows(case, record_property):
    mjd, seconds = TIME_SCALE_EOP_CASES[case]
    jd = MJD_ZERO + mjd + seconds / DAY
    year, month, day, _ = erfa.jd2cal(MJD_ZERO, mjd)
    hour, remainder = divmod(seconds, 3600)
    minute, second = divmod(remainder, 60)
    utc = erfa.dtf2d("UTC", year, month, day, hour, minute, second)
    tai = erfa.utctai(*utc)
    tt = erfa.taitt(*tai)
    first = _ut1_minus_tai_at_midnight(mjd)
    ut1_minus_tai = first
    if seconds:
        ut1_minus_tai += seconds / DAY * (_ut1_minus_tai_at_midnight(mjd + 1) - first)
    dut1 = ut1_minus_tai + float(erfa.dat(year, month, day, seconds / DAY))
    ut1 = erfa.utcut1(*utc, dut1)

    # erfa.dtf2d constructs its UTC quasi-JD on leap days. The Moira input
    # is the separately assembled civil label on a nominal 86400-second day.
    _record_conversion(record_property, "utc_to_tt", case, jd, utc_to_tt(jd), _seconds_from_pair(tt, jd))
    _record_conversion(record_property, "utc_to_ut1", case, jd, utc_to_ut1(jd), _seconds_from_pair(ut1, jd))
    jd_ut1 = float(sum(ut1))
    expected_delta_t = math.fsum([*tt, -ut1[0], -ut1[1]]) * DAY
    _record(record_property, "delta_t_from_jd", case, jd_ut1, delta_t_from_jd(jd_ut1), expected_delta_t)


def _long_term_polynomial(year: int) -> float:
    return -20.0 + 32.0 * ((year - 1820) / 100.0) ** 2


@pytest.mark.parametrize("case", TIME_SCALE_HISTORICAL_YEARS)
def test_public_historical_scales_against_authority_and_proxy_policy(case, record_property):
    year = TIME_SCALE_HISTORICAL_YEARS[case]
    jd = _calendar_jd(year)
    if case == "ancient-polynomial":
        delta = _long_term_polynomial(year)
    elif case == "ancient-bridge":
        delta = (_long_term_polynomial(-2100) + HPIERS_SECONDS[-2000]) / 2.0
    elif case == "hpiers-interpolation":
        delta = (HPIERS_SECONDS[-720] + HPIERS_SECONDS[-700]) / 2.0
    else:
        delta = HPIERS_SECONDS[year]

    _record_conversion(record_property, "utc_to_ut1", case, jd, utc_to_ut1(jd), 0.0)
    _record_conversion(record_property, "utc_to_tt", case, jd, utc_to_tt(jd), delta)
    _record(record_property, "delta_t_from_jd", case, jd, delta_t_from_jd(jd), delta)


def _use_constant_model(monkeypatch, seconds: float, data: dict[int, float]) -> None:
    monkeypatch.setattr(julian.EOPRegistry, "_data", data)
    monkeypatch.setattr(julian, "_resolve_delta_t", lambda _year: julian._resolved_delta_t(seconds, "synthetic_fixture"))


@pytest.mark.parametrize("case", TIME_SCALE_UTC_HANDOFF_CASES)
def test_public_1972_handoff_with_controlled_delta_t(case, monkeypatch, record_property):
    _use_constant_model(monkeypatch, 42.5, {})
    jd, smoothstep = TIME_SCALE_UTC_HANDOFF_CASES[case]
    ut1_offset = (42.184 - 42.5) * smoothstep
    _record_conversion(record_property, "utc_to_ut1", case, jd, utc_to_ut1(jd), ut1_offset)
    _record_conversion(record_property, "utc_to_tt", case, jd, utc_to_tt(jd), 42.5 + ut1_offset)


@pytest.mark.parametrize("case", TIME_SCALE_GAP_CASES)
def test_public_eop_gap_rules_and_outer_taper(case, monkeypatch, record_property):
    first = MJD_ZERO + 60000
    right = first + 2 + 0.2 / DAY
    last = right + 1
    fallback_delta = 68.0
    atomic_offset = 69.184
    right_delta = atomic_offset - 0.2
    # At half a Julian year the cubic taper has weight 1/2. The internal
    # gap uses its UT1 midpoint, while the missing neighbouring day holds zero.
    expected = {
        "synthetic-valid-zero": (first + 0.25, atomic_offset),
        "synthetic-internal-gap": ((first + 1 + right) / 2, (atomic_offset + right_delta) / 2),
        "synthetic-leading-taper": (first - 365.25 / 2, (fallback_delta + atomic_offset) / 2),
        "synthetic-trailing-taper": (last + 365.25 / 2, (fallback_delta + right_delta) / 2),
        "synthetic-no-extended-taper": (first - 366, fallback_delta),
        "synthetic-empty-eop": (first + 1, fallback_delta),
    }
    jd_ut1, delta = expected[case]
    _use_constant_model(monkeypatch, fallback_delta, {} if case == "synthetic-empty-eop" else {60000: 0.0, 60002: 0.2})
    correction = atomic_offset - delta
    jd_utc = jd_ut1 - correction / DAY
    _record_conversion(record_property, "utc_to_ut1", case, jd_utc, utc_to_ut1(jd_utc), correction)
    _record(record_property, "delta_t_from_jd", case, jd_ut1, delta_t_from_jd(jd_ut1), delta)


def _monthly_anchor(year: int, samples: tuple[float, ...]) -> tuple[float, float]:
    start = date(year, 1, 1)
    offsets = [(date(year, month, 1) - start).days for month in range(1, len(samples) + 1)]
    return _calendar_jd(year) + math.fsum(offsets) / len(offsets), round(math.fsum(samples) / len(samples), 2)


def _future_scenario(jd: float) -> float:
    year, _, _, _ = erfa.jd2cal(jd, 0.0)
    year = int(year)
    year_start = _calendar_jd(year)
    year_coordinate = year + (jd - year_start) / (_calendar_jd(year + 1) - year_start)
    anchor_jd, anchor_total = _monthly_anchor(2026, USNO_2026)
    anchor_year = 2026 + (anchor_jd - _calendar_jd(2026)) / 365.0
    # Direct assembly of Moira's deterministic scenario with published tidal
    # and GIA coefficients. The offset holds the admitted anchor at the join.
    curvature = 43.7 - 0.80 * 365.25 / 20.0
    return anchor_total + curvature * ((year_coordinate - anchor_year) / 100.0) ** 2


@pytest.mark.parametrize("case", TIME_SCALE_MODEL_CASES)
def test_public_delta_t_with_no_eop_against_source_assembly(case, monkeypatch, record_property):
    monkeypatch.setattr(julian.EOPRegistry, "_data", {})
    if case == "hpiers-to-monthly-bridge":
        mean_jd, mean = _monthly_anchor(2015, USNO_2015)
        jd = (_calendar_jd(2015) + mean_jd) / 2.0
        expected = (67.69 + mean) / 2.0  # HPIERS 2015.0 and the USNO mean.
    elif case == "usno-2015-mean":
        jd, expected = _monthly_anchor(2015, USNO_2015)
    elif case == "usno-2026-partial-mean":
        jd, expected = _monthly_anchor(2026, USNO_2026)
    else:
        jd = _calendar_jd(2100 if case == "future-scenario-2100" else 2200)
        expected = _future_scenario(jd)
    _record(record_property, "delta_t_from_jd", case, jd, delta_t_from_jd(jd), expected)


def test_future_utc_uses_last_admitted_atomic_offset_and_scenario_relation(record_property):
    case = "future-scenario-2100"
    jd = _calendar_jd(2100)
    ut1 = utc_to_ut1(jd)
    _record_conversion(record_property, "utc_to_tt", case, jd, utc_to_tt(jd), 69.184)
    # Solve the reference relation at its own UT1. The engine result under
    # test cannot determine the oracle's input or its reference offset.
    reference_ut1 = jd
    for _ in range(3):
        reference_ut1 = jd + (69.184 - _future_scenario(reference_ut1)) / DAY
    _record_conversion(record_property, "utc_to_ut1", case, jd, ut1, 69.184 - _future_scenario(reference_ut1))


@pytest.mark.parametrize("calculate", [utc_to_tt, utc_to_ut1, delta_t_from_jd])
@pytest.mark.parametrize("value", [math.nan, math.inf, 40000001.0])
def test_public_scales_reject_invalid_jd(calculate, value):
    with pytest.raises(ValueError, match="finite|representable time-transform domain"):
        calculate(value)
