"""VA-02/03/04/05/06 source and adversarial witnesses.

Raman 1996 local PDF SHA256
727c8063f64816a0c1c7f6bc577c249629854e980bf860bf4cfd8de16ec9bab2:
PDF7 positions; PDF27-28 article30/example9; PDF37-38 Dig Bala;
PDF40-46 temporal rules;
PDF64-66 Ayana and war algebra. Printed decimal precision is retained.
BPHS Santhanam I PDF264/printed265 supplies the separately named scale.
"""

from dataclasses import replace
from datetime import datetime, timezone
from itertools import permutations
from types import SimpleNamespace
import math
import pytest

from moira.houses import _sripati
from moira.shadbala import (
    sthana_bala,
    dig_bala,
    bhava_bala,
    kala_bala,
    shadbala,
    ShadbalaPolicy,
    validate_shadbala_output,
    shadbala_network_profile,
    SthanaBala,
    KalaBala,
    _resolve_wars,
    graha_yuddha_pairs,
)
from moira.shadbala_context import (
    RAMAN_PROFILE, RamanStrengthInputs, ShadbalaContext, ShadbalaContextError, SEVEN,
    resolve_shadbala_hora,
)
from moira.sidereal import sidereal_to_tropical
from moira.julian import jd_from_datetime, utc_to_ut1
from moira._shadbala_components import (
    raman_drishti_arc, raman_motion_values, saptavargaja_breakdown, strength_varga_sign,
)


def context(positions=None, fraction=0.5, jd=2451545.0, declinations=None):
    p = (
        dict(zip(SEVEN, (0.0, 179.9, 90.0, 31.0, 150.0, 210.0, 270.0)))
        if positions is None
        else positions
    )
    return ShadbalaContext(
        jd,
        "Lahiri",
        tuple(p.items()),
        tuple((p, 0.0 if declinations is None else declinations[p]) for p in SEVEN),
        tuple((p, 30.0) for p in SEVEN),
        fraction,
        jd - 0.25,
        jd + 0.25,
        jd + 0.75,
        "Sun",
        "Moon",
        "Sun",
    )


def kala(p, c):
    lons = dict(c.sidereal_longitudes)
    return kala_bala(
        p, lons[p], lons["Sun"], c.jd, 1, c.is_day, c.vara_lord, {}, context=c
    )


@pytest.mark.parametrize(
    "planet,longitude_dms,arc_dms",
    [
        ("Sun", (180, 54), (144, 18)),
        ("Moon", (311, 17), (94, 41)),
        ("Mars", (229, 31), (167, 5)),
        ("Mercury", (181, 32), (63, 5)),
        ("Jupiter", (84, 1), (34, 26)),
        ("Venus", (171, 10), (45, 26)),
        ("Saturn", (124, 23), (174, 4)),
    ],
)
def test_raman_dig_bala_uses_sripati_centers(planet, longitude_dms, arc_dms):
    # Example 14, p. 32, gives the longitudes, cardinal centers and arcs.
    # Divide the arcs by three per §45; Example 15 has arithmetic discrepancies.
    jd = 2421882.872175926
    asc = sidereal_to_tropical(298 + 27 / 60, jd, system="Raman")
    mc = sidereal_to_tropical(216 + 36 / 60, jd, system="Raman")
    centers, sandhis = _sripati(asc, mc)
    houses = SimpleNamespace(asc=asc, cusps=sandhis, house_centers=centers)
    longitude = longitude_dms[0] + longitude_dms[1] / 60
    expected = (arc_dms[0] + arc_dms[1] / 60) / 3

    assert dig_bala(planet, longitude, houses, jd, "Raman") == pytest.approx(
        expected, rel=0, abs=1e-10
    )


