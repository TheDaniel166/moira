"""The new typed station is an adapter to the existing reducers."""

from datetime import datetime, timezone
from dataclasses import replace

import pytest

from moira.batch import ChartBatchRequest, batch_charts
from moira.corrections import _observer_position_icrf
from moira.geodetic import GeodeticLocation
from moira.observer import (
    Atmosphere, ObserverSite, observer_from_geodetic, station_direction_at, station_refraction,
)
from moira.planets import sky_position_at


def test_height_reference_and_offset_once():
    mark = GeodeticLocation(40, 180, "geodetic", "WGS 84", coordinate_epoch=2010,
                            ellipsoidal_height_m=-12, source="survey")
    site = observer_from_geodetic(mark, geoid_undulation_m=25, geoid_source="local",
                                  instrument_offset_m=2)
    assert (site.eye_ellipsoidal_m, site.eye_orthometric_m) == (-10, -35)
    assert (site.source, site.coordinate_epoch, site.longitude_deg) == ("survey", 2010, -180)
    assert replace(site, ellipsoidal_height_m=None, orthometric_height_m=-37).chart_arguments() == site.chart_arguments()
    with pytest.raises(ValueError, match="inconsistent"):
        replace(site, orthometric_height_m=0)
    with pytest.raises(ValueError, match="geoid_source"):
        replace(site, geoid_source=None)
    for change in (dict(reference_frame="NAD83"), dict(latitude_kind="astronomical"),
                   dict(latitude_kind="geocentric"), dict(datum=None, ellipsoidal_height_m=None)):
        with pytest.raises(ValueError):
            observer_from_geodetic(replace(mark, **change))


@pytest.mark.parametrize("lat", [-90, 0, 90])
def test_undated_offset_is_metres(lat):
    import math

    a, b = (ObserverSite(lat, 720, 0, instrument_offset_m=m) for m in (0, 1000))
    assert a.longitude_deg == 0
    vectors = [_observer_position_icrf(lat, 0, 0, s.eye_ellipsoidal_m) for s in (a, b)]
    assert math.dist(*vectors) == pytest.approx(1.0, abs=1e-10)


def test_unknown_weather_and_independent_inputs():
    weather = Atmosphere(1005, 7, 0.8, "reference test", reference=True)
    with pytest.raises(ValueError, match="ellipsoidal"):
        ObserverSite(0, 0, orthometric_height_m=0).chart_arguments()
    with pytest.raises(ValueError, match="orthometric"):
        station_refraction(2, ObserverSite(0, 0, 0), weather)
    a = ObserverSite(40, 0, 1000, 980)
    ray = station_refraction(2, a, weather)
    assert station_refraction(2, replace(a, ellipsoidal_height_m=1010), weather) == ray
    assert station_refraction(2, replace(a, orthometric_height_m=990), weather) != ray
    assert station_refraction(2, a, replace(weather, pressure_mbar=800)).altitude_deg < ray.altitude_deg
    for change in (dict(relative_humidity=80), dict(pressure_mbar=float("inf")), dict(reference=False),
                   dict(reference=False, observed_at=datetime(2026, 1, 1))):
        with pytest.raises(ValueError):
            replace(weather, **change)
    for change in (dict(latitude_deg=91), dict(longitude_deg=float("nan")), dict(ellipsoidal_height_m=True)):
        with pytest.raises(ValueError):
            replace(a, **change)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_adapter_matches_scalar_batch_and_facade(planetary_reader, moira_engine):
    site = ObserverSite(40, 0, orthometric_height_m=1970, geoid_undulation_m=28,
                        geoid_source="control", instrument_offset_m=2)
    jd = 2461119.75
    result = station_direction_at("Moon", jd, site, reader=planetary_reader)
    assert result == sky_position_at("Moon", jd, 40, 0, 2000, reader=planetary_reader, refraction=False)
    assert 300000 < result.distance < 450000
    when = datetime(2026, 3, 20, 6, tzinfo=timezone.utc)
    options = dict(bodies=["Sun", "Moon"], include_nodes=False)
    chart = moira_engine.chart(when, **options, observer_lat=40, observer_lon=0, observer_elev_m=2000)
    request = ChartBatchRequest(when, **options, **site.chart_arguments())
    (batch,) = batch_charts([request], reader=planetary_reader)
    assert batch.failure is None
    assert batch.chart.planets == chart.planets
