"""Shared translation for the local crossing and observing routes."""

from datetime import datetime

from moira import (
    Atmosphere,
    GeometricHorizonSample,
    LocalCrossingRequest,
    LocalHorizon,
    Moira,
    ObserverSite,
    PhysicalHorizonProfile,
    PhysicalHorizonSample,
    RegisteredSkyline,
)

from ..models.phenomena import LocalCrossingsRequest, LocalSkylineInput, LocalWeatherInput


def station_weather(weather: LocalWeatherInput) -> Atmosphere:
    values = weather.model_dump()
    stamp = weather.observed_at
    if stamp is not None:
        # Python 3.10 requires the numeric UTC offset.
        values["observed_at"] = datetime.fromisoformat(
            stamp.removesuffix("Z") + "+00:00" if stamp.endswith("Z") else stamp
        )
    return Atmosphere(**values)


def registered_skyline(
    engine: Moira, survey: LocalSkylineInput, *, apparent: bool,
) -> RegisteredSkyline:
    origin = ObserverSite(**survey.site.model_dump())
    accuracy = dict(resolution_deg=survey.resolution_deg, uncertainty_deg=survey.uncertainty_deg)
    identity = dict(profile_id=survey.profile_id, source_id=survey.source_id,
                    source_receipt_sha256=survey.source_receipt_sha256)
    if apparent:
        samples = tuple(PhysicalHorizonSample(s.azimuth_deg, s.altitude_deg) for s in survey.samples)
        return engine.register_apparent_skyline(PhysicalHorizonProfile(samples, **identity),
                                                origin, **accuracy)
    rows = tuple(GeometricHorizonSample(s.azimuth_deg, s.altitude_deg) for s in survey.samples)
    return RegisteredSkyline(origin, samples=rows, **accuracy, **identity)


def local_crossing_input(engine: Moira, request: LocalCrossingsRequest) -> LocalCrossingRequest:
    """Build the engine request without inventing station, horizon or weather data."""
    site = ObserverSite(**request.site.model_dump())
    weather = station_weather(request.atmosphere) if request.atmosphere is not None else None
    survey = request.horizon.skyline
    skyline = None if survey is None else registered_skyline(
        engine, survey, apparent=request.horizon.angle_type == "apparent",
    )
    horizon = LocalHorizon(**request.horizon.model_dump(exclude={"skyline"}), skyline=skyline)
    return LocalCrossingRequest(
        request.body, site, horizon, request.start_jd_ut1, request.end_jd_ut1,
        star_product=request.star_product, criterion=request.criterion,
        atmosphere=weather, max_evaluations=request.max_evaluations,
    )
