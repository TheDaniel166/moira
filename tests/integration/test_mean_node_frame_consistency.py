"""Authority checks for mean lunar node and apogee longitudes and rates."""

from __future__ import annotations

from datetime import datetime, timezone
import math

import pytest

from moira.julian import centuries_from_j2000, jd_from_datetime, tt_to_ut, ut_to_tt, utc_to_ut1
from moira.nodes import mean_lilith, mean_node
from moira.obliquity import nutation

erfa = pytest.importorskip("erfa")


def _angular_difference_arcsec(a: float, b: float) -> float:
    return ((a - b + 180.0) % 360.0 - 180.0) * 3600.0


@pytest.mark.parametrize(
    "jd_tt",
    [
        pytest.param(2314654.0, id="1625"),
        pytest.param(2450333.25, id="1996"),
        pytest.param(2451545.0, id="j2000"),
        pytest.param(2461199.9375, id="2026"),
    ],
)
def test_mean_node_mean_equinox_matches_iers_erfa(jd_tt: float) -> None:
    """Authority validation against ERFA's IERS 2003 faom03 argument."""
    jd_ut = tt_to_ut(jd_tt)
    T = centuries_from_j2000(jd_tt)
    expected = math.degrees(erfa.faom03(T)) % 360.0

    actual = mean_node(jd_ut, nutation=False).longitude

    assert abs(_angular_difference_arcsec(actual, expected)) < 1.0e-5


@pytest.mark.parametrize("apply_nutation", [False, True])
def test_mean_node_uses_supplied_tt_for_argument_and_nutation(monkeypatch, apply_nutation: bool) -> None:
    """The explicit clock binds both terms and bypasses UT1-to-TT derivation."""

    def unexpected_conversion(_jd: float) -> float:
        pytest.fail("mean_node must use supplied TT directly")

    monkeypatch.setattr("moira.nodes.ut_to_tt", unexpected_conversion)
    jd_ut1, jd_tt = 2451545.0, 2451546.0
    expected = math.degrees(erfa.faom03(centuries_from_j2000(jd_tt)))
    if apply_nutation:
        expected += nutation(jd_tt)[0]
    actual = mean_node(jd_ut1, nutation=apply_nutation, jd_tt=jd_tt).longitude
    assert abs(_angular_difference_arcsec(actual, expected)) < 1.0e-5


@pytest.mark.parametrize(
    "jd_ut",
    [
        pytest.param(2439528.1944444445, id="1967"),
        pytest.param(2451545.0, id="j2000"),
        pytest.param(2461199.9375, id="2026"),
    ],
)
def test_mean_node_true_frame_differs_from_mean_frame_by_dpsi(jd_ut: float) -> None:
    """Frame invariant: true-equinox longitude is mean longitude plus Δψ."""
    jd_tt = ut_to_tt(jd_ut)
    dpsi_deg, _ = nutation(jd_tt)
    mean_longitude = mean_node(jd_ut, nutation=False).longitude
    true_longitude = mean_node(jd_ut, nutation=True).longitude

    assert abs(
        _angular_difference_arcsec(
            true_longitude,
            (mean_longitude + dpsi_deg) % 360.0,
        )
    ) < 1.0e-8
    assert mean_node(jd_ut).longitude == true_longitude


@pytest.mark.parametrize(
    "jd_ut",
    [
        pytest.param(2439528.1944444445, id="1967"),
        pytest.param(2451545.0, id="j2000"),
        pytest.param(2461199.9375, id="2026"),
    ],
)
def test_mean_node_speed_matches_mean_equinox_polynomial_rate(jd_ut: float) -> None:
    """The reported speed is the derivative of the governing mean argument."""
    step_days = 0.01
    before = mean_node(jd_ut - step_days, nutation=False).longitude
    after = mean_node(jd_ut + step_days, nutation=False).longitude
    finite_difference = (
        ((after - before + 180.0) % 360.0 - 180.0) / (2.0 * step_days)
    )

    actual = mean_node(jd_ut, nutation=False)

    assert actual.speed == pytest.approx(finite_difference, abs=2.0e-9)


@pytest.mark.parametrize(
    ("jd_tt", "swiss_mean_node"),
    [
        pytest.param(
            2314654.0,
            173.96717511336527,
            id="swe_calc-ipl10-1625",
        ),
        pytest.param(
            2450333.25,
            189.21224137130957,
            id="swe_nod_aps-method1-1996",
        ),
    ],
)
def test_mean_node_true_frame_is_corroborated_by_shipped_swiss_fixture(
    jd_tt: float,
    swiss_mean_node: float,
) -> None:
    """Secondary corroboration, not primary proof.

    Provenance: ``tests/fixtures/swe_t.exp``, Swiss Ephemeris 2.10.02a.
    The 1625 value is ``swe_calc`` body 10 with ``SEFLG_SPEED``; the 1996
    value is the Moon's ascending node from ``swe_nod_aps`` method 1.
    Both use the fixture's default true-equinox-of-date convention. The
    one-arcsecond tolerance admits historical model differences; the IERS
    and frame invariants above carry the primary proof burden.
    """
    actual = mean_node(tt_to_ut(jd_tt)).longitude

    assert abs(_angular_difference_arcsec(actual, swiss_mean_node)) < 1.0