def _raman_chart():
    """Printed planet positions, solar clock, declinations and raw motion."""
    def degrees(d, m, s=0):
        return d + m / 60 + s / 3600

    positions = dict(zip(SEVEN, (
        degrees(180, 53, 55), degrees(311, 17, 19), degrees(229, 30, 34),
        degrees(181, 31, 34), degrees(84, 0, 49), degrees(171, 9, 56),
        degrees(124, 22, 41),
    ), strict=True))
    jd = utc_to_ut1(jd_from_datetime(datetime(1918, 10, 16, 8, 55, 56, tzinfo=timezone.utc)))
    sunrise = jd - degrees(20, 32) / 60
    c = ShadbalaContext(
        jd, "Raman", tuple(positions.items()),
        tuple(zip(SEVEN, (-8.75, -10.75, -22.45, -9.0, 23.5, -4.96, 13.03), strict=True)),
        tuple(dict.fromkeys(SEVEN, 0.0).items()),
        0.5 + degrees(5, 50) / 60, sunrise, sunrise + degrees(29, 20) / 60,
        sunrise + 1, "Saturn", "Mercury", "Mercury", "Moon",
        observer_longitude=degrees(77, 35), declination_frame="raman_kranti",
        mercury_nature="malefic",
        raman_inputs=RamanStrengthInputs(
            714_404_130_045, degrees(202, 10),
            (
                ("Mars", 266.34, 229.50, 181.23),
                ("Mercury", 181.23, 181.52, 174.49),
                ("Jupiter", 66.91, 84.01, 181.23),
                ("Venus", 181.23, 171.16, 158.35),
                ("Saturn", 111.23, 124.39, 181.23),
            ),
        ),
    )
    asc = sidereal_to_tropical(degrees(298, 27), jd, system="Raman")
    mc = sidereal_to_tropical(degrees(216, 36), jd, system="Raman")
    centers, sandhis = _sripati(asc, mc)
    return c, SimpleNamespace(asc=asc, house_centers=centers, cusps=sandhis)


def _shadbala_raman(c, houses):
    return shadbala(
        dict(c.sidereal_longitudes), dict.fromkeys(SEVEN, 0.0), houses,
        c.jd, 11, c.vara_lord, c.is_day, c.ayanamsa_system, c.hora_lord,
        context=c, policy=ShadbalaPolicy(c.ayanamsa_system, calculation_profile=RAMAN_PROFILE),
    )


def test_raman_profile_replays_all_six_strengths_and_twelve_madhyas():
    c, houses = _raman_chart()
    result = _shadbala_raman(c, houses)
    expected = (
        (198.0338, 48.0995, 102.9950, 0, 60.00, 15.8731),
        (126.5129, 31.5629, 202.0308, 0, 51.43, -21.7330),
        (172.1698, 55.6969, 30.1408, 22.2300, 17.14, 0.9586),
        (279.4913, 21.0254, 192.7867, 2.2950, 25.70, 15.6377),
        (157.5879, 11.4788, 211.1717, 35.2567, 34.28, -16.0239),
        (178.1948, 15.1448, 115.5967, 5.9483, 42.85, 18.4549),
        (177.2927, 58.0240, 116.9158, 21.1400, 8.57, 7.1989),
    )
    assert result.calculation_profile == RAMAN_PROFILE
    assert result.context.raman_inputs.calendar_lords == ("Saturn", "Mercury", "Mercury")
    assert result.context.vara_basis == "raman_ahargana"
    assert result.context.hora_status == "supplied"
    assert result.war_resolution.pairs == ()
    for planet, row in zip(SEVEN, expected, strict=True):
        planet_result = result.planets[planet]
        actual = (
            planet_result.sthana_bala.total, planet_result.dig_bala,
            planet_result.kala_bala.total, planet_result.chesta_bala,
            planet_result.naisargika_bala, planet_result.drig_bala,
        )
        assert actual == pytest.approx(row, abs=0.000055, rel=0)
        assert planet_result.total_shashtiamsas == pytest.approx(sum(row), abs=0.0003, rel=0)
        assert planet_result.total_rupas == pytest.approx(sum(row) / 60, abs=0.000005, rel=0)
    sun, moon = result.planets["Sun"], result.planets["Moon"]
    assert sun.required_rupas == 5.0  # §122, distinct from Moira's legacy threshold.
    assert sun.phala_chesta_bala == pytest.approx((67 + 50 / 60) / 3)
    assert moon.phala_chesta_bala == pytest.approx((130 + 23 / 60) / 3, abs=0.004)
    assert sun.ishta_phala > 8
    assert moon.kashta_phala == pytest.approx(21.23, abs=0.01)
    validate_shadbala_output(result)
    with pytest.raises(ValueError, match="Phala Chesta"):
        validate_shadbala_output(replace(result, planets={
            **result.planets, "Moon": replace(moon, phala_chesta_bala=1),
        }))

    # Example 59 H2 prints 311°10′. Its 247°09′ Jupiter arc gives 331°10′,
    # which also agrees with the quadrant trisection and Example 58's lord.
    mids = (
        (298, 27), (331, 10), (3, 53), (36, 36), (63, 53), (91, 10),
        (118, 27), (151, 10), (183, 53), (216, 36), (243, 53), (271, 10),
    )
    lords = "Saturn Jupiter Mars Venus Mercury Moon Moon Mercury Venus Mars Jupiter Saturn".split()
    directional = (30, 40, 10, 0, 20, 40, 30, 10, 20, 30, 40, 40)
    aspects = (
        54.1716, 36.4552, 59.0259, 28.0567, 11.5153, 2.9507,
        5.6484, 32.3755, 44.8026, 44.5310, 32.8937, 97.5874,
    )
    house_result = bhava_bala(result, dict(c.sidereal_longitudes), houses)
    for row, (degree, minute), lord, dig, aspect in zip(
        house_result.houses.values(), mids, lords, directional, aspects, strict=True,
    ):
        assert row.madhya_sidereal_lon == pytest.approx(degree + minute / 60, abs=1e-10, rel=0)
        assert row.lord == lord
        assert row.bhavadhipati_bala == result.planets[lord].total_shashtiamsas
        assert row.bhava_dig_bala == dig
        assert row.bhava_drishti_bala == pytest.approx(aspect, abs=0.00005, rel=0)
        assert row.total_shashtiamsas == pytest.approx(
            row.bhavadhipati_bala + dig + row.bhava_drishti_bala,
        )
    assert house_result.houses[1].bhava_drishti_bala == pytest.approx(54.18, abs=0.04)
    assert house_result.strongest_house == 8
    assert house_result.weakest_house == 3


