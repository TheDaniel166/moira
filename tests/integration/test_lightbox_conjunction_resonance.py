"""Independent, bounded Wave 2 comparisons for the conjunction and resonance APIs."""

from fractions import Fraction
import json
import math

import numpy as np
import pytest

from moira import facade
from moira.julian import ut_to_tt
from scripts.replay_lightbox_receipts import PHENOMENA_MODES, phenomena_case_limits, phenomena_reference


erfa = pytest.importorskip("erfa")
REFERENCE = phenomena_reference()
DAY = 86400.0
J2000 = 2451545.0


def _tt(jd, mode):
    if mode == "geocentric":
        return jd
    return jd - erfa.dtdb(J2000, jd - J2000, 0.0, 0.0, 0.0, 0.0) / DAY


def _longitude(jd, coordinates, mode):
    date2 = _tt(jd, mode) - J2000
    matrix = erfa.rx(
        erfa.obl06(J2000, date2) + erfa.nut06a(J2000, date2)[1],
        erfa.pnm06a(J2000, date2),
    )
    direction = erfa.s2c(*np.radians(coordinates)) if mode == "geocentric" else coordinates
    x, y, _ = matrix @ direction
    return math.degrees(math.atan2(y, x)) % 360.0


def _reference_root(mode, evidence):
    first, second = evidence["samples"]
    epoch = first[2][0]
    x = []
    offsets = []
    first_longitudes = []
    for (j1, a), (j2, b) in zip(first, second, strict=True):
        assert j1 == j2
        lon1 = _longitude(j1, a, mode)
        lon2 = _longitude(j2, b, mode)
        x.append((j1 - epoch) * DAY)
        offsets.append(math.remainder(lon1 - lon2, 360.0))
        first_longitudes.append(lon1)
    assert offsets[0] * offsets[-1] < 0.0
    assert max(map(abs, offsets)) < 90.0

    fit = np.polynomial.Polynomial.fit(x, offsets, 3)
    roots = [root.real for root in fit.roots() if abs(root.imag) < 1e-8 and x[0] < root.real < x[-1]]
    offset, = roots
    expected_tt = _tt(epoch + offset / DAY, mode)
    assert abs(expected_tt - evidence["root_jd_tt"]) * DAY < 1e-3
    unwrapped = np.degrees(np.unwrap(np.radians(first_longitudes)))
    longitude = float(np.polynomial.Polynomial.fit(x, unwrapped, 3)(offset) % 360.0)
    assert abs(math.remainder(longitude - evidence["longitude_deg"], 360)) * 3600.0 < 1e-5
    direction = 1 if offsets[-1] > offsets[0] else -1
    return evidence["root_jd_tt"], evidence["longitude_deg"], direction


def _record(record_property, surface, case, residuals):
    limits = phenomena_case_limits(surface)[case]
    assert limits.keys() == residuals.keys()
    for field, value in residuals.items():
        assert abs(value) < limits[field], (surface, case, field, value)
    record_property(f"lightbox_{surface}", json.dumps({"case": case, "residuals": residuals}))


