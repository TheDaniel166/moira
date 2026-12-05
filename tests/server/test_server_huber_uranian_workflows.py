"""HTTP parity for the Huber and Hamburg School workflow routes."""

from __future__ import annotations

from fractions import Fraction
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from moira import Body, HouseSystem, Moira
from moira.chart import create_chart
from moira.houses import HouseCusps, HousePolicy
from moira.uranian_pictures import (
    UranianFactor, UranianSumDifferencePoint, uranian_discover_axes, uranian_picture_profile,
    uranian_sum_difference_profile,
)
from moira_server.app import create_app
from moira_server.config import ServerConfig


pytestmark = pytest.mark.loopback


@pytest.fixture(scope="module")
def geometry_engine():
    engine = Moira.__new__(Moira)
    engine._reader_obj = None
    return engine


@pytest.fixture(scope="module")
def geometry_client(geometry_engine):
    with patch("moira_server.app.create_engine", return_value=geometry_engine):
        with TestClient(create_app(ServerConfig(docs_enabled=False))) as client:
            yield client


@pytest.fixture(scope="module")
def dated_client(moira_engine):
    with patch("moira_server.app.create_engine", return_value=moira_engine):
        with TestClient(create_app(ServerConfig(docs_enabled=False))) as client:
            yield client


def _post(client, school, route, payload):
    response = client.post(f"/v1/{school}/{route}", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _json(result):
    return TypeAdapter(type(result)).dump_python(result, mode="json")


def _rows(results):
    return [_json(result) for result in results]


_CUSPS = HouseCusps(system=HouseSystem.KOCH, cusps=tuple(range(0, 360, 30)), asc=0, mc=270, armc=270)
_FRAME = {"direct": {"cusps": list(_CUSPS.cusps), "asc": 0, "mc": 270, "armc": 270}}
_RAYS = {
    Body.SUN: 5, Body.MOON: 195, Body.SATURN: 100, Body.URANUS: 274,
    Body.NEPTUNE: 66, Body.PLUTO: 138, Body.TRUE_NODE: 44,
}


def test_huber_direct_routes_match_engine(geometry_client, geometry_engine):
    engine = geometry_engine
    points = dict.fromkeys(Body.ALL_PLANETS, 2) | _RAYS
    one_way_points = {"Moon": 10, "Saturn": 254, "True Node": 0}
    integration = _post(geometry_client, "huber", "integration-chart", {
        "house_frame": _FRAME, "points": one_way_points,
    })
    assert integration == _json(engine.huber_integration_chart(_CUSPS, one_way_points))
    assert any(link["state"] == "one_way" for link in integration["aspects"])
    direct = {"house_frame": _FRAME, "points": points}
    assert _post(geometry_client, "huber", "family-model", direct) == _json(engine.huber_family_model(_CUSPS, points))
    assert _post(geometry_client, "huber", "partner-dynamic-quadrants", {
        "first": direct, "second": {"house_frame": _FRAME, "points": one_way_points},
    }) == _json(engine.huber_partner_dynamic_quadrants(_CUSPS, points, _CUSPS, one_way_points))
    assert _post(geometry_client, "huber", "seven-rays", {
        "natal_ascendant_deg": 15, "natal_midheaven_deg": 105, "points": _RAYS,
    }) == _json(engine.huber_seven_rays(15, 105, _RAYS))
    assert _post(geometry_client, "huber", "nodal-age-point", {
        "age_years": 6, "true_north_node_deg": 44,
    }) == _json(engine.huber_nodal_age_point(6, 44))
    assert _post(geometry_client, "huber", "temperament-age-point", {
        "age_years": 6, "house_frame": _FRAME,
    }) == _json(engine.huber_temperament_age_point(6, _CUSPS))


@pytest.mark.parametrize(("frame", "points"), [
    (_FRAME, {"Moon": 10, "Saturn": "254", "True Node": 0}),
    ({"direct": _FRAME["direct"] | {"asc": False}}, {"Moon": 10, "True Node": 0}),
    ({"direct": _FRAME["direct"] | {"cusps": [False, *_CUSPS.cusps[1:]]}}, {"Moon": 10, "True Node": 0}),
    ({"direct": _FRAME["direct"] | {"armc": True}}, {"Moon": 10, "True Node": 0}),
])
def test_huber_geometry_rejects_coerced_numbers(geometry_client, frame, points):
    response = geometry_client.post("/v1/huber/integration-chart", json={"house_frame": frame, "points": points})
    assert response.status_code == 422
    assert response.json()["error_code"] == "validation_error"


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_local_huber_routes_share_the_same_natal_and_destination_frames(dated_client, moira_engine):
    from moira.julian import julian_day

    inputs = {
        "natal_jd_ut1": julian_day(1924, 5, 10, 2.25),
        "natal_latitude_deg": 49.8988, "natal_longitude_deg": 10.9028,
        "latitude_deg": 47.3769, "longitude_deg": 8.5417,
    }
    chart = create_chart(
        inputs["natal_jd_ut1"], inputs["natal_latitude_deg"], inputs["natal_longitude_deg"],
        house_system=HouseSystem.KOCH, policy=HousePolicy.strict(), reader=moira_engine._reader,
    )
    expected = moira_engine.huber_local_horoscope(chart, inputs["latitude_deg"], inputs["longitude_deg"])
    local = _post(dated_client, "huber", "local-horoscope", inputs)
    assert local["placements"] == _rows(expected.placements)
    assert local["aspects"] == _rows(expected.aspects)
    assert local["natal"]["houses"] == _json(chart.houses)
    assert local["natal"]["planets"]["Sun"] == _json(chart.planets["Sun"])
    assert local["natal"]["jd_ut1"] == chart.jd_ut
    assert local["source"] == expected.source
    assert local["local"]["houses"]["mc"] == pytest.approx(8.5417)
    assert _post(dated_client, "huber", "local-age-point", inputs | {
        "age_years": 28, "start_age": 28, "end_age": 29,
    }) == _json(moira_engine.huber_local_age_point(expected, 28, start_age=28, end_age=29))


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_local_age_point_rejects_coerced_civil_date(dated_client):
    payload = {
        "natal_jd_ut1": 2423915.59375, "natal_latitude_deg": 49.8988, "natal_longitude_deg": 10.9028,
        "latitude_deg": 47.3769, "longitude_deg": 8.5417, "start_age": 0, "end_age": 1,
    }
    for birth_date in (0, "1970-01-01T00:00:00"):
        response = dated_client.post("/v1/huber/local-age-point", json=payload | {"birth_date": birth_date})
        assert response.status_code == 422
    assert _post(dated_client, "huber", "local-age-point", payload | {"birth_date": "1924-05-10"})["birth_date"] == "1924-05-10"


def test_uranian_factor_routes_preserve_rationals_and_repeated_operands(geometry_client):
    factors = [{"name": "Sun", "longitude_deg": "1/10"}, {"name": "Moon", "longitude_deg": "1/10"}]
    natal = (UranianFactor("Sun", Fraction(1, 10)), UranianFactor("Moon", Fraction(1, 10)))
    sensitive = _post(geometry_client, "uranian", "sensitive-point", {
        "first": factors[0], "second": factors[0], "subtract": factors[1],
    })
    assert sensitive["longitude_deg"] == 0.1
    assert sensitive["point"]["first"]["longitude_deg"] == "1/10"
    picture = _post(geometry_client, "uranian", "picture-profile", {
        "axis": "1/10", "orb_deg": 0, "factors": factors,
    })
    assert picture == _json(uranian_picture_profile(Fraction(1, 10), natal, orb_deg=0))
    found = _post(geometry_client, "uranian", "discover-axes", {
        "factors": factors, "pairs": [[factors[0], factors[0]], factors[::-1]], "orb_deg": 0,
    })
    assert found == _rows(uranian_discover_axes(natal, pairs=((natal[0], natal[0]), natal[::-1]), orb_deg=0))
    assert len(found[0]["terms"][0]["factors"]) == 2
    response = _post(geometry_client, "uranian", "sum-difference-profile", {
        "axis": {"first": factors[0], "second": factors[1], "kind": "sum"}, "factors": factors, "orb_deg": 0,
    })
    assert response == _json(uranian_sum_difference_profile(UranianSumDifferencePoint(*natal, "sum"), natal, orb_deg=0))


def test_integral_fraction_round_trip(geometry_client):
    first = {"name": "Sun", "longitude_deg": "1/1"}
    second = {"name": "Moon", "longitude_deg": "1/3"}
    point = _post(geometry_client, "uranian", "sensitive-point", {
        "first": first, "second": second, "subtract": second,
    })
    result = _post(geometry_client, "uranian", "picture-profile", {
        "axis": 1, "orb_deg": 0, "factors": [first], "sensitive_points": [point["point"]],
    })
    assert result["sensitive_hits"][0]["geometry"]["dial_offset_deg"] == 0


def test_derived_fraction_round_trip(geometry_client):
    differentiated = _post(geometry_client, "uranian", "differentiated-chart", {
        "natal": [
            {"name": "Sun", "longitude_deg": "1/100000000000000000000000000013"},
            {"name": "Mars", "longitude_deg": "1/100000000000000000000000000039"},
        ],
        "progressed_sun_deg": "1/100000000000000000000000000061",
        "progressed_ic_deg": 0,
    })
    mars = differentiated["forward"]["positions"][1]
    longitude = mars["longitude_deg"]
    assert len(longitude) > 64
    result = _post(geometry_client, "uranian", "picture-profile", {
        "axis": longitude, "orb_deg": 0, "factors": [mars],
    })
    assert result["terms"][0]["factors"] == [mars]
    assert result["terms"][0]["geometry"]["dial_offset_deg"] == 0


@pytest.mark.parametrize("longitude", [2**53 + 1, -(2**53 + 1)])
def test_exact_fields_preserve_large_integers(geometry_client, longitude):
    second = {"name": "Moon", "longitude_deg": 0}
    result = _post(geometry_client, "uranian", "sensitive-point", {
        "first": {"name": "Sun", "longitude_deg": longitude}, "second": second, "subtract": second,
    })
    assert Fraction(result["point"]["first"]["longitude_deg"]) == longitude
    assert result["longitude_deg"] == longitude % 360


def test_fractional_sum_reference_keeps_zero_orb_hits(geometry_client):
    sun = {"name": "Sun", "longitude_deg": 0}
    moon = {"name": "Moon", "longitude_deg": "1/3"}
    venus = {"name": "Venus", "longitude_deg": 0}
    factors = (UranianFactor("Sun", 0.0), UranianFactor("Moon", Fraction(1, 3)), UranianFactor("Venus", 0.0))
    expected = uranian_sum_difference_profile(
        UranianSumDifferencePoint(*factors[:2], "sum", Fraction(1, 3)), factors, dial_deg=360, orb_deg=0,
    )
    result = _post(geometry_client, "uranian", "sum-difference-profile", {
        "axis": {"first": sun, "second": moon, "kind": "sum", "reference_deg": "1/3"},
        "factors": [sun, moon, venus], "dial_deg": 360, "orb_deg": 0,
    })
    assert result["axis_longitude_deg"] == expected.axis_longitude_deg == 0
    assert result["axis"]["reference_deg"] == "1/3"
    assert result["hits"] == _rows(expected.hits)
    assert len(result["hits"]) == 8


def test_uranian_house_routes_preserve_the_node_and_placement_provenance(geometry_client, geometry_engine):
    engine = geometry_engine
    values = {"MC": 100, "ASC": 10, "Sun": 0, "Moon": 90, "True Node": 45, "A": "1/10", "B": "1/10"}
    inputs = {"longitudes": values, "obliquity_deg": 23.45, "node_name": "True Node", "meridian_method": "equal_ecliptic"}
    exact = {name: Fraction(value) for name, value in values.items()}
    profile = engine.uranian_house_profile(exact, obliquity_deg=23.45, node_name="True Node", meridian_method="equal_ecliptic")
    result = _post(geometry_client, "uranian", "house-profile", inputs)
    assert result == {"frames": _rows(profile.frames), "meridian_method": profile.meridian_method, "sources": list(profile.sources)}
    assert _post(geometry_client, "uranian", "house-reflections", inputs) == _rows(profile.house_reflections())
    assert _post(geometry_client, "uranian", "planet-house-frame", inputs | {"planet": "True Node"}) == _json(
        profile.planet_house_frame("True Node")
    )
    request = inputs | {"house": 4}
    assert _post(geometry_client, "uranian", "house-placements", request) == _rows(profile.placements_in_house(4))
    assert _post(geometry_client, "uranian", "house-picture-profile", request | {"axis_deg": 0}) == _json(
        profile.picture_profile(4, 0)
    )
    pairs = [["A", "A"], ["A", "B"]]
    assert _post(geometry_client, "uranian", "discover-house-pictures", request | {"pairs": pairs, "orb_deg": 0}) == _rows(
        profile.discover_pictures(4, pairs=pairs, orb_deg=0)
    )
    matches = _post(geometry_client, "uranian", "cross-house-axes", request | {
        "seed_pairs": [["A", "A"]], "pairs": [["B", "A"]], "orb_deg": 0,
    })
    assert matches == _rows(profile.search_cross_house_axes(4, seed_pairs=[("A", "A")], pairs=[("B", "A")], orb_deg=0))
    assert matches[0]["matches"][0]["relative_placement"]["frame"] == "planet:B"


def test_cross_house_budget_counts_normalized_ordered_pairs(geometry_client, geometry_engine, monkeypatch):
    from moira_server.models import uranian_workflows

    values = {"MC": 100, "ASC": 10, "Sun": 0, "Moon": 90, "True Node": 45, "A": "1/10", "B": "1/10"}
    profile = geometry_engine.uranian_house_profile(
        {name: Fraction(value) for name, value in values.items()},
        obliquity_deg=23.45, node_name="True Node", meridian_method="equal_ecliptic",
    )
    seeds = [("A", "A"), (" a ", "a")] * 112 + [("A", "A")]
    pairs = [("B", "A"), (" a ", "b")] * 112 + [("B", "A")]
    payload = {
        "longitudes": values, "obliquity_deg": 23.45, "node_name": "True Node",
        "meridian_method": "equal_ecliptic", "house": 4, "orb_deg": 0, "seed_pairs": seeds, "pairs": pairs,
    }
    expected = profile.search_cross_house_axes(4, seed_pairs=seeds, pairs=pairs, orb_deg=0)
    result = _post(geometry_client, "uranian", "cross-house-axes", payload)
    assert result == _rows(expected)
    assert [row["relative_placement"]["frame"] for row in result[0]["matches"]] == ["planet:B", "planet:A"]
    monkeypatch.setattr(uranian_workflows, "MAX_CROSS_HOUSE_COMPARISONS", 1)
    response = geometry_client.post("/v1/uranian/cross-house-axes", json=payload)
    assert response.status_code == 422
    assert "seed/pair comparisons" in response.json()["message"]


def test_exact_declination_witnesses_survive_both_routes(geometry_client):
    exact = 30 + Fraction(0.1)
    inputs = {
        "factors": [
            {"name": "Sun", "longitude_deg": 0, "latitude_deg": 0, "natal_declination_deg": str(exact)},
            {"name": "Moon", "longitude_deg": 90, "latitude_deg": 0.1},
        ],
        "solar_arc_deg": 0, "obliquity_deg": 30, "orb_deg": 0,
    }
    profile = _post(geometry_client, "uranian", "solar-arc-declination-parallels", inputs)
    assert profile["positions"][1]["directed_declination_deg"] == float(exact)
    assert profile["positions"][1]["exact_directed_declination_deg"] == str(exact)
    picture = _post(geometry_client, "uranian", "declination-pictures", {
        "values": inputs,
        "equations": [{
            "label": "Exact quadrature",
            "left": {"add": [{"name": "Moon", "layer": "directed"}]},
            "right": {"add": [{"name": "Sun"}]},
        }],
        "orb_deg": 0,
    })
    assert picture["equations"][0]["within_orb"]
    assert picture["equations"][0]["signed_residual_deg"] == 0
    solved = _post(geometry_client, "uranian", "solve-declination-arcs", {
        "factor": {"name": "Sun", "longitude_deg": 0, "latitude_deg": 0},
        "target_declination_deg": 5, "obliquity_deg": 23.4,
    })
    assert len(solved["arcs"]) == 2


def test_geometry_comparison_differentiation_and_equation(geometry_client):
    sun = {"name": "Sun", "longitude_deg": "1/10"}
    moon = {"name": "Moon", "longitude_deg": "1/10"}
    differentiated = _post(geometry_client, "uranian", "differentiated-chart", {
        "natal": [sun], "progressed_sun_deg": "1/5", "progressed_ic_deg": "1/5",
    })
    assert differentiated["forward"]["positions"][0]["longitude_deg"] == "1/5"
    comparison = _post(geometry_client, "uranian", "comparison-profile", {
        "first": {"subject": "Alpha", "factors": [sun]},
        "second": {"subject": "Beta", "factors": [{"name": "Sun", "longitude_deg": 270}]},
    })
    assert comparison["first_in_second"]["positions"][0]["longitude_deg"] == "1/10"
    equation = _post(geometry_client, "uranian", "longitude-equation", {
        "equation": {"label": "Equality", "left": {"add": [{"name": "Sun"}]}, "right": {"add": [{"name": "Moon"}]}, "orb_deg": 0},
        "factors": [sun, moon],
    })
    assert equation["within_orb"] and equation["signed_residual_deg"] == 0
    estimate = _post(geometry_client, "uranian", "rectification-solar-estimate", {
        "witnesses": [{"label": "First", "progressed_suns_deg": ["101/10", 12], "solar_arcs_deg": ["21/10", 4]}],
    })
    assert estimate["mean_natal_sun_deg"] == 8
    assert estimate["witnesses"][0]["solar_arcs_deg"][0] == "21/10"


_BIRTH = 2451545.0
_EVENT = 2455198.0
_SITE = {"latitude_deg": 48.0, "longitude_deg": 13.4}
_DATED = {"natal_jd_ut1": _BIRTH, "target_jd_ut1": _EVENT, **_SITE, "factors": ["Sun", "Moon"]}


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize(("route", "method", "payload"), [
    ("forecast-profile", "uranian_forecast_profile", _DATED),
    ("personal-daily-horoscope", "uranian_personal_daily_horoscope", _DATED),
    ("differentiated-chart", "uranian_differentiated_chart_profile", _DATED),
    ("daily-lunar-chart", "uranian_daily_lunar_chart", {"jd_ut1": _EVENT, **_SITE, "factors": ["Sun", "Moon"]}),
    ("synodic-lunation", "uranian_synodic_lunation", {"natal_jd_ut1": _BIRTH, "ordinal": 2}),
    ("lunation-profection", "uranian_lunation_profection", _DATED),
    ("progressive-year-horoscope", "uranian_progressive_year_horoscope", {
        "natal_jd_ut1": _BIRTH, "year": 2010, **_SITE, "factors": ["Sun", "Moon"],
    }),
])
def test_dated_uranian_chart_routes_match_facade(dated_client, moira_engine, route, method, payload):
    assert _post(dated_client, "uranian", route, payload) == _json(getattr(moira_engine, method)(**payload))


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_earth_year_rest_routes_share_certified_boundaries(dated_client, moira_engine):
    inputs = {"year": 1922, "longitude_deg": 13.4, "factors": ["Neptune"]}
    chart = moira_engine.uranian_earth_year_chart(**inputs)
    assert _post(dated_client, "uranian", "earth-year-chart", inputs) == _json(chart) | {"local_ic_deg": chart.local_ic_deg}
    epoch = chart.start_jd_ut1 + 0.5
    activation = _post(dated_client, "uranian", "earth-year-activation", {"chart": inputs, "target_jd_ut1": epoch})
    assert activation == _json(moira_engine.uranian_earth_year_activation(chart, epoch))
    geometry = _post(dated_client, "uranian", "earth-year-activation", {
        "chart": inputs, "target_jd_ut1": epoch, "transit_sun_deg": 271.0,
    })
    assert geometry == _json(moira_engine.uranian_earth_year_activation_from_geometry(chart, epoch, 271.0))
    result = _post(dated_client, "uranian", "earth-year-local-returns", {"chart": inputs})
    assert result == _json(moira_engine.uranian_earth_year_local_returns(chart))
    assert len(result["lunar"]) == 14


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_fractional_earth_year_activation_matches_engine(dated_client, moira_engine):
    inputs = {"year": 1922, "longitude_deg": 13.4, "factors": []}
    chart = moira_engine.uranian_earth_year_chart(**inputs)
    event = chart.start_jd_ut1 + 1.0
    sun = Fraction(814, 3)
    positions = (UranianFactor("Sun", sun, "transiting"),)
    payload = {"chart": inputs, "target_jd_ut1": event, "transit_sun_deg": str(sun), "transiting": _rows(positions)}
    result = _post(dated_client, "uranian", "earth-year-activation", payload)
    assert result == _json(moira_engine.uranian_earth_year_activation_from_geometry(chart, event, sun, transiting=positions))
    assert result["solar_displacement_deg"] == float(Fraction(4, 3))
    payload["transiting"][0]["longitude_deg"] = float(sun)
    displayed = _post(dated_client, "uranian", "earth-year-activation", payload)
    assert displayed["solar_displacement_deg"] == result["solar_displacement_deg"]
    near = sun + Fraction(1, 10**20)
    assert float(near) == float(sun)
    payload["transiting"][0]["longitude_deg"] = str(near)
    response = dated_client.post("/v1/uranian/earth-year-activation", json=payload)
    assert response.status_code == 422
    assert "event Sun must agree" in response.json()["message"]


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_rest_preserves_uranian_search_evidence(dated_client, moira_engine):
    from moira.uranian_equations import UranianLongitudeEquation, UranianLongitudeExpression
    from moira.uranian_rectification import UranianRectificationEquation, UranianRectificationOperand

    common = {"natal_jd_ut1": _BIRTH, **_SITE, "start_jd_ut1": _EVENT, "end_jd_ut1": _EVENT + 0.1}
    activated = _post(dated_client, "uranian", "activation-search", common | {"target": 270, "movers": ["Sun"]})
    assert activated == _json(moira_engine.uranian_activation_search(270, ("Sun",), **common))
    mover = {"name": "Sun", "layer": "transiting"}
    request = {"label": "Solar", "left": {"add": [mover]}, "angle_deg": 270}
    expression = UranianLongitudeExpression((UranianRectificationOperand("Sun", "transiting"),))
    equation = UranianLongitudeEquation("Solar", expression, angle_deg=270.0)
    result = _post(dated_client, "uranian", "equation-search", common | {"equation": request})
    assert result == _json(moira_engine.uranian_equation_search(equation, **common))
    rectification = {"label": "Moon", "event_jd_ut1": _EVENT, "left": [{"name": "Moon"}], "right": [mover]}
    bounds = {"birth_start_jd_ut1": _BIRTH, "birth_end_jd_ut1": _BIRTH + 0.02, **_SITE}
    actual = _post(dated_client, "uranian", "birth-time-rectification", bounds | {"equations": [rectification]})
    direct = UranianRectificationEquation(
        "Moon", _EVENT, (UranianRectificationOperand("Moon"),), expression.add,
    )
    expected = moira_engine.uranian_birth_time_rectification(equations=(direct,), **bounds)
    assert actual == _json(expected) | {"complete": expected.complete}
    rational = _post(dated_client, "uranian", "birth-time-rectification", bounds | {
        "equations": [rectification | {"orb_deg": "1/10"}],
    })
    assert rational["contacts"][0]["equation"]["orb_deg"] == "1/10"


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_dated_comparison_and_declination_adapt_both_birth_inputs(dated_client, moira_engine):
    from moira.uranian_chart_profiles import UranianBirthChart

    first = {"subject": "Alpha", "jd_ut1": _BIRTH, **_SITE}
    second = {"subject": "Beta", "jd_ut1": _BIRTH + 100, **_SITE}
    options = {"factors": ["Sun", "Moon"], "event_jd_ut1": _EVENT, "event_location": [48, 13.4]}
    expected = moira_engine.uranian_comparison_profile(
        UranianBirthChart(**first), UranianBirthChart(**second), **options,
    )
    assert _post(dated_client, "uranian", "comparison-profile", options | {"first": first, "second": second}) == _json(expected)
    declination = {"natal_jd_ut1": _BIRTH, "target_jd_ut1": _EVENT, "factors": ["Sun", "Moon"]}
    actual = _post(dated_client, "uranian", "solar-arc-declination-parallels", declination)
    expected = moira_engine.uranian_solar_arc_declination_parallels(**declination)
    assert actual["sources"] == list(expected.sources)
    assert [row["exact_directed_declination_deg"] for row in actual["positions"]] == [
        row.exact_directed_declination_deg for row in expected.positions
    ]


@pytest.mark.parametrize(("path", "payload"), [
    ("huber/nodal-age-point", {"age_years": True, "true_north_node_deg": 44}),
    ("huber/seven-rays", {"natal_ascendant_deg": 15, "natal_midheaven_deg": 105, "points": _RAYS | {"Sun": False}}),
    ("uranian/discover-axes", {"factors": [{"name": "Sun", "longitude_deg": True}]}),
    ("uranian/discover-axes", {"factors": [{"name": "Sun", "longitude_deg": "1/0"}]}),
    ("uranian/discover-axes", {"factors": [{"name": f"P{i}", "longitude_deg": i} for i in range(25)]}),
    ("uranian/synodic-lunation", {"natal_jd_ut1": _BIRTH, "ordinal": 201}),
    ("uranian/activation-search", {
        "natal_jd_ut1": _BIRTH, "start_jd_ut1": _EVENT, "end_jd_ut1": _EVENT + 1, **_SITE,
        "target": 0, "movers": ["Sun"], "max_evaluations": 20_001,
    }),
])
def test_workflow_requests_reject_invalid_or_unbounded_inputs(geometry_client, path, payload):
    response = geometry_client.post(f"/v1/{path}", json=payload)
    assert response.status_code == 422
    assert response.json()["error_code"] == "validation_error"


def test_openapi_lists_typed_workflow_routes(geometry_client):
    schema = geometry_client.app.openapi()
    paths = schema["paths"]
    huber = [path for path in paths if path.startswith("/v1/huber/")]
    uranian = [path for path in paths if path.startswith("/v1/uranian/")]
    assert len(huber) == 20
    assert len(uranian) == 33
    for path in (*huber, *uranian):
        if "post" in paths[path]:
            operation = paths[path]["post"]
            assert operation["requestBody"]["content"]["application/json"]["schema"]
            assert operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert "huber_catalogue" in schema["components"]["schemas"]["SuppliedPatternRequest"]["properties"]
    responses = schema["components"]["schemas"]
    for name in (
        "AgePointPosition", "HuberAspectLink", "HuberChart", "HuberChartPosition",
        "HuberQuadrant", "HuberQuadrantPosition", "LifeClockEvent",
    ):
        assert responses[name]["additionalProperties"] is False, name
