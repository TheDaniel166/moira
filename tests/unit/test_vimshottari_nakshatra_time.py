from __future__ import annotations

import math
from datetime import datetime, timezone
from fractions import Fraction
from types import SimpleNamespace

import pytest

from moira import Moira
from moira import dasha, planets
from moira.julian import jd_from_datetime, utc_datetime_from_ut1, utc_to_ut1


BIRTH_JD = 2451545.0


@pytest.fixture
def supplied_moon(monkeypatch):
    selected_reader = object()

    def supply(longitude_at):
        def planet_at(body, jd, *, reader):
            assert body == "Moon"
            assert reader is selected_reader
            return SimpleNamespace(longitude=longitude_at(jd) % 360.0)

        def reduce(longitude, jd, *, system, mode):
            assert (system, mode) == ("Lahiri", "true")
            return longitude

        monkeypatch.setattr(planets, "planet_at", planet_at)
        monkeypatch.setattr(dasha, "tropical_to_sidereal", reduce)
        return selected_reader

    return supply


def test_kapoor_mrigashira_transit_balance(supplied_moon):
    """BPHS 46.16, Kapoor vol. II, p. 508, starting from the raw palas."""
    elapsed = 58 * 60 + 15
    total = 59 * 60 + 31
    ingress = BIRTH_JD - elapsed / 3600
    egress = BIRTH_JD + (total - elapsed) / 3600

    def longitude(jd):
        phase = (jd - ingress) / (egress - ingress)
        # A forward, nonuniform Moon lets this test distinguish time from arc.
        return (4 + phase + phase * (1 - phase) / 10) * 40 / 3

    reader = supplied_moon(longitude)
    result = dasha.vimshottari_by_nakshatra_time(
        BIRTH_JD, levels=6, year_basis="savana_360", reader=reader,
    )
    first = result.periods[0]
    assert first.planet == "Mars"
    assert first.birth_nakshatra == "Mrigashira"
    assert result.ingress_jd_ut1 == pytest.approx(ingress, rel=0, abs=1e-9)
    assert result.egress_jd_ut1 == pytest.approx(egress, rel=0, abs=1e-9)
    assert first.nakshatra_fraction == pytest.approx(Fraction(3495, 3571), abs=1e-9, rel=0)
    assert first.years == pytest.approx(Fraction(532, 3571), abs=1e-8, rel=0)
    rounded_palas = round(first.days * 3600)
    assert rounded_palas == (30 + 23) * 3600 + 37 * 60 + 55
    assert first.sub[0].planet == "Moon"  # The full-parent schedule was clipped at birth.
    period_at_birth = first
    for _ in range(5):
        period_at_birth = period_at_birth.sub[0]
    assert period_at_birth.level_name == "Deha"
    assert period_at_birth.start_jd == BIRTH_JD
    dasha.validate_vimshottari_output(list(result.periods))


@pytest.mark.parametrize(
    ("seam", "departing", "entering"),
    [(0.0, "Revati", "Ashwini"), (400 / 3, "Magha", "Purva Phalguni")],
)
def test_crossing_is_half_open_on_reusable_julian_dates(supplied_moon, seam, departing, entering):
    reader = supplied_moon(lambda jd: seam + (jd - BIRTH_JD) * 12.0)
    prior_jd = math.nextafter(BIRTH_JD, -math.inf)
    prior = dasha.vimshottari_by_nakshatra_time(prior_jd, reader=reader)
    current = dasha.vimshottari_by_nakshatra_time(prior.egress_jd_ut1, reader=reader)

    assert prior.periods[0].birth_nakshatra == departing
    assert prior.egress_jd_ut1 == BIRTH_JD == current.ingress_jd_ut1
    first = current.periods[0]
    assert first.birth_nakshatra == entering
    assert first.nakshatra_fraction == 0
    assert first.full_start_jd == first.start_jd == BIRTH_JD
    assert first.years == dasha.VIMSHOTTARI_YEARS[first.planet]
    assert first.sub[0].planet == first.planet


def test_backwards_motion_fails_instead_of_falling_back(supplied_moon):
    reader = supplied_moon(lambda jd: 5.0 - (jd - BIRTH_JD) * 12.0)
    with pytest.raises(ValueError, match="lunar motion violates"):
        dasha.vimshottari_by_nakshatra_time(BIRTH_JD, reader=reader)


@pytest.mark.requires_ephemeris
def test_new_delhi_chart_uses_the_bound_reader_and_selected_dasha_clock(planetary_kernel_path):
    birth = datetime(1984, 2, 17, 17, 5, tzinfo=timezone.utc)
    birth_jd = utc_to_ut1(jd_from_datetime(birth))
    engine = Moira(str(planetary_kernel_path))
    result = engine.vimshottari_dasha_by_nakshatra_time(birth, levels=3)
    savana = engine.vimshottari_dasha_by_nakshatra_time(birth, levels=1, year_basis="savana_360")
    chart = engine.chart(birth, bodies=["Moon"], include_nodes=False)
    arc = engine.vimshottari_dasha(chart, birth, levels=3)
    first = result.periods[0]

    assert result.ayanamsa_system == "Lahiri"
    assert first.start_jd == birth_jd
    assert first.birth_nakshatra == arc[0].birth_nakshatra == "Purva Phalguni"
    assert first.planet == first.sub[0].planet == "Venus"
    # Independent signed-longitude bisection of the 400/3 and 440/3 degree
    # targets with DE441 and true Lahiri, in JD UT1.
    assert result.ingress_jd_ut1 == pytest.approx(2445748.142036836, abs=1e-7, rel=0)
    assert result.egress_jd_ut1 == pytest.approx(2445749.0125308284, abs=1e-7, rel=0)
    assert result.periods[1].start_jd == pytest.approx(2452467.696328612, abs=0.0002, rel=0)
    assert savana.ingress_jd_ut1 == result.ingress_jd_ut1
    assert savana.egress_jd_ut1 == result.egress_jd_ut1
    assert savana.periods[0].nakshatra_fraction == first.nakshatra_fraction
    assert savana.periods[0].days == pytest.approx(first.years * 360, abs=1e-8, rel=0)
    assert arc[1].start_jd == arc[0].end_jd
    assert utc_datetime_from_ut1(result.periods[1].start_jd).date().isoformat() == "2002-07-12"
    assert utc_datetime_from_ut1(arc[1].start_jd).date().isoformat() == "2002-07-10"
    dasha.validate_vimshottari_output(list(result.periods))