def test_raman_directed_aspects_match_worked_and_boundary_arcs():
    c, _ = _raman_chart()
    longitudes = dict(c.sidereal_longitudes)
    # Independent rational interpolation from Ex. 53 inputs and §§114–115.
    expected = (
        (0, 19.6100, 9.3054, 0, 18.4425, 0, 0),
        (35.1950, 0, 10.8896, 34.8813, 17.2750, 40.0615, 46.1789),
        (0, 36.7792, 0, 0, 57.7479, 0, 22.5657),
        (0, 20.2375, 8.9917, 0, 18.7563, 0, 0),
        (41.5575, 36.3625, 34.5042, 41.2437, 0, 42.1519, 5.1822),
        (0, 9.8769, 14.1719, 0, 13.5760, 0, 0),
        (13.2603, 56.5447, 37.4343, 13.5740, 0, 8.3938, 0),
    )
    # Test the full piecewise reducer separately from the signed column sums.
    for (caster, source), row in zip(longitudes.items(), expected, strict=True):
        for (target, longitude), score in zip(longitudes.items(), row, strict=True):
            if caster != target:
                assert raman_drishti_arc(caster, source, longitude) == pytest.approx(score, abs=0.00005, rel=0)
    for target, expected_score in ((30, 0), (60, 15), (90, 45), (120, 30), (150, 0), (180, 60), (300, 0)):
        assert raman_drishti_arc("Sun", 0, target) == expected_score
    assert raman_drishti_arc("Saturn", 359, 59) == 60
    assert raman_drishti_arc("Saturn", 359, 89) == 45


def test_sunrise_hora_owns_local_weekday_and_exact_hour_boundary():
    sunrise = utc_to_ut1(jd_from_datetime(datetime(2000, 1, 1, 22, tzinfo=timezone.utc)))
    boundary = sunrise + 1 / 24
    c = replace(
        context(), jd=boundary, sunrise_jd=sunrise, sunset_jd=sunrise + 0.5,
        next_sunrise_jd=sunrise + 1, observer_longitude=150,
    )
    before = resolve_shadbala_hora(replace(c, jd=math.nextafter(boundary, -math.inf)), None, derive=True)
    at = resolve_shadbala_hora(c, None, derive=True)
    assert (before.hora_lord, before.hora.hour_index) == ("Sun", 0)
    assert (at.hora_lord, at.hora.hour_index) == ("Venus", 1)
    assert at.hora.weekday_lord == "Sun"
    assert at.hora.date_basis == "local_mean_time"
    assert at.vara_lord == c.vara_lord
    civil = resolve_shadbala_hora(c, None, derive=True, timezone="UTC")
    assert (civil.hora.weekday_lord, civil.hora_lord) == ("Saturn", "Jupiter")
    assert civil.hora.date_basis == "civil_timezone"
    assert resolve_shadbala_hora(c, "Mars", derive=True).hora_status == "supplied"
    assert resolve_shadbala_hora(at, "Venus", derive=True).hora_status == "supplied"
    assert resolve_shadbala_hora(c, None).hora_status == "omitted"
    with pytest.raises(ShadbalaContextError, match="disagrees"):
        resolve_shadbala_hora(at, "Mars", derive=True)
    with pytest.raises(ShadbalaContextError, match="unavailable"):
        resolve_shadbala_hora(replace(c, sunrise_jd=None, sunset_jd=None, next_sunrise_jd=None), None, derive=True)


