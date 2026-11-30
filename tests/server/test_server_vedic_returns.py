"""Source examples and dated HTTP parity for the Vedic return methods."""
from datetime import datetime
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient

from moira import SixtyHourTajikaResult, sixty_hour_tajika
from moira.julian import jd_from_datetime, utc_datetime_from_ut1, utc_to_ut1
from moira_server.app import create_app
from moira_server.config import ServerConfig
from moira_server.models.vedic_returns import MonthlyTajikaResponse, SixtyHourTajikaResponse, TithiPraveshaResponse

pytestmark = [pytest.mark.loopback, pytest.mark.requires_ephemeris]

BIRTH = dict(natal_dt="1971-09-12T08:25:00+05:30", return_year=1992, timezone="UTC+05:30",
             latitude=16.3, longitude=80.45)


@pytest.fixture(scope="module")
def rao_sixty_hour_args():
    # Example 118, chapter 27. Coordinates are 26°18′ N and 73°04′ E.
    birth = utc_to_ut1(jd_from_datetime(datetime.fromisoformat("1967-03-08T17:40:00+05:30")))
    return dict(birth_jd_ut1=birth, return_year=2000, latitude=26.3, longitude=73 + 4 / 60,
                timezone="UTC+05:30", ayanamsa_system="Lahiri")


@pytest.fixture(scope="module")
def return_client(moira_engine):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
        with TestClient(create_app(ServerConfig(prewarm_enabled=False))) as client:
            yield client


@pytest.mark.parametrize("selection,expected,sign", [
    ("rao_2014_tropical", "1992-08-22T00:14:02+05:30", 4),
    ("rao_2014_sidereal_comparison", "1992-09-20T09:47:45+05:30", 4),
])
def test_rao_1992_full_year_and_http(return_client, moira_engine, selection, expected, sign):
    request = dict(BIRTH, profile=selection)
    answer = return_client.post("/v1/tithi-pravesha/chart", json=request)
    assert answer.status_code == 200, answer.text
    value = moira_engine.tithi_pravesha(**dict(request, natal_dt=datetime.fromisoformat(request["natal_dt"])))
    assert answer.json() == TithiPraveshaResponse.model_validate(value, from_attributes=True).model_dump(mode="json")
    assert value.status == "available"
    assert len(value.candidates) == 1
    hit = value.candidates[0]
    assert hit.conjunction_sign_index == sign
    assert abs((hit.time.local - datetime.fromisoformat(expected)).total_seconds()) < 1
    assert abs(hit.crossing.residual_degrees * 3600) < 0.03
    assert value.chart.jd_ut1 == hit.crossing.jd_ut1


def test_rao_duplicate_lunations_keep_both_after_full_year_search(moira_engine):
    value = moira_engine.tithi_pravesha(
        datetime.fromisoformat("1975-07-13T16:02:00+05:30"), 2020, 16.7, 81.1,
        timezone="UTC+05:30", profile="rao_2014_tropical",
    )
    assert value.status == "ambiguous"
    assert value.reason == "multiple_matching_lunations"
    assert value.chart is None
    assert [hit.time.local.date().isoformat() for hit in value.candidates] == ["2020-06-26", "2020-07-25"]


def test_rao_no_capricorn_match_and_site_geometry(moira_engine):
    absent = moira_engine.tithi_pravesha(
        datetime.fromisoformat("2019-01-07T00:00:00+00:00"), 2020, 1, 2,
        timezone="UTC", profile="rao_2014_tropical",
    )
    assert absent.natal_conjunction_sign_index == 9
    assert absent.status == "unavailable"
    assert absent.reason == "no_matching_lunation_in_year"
    assert absent.candidates == ()
    assert absent.chart is None

    instant = datetime.fromisoformat(BIRTH["natal_dt"])
    result = moira_engine.tithi_pravesha(instant, 1992, 16.3, 80.45, timezone="UTC+05:30",
                                        profile="rao_2014_tropical")
    relocated = moira_engine.tithi_pravesha(instant, 1992, 51.5, -0.12, timezone="UTC+05:30",
                                           profile="rao_2014_tropical")
    assert result.candidates == relocated.candidates
    assert result.chart.sidereal_ascendant != relocated.chart.sidereal_ascendant


