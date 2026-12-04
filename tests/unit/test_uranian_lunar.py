"""Source replays and geometry checks for Witte's lunar timing workflows."""

from fractions import Fraction
from math import inf, remainder

import pytest

from moira import (
    UranianDailyLunarChart, UranianLunationProfection, UranianSynodicLunation,
    uranian_daily_lunar_chart, uranian_lunation_profection, uranian_synodic_lunation,
)
from moira import uranian_lunar as lunar
from moira.houses import _local_angles_at
from moira.julian import calendar_from_jd, julian_day


def _dms(degree, minute):
    return degree + Fraction(minute, 60)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_wittes_wilhelm_first_and_sixty_third_lunations_and_profection(moira_engine):
    # Die Synodische Lunation, pp. 53–55. Use Witte's rectified radix as
    # reproduced by Kröncke, KENNER 01/2010 p. 2.
    clock = 9 + 13 / 60 + 5 / 3600
    natal = julian_day(1859, 1, 27, clock)
    first = moira_engine.uranian_synodic_lunation(natal)
    assert isinstance(first, UranianSynodicLunation)
    assert first.start_jd_ut1 == natal
    assert first.natal_elongation_deg == pytest.approx(_dms(287, 24), abs=0.01, rel=0)
    assert first.end_sun_deg == pytest.approx(_dms(337, 4), abs=0.02, rel=0)
    assert first.end_moon_deg == pytest.approx(_dms(264, 28), abs=0.05, rel=0)
    assert first.moon_arc_deg == pytest.approx(_dms(390, 4), abs=0.05, rel=0)
    assert tuple(p.elongation_deg for p in first.phases) == (300, 330, *range(0, 300, 30))
    assert first.phases[0].moon_longitude_deg == pytest.approx(_dms(248, 7), abs=0.02, rel=0)
    assert first.phases[0].life_year_fraction * 365 == pytest.approx(13, abs=0.2, rel=0)

    event = julian_day(1921, 4, 11, clock)
    result = moira_engine.uranian_lunation_profection(natal, event, 52.5, 13.5, factors=("Sun", "Moon", "MC", "ASC"))
    assert isinstance(result, UranianLunationProfection)
    later = result.lunation
    assert later.ordinal == 62  # Witte calls the interval the 63rd lunation.
    assert tuple(p.life_year_fraction for p in later.phases) == tuple(p.life_year_fraction for p in first.phases)
    assert (later.end_moon_deg - later.end_sun_deg) % 360 == pytest.approx(later.natal_elongation_deg, abs=1e-5)
    conjunction = next(p for p in later.phases if p.elongation_deg == 0)
    assert calendar_from_jd(conjunction.jd_ut1)[:3] == (1864, 2, 7)
    assert conjunction.sun_longitude_deg == pytest.approx(_dms(318, 20), abs=0.05, rel=0)
    assert conjunction.moon_longitude_deg == pytest.approx(conjunction.sun_longitude_deg, abs=1e-5, rel=0)
    # His 30/31-day hand schedule gives April 10. The direct first-cycle
    # lunar-travel formula places the same contact on April 11 UT1.
    equivalent = result.year_start_jd_ut1 + conjunction.life_year_fraction * (result.year_end_jd_ut1 - result.year_start_jd_ut1)
    assert calendar_from_jd(equivalent)[:3] == (1921, 4, 11)
    assert result.symbolic_jd_ut1 < conjunction.jd_ut1
    assert result.profection_arc_deg == pytest.approx(_dms(11, 26), abs=0.15, rel=0)
    for radix, directed in zip(result.natal, result.profected, strict=True):
        assert (radix.name, directed.layer) == (directed.name, "directed")
        assert remainder(directed.longitude_deg - radix.longitude_deg - result.profection_arc_deg, 360) == pytest.approx(0, abs=1e-12)


def test_exact_natal_twelfth_aspect_owns_cycle_boundaries():
    natal = julian_day(2000, 1, 1)

    def positions(jd):
        elapsed = jd - natal
        return (350 + elapsed) % 360, (350 + 13 * elapsed) % 360

    result = lunar._synodic_lunation(natal, 2, positions)
    assert result.start_jd_ut1 == pytest.approx(natal + 60, rel=0, abs=0.02 / 86400)
    assert result.end_jd_ut1 == pytest.approx(natal + 90, rel=0, abs=0.02 / 86400)
    assert tuple(p.elongation_deg for p in result.phases) == tuple(range(30, 360, 30))
    assert result.moon_arc_deg == pytest.approx(390, abs=1e-6, rel=0)
    assert lunar._symbolic_epoch(result, 0.0, positions) == result.start_jd_ut1
    assert lunar._symbolic_epoch(result, 0.5, positions) == pytest.approx(natal + 75, rel=0, abs=0.02 / 86400)