def test_raman_hora_worked_example_and_war_composition():
    c, houses = _raman_chart()
    # Example 31 uses 20 ghaṭī 16 vighaṭī for Hora's own elapsed time.
    sunrise = c.jd - (20 + 16 / 60) / 60
    c = replace(c, sunrise_jd=sunrise, hora_lord=None)
    result = _shadbala_raman(c, houses)
    assert (result.context.hora_lord, result.context.hora.hour_index) == ("Moon", 8)
    assert result.context.hora.weekday_lord == "Mercury"
    assert result.planets["Moon"].kala_bala.abda_masa_vara_hora == 60

    # A separate two-body fixture exercises §76 and the ledger's use of
    # Sthana, Dig and Kala through Hora (excluding Ayana).
    positions = dict(c.sidereal_longitudes)
    positions["Venus"] = positions["Mercury"] + 0.25
    warring = replace(c, sidereal_longitudes=tuple(positions.items()))
    for test_context in (warring, replace(warring, hora_lord="Mercury")):
        strength = _shadbala_raman(test_context, houses)
        ledger = strength.war_resolution
        pair, = ledger.pairs
        assert (pair.victor, pair.loser) == ("Mercury", "Venus")
        bases = {}
        for planet in ("Mercury", "Venus"):
            row = strength.planets[planet]
            kala_row = row.kala_bala
            bases[planet] = (
                row.sthana_bala.total + row.dig_bala + kala_row.nathonnatha
                + kala_row.paksha + kala_row.tribhaga + kala_row.abda_masa_vara_hora
            )
        amount = abs(bases["Mercury"] - bases["Venus"]) / (16.6 - 6.6)
        assert pair.adjustment_shashtiamsas == pytest.approx(amount)
        assert dict(ledger.adjustments)["Mercury"] == pytest.approx(amount)
        assert dict(ledger.adjustments)["Venus"] == pytest.approx(-amount)
        assert sum(dict(ledger.adjustments).values()) == pytest.approx(0)


def test_raman_motion_average_crosses_the_zodiac_origin():
    c, _ = _raman_chart()
    inputs = replace(c.raman_inputs, motion=(
        ("Mars", 359.0, 1.0, 30.0),
        *c.raman_inputs.motion[1:],
    ))
    assert raman_motion_values(inputs, dict(c.sidereal_longitudes))["Mars"] == 10.0


@pytest.mark.parametrize(
    "fraction,day",
    [(0.0, 0.0), (0.125, 15.0), (0.25, 30.0), (0.5, 60.0), (0.75, 30.0), (0.875, 15.0)],
)
def test_nathonnatha_source_linear_apparent_time(fraction, day):
    c = context(fraction=fraction)
    assert kala("Sun", c).nathonnatha == day
    assert kala("Moon", c).nathonnatha == 60 - day
    assert kala("Mercury", c).nathonnatha == 60


def test_continuous_paksha_and_moon_doubling():
    c = context()
    assert kala("Moon", c).paksha == pytest.approx(2 * 179.9 / 3, abs=1e-12)
    for phase in (
        0.0,
        math.nextafter(180.0, 0.0),
        180.0,
        math.nextafter(180.0, 360.0),
        359.9,
    ):
        p = dict(c.sidereal_longitudes)
        p["Moon"] = phase
        cc = context(p)
        bright = min(phase, 360 - phase) / 3
        assert kala("Venus", cc).paksha == pytest.approx(bright, abs=1e-12)
        assert kala("Sun", cc).paksha == pytest.approx(60 - bright, abs=1e-12)