def test_tajika_shujah_modern_projection_and_http(return_client, moira_engine):
    # Gansten explains 19:00 local apparent time. Modern test uses the declared
    # 13:59 UTC display approximation for the corresponding natal instant.
    birth = utc_to_ut1(jd_from_datetime(datetime.fromisoformat("1616-07-02T13:59:00+00:00")))
    place = dict(latitude=25 + 55 / 60, longitude=74.64)
    args = dict(birth_jd_ut1=birth, return_year=1648, **place)
    annual = moira_engine.monthly_tajika(**args, month=1)
    assert annual.time.jd_ut1 == moira_engine.varshaphal(birth, 1648)
    assert annual.crossing is None
    answer = return_client.post("/v1/varshaphal/monthly/chart", json=dict(args, month=2))
    assert answer.status_code == 200, answer.text
    second = moira_engine.monthly_tajika(**args, month=2)
    assert answer.json() == MonthlyTajikaResponse.model_validate(second, from_attributes=True).model_dump(mode="json")
    assert (second.target_sidereal_sun_degrees - annual.target_sidereal_sun_degrees) % 360 == pytest.approx(30)
    assert second.chart.jd_ut1 == second.crossing.jd_ut1
    assert abs(second.crossing.residual_degrees * 3600) < 0.01
    last = moira_engine.monthly_tajika(**args, month=12)
    assert (last.target_sidereal_sun_degrees - annual.target_sidereal_sun_degrees) % 360 == pytest.approx(330)
    assert annual.time.jd_ut1 < second.time.jd_ut1 < last.time.jd_ut1 < last.next_annual_return_jd_ut1
    assert abs((second.time.utc - datetime.fromisoformat("1648-08-03T04:32:15.18+00:00")).total_seconds()) < 0.1