@pytest.mark.parametrize(
    "jd_ut",
    [
        pytest.param(2439528.1944444445, id="1967"),
        pytest.param(2451545.0, id="j2000"),
        pytest.param(2461199.9375, id="2026"),
    ],
)
def test_mean_lilith_uses_the_same_explicit_equinox_policy(jd_ut: float) -> None:
    """Mean Lilith must not remain the chart's hidden mean-frame exception."""
    jd_tt = ut_to_tt(jd_ut)
    dpsi_deg, _ = nutation(jd_tt)
    mean_longitude = mean_lilith(jd_ut, nutation=False).longitude
    true_longitude = mean_lilith(jd_ut, nutation=True).longitude

    assert abs(
        _angular_difference_arcsec(
            true_longitude,
            (mean_longitude + dpsi_deg) % 360.0,
        )
    ) < 1.0e-8
    assert mean_lilith(jd_ut).longitude == true_longitude


def _simon_apogee_ecliptic_longitude(jd_tt: float) -> float:
    """Construct the apsidal vector in an orthonormal basis of the mean orbit."""
    t = (jd_tt - 2451545.0) / 36525.0
    # Simon et al. (1994), p. 670, section 3.4(b.3), mean ecliptic of date.
    inclination = math.radians(5.15668983 - 0.00008 * t / 3600.0)
    node = erfa.faom03(t)
    argument_of_apogee = erfa.faf03(t) - erfa.fal03(t) + math.pi
    ascending = (math.cos(node), math.sin(node), 0.0)
    pole = (
        math.sin(inclination) * math.sin(node),
        -math.sin(inclination) * math.cos(node),
        math.cos(inclination),
    )
    transverse = erfa.pxp(pole, ascending)
    along_ascending = math.cos(argument_of_apogee)
    along_transverse = math.sin(argument_of_apogee)
    x, y, _z = (
        along_ascending * a + along_transverse * b for a, b in zip(ascending, transverse)
    )
    return math.degrees(math.atan2(y, x)) % 360.0


_MEAN_LILITH_TT_EPOCHS = [
    pytest.param(1538803.5, id="500-bce"),
    pytest.param(2314654.0, id="1625"),
    pytest.param(2450333.25, id="1996"),
    pytest.param(2451545.0, id="j2000"),
    pytest.param(2452412.17, id="longitude-wrap"),
    pytest.param(2461199.9375, id="2026"),
]


@pytest.mark.parametrize("jd_tt", _MEAN_LILITH_TT_EPOCHS)
@pytest.mark.parametrize("apply_nutation", [False, True], ids=["mean-equinox", "true-equinox"])
def test_mean_lilith_matches_vector_projection(jd_tt: float, apply_nutation: bool) -> None:
    """The ecliptic azimuth follows the Simon inclination and IERS orbital arguments."""
    jd_ut = tt_to_ut(jd_tt)
    expected = _simon_apogee_ecliptic_longitude(jd_tt)
    tolerance_arcsec = 1.0e-5
    if apply_nutation:
        delta_psi, _ = erfa.nut06a(2451545.0, jd_tt - 2451545.0)
        expected = (expected + math.degrees(delta_psi)) % 360.0
        # The installed IAU 2000A series uses the tolerance of the ERFA frame tests.
        tolerance_arcsec = 1.0e-3

    actual = mean_lilith(jd_ut, nutation=apply_nutation).longitude

    assert 0.0 <= actual < 360.0
    assert abs(_angular_difference_arcsec(actual, expected)) < tolerance_arcsec


@pytest.mark.parametrize("jd_tt", _MEAN_LILITH_TT_EPOCHS)
@pytest.mark.parametrize("apply_nutation", [False, True], ids=["mean-equinox", "true-equinox"])
def test_mean_lilith_speed_matches_vector_projection_rate(jd_tt: float, apply_nutation: bool) -> None:
    """Both speed modes report the mean projected rate in degrees per TT day."""
    # The fourth-order stencil allows wider steps to limit roundoff in the
    # far-past ERFA arguments. Each arc is unwrapped across the 0-degree seam.
    step_days = 2.0
    inner_arc = _angular_difference_arcsec(
        _simon_apogee_ecliptic_longitude(jd_tt + step_days),
        _simon_apogee_ecliptic_longitude(jd_tt - step_days),
    )
    outer_arc = _angular_difference_arcsec(
        _simon_apogee_ecliptic_longitude(jd_tt + 2.0 * step_days),
        _simon_apogee_ecliptic_longitude(jd_tt - 2.0 * step_days),
    )
    expected = (8.0 * inner_arc - outer_arc) / (3600.0 * 12.0 * step_days)

    actual = mean_lilith(tt_to_ut(jd_tt), nutation=apply_nutation).speed

    assert actual == pytest.approx(expected, rel=0.0, abs=2.0e-9)


@pytest.mark.parametrize(
    ("when", "swiss_mean_apog"),
    [
        pytest.param(
            datetime(1995, 7, 4, 9, 5, tzinfo=timezone.utc),
            80.3030,
            id="issue-18-1995-07-04",
        ),
        pytest.param(
            datetime(1955, 2, 8, 18, 45, tzinfo=timezone.utc),
            236.7037,
            id="issue-18-1955-02-08",
        ),
    ],
)
def test_projected_mean_lilith_is_corroborated_by_issue_18_swiss_fixture(
    when: datetime,
    swiss_mean_apog: float,
) -> None:
    """Secondary corroboration, not a parity target.

    Provenance: GitHub TheDaniel166/moira#18, pyswisseph 2.10.3.2
    ``swe.calc_ut(..., swe.MEAN_APOG)`` on the reporter's UTC instants.
    The fixture is rounded and the two implementations use different mean
    elements. The vector projection tests above validate Moira's model.
    """
    jd_ut = utc_to_ut1(jd_from_datetime(when))
    actual = mean_lilith(jd_ut).longitude
    assert abs(_angular_difference_arcsec(actual, swiss_mean_apog)) < 5.0
