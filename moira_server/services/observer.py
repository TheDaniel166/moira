"""Bind station inputs and source queries to the server-owned Moira instance."""

from moira import GeodeticLocation, Moira, ObserverSite
from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira.eclipse import EclipseCalculator
from moira.heliacal import _lunar_crescent_details_for_evening, _lunar_crescent_details_for_morning
from moira.spk_reader import use_reader_override
from moira.stars import star_at

from ..config import ServerConfig
from ..models.observer import (
    LocalContactReportRequest,
    LocalInstantRequest,
    LocalObservingWindowRequest,
    ObservedParansRequest,
    ObservedSolarDayRequest,
    ObserverFromGeodeticRequest,
    StationDirectionRequest,
    StationRefractionRequest,
)
from ..models.phenomena import (
    GeneralVisibilityEventRequest,
    HeliacalPhasisRequest,
    HeliacalPlanetEventRequest,
    LunarOccultationRequest,
    LunarStarOccultationRequest,
)
from ..models.visibility import PhysicalVisibilityEventRequest, PhysicalVisibilitySearchPolicyRequest
from .daily_panchanga import compute_daily_panchanga
from .observer_inputs import local_crossing_input, station_weather
from .phenomena import (
    compute_general_visibility_event,
    compute_heliacal_phasis,
    compute_lunar_occultations,
    compute_lunar_star_occultations,
    compute_planet_heliacal_event,
)
from .positions import _require_supported_planet_body
from .visibility import compute_physical_visibility_event, visibility_policy_from_request


def compute_observer_site(engine: Moira, request: ObserverFromGeodeticRequest):
    return engine.observer_from_geodetic(
        GeodeticLocation(**request.location.model_dump()),
        **request.model_dump(exclude={"location"}),
    )


def compute_station_direction(engine: Moira, request: StationDirectionRequest):
    _require_supported_planet_body(request.body)
    return engine.station_direction_at(
        request.body, request.jd_ut1, ObserverSite(**request.site.model_dump()),
    )


def compute_station_refraction(engine: Moira, request: StationRefractionRequest):
    return engine.station_refraction(
        request.altitude_deg, ObserverSite(**request.site.model_dump()), station_weather(request.weather),
    )


def compute_local_clearance(engine: Moira, request: LocalInstantRequest):
    return engine.local_clearance_at(local_crossing_input(engine, request), request.jd_ut1)


def compute_observed_local_space(engine: Moira, request: LocalInstantRequest):
    return engine.observed_local_space(local_crossing_input(engine, request), request.jd_ut1)


def compute_observed_parans(engine: Moira, request: ObservedParansRequest):
    observations = tuple(local_crossing_input(engine, r) for r in request.requests)
    return engine.observed_parans(observations, orb_minutes=request.orb_minutes)


def compute_observed_solar_day(engine: Moira, request: ObservedSolarDayRequest):
    observation = local_crossing_input(engine, request.observation)
    calendar = (compute_daily_panchanga(engine, request.conventional)
                if request.conventional is not None else None)
    return engine.observed_solar_day(observation, conventional=calendar)


def compute_contact_reports(engine: Moira, request: LocalContactReportRequest):
    """Derive both the nominal source and local directions at the same optical center."""
    observation = local_crossing_input(engine, request.observation)
    site, source = observation.site, request.source
    station = site.chart_arguments()
    if source.type in ("lunar_occultation", "lunar_star_occultation"):
        if observation.body not in ("Moon", source.target):
            raise ValueError("body does not participate in source event")
        window = dict(jd_start=observation.start_jd_ut1, jd_end=observation.end_jd_ut1, **station)
        if source.type == "lunar_occultation":
            originals = compute_lunar_occultations(engine, LunarOccultationRequest(
                target=source.target, **window,
            ))
        else:
            # The station solver evaluates the named apparent star at each epoch.
            # Supply the same catalogue for the source API's coordinate fields.
            tt = _ut1_to_ephemeris_tt(observation.start_jd_ut1, engine._reader)
            star = star_at(source.target, tt, product="apparent", reader=engine._reader)
            originals = compute_lunar_star_occultations(engine, LunarStarOccultationRequest(
                star_name=source.target, star_lon=star.longitude, star_lat=star.latitude, **window,
            ))
    else:
        calculator = EclipseCalculator(reader=engine._reader)
        kwargs = dict(jd_start=source.jd_start, kind=source.kind, latitude=site.latitude_deg,
                      longitude=site.longitude_deg, elevation_m=station["observer_elev_m"])
        if source.type == "solar_eclipse":
            originals = (calculator.solar_local_circumstances(**kwargs),)
        else:
            originals = (calculator.lunar_local_circumstances(**kwargs, mode=source.mode),)
    return tuple(engine.local_contact_report(observation, original) for original in originals)


def compute_observing_window(
    engine: Moira, request: LocalObservingWindowRequest, config: ServerConfig,
):
    """Keep source models and local clearance separate, including their horizon policies."""
    observation = local_crossing_input(engine, request.observation)
    site, source = observation.site, request.source
    target = dict(body=observation.body, lat=site.latitude_deg, lon=site.longitude_deg)
    if source.type == "crescent":
        if observation.body.casefold() != "moon":
            raise ValueError("crescent observations require the Moon")
        details = (_lunar_crescent_details_for_evening if source.period == "evening"
                   else _lunar_crescent_details_for_morning)
        with use_reader_override(engine._reader):
            original = details(source.jd_midnight, site.latitude_deg, site.longitude_deg)
    elif source.type == "phasis":
        original = compute_heliacal_phasis(engine, HeliacalPhasisRequest(
            **target, jd_ut=source.jd_ut, window_days=source.window_days,
        ))
    elif source.type == "visibility_event":
        original = compute_general_visibility_event(engine, GeneralVisibilityEventRequest(
            **target, kind=source.kind, jd_start=source.jd_start, search_window_days=source.search_days,
        ), visibility_policy=visibility_policy_from_request(source.policy))
    elif source.type == "planet_heliacal":
        original = compute_planet_heliacal_event(engine, HeliacalPlanetEventRequest(
            **target, kind=source.kind, jd_start=source.jd_start, search_days=source.search_days,
        ))
    else:
        original = compute_physical_visibility_event(engine, PhysicalVisibilityEventRequest(
            **target, phase=source.phase, jd_start=source.jd_start, policy=source.policy,
            search_policy=PhysicalVisibilitySearchPolicyRequest(search_window_days=source.search_days),
        ), config)
    if original is None:
        return None
    return engine.local_observing_window(observation, original)
