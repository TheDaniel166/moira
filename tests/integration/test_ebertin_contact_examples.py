"""Replay contacts from two of Ebertin's published worked charts."""

from math import remainder

import pytest

from moira import ebertin_contact_cosmogram, julian_day
from moira.planets import planet_at


def _positions(reader, jd, bodies):
    return {body: planet_at(body, jd, reader=reader).longitude for body in bodies}


def test_fabiola_baudouin_contact_cosmogram_against_de441(planetary_reader):
    # Ebertin, Astrological Healing, pp. 315–317, Figs. 126–127. The prose
    # identifies groups, without numerical orbs. Replay the planet geometry
    # with the printed Fabiola clock and the Astro-Databank Baudouin clock.
    fabiola = _positions(planetary_reader, julian_day(1928, 6, 11, 12 + 13 / 60),
                         ("Venus", "Mars", "Jupiter", "Uranus", "Neptune", "Pluto"))
    baudouin = _positions(planetary_reader, julian_day(1930, 9, 7, 15 + 25 / 60),
                           ("Sun", "Mercury", "Venus", "Mars", "Jupiter", "Uranus", "Neptune", "Pluto"))
    charts = {"Fabiola": fabiola, "Baudouin": baudouin}
    result = ebertin_contact_cosmogram(charts)
    hits = {(hit.first_factors[0], hit.second_factors[0]): hit for hit in result.direct_contacts}
    for a, b, angle, expected in (
        ("Uranus", "Mercury", 180, 0.26787),
        ("Uranus", "Mars", 90, 0.70295),
        ("Venus", "Sun", 90, 0.51217),
        ("Jupiter", "Venus", 180, 0.99539),
    ):
        hit = hits[a, b]
        assert hit.angle_deg == angle
        assert hit.orb_deg == pytest.approx(abs(remainder(fabiola[a] - baudouin[b], 90)), abs=1e-12)
        assert hit.orb_deg == pytest.approx(expected, abs=1e-5)

    # Figure 127's Pluto–Jupiter–Uranus group can be seen with a wider scan.
    # These two cross-ring distances exceed the default one-degree limit.
    wider = ebertin_contact_cosmogram(charts, orb_deg=1.5)
    wide_hits = {(hit.first_factors[0], hit.second_factors[0]): hit for hit in wider.direct_contacts}
    for body, expected in (("Jupiter", 1.00996), ("Uranus", 1.46573)):
        assert ("Pluto", body) not in hits
        assert wide_hits["Pluto", body].orb_deg == pytest.approx(expected, abs=1e-5)

    # Figure 127's prose groups Neptune with Mars and Pluto but the extract
    # leaves the ring labels unclear. Check both cross-ring assignments.
    for a, b, expected in (
        ("Mars", "Neptune", 44.580435), ("Neptune", "Mars", 39.579081),
        ("Pluto", "Neptune", 42.244115), ("Neptune", "Pluto", 36.228411),
    ):
        assert (a, b) not in wide_hits
        distance = abs(remainder(fabiola[a] - baudouin[b], 90))
        assert distance == pytest.approx(expected, abs=1e-5)


def test_soraya_shah_sun_venus_picture_is_a_wider_orb_replay(planetary_reader):
    # Astrological Healing, Figs. 122 and 125 and the p. 314 discussion.
    # Use local mean time for the printed Soraya clock and the Shah clock
    # attributed to Ebertin by Astro-Databank. The latter is disputed.
    esfahan_jd = julian_day(1932, 6, 22, 13 + 13 / 60 - (51 + 38 / 60) / 15)
    tehran_jd = julian_day(1919, 10, 26, 23 + 40 / 60 - (51 + 26 / 60) / 15)
    soraya = _positions(planetary_reader, esfahan_jd, ("Sun", "Venus"))
    shah = _positions(planetary_reader, tehran_jd, ("Pluto",))
    charts = {"Soraya": soraya, "Shah": shah}
    assert ebertin_contact_cosmogram(charts).midpoint_contacts == ()
    hit, = ebertin_contact_cosmogram(charts, orb_deg=2).midpoint_contacts
    assert (hit.first_ring, hit.first_factors) == ("Shah", ("Pluto",))
    assert (hit.second_ring, hit.second_factors) == ("Soraya", ("Sun", "Venus"))
    midpoint = soraya["Sun"] + remainder(soraya["Venus"] - soraya["Sun"], 360) / 2
    assert hit.orb_deg == pytest.approx(abs(remainder(shah["Pluto"] - midpoint, 90)), abs=1e-12)
    assert hit.orb_deg == pytest.approx(1.73125, abs=1e-5)