@pytest.mark.parametrize(
    "offset,lord",
    [
        (0, "Mercury"),
        (1 / 6, "Sun"),
        (1 / 3, "Saturn"),
        (0.5, "Moon"),
        (2 / 3, "Venus"),
        (5 / 6, "Mars"),
    ],
)
def test_tribhaga_exact_thirds(offset, lord):
    rise = 2451544.75
    c = context(jd=rise + offset)
    c = replace(c, sunrise_jd=rise, sunset_jd=rise + 0.5, next_sunrise_jd=rise + 1)
    assert kala(lord, c).tribhaga == 60
    assert kala("Jupiter", c).tribhaga == 60
    assert sum(kala(p, c).tribhaga for p in SEVEN) == 120


@pytest.mark.parametrize(
    "planet,dec,expected",
    [
        ("Sun", -8.75, 38.125),
        ("Moon", -10.75, 43.4375),
        ("Mars", -22.45, 1.9375),
        ("Mercury", -9.0, 41.25),
        ("Jupiter", 23.5, 59.375),
        ("Venus", -4.96, 23.8),
        ("Saturn", 13.0, 13.75),
    ],
)
def test_ayana_source_algebra(planet, dec, expected):
    c = context(declinations=dict.fromkeys(SEVEN, dec))
    assert kala(planet, c).ayana == pytest.approx(expected, abs=1e-12)
    # Some printed example totals contain rounding/arithmetic discrepancies;
    # this test follows the explicitly printed article75 algebra and inputs.


def test_raman_printed_sun_saptavargaja_90():
    dms = (
        (180, 53, 55),
        (311, 17, 19),
        (229, 30, 34),
        (181, 31, 34),
        (84, 0, 49),
        (171, 9, 56),
        (124, 22, 41),
    )
    positions = {p: d + m / 60 + s / 3600 for p, (d, m, s) in zip(SEVEN, dms)}
    entries = saptavargaja_breakdown("Sun", positions["Sun"], positions)
    assert [e.shashtiamsas for e in entries] == [7.5, 30, 7.5, 7.5, 7.5, 7.5, 22.5]
    assert sum(e.shashtiamsas for e in entries) == 90
    other = saptavargaja_breakdown(
        "Sun", positions["Sun"], positions, "bphs_santhanam_27"
    )
    assert [e.shashtiamsas for e in other] == [10, 30, 10, 10, 10, 10, 20]


@pytest.mark.parametrize(
    "lon,expected", [(1.0, 30.0), (31.0, 0.0), (4.0, 15.0), (34.0, 15.0)]
)
def test_mercury_ojayugma_source_parities(lon, expected):
    positions = dict(context().sidereal_longitudes)
    positions["Mercury"] = lon
    b = sthana_bala(
        "Mercury",
        lon,
        SimpleNamespace(asc=0.0),
        2451545.0,
        sidereal_longitudes=positions,
    )
    assert b.ojayugma == expected


def test_moolatrikona_actual_degree_and_d1_only():
    p = dict(context().sidereal_longitudes)
    p["Sun"] = 125.0
    e = saptavargaja_breakdown("Sun", 125.0, p)
    assert e[0].dignity == "mulatrikona" and e[0].shashtiamsas == 45
    assert all(x.shashtiamsas <= 30 for x in e[1:])
    p["Sun"] = 145.0
    assert saptavargaja_breakdown("Sun", 145.0, p)[0].shashtiamsas == 30


@pytest.mark.parametrize(
    "lon,n,expected",
    [(30.0, 7, 7), (30.0, 12, 1), (10.0, 30, 8), (40.0, 30, 5), (55.0, 30, 7)],
)
def test_source_divisions(lon, n, expected):
    assert strength_varga_sign(lon, n) == expected


def test_context_required_polar_and_mismatch():
    with pytest.raises(ShadbalaContextError, match="requires explicit"):
        kala_bala("Sun", 0.0, 0.0, 2451545.0, 1, True, "Sun", {})
    c = replace(context(), sunrise_jd=None, sunset_jd=None, next_sunrise_jd=None)
    assert c.missing_components == ("tribhaga",)
    with pytest.raises(ShadbalaContextError, match="missing sunrise"):
        kala("Sun", c)
    with pytest.raises(ShadbalaContextError, match="position mismatch"):
        context().check_positions(2451545.0, "Lahiri", {"Sun": 1.0})