def test_life_year_uses_birth_clock_and_rolls_leap_birthday_to_march_first():
    natal = julian_day(2000, 2, 29, 11.25)
    first_anniversary = julian_day(2001, 3, 1, 11.25)
    assert lunar._life_year(natal, first_anniversary - 0.1)[0] == 0
    assert lunar._life_year(natal, first_anniversary) == (1, first_anniversary, julian_day(2002, 3, 1, 11.25))
    assert lunar._life_year(natal, julian_day(2004, 2, 29, 11.25))[0] == 4


def test_witte_daily_lunar_wheels_replay_published_1924_rotations():
    # Vergleichende Astrologie, pp. 138–139. The same Sun, MC and ASC
    # rotations are specified by Witte on p. 188 of his daily lunar paper.
    positions = {name: _dms(deg, minute) for name, deg, minute in (
        ("Sun", 298, 1), ("Moon", 264, 15), ("ASC", 77, 19), ("MC", 310, 17),
        ("Jupiter", 77, 15), ("Uranus", 114, 27),
    )}
    place, frames, projections = lunar._daily_lunar_geometry(positions, 23.45)
    assert place == float(_dms(347, 19))
    by_wheel = {wheel.name: {p.factor: p for p in wheel.placements} for wheel in frames}
    for wheel, factor, degree, minute in (
        ("sun", "Sun", 270, 0), ("sun", "Moon", 236, 14), ("sun", "Jupiter", 49, 14),
        ("ascendant", "ASC", 180, 0), ("ascendant", "Sun", 40, 42), ("ascendant", "Moon", 6, 56),
        ("meridian", "MC", 90, 0), ("meridian", "Sun", 77, 44), ("meridian", "Moon", 43, 58),
        ("moon", "Moon", 90, 0),
    ):
        assert by_wheel[wheel][factor].aligned_longitude_deg == float(_dms(degree, minute))
    assert by_wheel["earth"]["Sun"].house == 4
    assert by_wheel["sun"]["Moon"].house == 2
    assert by_wheel["moon"]["Place Longitude"].house == 12

    first, reverse, solar, solar_reverse = projections
    assert (first.rotation_deg + reverse.rotation_deg) % 360 == 0
    assert (solar.rotation_deg + solar_reverse.rotation_deg) % 360 == 0
    direct = {p.factor: p for p in first.points}
    assert direct["Moon"].projected_longitude_deg == direct["Moon"].mirror_longitude_deg == 90
    assert direct["Uranus"].projected_longitude_deg == float(_dms(300, 12))
    assert direct["Uranus"].mirror_longitude_deg == float(_dms(239, 48))
    assert next(p for p in solar.points if p.factor == "Moon").projected_longitude_deg == float(_dms(118, 1))
    assert next(p for p in solar_reverse.points if p.factor == "Sun").projected_longitude_deg == float(_dms(84, 15))

    # With the Moon already on Cancer, reproduce Witte's p. 138 mirror
    # of Uranus at 24°27′ Cancer, 5°33′ Gemini.
    _, _, projections = lunar._daily_lunar_geometry({**positions, "Moon": 90}, 23.45)
    point = next(p for p in projections[0].points if p.factor == "Uranus")
    assert point.mirror_longitude_deg == float(_dms(65, 33))


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_daily_lunar_facade_uses_the_events_angles_and_requested_factors(moira_engine):
    jd = julian_day(2026, 5, 22, 16)
    chart = moira_engine.uranian_daily_lunar_chart(jd, 40.71, -74.01, factors=("Mars",))
    assert isinstance(chart, UranianDailyLunarChart)
    assert chart.jd_ut1 == jd
    angles = _local_angles_at(jd, 40.71, -74.01)
    assert chart.place_longitude_deg == pytest.approx((angles.asc - 90) % 360)
    assert [frame.name for frame in chart.frames] == ["earth", "sun", "moon", "ascendant", "meridian"]
    by_wheel = {frame.name: frame for frame in chart.frames}
    assert by_wheel["ascendant"].cusps_deg[0] == angles.asc
    assert by_wheel["meridian"].cusps_deg[9] == angles.mc
    assert {p.factor for p in by_wheel["earth"].placements} == {"Sun", "Moon", "Mars", "MC", "ASC", "Place Longitude"}


def test_lunar_workflows_reject_invalid_inputs_before_requesting_ephemeris(monkeypatch):
    def unexpected_reader():
        pytest.fail("Invalid lunar inputs requested a kernel")

    monkeypatch.setattr(lunar, "get_reader", unexpected_reader)
    jd = julian_day(2000, 1, 1)
    for ordinal in (True, -1, 1.0):
        with pytest.raises(ValueError, match="ordinal"):
            uranian_synodic_lunation(jd, ordinal)
    with pytest.raises(ValueError, match="precedes birth"):
        uranian_lunation_profection(jd, jd - 0.25, 0, 0)
    with pytest.raises(ValueError, match="finite number"):
        uranian_daily_lunar_chart(inf, 0, 0)
