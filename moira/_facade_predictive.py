"""
Internal predictive-method mixin for the public Moira facade.

The methods here are compatibility wrappers. Progression, transit, station,
return, syzygy, and planetary-hour computation remains owned by the underlying
engine modules.
"""

from __future__ import annotations

import sys
from datetime import datetime
from typing import Any, Sequence

from .constants import HouseSystem
from .orbits import ApsidalDirection, OrbitalCenter, OrbitalFrame
from .rectification import RectificationEvidence, RectificationObservation, rectification_evidence
from .transits import solar_return_at_ordinal
from .western_revolutions import AbuMasharAnnualRevolution, abu_mashar_annual_revolution


def _facade_module() -> Any:
    """Return the loaded public facade module for compatibility globals."""

    return sys.modules[f"{__package__}.facade"]


def _ut1_from_datetime(facade: Any, value: datetime) -> float:
    """Resolve one UTC-aware public datetime to the engine's UT1 scalar."""

    return facade.utc_to_ut1(facade.jd_from_datetime(value))


class PredictiveFacadeMixin:
    """RITE: The Time-Mapper — the layer that routes the public Moira surface
    to predictive techniques: secondary progressions, transit search, solar
    and lunar returns, station detection, syzygy, and planetary hours.

THEOREM: Mixin that provides predictive astrological technique wrappers
         for the public ``moira.facade.Moira`` class, delegating each
         time-directed technique to the authoritative owning module.

RITE OF PURPOSE:
    PredictiveFacadeMixin extracts all predictive-technique-facing public
    methods from the monolithic facade.py into a composable unit,
    preserving the legacy Moira surface while cleanly routing to the
    correct engine module without duplicating logic.

LAW OF OPERATION:
    Responsibilities:
        - Delegate progression, transit, return, station, syzygy, and
          planetary-hour computations to their owning modules.
    Non-responsibilities:
        - Does not compute planetary ephemerides, house cusps, or chart
          aspects directly.
        - Does not own kernel management or caching.
    Dependencies:
        - moira.facade (for internal cross-domain delegations)
        - moira.transits
        - moira.progressions
        - moira.planetary_hours
        - moira.constants.HouseSystem
    Structural invariants:
        - All methods delegate to facade-module callables.

Canon: Moira Sovereign Facade Architecture; moira.predictive and related
       time-direction engine modules.

[MACHINE_CONTRACT v1]
{
    "scope": "class",
    "id": "moira._facade_predictive.PredictiveFacadeMixin",
    "risk": "medium",
    "api": {"frozen": ["progression", "transits", "assess_transit_cardinal_ingress", "assess_transit_primary_syzygy", "eclipse_receipt_from_event", "jupiter_saturn_sequence_from_series", "solar_return", "solar_return_chart", "varshaphal", "varshaphal_chart", "build_varshaphal_chart", "mudda_dasha", "lunar_return", "station", "planetary_hours", "osculating_elements", "apsidal_passages", "orbit_class", "orbit_classes_at"], "internal": []},
    "state": {"mutable": false, "owners": []},
    "effects": {"signals_emitted": [], "io": [], "mutation": "none"},
    "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
    "failures": {"policy": "propagate"},
    "succession": {"stance": "mixin", "override_points": []},
    "agent": {"autofix": "disallowed", "requires_human_for": ["api_change"]}
}
[/MACHINE_CONTRACT]
    """

    def osculating_elements(
        self,
        body: str | int,
        jd_ut: float,
        *,
        center: OrbitalCenter,
        frame: OrbitalFrame,
    ):
        """Return strict osculating elements through this facade's reader."""

        facade = _facade_module()
        return facade.osculating_elements(
            body,
            jd_ut,
            center=center,
            frame=frame,
            reader=self._reader,
        )

    def apsidal_passages(
        self,
        body: str | int,
        jd_ut: float,
        *,
        center: OrbitalCenter,
        direction: ApsidalDirection,
        max_days: float | None = None,
    ):
        """Return strict apsidal passages through this facade's reader."""

        facade = _facade_module()
        return facade.apsidal_passages(
            body,
            jd_ut,
            center=center,
            direction=direction,
            max_days=max_days,
            reader=self._reader,
        )

    def orbit_class(
        self,
        body: str | int,
        jd_ut: float,
    ):
        """Return strict SBDB osculating asteroid classification through this facade's reader."""

        facade = _facade_module()
        return facade.orbit_class(
            body,
            jd_ut,
            reader=self._reader,
        )

    def orbit_classes_at(
        self,
        bodies: Sequence[str | int],
        jd_ut: float,
    ):
        """Return batch SBDB osculating asteroid classifications through this facade's reader."""

        facade = _facade_module()
        return facade.orbit_classes_at(
            bodies,
            jd_ut,
            reader=self._reader,
        )

    def progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Secondary Progressed chart."""
        facade = _facade_module()
        return facade.secondary_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def solar_arc_directions(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Solar Arc directed chart."""
        facade = _facade_module()
        return facade.solar_arc(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def solar_arc_directions_ra(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Solar Arc directed chart measured in right ascension."""
        facade = _facade_module()
        return facade.solar_arc_right_ascension(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def naibod_in_longitude(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Naibod directions in ecliptic longitude."""
        facade = _facade_module()
        return facade.naibod_longitude(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def naibod_in_right_ascension(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Naibod directions in right ascension."""
        facade = _facade_module()
        return facade.naibod_right_ascension(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def tertiary_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Tertiary Progressed chart."""
        facade = _facade_module()
        return facade.tertiary_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def tertiary_ii_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Tertiary II / Klaus Wessel progression."""
        facade = _facade_module()
        return facade.tertiary_ii_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Secondary Progressed chart."""
        facade = _facade_module()
        return facade.converse_secondary_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_solar_arc(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Solar Arc directed chart."""
        facade = _facade_module()
        return facade.converse_solar_arc(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_solar_arc_ra(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Solar Arc directed chart measured in right ascension."""
        facade = _facade_module()
        return facade.converse_solar_arc_right_ascension(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_tertiary_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Tertiary Progressed chart."""
        facade = _facade_module()
        return facade.converse_tertiary_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_tertiary_ii_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Tertiary II / Klaus Wessel progression."""
        facade = _facade_module()
        return facade.converse_tertiary_ii_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def minor_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Minor Progressed chart."""
        facade = _facade_module()
        return facade.minor_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_naibod_in_longitude(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Naibod directions in ecliptic longitude."""
        facade = _facade_module()
        return facade.converse_naibod_longitude(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_naibod_in_right_ascension(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Naibod directions in right ascension."""
        facade = _facade_module()
        return facade.converse_naibod_right_ascension(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_minor_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Minor Progressed chart."""
        facade = _facade_module()
        return facade.converse_minor_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def duodenary_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Duodenary progression."""
        facade = _facade_module()
        return facade.duodenary_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_duodenary_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Duodenary progression."""
        facade = _facade_module()
        return facade.converse_duodenary_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def quotidian_solar_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Quotidian solar progression."""
        facade = _facade_module()
        return facade.quotidian_solar_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_quotidian_solar_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Quotidian solar progression."""
        facade = _facade_module()
        return facade.converse_quotidian_solar_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def quotidian_lunar_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Quotidian lunar progression."""
        facade = _facade_module()
        return facade.quotidian_lunar_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_quotidian_lunar_progression(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        bodies: list[str] | None = None,
    ):
        """Converse Quotidian lunar progression."""
        facade = _facade_module()
        return facade.converse_quotidian_lunar_progression(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            bodies=bodies,
            reader=self._reader,
        )

    def planetary_arc_directions(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        arc_body: str,
        bodies: list[str] | None = None,
    ):
        """Planetary Arc directed chart."""
        facade = _facade_module()
        return facade.planetary_arc(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            arc_body=arc_body,
            bodies=bodies,
            reader=self._reader,
        )

    def converse_planetary_arc_directions(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        arc_body: str,
        bodies: list[str] | None = None,
    ):
        """Converse Planetary Arc directed chart."""
        facade = _facade_module()
        return facade.converse_planetary_arc(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            arc_body=arc_body,
            bodies=bodies,
            reader=self._reader,
        )

    def ascendant_arc_directions(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        latitude: float,
        longitude: float,
        bodies: list[str] | None = None,
    ):
        """Ascendant Arc directed chart."""
        facade = _facade_module()
        return facade.ascendant_arc(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            latitude,
            longitude,
            bodies=bodies,
            reader=self._reader,
        )

    def daily_house_frame(
        self,
        natal_dt: datetime,
        target_dt: datetime,
        latitude: float,
        longitude: float,
        system: str = HouseSystem.PLACIDUS,
    ):
        """Daily Houses progressed house frame."""
        facade = _facade_module()
        return facade.daily_houses(
            _ut1_from_datetime(facade, natal_dt),
            target_dt,
            latitude,
            longitude,
            system=system,
        )

    def transits(
        self,
        body: str,
        target_lon: float,
        jd_start: float,
        jd_end: float,
        search_motion: str = "forward",
    ):
        """Find all transits of a body to a given longitude."""
        return _facade_module().find_transits(
            body, target_lon, jd_start, jd_end, reader=self._reader, search_motion=search_motion
        )

    def aspect_transits(
        self,
        body: str,
        target: str | float,
        angle: float,
        orb: float,
        jd_start: float,
        jd_end: float,
        search_motion: str = "forward",
    ):
        """Find all transits of a body forming an aspect to a target (body or fixed longitude)."""
        return _facade_module().find_aspect_transits(
            body, target, angle, orb, jd_start, jd_end, reader=self._reader, search_motion=search_motion
        )

    def natal_aspect_transits(
        self,
        body: str,
        natal_longitudes,
        aspect_angles,
        jd_start: float,
        jd_end: float,
        aspect_orbs=None,
        search_motion: str = "forward",
    ):
        """Find aspect hits of one moving body against many frozen natal longitudes.

        ``natal_longitudes`` are ecliptic longitudes (degrees) that stay fixed
        for the whole search. ``aspect_angles`` and ``aspect_orbs`` are
        parallel sequences; when ``aspect_orbs`` is None every angle uses an
        orb of zero. Every longitude is searched against every angle.
        """
        angles = tuple(float(angle) for angle in aspect_angles)
        if aspect_orbs is None:
            orbs = tuple(0.0 for _ in angles)
        else:
            orbs = tuple(float(orb) for orb in aspect_orbs)
        if len(orbs) != len(angles):
            raise ValueError("aspect_orbs must match aspect_angles")
        specs = [
            (float(longitude), angle, orb)
            for longitude in natal_longitudes
            for angle, orb in zip(angles, orbs, strict=True)
        ]
        return _facade_module().find_aspect_transits_to_longitudes(
            body, specs, jd_start, jd_end, reader=self._reader, search_motion=search_motion
        )

    def declination_transits(
        self,
        body: str,
        target: str | float,
        jd_start: float,
        jd_end: float,
        is_contra_parallel: bool = False,
        search_motion: str = "forward",
    ):
        """Find all transits of a body forming a declination aspect (parallel or contra-parallel)."""
        return _facade_module().find_declination_transits(
            body, target, jd_start, jd_end, is_contra_parallel=is_contra_parallel, reader=self._reader, search_motion=search_motion
        )

    def out_of_bounds(
        self,
        body: str,
        jd_start: float,
        jd_end: float,
        *,
        policy=None,
    ):
        """Find every out-of-bounds declination excursion of a body in a range.

        A body is out of bounds when the magnitude of its geocentric apparent
        declination exceeds the true obliquity of date. Both terms move, so
        entries and returns are solved as roots of ``|delta(t)| - epsilon(t)``,
        and the extremal declination inside each excursion is solved as a root
        of the declination rate rather than read off a grid.

        Every crossing carries its declination rate, the rate of the bound
        function, and the tolerance the solver achieved, because a grazing
        crossing is genuinely ill-conditioned and an instant cannot be judged
        without them. Planets, asteroids and comets are all admitted, and the
        scan cadence is derived from the body's own measured motion rather
        than from a per-body table.

        Raises:
            OutOfBoundsUnavailableError: If the body cannot be resolved, or if
                its ephemeris does not cover the requested range. An uncovered
                range never degrades to an empty excursion list.
        """
        return _facade_module().find_out_of_bounds(
            body, jd_start, jd_end, reader=self._reader, policy=policy
        )

    def ingresses(self, body: str, jd_start: float, jd_end: float):
        """Find all sign ingresses for a body in a date range."""
        return _facade_module().find_ingresses(
            body, jd_start, jd_end, reader=self._reader
        )

    def assess_transit_cardinal_ingress(self, event):
        """Revalidate one transit ingress as neutral Mundane event evidence."""

        return _facade_module().assess_transit_cardinal_ingress(
            event,
            reader=self._reader,
        )

    def assess_transit_primary_syzygy(self, anchor_event, *, policy=None):
        """Solve and bind the primary syzygy preceding one ingress receipt."""

        return _facade_module().assess_transit_primary_syzygy(
            anchor_event,
            reader=self._reader,
            policy=policy,
        )

    def eclipse_receipt_from_event(self, event, *, eclipse_id):
        """Revalidate one eclipse event with an explicit public identity."""

        return _facade_module().eclipse_receipt_from_event(
            event,
            eclipse_id=eclipse_id,
            reader=self._reader,
        )

    def jupiter_saturn_sequence_from_series(self, series):
        """Revalidate one Jupiter-Saturn series as neutral event receipts."""

        return _facade_module().jupiter_saturn_sequence_from_series(
            series,
            reader=self._reader,
        )

    def next_ingress(
        self, body: str, jd_start: float, max_days: float | None = None
    ):
        """Find the next sign ingress of *body* after jd_start."""
        return _facade_module().next_ingress(
            body, jd_start, reader=self._reader, max_days=max_days
        )

    def next_ingress_into(
        self, body: str, sign: str, jd_start: float, max_days: float | None = None
    ):
        """Find the next time *body* enters a specific zodiac *sign*."""
        return _facade_module().next_ingress_into(
            body, sign, jd_start, reader=self._reader, max_days=max_days
        )

    def rectification_evidence(
        self,
        birth_start: datetime,
        birth_end: datetime,
        latitude: float,
        longitude: float,
        observations: Sequence[RectificationObservation],
        *,
        step_seconds: int,
    ) -> RectificationEvidence:
        """Compare candidate births against supplied observations with the bound reader."""
        return rectification_evidence(
            birth_start, birth_end, latitude, longitude, observations,
            step_seconds=step_seconds, reader=self._reader,
        )

    def solar_return(self, natal_sun_lon: float, year: int) -> float:
        """Find the exact Julian Day of the Solar Return for a given year."""
        return _facade_module().solar_return(
            natal_sun_lon, year, reader=self._reader
        )

    def solar_return_at_ordinal(self, birth_jd_ut1: float, ordinal: int) -> float:
        """Find a tropical solar return by its cycle number from birth."""
        return solar_return_at_ordinal(birth_jd_ut1, ordinal, reader=self._reader)

    def abu_mashar_annual_revolution(
        self, birth_jd_ut1: float, ordinal: int, latitude: float, longitude: float,
    ) -> AbuMasharAnnualRevolution:
        """Compute the birthplace reconstruction from the Almagest table model."""
        return abu_mashar_annual_revolution(birth_jd_ut1, ordinal, latitude, longitude)

    def solar_return_chart(
        self,
        natal_sun_lon: float,
        year: int,
        latitude: float,
        longitude: float,
        system: str | None = None,
        bodies: list[str] | None = None,
        house_policy: Any | None = None,
        return_policy: Any | None = None,
    ):
        """Construct the chart for the exact Solar Return at a geographic site."""
        facade = _facade_module()
        house_system = HouseSystem.PLACIDUS if system is None else system
        return facade.solar_return_chart(
            natal_sun_lon,
            year,
            latitude,
            longitude,
            house_system=house_system,
            bodies=bodies,
            reader=self._reader,
            return_policy=return_policy,
            house_policy=house_policy,
        )

    def tithi_pravesha(
        self, natal_dt, return_year, latitude, longitude, *, timezone, profile,
        ayanamsa_system="True Pushya", house_system=HouseSystem.PLACIDUS,
    ):
        """Search Rao's matching lunations and materialize a uniquely owned return chart."""
        from .vedic_returns import tithi_pravesha

        return tithi_pravesha(
            natal_dt, return_year, latitude, longitude, timezone=timezone, profile=profile,
            ayanamsa_system=ayanamsa_system, house_system=house_system, reader=self._reader,
        )

    def monthly_tajika(
        self, birth_jd_ut1, return_year, month, latitude, longitude, *, timezone="UTC",
        ayanamsa_system="Lahiri", house_system=HouseSystem.PLACIDUS,
    ):
        """Solve the selected monthly solar return from the sidereal Varshaphal anchor."""
        from .vedic_returns import monthly_tajika

        return monthly_tajika(
            birth_jd_ut1, return_year, month, latitude, longitude, timezone=timezone,
            ayanamsa_system=ayanamsa_system, house_system=house_system, reader=self._reader,
        )

    def sixty_hour_tajika(
        self, birth_jd_ut1, return_year, month, period, latitude, longitude, *, timezone="UTC",
        ayanamsa_system="Lahiri", house_system=HouseSystem.PLACIDUS,
    ):
        """Cast the opening chart of a selected period in Rao's solar month."""
        from .vedic_returns import sixty_hour_tajika

        return sixty_hour_tajika(
            birth_jd_ut1, return_year, month, period, latitude, longitude, timezone=timezone,
            ayanamsa_system=ayanamsa_system, house_system=house_system, reader=self._reader,
        )

    def varshaphal(
        self,
        birth_jd: float,
        year: int,
        ayanamsa_system: str | None = None,
    ) -> float:
        """Find the exact sidereal solar return JD for a Varshaphal year."""
        facade = _facade_module()
        system = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        return facade.varshaphal(
            birth_jd,
            year,
            ayanamsa_system=system,
            reader=self._reader,
        )

    def varshaphal_chart(
        self,
        birth_jd: float,
        year: int,
        latitude: float,
        longitude: float,
        ayanamsa_system: str | None = None,
        system: str | None = None,
        bodies: list[str] | None = None,
        house_policy: Any | None = None,
        return_policy: Any | None = None,
    ):
        """Construct the chart for the exact sidereal solar return at a site."""
        facade = _facade_module()
        ayanamsa = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        house_system = HouseSystem.PLACIDUS if system is None else system
        return facade.varshaphal_chart(
            birth_jd,
            year,
            latitude,
            longitude,
            ayanamsa_system=ayanamsa,
            house_system=house_system,
            bodies=bodies,
            reader=self._reader,
            return_policy=return_policy,
            house_policy=house_policy,
        )

    def build_varshaphal_chart(
        self,
        birth_jd: float,
        natal_latitude: float,
        natal_longitude: float,
        year: int,
        latitude: float,
        longitude: float,
        ayanamsa_system: str | None = None,
        system: str | None = None,
        bodies: list[str] | None = None,
        house_policy: Any | None = None,
        return_policy: Any | None = None,
    ):
        """Build a structured Varshaphal doctrine vessel with Muntha and Sahams."""
        facade = _facade_module()
        ayanamsa = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        house_system = HouseSystem.PLACIDUS if system is None else system
        return facade.build_varshaphal_chart(
            birth_jd,
            natal_latitude,
            natal_longitude,
            year,
            latitude,
            longitude,
            ayanamsa_system=ayanamsa,
            house_system=house_system,
            bodies=bodies,
            reader=self._reader,
            return_policy=return_policy,
            house_policy=house_policy,
        )

    def mudda_dasha(
        self,
        birth_jd: float,
        year: int,
        ayanamsa_system: str | None = None,
        school: str = "gauri",
        return_policy: Any | None = None,
    ):
        """Build the annual mudda dasha schedule from the natal lunar asterism."""
        facade = _facade_module()
        ayanamsa = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        return facade.mudda_dasha(
            birth_jd,
            year,
            ayanamsa_system=ayanamsa,
            school=school,
            reader=self._reader,
            return_policy=return_policy,
        )

    def lunar_return(self, natal_moon_lon: float, jd_start: float) -> float:
        """Find the next Lunar Return after jd_start."""
        return _facade_module().lunar_return(
            natal_moon_lon, jd_start, reader=self._reader
        )

    def planet_return(
        self,
        body: str,
        natal_lon: float,
        jd_start: float,
        direction: str = "direct",
        *,
        max_days: float | None = None,
    ) -> float:
        """Find the next longitude return of any admitted physical body."""
        facade = _facade_module()
        policy = None
        if max_days is not None:
            policy = facade.TransitComputationPolicy(
                returns=facade.ReturnSearchPolicy(default_max_days=max_days)
            )
        return facade.planet_return(
            body,
            natal_lon,
            jd_start,
            direction=direction,
            reader=self._reader,
            policy=policy,
        )

    def relocated_solar_return(
        self,
        natal_sun_longitude: float,
        year: int,
        source_latitude: float,
        source_longitude: float,
        relocated_latitude: float,
        relocated_longitude: float,
        **kwargs,
    ):
        """Cast one exact solar return at source and relocated house frames."""
        return _facade_module().relocated_solar_return(
            natal_sun_longitude,
            year,
            source_latitude,
            source_longitude,
            relocated_latitude,
            relocated_longitude,
            reader=self._reader,
            **kwargs,
        )

    def relocated_lunar_return(
        self,
        natal_moon_longitude: float,
        jd_start: float,
        source_latitude: float,
        source_longitude: float,
        relocated_latitude: float,
        relocated_longitude: float,
        **kwargs,
    ):
        """Cast the next lunar return at source and relocated house frames."""
        return _facade_module().relocated_lunar_return(
            natal_moon_longitude,
            jd_start,
            source_latitude,
            source_longitude,
            relocated_latitude,
            relocated_longitude,
            reader=self._reader,
            **kwargs,
        )

    def relocated_planetary_return(
        self,
        body: str,
        natal_longitude: float,
        jd_start: float,
        source_latitude: float,
        source_longitude: float,
        relocated_latitude: float,
        relocated_longitude: float,
        **kwargs,
    ):
        """Cast an admitted planetary return at source and relocated frames."""
        return _facade_module().relocated_planetary_return(
            body,
            natal_longitude,
            jd_start,
            source_latitude,
            source_longitude,
            relocated_latitude,
            relocated_longitude,
            reader=self._reader,
            **kwargs,
        )

    def syzygy(self, jd: float) -> tuple[float, str]:
        """Find the prenatal syzygy."""
        return _facade_module().prenatal_syzygy(jd, reader=self._reader)

    def stations(self, body: str, jd_start: float, jd_end: float):
        """Find all retrograde and direct stations for a body in a date range."""
        return _facade_module().find_stations(
            body, jd_start, jd_end, reader=self._reader
        )

    def retrograde_periods(self, body: str, jd_start: float, jd_end: float):
        """Return retrograde intervals for a body."""
        return _facade_module().retrograde_periods(
            body, jd_start, jd_end, reader=self._reader
        )

    def planetary_hours(
        self,
        dt: datetime,
        latitude: float,
        longitude: float,
    ):
        """Calculate planetary hours for a date and location."""
        facade = _facade_module()
        from .planetary_hours import _planetary_hours_from_utc

        return _planetary_hours_from_utc(
            facade.jd_from_datetime(dt),
            latitude,
            longitude,
            reader=self._reader,
        )

    def batch_charts(self, requests):
        """Build many Chart vessels from explicit chart batch requests."""
        facade = _facade_module()
        return facade.batch_charts(requests, reader=self._reader)

    def batch_transits(self, requests):
        """Run many transit searches while preserving request order."""
        return _facade_module().batch_transits(requests, reader=self._reader)

    def batch_events(self, requests):
        """Run many predictive event searches across the public event family."""
        return _facade_module().batch_events(requests, reader=self._reader)

    def batch_returns(self, requests):
        """Run many scalar return searches across the public return family."""
        return _facade_module().batch_returns(requests, reader=self._reader)

    def batch_progressions(
        self,
        requests,
    ):
        """Run many progression requests across the public progression family."""
        return _facade_module().batch_progressions(requests, reader=self._reader)