def test_war_source_formula_multiway_conservation_and_permutation():
    positions = dict(zip(SEVEN, (90.0, 180.0, 10.0, 10.2, 10.4, 210.0, 270.0)))
    s = SthanaBala(10, 30, 15, 30, 0, 85)
    k = KalaBala(30, 30, 60, 45, 30, 0, 195)
    raw = {p: (s, float(i * 10), k, 30.0, 20.0, 0.0) for i, p in enumerate(SEVEN)}
    baseline = _resolve_wars(raw, positions)
    # Mars/Mercury aggregate difference10 divided by 9.4-6.6 = 25/7.
    pair = next(w for w in baseline.pairs if {w.victor, w.loser} == {"Mars", "Mercury"})
    assert pair.victor == "Mars"
    assert pair.adjustment_shashtiamsas == pytest.approx(25 / 7, abs=1e-12)
    assert pair.chesta_transferred is None
    assert math.fsum(v for _, v in baseline.adjustments) == pytest.approx(0, abs=1e-12)
    assert dict(baseline.raw_chesta) == dict.fromkeys(SEVEN, 30.0)
    for order in permutations(("Mars", "Mercury", "Jupiter")):
        reordered = {
            p: positions[p] for p in (*order, "Sun", "Moon", "Venus", "Saturn")
        }
        assert _resolve_wars(dict(reversed(list(raw.items()))), reordered) == baseline
    assert not graha_yuddha_pairs({"Mars": 10.0, "Mercury": 11.0})
    tie = _resolve_wars(raw, {**positions, "Mercury": 10.0}).pairs
    assert next(w for w in tie if w.tied).adjustment_shashtiamsas == 0.0


def test_canonical_ledger_controls_network_and_detects_tamper():
    c = context(dict(zip(SEVEN, (90.0, 180.0, 10.0, 10.2, 10.4, 210.0, 270.0))))
    r = shadbala(
        dict(c.sidereal_longitudes),
        dict.fromkeys(SEVEN, 1.0),
        SimpleNamespace(asc=0.0),
        c.jd,
        1,
        c.vara_lord,
        c.is_day,
        context=c,
        policy=ShadbalaPolicy(),
    )
    validate_shadbala_output(r)
    assert shadbala_network_profile(r).active_wars == r.war_resolution.pairs
    ps = r.planets["Mars"]
    broken = replace(
        r,
        planets={
            **r.planets,
            "Mars": replace(ps, kala_bala=replace(ps.kala_bala, yuddha=0.0)),
        },
    )
    with pytest.raises(ValueError, match="inconsistent"):
        validate_shadbala_output(broken)


@pytest.mark.parametrize("origin", range(12))
@pytest.mark.parametrize("distance", range(1, 13))
def test_shared_temporary_friendship_source_houses(origin, distance):
    from moira.vedic_dignities import _temporary_relationship

    assert _temporary_relationship(origin, (origin + distance - 1) % 12) == (
        "friend" if distance in (2, 3, 4, 10, 11, 12) else "enemy"
    )


@pytest.mark.parametrize(
    "values",
    [
        (0, 40, 80, 120, 160),
        (10, 10.2, 80, 120, 160),
        (10, 10.2, 10.4, 120, 160),
        (10.4, 10.2, 10, 120, 160),
        (10, 10.8, 11.6, 120, 160),
        (10, 10.2, 10.4, 10.6, 10.8),
        (10, 10, 10, 10, 10),
    ],
)
def test_war_graphs_against_independent_pair_sum(values):
    eligible = ("Mars", "Mercury", "Jupiter", "Venus", "Saturn")
    positions = {"Sun": 200.0, "Moon": 250.0, **dict(zip(eligible, values))}
    diam = dict(zip(eligible, (9.4, 6.6, 190.4, 16.6, 158.0)))
    # Fixed bases include a zero; every expected amount follows the printed quotient.
    bases = dict(zip(SEVEN, (0.0, 0.0, 0.0, 10.0, 30.0, 60.0, 100.0)))
    raw = {
        p: (
            SthanaBala(0, 0, 0, 0, 0, 0),
            bases[p],
            KalaBala(0, 0, 0, 0, 0, 0, 0),
            0.0,
            0.0,
            0.0,
        )
        for p in SEVEN
    }
    expected = dict.fromkeys(SEVEN, 0.0)
    for i, p in enumerate(eligible):
        for q in eligible[i + 1 :]:
            if abs(positions[p] - positions[q]) >= 1 or positions[p] == positions[q]:
                continue
            w, l = (p, q) if positions[p] < positions[q] else (q, p)
            delta = abs(bases[p] - bases[q]) / abs(diam[p] - diam[q])
            expected[w] += delta
            expected[l] -= delta
    ledger = _resolve_wars(raw, positions)
    assert dict(ledger.adjustments) == pytest.approx(expected, abs=1e-12)
    assert math.fsum(v for _, v in ledger.adjustments) == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize(
    "field,value",
    [
        ("jd", True),
        ("jd", 10**1000),
        ("local_apparent_day_fraction", "0.5"),
        ("ayanamsa_system", True),
        ("observer_latitude", False),
    ],
)
def test_context_strict_scalar_admission(field, value):
    with pytest.raises(ShadbalaContextError):
        replace(context(), **{field: value})