def test_shujah_printed_mixed_radix_worked_arithmetic():
    # Hayanaratna §8.3, pp. 920–921. Preserve both the historical target
    # and the exact ratio in the historical day/ghati/pala units.
    julian_day = Fraction(6815, 3437)
    clock = int((julian_day + Fraction(3 * 3600 + 24 * 60 + 51, 3600)) * 3600)
    assert divmod(clock % 3600, 60) == (23, 49)
    assert (86 + 30 + clock // 3600) % 7 == 2


def test_rao_sixty_hour_worked_example_and_http(return_client, moira_engine, rao_sixty_hour_args):
    # §27.4 uses the second month and the first two shashti-hora charts.
    printed_first = 330 * 3600 + 23 * 3600 + 50 * 60 + 25
    printed_second = 330 * 3600 + 26 * 3600 + 20 * 60 + 25
    assert Fraction(printed_second - printed_first, 3600) == Fraction(5, 2)
    printed_clocks = tuple(datetime.fromisoformat(t) for t in (
        "2000-04-07T10:38:06+05:30", "2000-04-09T23:40:51+05:30",
    ))
    assert (printed_clocks[1] - printed_clocks[0]).total_seconds() == 219765

    month = moira_engine.monthly_tajika(**rao_sixty_hour_args, month=2)
    first = moira_engine.sixty_hour_tajika(**rao_sixty_hour_args, month=2, period=1)
    second = moira_engine.sixty_hour_tajika(**rao_sixty_hour_args, month=2, period=2)
    response = return_client.post(
        "/v1/varshaphal/sixty-hour/chart", json=dict(rao_sixty_hour_args, month=2, period=2),
    )
    assert response.status_code == 200, response.text
    assert response.json() == SixtyHourTajikaResponse.model_validate(second, from_attributes=True).model_dump(mode="json")
    assert isinstance(second, SixtyHourTajikaResult)
    assert second.profile_id == "rao_sixty_hour_sidereal_ephemeris"
    assert first.time == month.time
    assert first.chart == month.chart
    assert first.crossing == month.crossing
    assert first.target_sidereal_sun_degrees == month.target_sidereal_sun_degrees
    assert first.month_start_jd_ut1 == second.month_start_jd_ut1 == month.time.jd_ut1
    assert second.month_start_jd_ut1 < second.time.jd_ut1 < second.next_month_start_jd_ut1
    following_month = moira_engine.monthly_tajika(**rao_sixty_hour_args, month=3)
    assert second.next_month_start_jd_ut1 == following_month.time.jd_ut1
    assert second.target_sidereal_sun_degrees - first.target_sidereal_sun_degrees == 2.5
    assert second.chart.jd_ut1 == second.crossing.jd_ut1 == second.time.jd_ut1
    assert second.crossing.lower_jd_ut1 <= second.time.jd_ut1 <= second.crossing.upper_jd_ut1
    assert second.crossing.target_degrees == second.target_sidereal_sun_degrees
    assert abs(second.crossing.residual_degrees * 3600) < 0.01
    assert second.chart.sidereal_longitudes["Sun"] == pytest.approx(
        second.target_sidereal_sun_degrees, abs=0.01 / 3600, rel=0,
    )

    # Independent bisection with DE441/Lahiri and the printed birth data.
    for actual, expected in zip((first.time.local, second.time.local), (
        "2000-04-07T10:37:16.937253+05:30", "2000-04-09T23:40:05.821981+05:30",
    ), strict=True):
        assert abs((actual - datetime.fromisoformat(expected)).total_seconds()) < 0.05


def test_rao_sixty_hour_annual_ownership_and_longitude_wrap(moira_engine, rao_sixty_hour_args):
    start = moira_engine.sixty_hour_tajika(**rao_sixty_hour_args, month=1, period=1)
    wrapped = moira_engine.sixty_hour_tajika(**rao_sixty_hour_args, month=2, period=4)
    last = moira_engine.sixty_hour_tajika(**rao_sixty_hour_args, month=12, period=12)
    assert start.time.jd_ut1 == start.month_start_jd_ut1 == start.annual_return_jd_ut1
    assert start.crossing is None
    assert 0 < wrapped.target_sidereal_sun_degrees < 2
    assert wrapped.month_start_jd_ut1 < wrapped.time.jd_ut1 < wrapped.next_month_start_jd_ut1
    assert last.month_start_jd_ut1 < last.time.jd_ut1 < last.next_month_start_jd_ut1
    assert last.next_month_start_jd_ut1 == last.next_annual_return_jd_ut1
    assert last.target_sidereal_sun_degrees == pytest.approx(start.target_sidereal_sun_degrees - 2.5)


@pytest.mark.parametrize("bad_period", [0, 13, True, 2.0, "2"])
def test_rao_sixty_hour_rejects_invalid_period(return_client, rao_sixty_hour_args, bad_period):
    args = dict(rao_sixty_hour_args, month=2, period=bad_period)
    with pytest.raises(ValueError, match="period must be an integer"):
        sixty_hour_tajika(**args)
    response = return_client.post("/v1/varshaphal/sixty-hour/chart", json=args)
    assert response.status_code == 422


@pytest.mark.parametrize("opening_year,last_opening,closing_date", [
    (2022, "2022-12-31", "2024-01-01"),
    (2024, "2024-01-01", "2024-12-31"),
])
def test_tajika_ends_at_next_physical_return(return_client, moira_engine, opening_year, last_opening, closing_date):
    # DE441/Lahiri, at the exact start of 2000 UT1. The Gregorian
    # labels leave 2023 empty and put two sidereal crossings in 2024.
    args = dict(birth_jd_ut1=2451544.5, return_year=opening_year, latitude=26.3, longitude=73.0)
    opening = moira_engine.monthly_tajika(**args, month=1)
    last = moira_engine.sixty_hour_tajika(**args, month=12, period=12)
    assert opening.time.utc.date().isoformat() == last_opening
    assert opening.time.jd_ut1 == moira_engine.varshaphal(2451544.5, opening_year)
    assert opening.next_annual_return_jd_ut1 == last.next_month_start_jd_ut1
    elapsed_days = last.next_annual_return_jd_ut1 - opening.annual_return_jd_ut1
    assert elapsed_days == pytest.approx(365.255, abs=0.01)
    assert last.time.jd_ut1 < last.next_annual_return_jd_ut1
    assert utc_datetime_from_ut1(last.next_annual_return_jd_ut1).date().isoformat() == closing_date

    response = return_client.post("/v1/varshaphal/sixty-hour/chart", json=dict(args, month=12, period=12))
    assert response.status_code == 200, response.text
    assert response.json()["next_annual_return_jd_ut1"] == last.next_month_start_jd_ut1
