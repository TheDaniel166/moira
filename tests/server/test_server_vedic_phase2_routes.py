"""Vedic Phase-2 quick-win route tests: vimshopaka, personal muhurta, sade sati."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from moira.varga import VargaPlacementProfile
from moira_server.app import create_app
from moira_server.config import ServerConfig


pytestmark = pytest.mark.loopback


_LONS = {
    "Sun": 10.0, "Moon": 35.0, "Mars": 190.0, "Mercury": 160.0,
    "Jupiter": 100.0, "Venus": 185.0, "Saturn": 280.0,
}


@pytest.fixture
def client(moira_engine, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
    app = create_app(ServerConfig(docs_enabled=False))
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# /v1/varga/vimshopaka
# ---------------------------------------------------------------------------

def test_vimshopaka_route_matches_engine(client: TestClient) -> None:
    from moira.varga import vimshopaka_all, vargottama_planets

    response = client.post(
        "/v1/varga/vimshopaka",
        json={"sidereal_longitudes": _LONS, "group": "shodashavarga"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body.keys() == {"group", "planets", "vargottama"}
    direct = vimshopaka_all(_LONS, "shodashavarga")
    assert set(body["planets"]) == set(direct)
    for planet, vb in direct.items():
        planet_body = body["planets"][planet]
        assert planet_body.keys() == {
            "planet", "group", "entries", "total", "d60_method", "d60_source_references",
        }
        assert planet_body["total"] == pytest.approx(vb.total)
        assert len(planet_body["entries"]) == len(vb.entries)
        for entry_body, entry in zip(planet_body["entries"], vb.entries):
            assert entry_body.keys() == {
                "division", "varga_sign_index", "lord", "dignity", "vishva", "weight", "points",
            }
            assert entry_body["division"] == entry.division
            assert entry_body["dignity"] == entry.dignity
            assert entry_body["points"] == pytest.approx(entry.points)
    assert tuple(body["vargottama"]) == tuple(sorted(vargottama_planets(_LONS)))


def test_vimshopaka_route_rejects_missing_planet(client: TestClient) -> None:
    lons = dict(_LONS)
    del lons["Saturn"]
    response = client.post(
        "/v1/varga/vimshopaka",
        json={"sidereal_longitudes": lons},
    )
    assert response.status_code == 422


def test_vimshopaka_route_rejects_unknown_group(client: TestClient) -> None:
    response = client.post(
        "/v1/varga/vimshopaka",
        json={"sidereal_longitudes": _LONS, "group": "panchavarga"},
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("group", "total", "method"),
    [("shadvarga", 16.8, None), ("shodashavarga", 16.525, "bphs_santhanam_sign")],
)
def test_vimshopaka_route_accepts_santhanam_placement(client, moira_engine, group, total, method) -> None:
    # BPHS I pp. 98–99. Use the D1 sign for the planets other than Venus.
    longitudes = {
        "Sun": 315, "Moon": 135, "Mars": 195, "Mercury": 285,
        "Jupiter": 255, "Venus": 270 + 4 + 32 / 60 + 30 / 3600, "Saturn": 195,
    }
    response = client.post(
        "/v1/varga/vimshopaka",
        json={"sidereal_longitudes": longitudes, "group": group, "placement_profile": "bphs_santhanam"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["placement_profile"] == "bphs_santhanam"
    assert set(body["planets"]) == longitudes.keys()
    venus = body["planets"]["Venus"]
    facade_scores = moira_engine.vimshopaka_all(
        longitudes, group, placement_profile=VargaPlacementProfile.BPHS_SANTHANAM,
    )
    assert moira_engine.vimshopaka_bala(
        "Venus", longitudes, group, placement_profile=VargaPlacementProfile.BPHS_SANTHANAM,
    ) == facade_scores["Venus"]
    assert {name: row["total"] for name, row in body["planets"].items()} == {
        name: row.total for name, row in facade_scores.items()
    }
    assert venus["total"] == pytest.approx(total, abs=1e-12)
    assert venus["d60_method"] == method
    assert venus["scoring_source_references"] == [
        "BPHS-Santhanam-Vol1:7.17-27:printed95-98",
        "BPHS-Santhanam-Vol1:3.55-58:printed40-42",
    ]
    assert venus["commentary_grade"] == {
        "matching_grades": ["poorna"],
        "percent_of_maximum": pytest.approx(total * 5),
        "source_reference": "BPHS-Santhanam-Vol1:7.30-32:printed101:commentary",
    }
    entries = {entry["division"]: entry for entry in venus["entries"]}
    assert entries[2]["d1_lord_relationship"] == {
        "from_planet": "Venus", "to_planet": "Moon", "natural": "enemy", "temporary": "enemy",
        "compound": "adhi_shatru", "is_friendly": False, "is_hostile": True,
    }
    assert entries[30] == {
        "division": 30, "varga_sign_index": 1, "lord": "Venus", "dignity": "own_sign",
        "vishva": 20.0, "weight": 1.0, "points": 1.0,
        "placement_source_reference": "BPHS-Santhanam-Vol1:6.27-28:printed79-80",
    }
    if method is not None:
        assert entries[60]["varga_sign_index"] == 6
        assert entries[60]["points"] == 4.0
        assert venus["d60_source_references"]
    else:
        assert 60 not in entries
        assert venus["d60_source_references"] == []


@pytest.mark.parametrize("method", ["harmonic", "bphs_santhanam_sign"])
def test_vimshopaka_route_rejects_combined_placement_and_d60(client, method) -> None:
    response = client.post(
        "/v1/varga/vimshopaka",
        json={"sidereal_longitudes": _LONS, "placement_profile": "bphs_santhanam", "d60_method": method},
    )
    assert response.status_code == 422
    assert "mutually exclusive" in response.text


# ---------------------------------------------------------------------------
# /v1/muhurta/personal/score
# ---------------------------------------------------------------------------

def test_personal_muhurta_route_matches_engine(client: TestClient) -> None:
    from moira.muhurta import personal_muhurta_score
    from moira.panchanga import panchanga_at
    from moira.sidereal import tropical_to_sidereal

    payload = {
        "sun_tropical_lon": 280.0,
        "moon_tropical_lon": 35.0,
        "jd": 2451545.0,
        "janma_moon_sidereal_lon": 100.0,
    }
    response = client.post("/v1/muhurta/personal/score", json=payload)

    assert response.status_code == 200
    body = response.json()
    panchanga = panchanga_at(280.0, 35.0, 2451545.0)
    transit_sidereal = tropical_to_sidereal(35.0, 2451545.0, system="Lahiri")
    direct = personal_muhurta_score(panchanga, 100.0, transit_sidereal)
    assert body["total"] == pytest.approx(direct.total)
    assert body["breakdown"]["tara"] == pytest.approx(direct.breakdown["tara"])
    assert body["breakdown"]["chandra"] == pytest.approx(direct.breakdown["chandra"])
    assert body["tara"]["tara_name"] == direct.tara.tara_name
    assert body["chandra"]["house_from_moon"] == direct.chandra.house_from_moon
    assert body["chandra"]["is_chandrashtama"] is direct.chandra.is_chandrashtama


def test_personal_muhurta_route_rejects_non_finite_janma(client: TestClient) -> None:
    response = client.post(
        "/v1/muhurta/personal/score",
        json={
            "sun_tropical_lon": 280.0,
            "moon_tropical_lon": 35.0,
            "jd": 2451545.0,
            "janma_moon_sidereal_lon": "NaN",
        },
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# /v1/sade-sati
# ---------------------------------------------------------------------------

def test_sade_sati_status_route_matches_engine(client: TestClient) -> None:
    from moira.sade_sati import sade_sati_status

    response = client.post(
        "/v1/sade-sati/status",
        json={"natal_moon_sidereal_lon": 35.0, "saturn_sidereal_lon": 5.0},
    )

    assert response.status_code == 200
    body = response.json()
    direct = sade_sati_status(35.0, 5.0)
    assert body["phase"] == direct.phase == "rising"
    assert body["house_from_moon"] == direct.house_from_moon
    assert body["in_sade_sati"] is direct.in_sade_sati
    assert body["is_ashtama_shani"] is direct.is_ashtama_shani
    assert body["is_kantaka_shani"] is direct.is_kantaka_shani


@pytest.mark.requires_ephemeris
def test_sade_sati_windows_route_returns_marked_windows(client: TestClient) -> None:
    response = client.post(
        "/v1/sade-sati/windows",
        json={
            "natal_moon_sidereal_lon": 35.0,
            "start_dt": "2000-01-01T00:00:00+00:00",
            "end_dt": "2006-01-01T00:00:00+00:00",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["windows"], "expected windows for a Taurus Moon 2000-2006"
    for window in body["windows"]:
        assert window["phase"] in {"rising", "peak", "setting"}
        assert window["start_jd"] < window["end_jd"]
    ranks = [w["start_jd"] for w in body["windows"]]
    assert ranks == sorted(ranks)


def test_sade_sati_windows_route_rejects_naive_datetime(client: TestClient) -> None:
    response = client.post(
        "/v1/sade-sati/windows",
        json={
            "natal_moon_sidereal_lon": 35.0,
            "start_dt": "2000-01-01T00:00:00",
            "end_dt": "2006-01-01T00:00:00+00:00",
        },
    )
    assert response.status_code == 422