def test_context_receipts_and_signed_fields_cannot_be_forged():
    c = context()
    r = shadbala(
        dict(c.sidereal_longitudes),
        dict.fromkeys(SEVEN, 1.0),
        SimpleNamespace(asc=0.0),
        c.jd,
        1,
        c.vara_lord,
        c.is_day,
        context=c,
    )
    for bad in (
        replace(r, war_resolution=None),
        replace(r, context=None),
        replace(r, war_resolution=replace(r.war_resolution, source="invented")),
    ):
        with pytest.raises(ValueError):
            validate_shadbala_output(bad)
    ps = r.planets["Sun"]
    with pytest.raises(ValueError):
        validate_shadbala_output(
            replace(
                r,
                planets={
                    **r.planets,
                    "Sun": replace(ps, kala_bala=replace(ps.kala_bala, ayana=True)),
                },
            )
        )


@pytest.mark.parametrize(
    "phase",
    [0.0, math.nextafter(84.0, 0.0), 84.0, math.nextafter(264.0, 0.0), 264.0, 359.0],
)
def test_named_paksha_nature_boundaries_and_mercury_options(phase):
    p = dict(context().sidereal_longitudes)
    p["Moon"] = phase
    c = context(p)
    bright = min(phase, 360 - phase) / 3
    expected = 2 * (bright if 84 <= phase < 264 else 60 - bright)
    assert kala("Moon", c).paksha == pytest.approx(expected, abs=1e-12)
    assert kala(
        "Mercury", replace(c, mercury_nature="benefic")
    ).paksha == pytest.approx(bright, abs=1e-12)
    assert kala(
        "Mercury", replace(c, mercury_nature="malefic")
    ).paksha == pytest.approx(60 - bright, abs=1e-12)


@pytest.mark.parametrize("dec", [-30.0, -24.0, 0.0, 24.0, 30.0])
def test_ayana_signed_extrema_and_mercury_floor(dec):
    c = context(declinations=dict.fromkeys(SEVEN, dec))
    assert kala("Sun", c).ayana == pytest.approx((24 + dec) * 2.5, abs=1e-12)
    assert kala("Moon", c).ayana == pytest.approx((24 - dec) * 1.25, abs=1e-12)
    assert kala("Mercury", c).ayana == pytest.approx((24 + abs(dec)) * 1.25, abs=1e-12)
    assert kala("Mercury", c).ayana >= 30


def test_strength_cyclic_negative_and_context_boundary_identity():
    p = dict(context().sidereal_longitudes)
    p["Mercury"] = -1e-300
    s = sthana_bala(
        "Mercury",
        p["Mercury"],
        SimpleNamespace(asc=0.0),
        2451545.0,
        sidereal_longitudes=p,
    )
    assert s.ojayugma == 0
    canonical = {**p, "Mercury": math.nextafter(360.0, 0.0)}
    c = context(canonical)
    result = shadbala(
        p,
        dict.fromkeys(SEVEN, 1.0),
        SimpleNamespace(asc=0.0),
        c.jd,
        1,
        c.vara_lord,
        c.is_day,
        context=c,
    )
    validate_shadbala_output(result)
    assert result.planets["Mercury"].sthana_bala == s
