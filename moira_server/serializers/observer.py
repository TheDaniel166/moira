"""Serialize the observing companions without replacing their source records."""

from dataclasses import asdict

from moira import (
    ContactReport,
    LocalClearance,
    LocalRiseSet,
    ObservedLocalSpace,
    ObservedParans,
    ObservedSolarDay,
    ObservingWindow,
    ObserverSite,
    RegisteredSkyline,
    SkyRefraction,
)
from moira.heliacal import GeneralVisibilityEvent, PhasisSearchResult

from ..models.observer import (
    ContactObservationResponse,
    ContactReportResponse,
    LocalContactReportRequest,
    LocalContactReportResponse,
    LocalObservingWindowRequest,
    LocalObservingWindowResponse,
    LocalRiseSetResponse,
    ObservedHoursResponse,
    ObservedLocalSpaceResponse,
    ObservedParansRequest,
    ObservedParansResponse,
    ObservedSolarDayResponse,
    ObserverSiteResponse,
    StationRefractionResponse,
)
from ..models.phenomena import (
    LocalBoundaryInput,
    LocalClearanceResponse,
    LocalCrossingsRequest,
    LocalSkylineInput,
    LocalSkylineSampleInput,
)
from .daily_panchanga import serialize_daily_panchanga
from .local_space import serialize_local_space_position
from .phenomena import (
    serialize_general_visibility_event,
    serialize_heliacal_phasis,
    serialize_local_crossings,
    serialize_lunar_eclipse_local,
    serialize_lunar_occultation,
    serialize_paran,
    serialize_planet_heliacal_event,
    serialize_solar_eclipse_local,
)
from .visibility import serialize_lunar_crescent_details, serialize_physical_visibility_event


def serialize_observer_site(site: ObserverSite) -> ObserverSiteResponse:
    return ObserverSiteResponse(site=asdict(site), eye_ellipsoidal_m=site.eye_ellipsoidal_m,
                                eye_orthometric_m=site.eye_orthometric_m)


def serialize_apparent_skyline(survey: RegisteredSkyline) -> LocalBoundaryInput:
    skyline = LocalSkylineInput(
        site=asdict(survey.site), resolution_deg=survey.resolution_deg,
        uncertainty_deg=survey.uncertainty_deg, profile_id=survey.profile_id,
        source_id=survey.source_id, source_receipt_sha256=survey.source_receipt_sha256,
        samples=[LocalSkylineSampleInput(azimuth_deg=az, altitude_deg=alt)
                 for az, alt in zip(survey.bearings, survey.heights, strict=True)],
    )
    return LocalBoundaryInput(kind="profile", angle_type="apparent", skyline=skyline)


def serialize_station_refraction(result: SkyRefraction) -> StationRefractionResponse:
    return StationRefractionResponse(
        **asdict(result), apparent_altitude_deg=result.altitude_deg if result.status == "applied" else None,
    )


def serialize_clearance(result: LocalClearance) -> LocalClearanceResponse:
    return LocalClearanceResponse(**asdict(result))


def serialize_local_rise_set(request: LocalCrossingsRequest, result: LocalRiseSet) -> LocalRiseSetResponse:
    return LocalRiseSetResponse(
        search=serialize_local_crossings(request, result.search), status=result.status,
        rise=asdict(result.rise) if result.rise else None,
        setting=asdict(result.setting) if result.setting else None,
    )


def serialize_observed_local_space(result: ObservedLocalSpace) -> ObservedLocalSpaceResponse:
    return ObservedLocalSpaceResponse(
        position=serialize_local_space_position(result.position) if result.position else None,
        observation=serialize_clearance(result.observation),
    )


def serialize_observed_parans(
    request: ObservedParansRequest, result: ObservedParans,
) -> ObservedParansResponse:
    return ObservedParansResponse(
        searches=tuple(serialize_local_crossings(r, s)
                       for r, s in zip(request.requests, result.searches, strict=True)),
        matches=tuple(serialize_paran(p) for p in result.matches), status=result.status,
    )


def serialize_observed_solar_day(
    request: LocalCrossingsRequest, result: ObservedSolarDay,
) -> ObservedSolarDayResponse:
    return ObservedSolarDayResponse(
        search=serialize_local_crossings(request, result.search), status=result.status,
        hours=ObservedHoursResponse(**asdict(result.hours)) if result.hours else None,
        conventional=serialize_daily_panchanga(result.conventional) if result.conventional else None,
    )


def serialize_contact_reports(
    request: LocalContactReportRequest, results: tuple[ContactReport, ...],
) -> LocalContactReportResponse:
    serialize_original = {
        "solar_eclipse": serialize_solar_eclipse_local,
        "lunar_eclipse": serialize_lunar_eclipse_local,
        "lunar_occultation": serialize_lunar_occultation,
        "lunar_star_occultation": serialize_lunar_occultation,
    }[request.source.type]
    return LocalContactReportResponse(
        request=request.observation, source=request.source, status="reported" if results else "no_event",
        reports=tuple(ContactReportResponse(
            original=serialize_original(report.original),
            observations=tuple(ContactObservationResponse(label=name, point=serialize_clearance(p))
                               for name, p in report.observations),
        ) for report in results),
    )


def serialize_observing_window(
    request: LocalObservingWindowRequest, result: ObservingWindow | None,
) -> LocalObservingWindowResponse:
    submitted = dict(source=request.source, requested_start_jd_ut1=request.observation.start_jd_ut1,
                     requested_end_jd_ut1=request.observation.end_jd_ut1)
    if result is None:
        return LocalObservingWindowResponse(
            **submitted, status="no_event", original=None, search=None, at_source_epochs=(),
            embedded_crescents=(),
        )
    serialize_original = {
        "crescent": serialize_lunar_crescent_details,
        "phasis": serialize_heliacal_phasis,
        "visibility_event": serialize_general_visibility_event,
        "planet_heliacal": serialize_planet_heliacal_event,
        "physical_visibility": serialize_physical_visibility_event,
    }[request.source.type]
    # General visibility and phasis use compact event payloads. Retain their
    # full crescent scores and epochs alongside those existing representations.
    original = result.original
    events = (original,)
    if isinstance(original, PhasisSearchResult):
        events = tuple(row.event for row in original.results if row.event is not None)
    embedded = tuple(serialize_lunar_crescent_details(event.lunar_crescent_details)
                     for event in events if isinstance(event, GeneralVisibilityEvent)
                     and event.lunar_crescent_details is not None)
    effective = result.search.request
    interval = request.observation.model_copy(update={
        "start_jd_ut1": effective.start_jd_ut1, "end_jd_ut1": effective.end_jd_ut1,
    })
    return LocalObservingWindowResponse(
        **submitted, status="reported", original=serialize_original(original), embedded_crescents=embedded,
        search=serialize_local_crossings(interval, result.search),
        at_source_epochs=tuple(serialize_clearance(point) for point in result.at_source_epochs),
    )