CONJUNCTION_CASES = [
    (surface, case)
    for surface, modes in PHENOMENA_MODES.items()
    if modes != ("nominal",)
    for case in phenomena_case_limits(surface)
]
RESONANCE_CASES = [
    (surface, case)
    for surface in ("resonance", "resonance_with_truth")
    for case in phenomena_case_limits(surface)
]


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize(("surface", "case"), CONJUNCTION_CASES)
def test_conjunction_searches_against_horizons(surface, case, reader, record_property):
    selected, label = case.split("/")
    reference = REFERENCE["conjunctions"][label]
    mode = reference["mode"]
    body1, body2 = reference["bodies"]
    start, end = reference["start_jd_nominal"], reference["end_jd_nominal"]

    options = {"verify_intervals": True} if selected == "verified" else {}
    result = getattr(facade, surface)(body1, body2, start, end, reader=reader, **options)
    with_truth = surface.endswith("_with_truth")
    events = result.events if with_truth else result
    refs = [_reference_root(mode, evidence) for evidence in reference["roots"]]
    assert len(events) == len(refs)
    times = [event.jd_ut for event in events]
    assert times == sorted(set(times))
    assert all(start <= t <= end for t in times)
    for event in events:
        assert event.body == f"{body1}-{body2}"
        assert event.phenomenon == ("Conjunction" if mode == "geocentric" else "Heliocentric Conjunction")

    if with_truth:
        truth = result.truth
        assert (truth.body1, truth.body2, truth.jd_start_ut1, truth.jd_end_ut1) == (body1, body2, start, end)
        assert truth.result_count == len(events)
        assert truth.coarse_step_days == 3.0
        assert (truth.bisection_tolerance_days, truth.bisection_max_iterations, truth.polish_neighborhood_steps) == (1e-8, 96, 64)
        if mode == "geocentric":
            assert truth.reference_frame == "apparent_geocentric_true_ecliptic_of_date"
            assert truth.center == "geocenter"
        else:
            assert truth.reference_frame == "heliocentric_true_ecliptic_of_date"
            assert truth.center == "Sun"
        if selected == "verified":
            assert truth.coarse_pass == "source_bound_apparent_longitude_intervals"
            assert truth.post_event_advance_days == 0.0
            resolution = result.resolution
            assert resolution.planetary_ephemeris == "DE441"
            assert resolution.source_sha256 and all(len(digest) == 64 for digest in resolution.source_sha256)
            assert resolution.excluded_intervals > 0
            assert not resolution.unresolved
            for event, (_, _, direction), witness in zip(events, refs, resolution.witnesses, strict=True):
                assert witness.lower_jd_ut1 < event.jd_ut < witness.upper_jd_ut1
                assert witness.direction == direction
                before = max(witness.lower_offset_deg) if direction == 1 else -min(witness.lower_offset_deg)
                after = min(witness.upper_offset_deg) if direction == 1 else -max(witness.upper_offset_deg)
                assert before < 0 < after
                assert min(direction * rate for rate in witness.relative_rate_deg_per_day) > 0
        else:
            assert result.resolution is None
            assert truth.post_event_advance_days == (1e-6 if mode == "geocentric" else 2.0)

    _record(record_property, surface, case, {
        "epoch_seconds": max((abs(ut_to_tt(event.jd_ut) - ref[0]) * DAY for event, ref in zip(events, refs)), default=0.0),
        "longitude_arcsec": max(
            (abs(math.remainder(event.value - ref[1], 360.0)) * 3600.0 for event, ref in zip(events, refs)), default=0.0,
        ),
        "event_mismatches": 0,
        "decision_mismatches": 0,
    })


@pytest.mark.parametrize(("surface", "case"), RESONANCE_CASES)
def test_nominal_resonance_against_exact_arithmetic(surface, case, record_property):
    body1, body2 = case.split("/")
    periods = REFERENCE["periods_days"]
    p1, p2 = Fraction(periods[body1]), Fraction(periods[body2])
    ratio = p1 / p2
    synodic = p1 * p2 / abs(p1 - p2)
    candidates = (Fraction(round(ratio * den), den) for den in range(1, 51))
    closest = min(candidates, key=lambda target: (abs(ratio - target), target.denominator, target.numerator))

    value = getattr(facade, surface)(body1, body2)
    if surface.endswith("_with_truth"):
        truth = value.truth
        assert (truth.body1, truth.body2) == (body1, body2)
        assert (truth.body1_sidereal_period_days, truth.body2_sidereal_period_days) == (float(p1), float(p2))
        assert truth.max_denominator == 50
        assert truth.period_source == "Body.SIDEREAL_PERIODS"
        value = value.result
    assert value.near_integer == (closest.numerator, closest.denominator)
    assert value.harmonic_ratio == f"{closest.numerator}:{closest.denominator}"
    _record(record_property, surface, case, {
        "ratio": value.ratio - float(ratio),
        "synodic_days": value.synodic_period - float(synodic),
        "approximation_error": value.error - float(abs(ratio - closest)),
        "decision_mismatches": 0,
    })


@pytest.mark.parametrize("surface", ("resonance", "resonance_with_truth"))
@pytest.mark.parametrize("pair", (("Sun", "Mars"), ("Moon", "Venus"), ("Mercury", "Mercury")))
def test_nominal_resonance_refuses_unsupported_period_pairs(surface, pair):
    with pytest.raises(ValueError, match="mean orbital periods|distinct orbital periods"):
        getattr(facade, surface)(*pair)


@pytest.mark.parametrize("surface", tuple(surface for surface in PHENOMENA_MODES if surface != "resonance" and surface != "resonance_with_truth"))
def test_conjunctions_refuse_reversed_intervals(surface):
    with pytest.raises(ValueError, match="jd_end"):
        getattr(facade, surface)("Mercury", "Venus", 2451546.0, 2451545.0, reader=object())


@pytest.mark.parametrize("start,end,error", [
    (2414000.0, 2414001.0, "1900"),
    (2451545.0, 2451912.0, "366 days"),
    (2451545.0, 2451545.0, "positive"),
])
def test_verified_conjunctions_refuse_outside_proof_domain(start, end, error):
    with pytest.raises(ValueError, match=error):
        facade.conjunctions_in_range_with_truth("Jupiter", "Saturn", start, end, reader=object(), verify_intervals=True)
