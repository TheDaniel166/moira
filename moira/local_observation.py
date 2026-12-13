"""Optional local observing companions. Conventional results keep their own rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .local_crossings import (
    LocalClearance, LocalContact, LocalCrossingRequest, LocalCrossingResult,
    find_local_crossings, local_clearance_at,
)
from .local_space import LocalSpacePosition
from .spk_reader import KernelReader

if TYPE_CHECKING:
    from .daily_panchanga import DailyPanchangaResult
    from .parans import Paran
    from .planetary_hours import PlanetaryHoursDay


@dataclass(frozen=True, slots=True)
class LocalRiseSet:
    """All crossings plus the uniquely owned rise or set when one exists."""

    search: LocalCrossingResult
    rise: LocalContact | None
    setting: LocalContact | None
    status: str


def local_rise_set(request: LocalCrossingRequest, *, reader: KernelReader | None = None) -> LocalRiseSet:
    """Select each direction only if unique. Touches never count as rises."""
    result = find_local_crossings(request, reader=reader)
    if result.unresolved:
        return LocalRiseSet(result, None, None, "unresolved")
    entries = [c for c in result.contacts if c.kind == "entry"]
    exits = [c for c in result.contacts if c.kind == "exit"]
    if len(entries) > 1 or len(exits) > 1:
        status = "ambiguous"
    elif not entries or not exits:
        status = "partial" if entries or exits else "no_crossing"
    else:
        status = "unique"
    return LocalRiseSet(result, entries[0] if len(entries) == 1 else None,
                        exits[0] if len(exits) == 1 else None, status)


@dataclass(frozen=True, slots=True)
class ObservedLocalSpace:
    """Airless Local Space position and a separate, possibly optical comparison."""

    position: LocalSpacePosition | None
    observation: LocalClearance


def observed_local_space(request: LocalCrossingRequest, jd_ut1: float, *,
                         reader: KernelReader | None = None) -> ObservedLocalSpace:
    """Keep is_above tied to geometric zero and report the skyline separately."""
    point = local_clearance_at(request, jd_ut1, reader=reader)
    position = None
    if point.azimuth_deg is not None and point.geometric_altitude_deg is not None:
        position = LocalSpacePosition(request.body, point.azimuth_deg, point.geometric_altitude_deg,
                                      point.geometric_altitude_deg >= 0)
    return ObservedLocalSpace(position, point)


@dataclass(frozen=True, slots=True)
class ContactReport:
    """Local directions at unchanged source epochs in their original order."""

    original: object
    request: LocalCrossingRequest
    observations: tuple[tuple[str, LocalClearance], ...]


def _check_location(site, latitude, longitude):
    if site.latitude_deg != latitude or (site.longitude_deg - longitude) % 360 != 0:
        raise ValueError("source and observation sites differ")


def local_contact_report(request: LocalCrossingRequest, original, *,
                         reader: KernelReader | None = None) -> ContactReport:
    """Annotate one eclipse or occultation without searching for new contacts.

    The nominal occultation record carries no site. The caller must reuse the
    original observing station and choose either the target or the Moon.
    """
    from .eclipse import LunarEclipseLocalCircumstances, SolarEclipseLocalCircumstances
    from .occultations import LunarOccultation

    if isinstance(original, (SolarEclipseLocalCircumstances, LunarEclipseLocalCircumstances)):
        _check_location(request.site, original.latitude, original.longitude)
        if original.elevation_m != request.site.eye_ellipsoidal_m:
            raise ValueError("source eclipse and station heights differ")
        if isinstance(original, SolarEclipseLocalCircumstances):
            bodies = ("Sun", "Moon")
            epochs = [("greatest", original.event.jd_ut)]
        else:
            bodies = ("Moon",)
            epochs = [(name, contact.jd_ut) for name in ("p1", "u1", "u2", "greatest", "u3", "u4", "p4")
                      if (contact := getattr(original, name)) is not None]
    elif isinstance(original, LunarOccultation):
        bodies = ("Moon", original.target)
        epochs = [("ingress", original.jd_ingress), ("mid", original.jd_mid),
                  ("egress", original.jd_egress)]
    else:
        raise TypeError("expected local eclipse circumstances or a lunar occultation")
    if request.body not in bodies:
        raise ValueError("body does not participate in source event")
    observations = tuple((name, local_clearance_at(request, jd, reader=reader))
                         for name, jd in epochs if jd is not None)
    return ContactReport(original, request, observations)


@dataclass(frozen=True, slots=True)
class ObservingWindow:
    """Line-of-sight windows and source epochs, without a detectability claim."""

    original: object
    search: LocalCrossingResult
    at_source_epochs: tuple[LocalClearance, ...]


def local_observing_window(request: LocalCrossingRequest, original, *,
                           reader: KernelReader | None = None) -> ObservingWindow:
    """Evaluate a caller-selected interval alongside a visibility product.

    Phasis occurrences outside the selected window remain in the original.
    A crescent window is clipped to the source's sunset and moonset pair.
    Its best time, score and visibility class remain owned by the source.
    """
    from dataclasses import replace
    from .heliacal import (
        GeneralVisibilityEvent, LunarCrescentDetails, PhasisSearchResult,
        PhysicalVisibilityEventResult, PlanetHeliacalEvent,
    )

    details = None
    if isinstance(original, LunarCrescentDetails):
        body = "Moon"
        details = original
        epochs = [details.best_time_jd_ut]
    elif isinstance(original, PhasisSearchResult):
        _check_location(request.site, original.lat, original.lon)
        body = original.body
        epochs = [row.event.jd_ut for row in original.results if row.event is not None]
    elif isinstance(original, PhysicalVisibilityEventResult):
        _check_location(request.site, original.latitude_deg, original.longitude_deg)
        body = original.body
        epochs = [original.event_jd_ut, original.peak_margin_jd_ut, original.assessment_jd_ut]
    elif isinstance(original, (GeneralVisibilityEvent, PlanetHeliacalEvent)):
        body = original.body
        epochs = [original.jd_ut]
        if isinstance(original, GeneralVisibilityEvent):
            details = original.lunar_crescent_details
    else:
        raise TypeError("expected heliacal, phasis or crescent result")
    if body.casefold() != request.body.casefold():
        raise ValueError("body and observation target differ")
    if details is not None:
        left, right = sorted((details.sunset_jd_ut, details.moonset_jd_ut))
        request = replace(request, start_jd_ut1=max(left, request.start_jd_ut1),
                          end_jd_ut1=min(right, request.end_jd_ut1))
    relevant = sorted({t for t in epochs if t is not None and request.start_jd_ut1 <= t < request.end_jd_ut1})
    points = tuple(local_clearance_at(request, t, reader=reader) for t in relevant)
    return ObservingWindow(original, find_local_crossings(request, reader=reader), points)


@dataclass(frozen=True, slots=True)
class ObservedParans:
    """Pairs matched using local horizon contacts and conventional meridians."""

    searches: tuple[LocalCrossingResult, ...]
    matches: tuple[Paran, ...]
    status: str


def observed_parans(requests: tuple[LocalCrossingRequest, ...], *, orb_minutes: float = 4.0,
                    reader: KernelReader | None = None) -> ObservedParans:
    """Match every owned entry/exit, excluding touches and unowned events."""
    from .observer import _finite
    from .parans import ParanCrossing, ParanPolicy, _match_parans_from_crossings
    from .rise_set import get_transit
    from .spk_reader import get_active_reader, use_reader_override

    _finite("orb_minutes", orb_minutes)
    if orb_minutes < 0 or len(requests) < 2:
        raise ValueError("require at least two targets and a nonnegative orb")
    ref = requests[0]
    site, start, end = ref.site, ref.start_jd_ut1, ref.end_jd_ut1
    if end - start != 1 or any(
        (r.start_jd_ut1, r.end_jd_ut1, r.site, r.horizon, r.atmosphere)
        != (start, end, site, ref.horizon, ref.atmosphere) for r in requests
    ):
        raise ValueError("parans require a shared one-day window, site, horizon and weather")
    if len({r.body.casefold() for r in requests}) != len(requests):
        raise ValueError("paran bodies must be distinct")
    searches = tuple(find_local_crossings(r, reader=reader) for r in requests)
    if any(s.unresolved for s in searches):
        return ObservedParans(searches, (), "unresolved")
    inventory = {}
    with use_reader_override(reader if reader is not None else get_active_reader()):
        for search in searches:
            r = search.request
            events = [
                ParanCrossing(r.body, "Rising" if c.kind == "entry" else "Setting", c.point.jd_ut1,
                              "find_local_crossings", c.point.boundary_deg if r.criterion == "center" else None)
                for c in search.contacts if c.kind != "touch"
            ]
            for circle, upper in (("Culminating", True), ("AntiCulminating", False)):
                try:
                    t = get_transit(r.body, start, site.latitude_deg, site.longitude_deg,
                                    upper=upper, star_product=r.star_product)
                except RuntimeError as exc:
                    if str(exc) != "no meridian transit bracket found in the 24-hour window":
                        raise
                    continue
                if t is not None and start <= t < end:
                    events.append(ParanCrossing(r.body, circle, t, "get_transit"))
            inventory[r.body] = events
    pairs = _match_parans_from_crossings(list(inventory), inventory, orb_minutes, ParanPolicy())
    return ObservedParans(searches, tuple(pairs), "resolved")


@dataclass(frozen=True, slots=True)
class ObservedSolarDay:
    """Explicit observation-day comparison, preserving any supplied calendar."""

    search: LocalCrossingResult
    status: str
    hours: PlanetaryHoursDay | None
    conventional: DailyPanchangaResult | None


def observed_solar_day(request: LocalCrossingRequest, *, conventional: DailyPanchangaResult | None = None,
                       reader: KernelReader | None = None) -> ObservedSolarDay:
    """Require one entry per UT1 day and one exit between the two entries."""
    from ._local_solar_day import LocalSolarDay, _local_weekday_at_sunrise
    from .daily_panchanga import DailyPanchangaResult
    from .planetary_hours import _planetary_hours_for_solar_day

    if request.body != "Sun" or request.end_jd_ut1 - request.start_jd_ut1 != 2:
        raise ValueError("provide two consecutive UT1 days for the Sun")
    site = request.site
    split = request.start_jd_ut1 + 1
    if conventional is not None:
        if not isinstance(conventional, DailyPanchangaResult):
            raise TypeError("expected DailyPanchangaResult")
        _check_location(site, conventional.latitude, conventional.longitude)
        if conventional.sunrise and not request.start_jd_ut1 <= conventional.sunrise.jd_ut1 < split:
            raise ValueError("calendar sunrise outside the first day")
    result = find_local_crossings(request, reader=reader)
    if result.unresolved:
        return ObservedSolarDay(result, "unresolved", None, conventional)
    entries = [c.point.jd_ut1 for c in result.contacts if c.kind == "entry"]
    first = [t for t in entries if t < split]
    second = [t for t in entries if t >= split]
    if max(len(first), len(second)) > 1:
        return ObservedSolarDay(result, "ambiguous", None, conventional)
    if not first or not second:
        return ObservedSolarDay(result, "missing_entry", None, conventional)
    exits = [c.point.jd_ut1 for c in result.contacts
             if c.kind == "exit" and first[0] < c.point.jd_ut1 < second[0]]
    if len(exits) != 1:
        return ObservedSolarDay(result, "ambiguous" if exits else "missing_exit", None, conventional)
    day = LocalSolarDay(first[0], site.latitude_deg, site.longitude_deg, first[0], exits[0], second[0],
                        _local_weekday_at_sunrise(first[0], site.longitude_deg))
    return ObservedSolarDay(result, "resolved", _planetary_hours_for_solar_day(day), conventional)
