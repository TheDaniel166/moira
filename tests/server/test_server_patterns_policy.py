"""Kernel-free contract tests for the public pattern route policy."""

from datetime import datetime, timezone

from fastapi import FastAPI
import pytest

from moira.aspects import AspectData
from moira.patterns import find_grand_trines
from moira_server.models.relationship import PatternRequest, RelationshipPartyRequest, SuppliedPatternRequest
from moira_server.routers import relationship as relationship_router_module
from moira_server.services import relationship as relationship_service


def _aspect(body1: str, body2: str, name: str, angle: float) -> AspectData:
    return AspectData(
        body1=body1,
        body2=body2,
        aspect=name,
        symbol="?",
        angle=angle,
        separation=angle,
        orb=0.0,
        allowed_orb=8.0,
        applying=None,
        stationary=False,
    )


def _party() -> RelationshipPartyRequest:
    return RelationshipPartyRequest(
        dt=datetime(2000, 1, 1, 12, tzinfo=timezone.utc),
        latitude=0.0,
        longitude=0.0,
    )


def test_pattern_request_openapi_exposes_opt_in_dominance() -> None:
    app = FastAPI()
    app.include_router(relationship_router_module.router)

    schema = app.openapi()["components"]["schemas"]["PatternRequest"]

    assert schema["properties"]["dominant_only"] == {
        "type": "boolean",
        "title": "Dominant Only",
        "default": False,
    }
    assert schema["properties"]["orb_factor"]["exclusiveMinimum"] == 0.0
    assert schema["properties"]["orb_factor"]["maximum"] == 10.0


def test_supplied_pattern_route_returns_huber_endpoint_evidence() -> None:
    positions = {"Neptune": 0, "Uranus": 60, "Mars": 152.5, "Venus": 210, "Pluto": 300}
    request = SuppliedPatternRequest(longitudes=positions, include=["Pandora's Box"])
    result = relationship_router_module.supplied_patterns_route(request).model_dump(mode="json")
    event, = result["events"]
    huber = event["huber"]
    assert huber["status"] == "one_way"
    assert len(huber["links"]) == 10
    link, = [row for row in huber["links"] if {row["body1"], row["body2"]} == {"Mars", "Neptune"}]
    assert link["one_way_from"] == "Mars"
    limits = dict(zip((link["body1"], link["body2"]), (link["body1_limit_deg"], link["body2_limit_deg"])))
    assert limits == {"Mars": 3, "Neptune": 2}
    positions["Pluto"] = 302.01
    request = SuppliedPatternRequest(longitudes=positions, include=["Pandora's Box"])
    assert relationship_router_module.supplied_patterns_route(request).events == []


def test_rest_huber_catalogue_uses_the_source_name_and_marks_incomplete_figures() -> None:
    positions = {"Sun": 0, "Moon": 90, "Mercury": 180, "Mars": 274.5}
    req = SuppliedPatternRequest(longitudes=positions, include=["Grand Cross"], huber_catalogue=True)
    result = relationship_router_module.supplied_patterns_route(req)
    assert result.computation_truth.aspect_catalog == "huber_longitude"
    assert result.computation_truth.resolved_patterns == ["Achievement Square"]
    event, = result.events
    assert event.name == "Achievement Square"
    assert event.huber.completeness == "incomplete"
    assert event.huber.completeness_reasons == ["two_or_three_one_way_links"]
    assert len(event.huber.links) == 6
    with pytest.raises(ValueError, match="fixed endpoint orbs"):
        SuppliedPatternRequest(longitudes=positions, huber_catalogue=True, orbs={"Square": 10})
    with pytest.raises(ValueError, match="valid boolean"):
        SuppliedPatternRequest(longitudes=positions, huber_catalogue="true")


def test_rest_huber_catalogue_excludes_closed_buffer() -> None:
    positions = {"Sun": 0, "Moon": 30, "Mercury": 90, "Venus": 120}
    request = SuppliedPatternRequest(longitudes=positions, include=["Buffer", "Shield"], huber_catalogue=True)
    result = relationship_router_module.supplied_patterns_route(request)
    shield, = result.events
    assert shield.name == "Shield"
    assert shield.huber.completeness == "complete"


@pytest.mark.parametrize(
    "orb_factor",
    [True, "1.0", 0.0, -1.0, float("nan"), float("inf"), 10.1],
)
def test_pattern_request_rejects_invalid_orb_factor(orb_factor: object) -> None:
    with pytest.raises(ValueError):
        PatternRequest(chart=_party(), orb_factor=orb_factor)  # type: ignore[arg-type]


@pytest.mark.parametrize("dominant_only", [0, 1, "true", "false", None])
def test_pattern_request_rejects_coerced_dominance_values(dominant_only: object) -> None:
    with pytest.raises(ValueError):
        PatternRequest(chart=_party(), dominant_only=dominant_only)  # type: ignore[arg-type]


def test_pattern_service_forwards_dominance_to_structural_filter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    positions = {"A": 0.0, "B": 120.0, "C": 240.0, "D": 60.0}
    monkeypatch.setattr(
        relationship_service,
        "_positions_for_analysis",
        lambda engine, request, include_nodes: positions,
    )

    ordinary = relationship_service.compute_patterns(
        object(),
        PatternRequest(
            chart=_party(),
            include=["Grand Trine", "Kite"],
            dominant_only=False,
        ),
    )
    dominant = relationship_service.compute_patterns(
        object(),
        PatternRequest(
            chart=_party(),
            include=["Grand Trine", "Kite"],
            dominant_only=True,
        ),
    )
    dominant_request = PatternRequest(
        chart=_party(),
        include=["Grand Trine", "Kite"],
        dominant_only=True,
    )
    chart_profile = relationship_service.compute_pattern_chart_profile(
        object(),
        dominant_request,
    )
    network = relationship_service.compute_pattern_network(
        object(),
        dominant_request,
    )

    assert [pattern.name for pattern in ordinary] == ["Grand Trine", "Kite"]
    assert [pattern.name for pattern in dominant] == ["Kite"]
    assert [profile.pattern_name for profile in chart_profile.profiles] == ["Kite"]
    assert [node.label for node in network.nodes if node.kind == "pattern"] == ["Kite"]


def test_patterns_find_serializes_grand_trine_structural_condition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pattern = find_grand_trines([
        _aspect("Sun", "Moon", "Trine", 120.0),
        _aspect("Moon", "Mars", "Trine", 120.0),
        _aspect("Sun", "Mars", "Trine", 120.0),
    ])[0]
    observed_dominance: list[bool] = []

    def _compute_patterns_with_coherence(engine, request):
        observed_dominance.append(request.dominant_only)
        return [(pattern, pattern.evaluate_coherence())]

    monkeypatch.setattr(
        relationship_router_module,
        "compute_patterns_with_coherence",
        _compute_patterns_with_coherence,
    )
    response = relationship_router_module.patterns_route(
        PatternRequest(chart=_party(), dominant_only=True),
        engine=object(),
    )

    assert observed_dominance == [True]
    body = response.model_dump(mode="json")["events"][0]
    assert body["name"] == "Grand Trine"
    assert {role["role"] for role in body["classification"]["body_roles"]} == {
        "cycle_member"
    }
    assert {contribution["role"] for contribution in body["contributions"]} == {
        "cycle_link"
    }
    assert body["condition_profile"]["state"] == "reinforced"
    assert body["condition_profile"]["generic_contribution_count"] == 0
