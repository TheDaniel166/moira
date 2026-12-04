"""
Internal classical-method mixin for the public Moira facade.

These are compatibility wrappers for classical and Hermetic astrology surfaces. The
underlying computations remain owned by their domain modules.
"""

from __future__ import annotations

import importlib
import sys
from datetime import date, datetime
from fractions import Fraction
from typing import Any, Iterable, Mapping

from .chart import ChartContext
from .dasha import VimshottariNakshatraTimeResult, vimshottari_by_nakshatra_time
from .houses import HouseCusps
from .huber import CYCLE_YEARS, AgePointPosition
from .huber_charts import HuberChart
from .huber_clicks import HuberClickHoroscope, HuberClickMode
from .huber_family import HuberFamilyModel
from .huber_integration import HuberIntegrationChart
from .huber_dynamics import HuberDynamicCounting, HuberDynamicQuadrants, HuberPartnerDynamicQuadrants
from .huber_local import HuberLocalAgePoint, HuberLocalHoroscope
from .huber_rays import HuberSevenRays
from .lifeclock import LifeClockResult
from .uranian_chart_profiles import (
    UranianBirthChart, UranianComparisonProfile, UranianComparisonRadix, UranianDifferentiatedChartProfile,
)
from .uranian_declination import (
    UranianDeclinationArcSolutions, UranianDeclinationFactor, UranianSolarArcDeclinationProfile,
)
from .uranian_declination_pictures import (
    UranianDeclinationEquation, UranianDeclinationPictureProfile, UranianDeclinationValue,
)
from .uranian_earth_year import UranianEarthYearActivation, UranianEarthYearLocalReturns
from .uranian_equations import UranianEquationSearch, UranianLongitudeEquation, UranianLongitudeEquationResult
from .uranian_houses import UranianHouseProfile
from .uranian_lunar import UranianDailyLunarChart, UranianLunationProfection, UranianSynodicLunation
from .uranian_progressive_year import UranianProgressiveYearChart
from .uranian_rectification import (
    UranianRectificationEquation, UranianRectificationResult,
    UranianRectificationSolarEstimate, UranianRectificationSolarWitness,
)
from .uranian_pictures import (
    UranianAxisTerm, UranianDiscoveredAxis, UranianFactor, UranianPictureProfile, UranianSensitivePoint,
    UranianSumDifferencePoint, UranianSumDifferenceProfile, _SumDifferenceReference,
)
from .uranian_timing import (
    UranianActivationSearch, UranianEarthYearChart, UranianForecastProfile, UranianPersonalDailyHoroscope,
)

_nine_parts = importlib.import_module("moira.nine_parts")


def _facade_module() -> Any:
    """Return the loaded public facade module for compatibility globals."""

    return sys.modules[f"{__package__}.facade"]


def _lots_house_frame(houses):
    """Describe the house system behind ``houses`` for lots receipts.

    Returns None for a cusp carrier that does not name its system: the frame
    is then unknown rather than guessed.
    """

    from .lots import LotsHouseFrame

    if getattr(houses, "system", None) is None:
        return None
    effective = getattr(houses, "effective_system", "") or houses.system
    return LotsHouseFrame(
        system=houses.system,
        effective_system=effective,
        fallback=bool(getattr(houses, "fallback", False)),
        fallback_reason=getattr(houses, "fallback_reason", None),
    )


class ClassicalFacadeMixin:
    """RITE: The Tradition-Keeper — the layer that routes the public Moira
    surface to classical and Hermetic astrological techniques: Hermetic Lots,
    essential dignities, Church of Light Astrodynes, midpoints, harmonics,
    profections, and time-lord systems.

THEOREM: Mixin that provides classical astrological technique wrappers
         for the public ``moira.facade.Moira`` class, delegating each
         computation to the authoritative owning module.

RITE OF PURPOSE:
    ClassicalFacadeMixin extracts all classical-technique-facing public
    methods from the monolithic facade.py into a coherent composable
    unit, preserving the legacy Moira surface while routing to the
    correct engine module without duplicating logic.

LAW OF OPERATION:
    Responsibilities:
        - Delegate lots, dignities, unified Hellenistic profiles, Astrodynes,
          midpoints, harmonics, profections, time-lord computations, and
          admitted raw truth helpers to their owning modules.
    Non-responsibilities:
        - Does not implement any astrological calculation itself.
        - Does not own kernel lifecycle or reader management.
    Dependencies:
        - moira.facade (resolved at runtime via sys.modules)
    Structural invariants:
        - All methods delegate to facade-module callables.

Canon: Moira Sovereign Facade Architecture; Hellenistic and medieval
       classical technique modules.

[MACHINE_CONTRACT v1]
{
    "scope": "class",
    "id": "moira._facade_classical.ClassicalFacadeMixin",
    "risk": "medium",
    "api": {"frozen": ["lots", "evaluate_lots", "hellenistic_chart_profile", "horary_evidence_at", "dignities", "solar_proximity_truth", "planetary_solar_phase_truth", "besieging_truth", "mutual_receptions", "astrodynes", "astrodynes_from_geometry", "normal_progressed_astrodynes", "practical_progressed_astrodynes", "progressed_astrodynes_geometry", "progressed_astrodynes_chart", "progressed_astrodyne_dated_aspect", "progressed_astrodyne_major_relation", "progressed_astrodyne_accessory_relation", "progressed_astrodyne_reenforcement", "progressed_astrodyne_total_influence", "progressed_astrodyne_compound_total_influence", "midpoints", "midpoints_to_point", "uranian_picture_profile", "uranian_discover_axes", "uranian_house_profile", "uranian_earth_year_chart", "uranian_progressive_year_horoscope", "uranian_synodic_lunation", "uranian_lunation_profection", "uranian_daily_lunar_chart", "uranian_birth_time_rectification", "uranian_rectification_solar_estimate", "uranian_solar_arc_declination_parallels", "uranian_declination_parallels_from_geometry", "uranian_solve_declination_arcs", "uranian_differentiation_from_geometry", "uranian_differentiated_chart_profile", "uranian_comparison_from_geometry", "uranian_comparison_profile", "uranian_declination_picture_profile", "uranian_earth_year_activation_from_geometry", "uranian_earth_year_activation", "uranian_earth_year_local_returns", "uranian_evaluate_longitude_equation", "uranian_equation_search", "uranian_forecast_profile", "uranian_personal_daily_horoscope", "uranian_activation_search", "harmonic", "harmonic_transit_forecast", "profection", "profection_activation_truth", "firdaria", "decennials", "decennial_sequence_truth", "current_decennials", "zodiacal_releasing", "zr_fortune_angularity_truth", "vimshottari_dasha", "vimshottari_dasha_by_nakshatra_time", "almuten_of_degree", "almuten_figuris", "huber_house_chart", "huber_moon_node_chart", "huber_click_horoscope", "huber_integration_chart", "huber_family_model", "huber_dynamic_counting", "huber_dynamic_quadrants", "huber_partner_dynamic_quadrants", "huber_local_horoscope", "huber_local_age_point", "huber_seven_rays", "huber_lifeclock", "huber_nodal_age_point", "huber_temperament_age_point", "huber_house_zones", "huber_age_point", "huber_age_point_contacts", "huber_dynamic_intensity", "huber_intensity_at", "huber_chart_intensity_profile", "nine_parts"], "internal": []},
    "state": {"mutable": false, "owners": []},
    "effects": {"signals_emitted": [], "io": [], "mutation": "none"},
    "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
    "failures": {"policy": "propagate"},
    "succession": {"stance": "mixin", "override_points": []},
    "agent": {"autofix": "disallowed", "requires_human_for": ["api_change"]}
}
[/MACHINE_CONTRACT]
    """

    def lots(
        self,
        chart,
        houses,
        *,
        policy=None,
        syzygy=None,
        prenatal_new_moon=None,
        prenatal_full_moon=None,
        lord_of_hour=None,
    ):
        """Compute Arabic Parts / Hermetic Lots for a chart.

        Each part records ``house_frame``: the requested and effective house
        system of ``houses`` and whether it fell back. House-based lots
        depend on that system.
        """
        facade = _facade_module()
        lons = chart.longitudes(include_nodes=True)
        if "Sun" not in lons:
            raise ValueError("Sun not found in chart - include it when calling chart()")
        cusps_map = {i + 1: c for i, c in enumerate(houses.cusps)}
        day = facade.is_day_chart(lons["Sun"], houses.asc)
        return facade.calculate_lots(
            lons,
            cusps_map,
            day,
            policy=policy,
            asc_longitude=houses.asc,
            mc_longitude=houses.mc,
            syzygy=syzygy,
            prenatal_new_moon=prenatal_new_moon,
            prenatal_full_moon=prenatal_full_moon,
            lord_of_hour=lord_of_hour,
            house_frame=_lots_house_frame(houses),
        )

    def evaluate_lots(
        self,
        chart,
        houses,
        *,
        policy=None,
        syzygy=None,
        prenatal_new_moon=None,
        prenatal_full_moon=None,
        lord_of_hour=None,
    ):
        """Evaluate catalogued lots without erasing unresolved entries.

        The evaluation and each part record ``house_frame`` for ``houses``.
        """

        facade = _facade_module()
        longitudes = chart.longitudes(include_nodes=True)
        if "Sun" not in longitudes:
            raise ValueError("Sun not found in chart - include it when calling chart()")
        cusps = {index + 1: cusp for index, cusp in enumerate(houses.cusps)}
        is_day = facade.is_day_chart(longitudes["Sun"], houses.asc)
        return facade.evaluate_lots(
            longitudes,
            cusps,
            is_day,
            policy=policy,
            asc_longitude=houses.asc,
            mc_longitude=houses.mc,
            syzygy=syzygy,
            prenatal_new_moon=prenatal_new_moon,
            prenatal_full_moon=prenatal_full_moon,
            lord_of_hour=lord_of_hour,
            house_frame=_lots_house_frame(houses),
        )

    def hellenistic_chart_profile(
        self,
        chart,
        houses,
        natal_dt: datetime,
        current_dt: datetime,
        *,
        civil_timezone=None,
        policy=None,
        syzygy=None,
        prenatal_new_moon=None,
        prenatal_full_moon=None,
        lord_of_hour=None,
        observer_latitude=None,
        observer_longitude=None,
        observer_elevation_m=None,
        position_frame=None,
        kernel_id=None,
        kernel_coverage=None,
    ):
        """Compose the admitted, score-free Hellenistic chart profile.

        ``chart`` must have been computed for ``natal_dt``. When
        ``observer_latitude`` and ``observer_longitude`` are supplied, the
        Whole Sign ``houses`` must also match ``natal_dt`` at that location,
        and the chart's true obliquity is forwarded so sect stays exact above
        the polar circles. Without an observer location the houses cannot be
        verified against the chart and sect uses the non-polar horizon frame.
        """

        facade = _facade_module()
        if (
            houses.system != facade.HouseSystem.WHOLE_SIGN
            or houses.effective_system != facade.HouseSystem.WHOLE_SIGN
            or houses.fallback
        ):
            raise ValueError(
                "hellenistic_chart_profile requires an explicit Whole Sign "
                "house result with no fallback"
            )

        # The chart, the houses and natal_dt must describe one nativity: a
        # mismatched pair silently changes sect, the angles and every lot.
        # Chart.jd_ut is the UTC-coded JD of the dt it was built from.
        natal_jd = facade.jd_from_datetime(natal_dt)
        if abs(chart.jd_ut - natal_jd) * 86400.0 > 1e-3:
            raise ValueError(
                "hellenistic_chart_profile chart was not computed for natal_dt"
            )
        # HouseCusps carries no epoch or place, so the angles can be checked
        # only when the observer location is supplied: recompute the Whole
        # Sign angles there and require the supplied ones to agree.
        if observer_latitude is not None and observer_longitude is not None:
            expected = self.houses(
                natal_dt,
                observer_latitude,
                observer_longitude,
                facade.HouseSystem.WHOLE_SIGN,
            )
            for name, supplied, recomputed in (
                ("Ascendant", houses.asc, expected.asc),
                ("Midheaven", houses.mc, expected.mc),
            ):
                delta = abs((supplied - recomputed + 180.0) % 360.0 - 180.0)
                if delta > 1e-6:
                    raise ValueError(
                        f"hellenistic_chart_profile houses {name} "
                        f"({supplied:.6f}) does not match natal_dt at the "
                        f"observer location ({recomputed:.6f})"
                    )

        positions = chart.longitudes(include_nodes=False)
        speeds = chart.speeds()
        cusps = {
            index + 1: cusp
            for index, cusp in enumerate(houses.cusps)
        }

        if kernel_id is None or kernel_coverage is None:
            reader = self._reader
            identity = getattr(reader, "_kernel_identity", None)
            if kernel_id is None and identity is not None:
                kernel_id = (
                    getattr(identity, "planetary_ephemeris", None)
                    or getattr(identity, "summary_label", None)
                )
            if kernel_id is None:
                primary_reader_getter = getattr(
                    reader,
                    "_primary_planetary_reader",
                    None,
                )
                primary_reader = (
                    primary_reader_getter()
                    if callable(primary_reader_getter)
                    else reader
                )
                path = getattr(primary_reader, "path", None)
                if path is not None:
                    kernel_id = f"SPK:{getattr(path, 'name', path)}"
            if kernel_coverage is None:
                coverage = reader.coverage()
                canonical_ranges = [
                    coverage[pair]
                    for pair in ((0, 3), (3, 399), (3, 301), (0, 10))
                    if pair in coverage
                ]
                if canonical_ranges:
                    start_jd = max(item[0] for item in canonical_ranges)
                    end_jd = min(item[1] for item in canonical_ranges)
                    if start_jd <= end_jd:
                        kernel_coverage = (
                            f"canonical_planetary_clock_routes:"
                            f"JD_TT[{start_jd:.6f},{end_jd:.6f}]"
                        )
        if position_frame is None:
            position_frame = "chart_supplied_position_frame_not_reconstructed"

        return facade.hellenistic_chart_profile(
            positions,
            speeds,
            cusps,
            houses.asc,
            houses.mc,
            natal_dt,
            current_dt,
            civil_timezone=civil_timezone,
            policy=policy,
            syzygy=syzygy,
            prenatal_new_moon=prenatal_new_moon,
            prenatal_full_moon=prenatal_full_moon,
            lord_of_hour=lord_of_hour,
            observer_latitude=observer_latitude,
            observer_longitude=observer_longitude,
            observer_elevation_m=observer_elevation_m,
            obliquity=chart.obliquity,
            position_frame=position_frame,
            engine_version=facade.__version__,
            kernel_id=kernel_id,
            kernel_coverage=kernel_coverage,
        )

    def horary_evidence_at(
        self,
        question,
        *,
        house_policy,
        perfection_jd_end=None,
    ):
        """Compute one source-bounded Horary evidence profile."""

        return _facade_module().horary_evidence_at(
            question,
            house_policy=house_policy,
            perfection_jd_end=perfection_jd_end,
            reader=self._reader,
        )

    def dignities(self, chart, houses, *, policy=None, observer_latitude=None):
        """Compute essential and accidental dignities for chart planets.

        ``observer_latitude`` (with the chart's true obliquity) lets the
        horizon frame place the Midheaven above or below the horizon, which
        keeps sect and hemispheres exact above the polar circles. Without it
        the frame assumes the Midheaven is above the horizon.
        """
        from .dignities import DignityHorizonFrame

        facade = _facade_module()
        planet_dicts = [
            {
                "name": name,
                "degree": data.longitude,
                "is_retrograde": data.speed < 0,
            }
            for name, data in chart.planets.items()
        ]
        house_dicts = [
            {"number": i + 1, "degree": cusp}
            for i, cusp in enumerate(houses.cusps)
        ]
        return facade.calculate_dignities(
            planet_dicts,
            house_dicts,
            policy=policy,
            horizon_frame=DignityHorizonFrame(
                asc_longitude=houses.asc,
                mc_longitude=houses.mc,
                geographic_latitude=observer_latitude,
                obliquity=None if observer_latitude is None else chart.obliquity,
            ),
        )

    def solar_proximity_truth(
        self,
        planet: str,
        planet_longitude: float,
        sun_longitude: float,
    ):
        """Return raw solar-proximity band truth."""

        return _facade_module().solar_proximity_truth(
            planet,
            planet_longitude,
            sun_longitude,
        )

    def planetary_solar_phase_truth(
        self,
        planet: str,
        planet_longitude: float,
        sun_longitude: float,
    ):
        """Return raw oriental/occidental longitude-phase truth."""

        return _facade_module().planetary_solar_phase_truth(
            planet,
            planet_longitude,
            sun_longitude,
        )

    def besieging_truth(
        self,
        planet_longitude: float,
        chart_positions: dict[str, float],
        planet_name: str | None = None,
        orb: float = 12.0,
    ):
        """Return raw nearest-neighbour besieging truth."""

        return _facade_module().besieging_truth(
            planet_longitude,
            chart_positions,
            planet_name=planet_name,
            orb=orb,
        )

    def mutual_receptions(self, chart, by_exaltation: bool = False):
        """Find mutual receptions between planets."""
        return _facade_module().mutual_receptions(
            chart.longitudes(include_nodes=False),
            by_exaltation=by_exaltation,
        )

    def astrodynes(
        self,
        body_inputs,
        cusp_signs,
        *,
        intercepted_signs_by_house=None,
        policy=None,
    ):
        """Compute the kernel-free Church of Light natal Astrodyne result."""

        return _facade_module().natal_astrodynes(
            body_inputs,
            cusp_signs,
            intercepted_signs_by_house=intercepted_signs_by_house,
            policy=policy,
        )

    def astrodynes_from_geometry(
        self,
        planet_longitudes,
        declinations,
        cusp_longitudes,
        mc_longitude,
        asc_longitude,
        *,
        policy=None,
    ):
        """Compute Church of Light natal Astrodynes from explicit geometry."""

        return _facade_module().natal_astrodynes_from_geometry(
            planet_longitudes,
            declinations,
            cusp_longitudes,
            mc_longitude,
            asc_longitude,
            policy=policy,
        )

    def normal_progressed_astrodynes(
        self,
        birth_body_values,
        birth_sign_values,
        birth_house_values,
        placements,
        *,
        policy=None,
    ):
        """Build the Church of Light normal progressed horoscope."""

        return _facade_module().normal_progressed_horoscope(
            birth_body_values,
            birth_sign_values,
            birth_house_values,
            placements,
            policy=policy,
        )

    def practical_progressed_astrodynes(
        self,
        normal,
        aspects,
        terminal_locations,
        house_cusp_signs,
        intercepted_signs=None,
        mutual_receptions=(),
    ):
        """Distribute dated progressed influence through signs and houses."""

        return _facade_module().practical_progressed_horoscope(
            normal,
            aspects,
            terminal_locations,
            house_cusp_signs,
            intercepted_signs,
            mutual_receptions,
        )

    def progressed_astrodynes_geometry(
        self,
        natal_dt,
        target_dt,
        observer_lat,
        observer_lon,
        **kwargs,
    ):
        """Build chart-backed Church of Light progression terminal geometry."""

        return _facade_module().church_of_light_progression_geometry(
            natal_dt,
            target_dt,
            observer_lat,
            observer_lon,
            reader=self._reader,
            **kwargs,
        )

    def progressed_astrodynes_chart(
        self,
        natal_dt,
        target_dt,
        observer_lat,
        observer_lon,
        **kwargs,
    ):
        """Compute the full chart-backed Church of Light Astrodyne product."""

        return _facade_module().church_of_light_progressed_astrodynes_chart(
            natal_dt,
            target_dt,
            observer_lat,
            observer_lon,
            reader=self._reader,
            **kwargs,
        )

    def search_progressed_astrodyne_contacts(
        self,
        natal_dt,
        start_dt,
        end_dt,
        observer_lat,
        observer_lon,
        query,
        **kwargs,
    ):
        """Search a bounded Church of Light one-degree contact chronology."""

        return _facade_module().search_progressed_contacts(
            natal_dt,
            start_dt,
            end_dt,
            observer_lat,
            observer_lon,
            query,
            reader=self._reader,
            **kwargs,
        )

    def integrate_progressed_astrodyne_influence(
        self,
        natal_dt,
        start_dt,
        end_dt,
        observer_lat,
        observer_lon,
        query,
        **kwargs,
    ):
        """Integrate the source curve over actual ephemeris-varying motion."""

        return _facade_module().integrate_progressed_influence(
            natal_dt,
            start_dt,
            end_dt,
            observer_lat,
            observer_lon,
            query,
            reader=self._reader,
            **kwargs,
        )

    def progressed_astrodyne_dated_aspect(self, *args, **kwargs):
        """Evaluate one progressed aspect from peak power and dated distance."""

        return _facade_module().progressed_dated_aspect(*args, **kwargs)

    def progressed_astrodyne_major_relation(self, *args, **kwargs):
        """Evaluate one explicit major-progressed terminal relation."""

        return _facade_module().evaluate_major_progressed_relation(*args, **kwargs)

    def progressed_astrodyne_accessory_relation(self, *args, **kwargs):
        """Evaluate one independent minor or transit relation."""

        return _facade_module().evaluate_accessory_progressed_relation(
            *args, **kwargs
        )

    def progressed_astrodyne_reenforcement(self, *args, **kwargs):
        """Apply a minor progressed power-only reenforcement."""

        return _facade_module().reenforce_major_progressed_relation(
            *args, **kwargs
        )

    def progressed_astrodyne_total_influence(self, *args, **kwargs):
        """Compute constant-rate total progressed influence."""

        return _facade_module().progressed_total_influence(*args, **kwargs)

    def progressed_astrodyne_compound_total_influence(self, *args, **kwargs):
        """Compute the manual's compound year/month/day influence product."""

        return _facade_module().progressed_compound_total_influence(
            *args, **kwargs
        )

    def midpoints(self, chart, planet_set: str = "classic"):
        """Calculate all planetary midpoints."""
        return _facade_module().calculate_midpoints(chart.longitudes(), planet_set)

    def midpoints_to_point(
        self,
        chart,
        longitude: float,
        orb: float = 1.5,
    ):
        """Find midpoints that fall at or oppose a given longitude."""
        return _facade_module().midpoints_to_point(
            longitude, chart.longitudes(), orb=orb
        )

    def uranian_picture_profile(
        self,
        axis: float | UranianFactor,
        factors: Iterable[UranianFactor],
        *,
        dial_deg: float = 90.0,
        orb_deg: float = 1.5,
        sensitive_points: Iterable[UranianSensitivePoint] = (),
    ) -> UranianPictureProfile:
        """Report Hamburg School planetary pictures around a supplied axis."""
        return _facade_module().uranian_picture_profile(
            axis, factors, dial_deg=dial_deg, orb_deg=orb_deg, sensitive_points=sensitive_points,
        )

    def uranian_sum_difference_profile(
        self,
        axis: float | UranianFactor | UranianSumDifferencePoint,
        factors: Iterable[UranianFactor],
        *,
        dial_deg: float = 22.5,
        orb_deg: float = 1.0,
        reference: _SumDifferenceReference = "aries",
        node_name: str = "Mean Node",
    ) -> UranianSumDifferenceProfile:
        """Report sum and difference pictures around a supplied Hamburg dial axis."""
        return _facade_module().uranian_sum_difference_profile(
            axis, factors, dial_deg=dial_deg, orb_deg=orb_deg, reference=reference, node_name=node_name,
        )

    def uranian_discover_axes(
        self,
        factors: Iterable[UranianFactor],
        *,
        pairs: Iterable[tuple[UranianFactor, UranianFactor]] | None = None,
        dial_deg: float = 90.0,
        orb_deg: float = 1.5,
        min_terms: int = 2,
    ) -> tuple[UranianDiscoveredAxis, ...]:
        """Find common Hamburg dial axes from supplied factors or pairs."""
        return _facade_module().uranian_discover_axes(
            factors, pairs=pairs, dial_deg=dial_deg, orb_deg=orb_deg, min_terms=min_terms,
        )

    def uranian_house_profile(
        self, longitudes: Mapping[str, float], *, obliquity_deg: float, **options,
    ) -> UranianHouseProfile:
        """Align the six Hamburg School house charts from supplied factors."""
        return _facade_module().uranian_house_profile(longitudes, obliquity_deg=obliquity_deg, **options)

    def uranian_earth_year_chart(
        self, year: int, longitude_deg: float = 0.0, *, factors: Iterable[str] | None = None,
    ) -> UranianEarthYearChart:
        """Cast Witte's December ingress chart and project its local Meridian."""
        return _facade_module().uranian_earth_year_chart(
            year, longitude_deg, factors=factors, reader=self._reader,
        )

    def uranian_progressive_year_horoscope(
        self, natal_jd_ut1: float, year: int, latitude_deg: float, longitude_deg: float, *,
        target_jd_ut1: float | None = None, factors: Iterable[str] | None = None,
        birth_table_noon_jd_ut1: float | None = None,
    ) -> UranianProgressiveYearChart:
        """Cast Witte's personal progressive year at the Capricorn ingress."""
        return _facade_module().uranian_progressive_year_horoscope(
            natal_jd_ut1, year, latitude_deg, longitude_deg, target_jd_ut1=target_jd_ut1,
            factors=factors, birth_table_noon_jd_ut1=birth_table_noon_jd_ut1, reader=self._reader,
        )

    def uranian_differentiation_from_geometry(
        self, natal: Iterable[UranianFactor], *, progressed_sun_deg: float,
        progressed_ic_deg: float, progressed_moon_deg: float | None = None,
    ) -> UranianDifferentiatedChartProfile:
        """Calculate Witte's differentiated positions from supplied geometry."""
        return _facade_module().uranian_differentiation_from_geometry(
            natal, progressed_sun_deg=progressed_sun_deg, progressed_ic_deg=progressed_ic_deg,
            progressed_moon_deg=progressed_moon_deg,
        )

    def uranian_differentiated_chart_profile(
        self, natal_jd_ut1: float, target_jd_ut1: float, latitude_deg: float, longitude_deg: float, **options,
    ) -> UranianDifferentiatedChartProfile:
        """Cast Witte's differentiated chart for a birth and event date."""
        return _facade_module().uranian_differentiated_chart_profile(
            natal_jd_ut1, target_jd_ut1, latitude_deg, longitude_deg, reader=self._reader, **options,
        )

    def uranian_comparison_from_geometry(
        self, first: UranianComparisonRadix, second: UranianComparisonRadix, **options,
    ) -> UranianComparisonProfile:
        """Put each supplied radix into the other's Capricorn reference."""
        return _facade_module().uranian_comparison_from_geometry(first, second, **options)

    def uranian_comparison_profile(
        self, first: UranianBirthChart, second: UranianBirthChart, **options,
    ) -> UranianComparisonProfile:
        """Compare two dated radices using Witte's reciprocal solar references."""
        return _facade_module().uranian_comparison_profile(first, second, reader=self._reader, **options)

    def uranian_earth_year_activation_from_geometry(
        self, chart: UranianEarthYearChart, target_jd_ut1: float, transit_sun_deg: float, *,
        transiting: Iterable[UranianFactor] = (),
    ) -> UranianEarthYearActivation:
        """Shift an annual chart from a supplied event Sun."""
        return _facade_module().uranian_earth_year_activation_from_geometry(
            chart, target_jd_ut1, transit_sun_deg, transiting=transiting,
        )

    def uranian_earth_year_activation(
        self, chart: UranianEarthYearChart, target_jd_ut1: float, *, factors: Iterable[str] | None = None,
    ) -> UranianEarthYearActivation:
        """Calculate the Earth Year shift and transits at an event."""
        return _facade_module().uranian_earth_year_activation(
            chart, target_jd_ut1, factors=factors, reader=self._reader,
        )

    def uranian_earth_year_local_returns(
        self, chart: UranianEarthYearChart, *, factors: Iterable[str] | None = None,
    ) -> UranianEarthYearLocalReturns:
        """Find the local Sun and Moon returns to Witte's ingress targets."""
        return _facade_module().uranian_earth_year_local_returns(chart, factors=factors, reader=self._reader)

    def uranian_declination_picture_profile(
        self, values: Iterable[UranianDeclinationValue] | UranianSolarArcDeclinationProfile,
        equations: Iterable[UranianDeclinationEquation], *, latitude_deg: float | Fraction | None = None,
        orb_deg: float | Fraction = 1.0,
    ) -> UranianDeclinationPictureProfile:
        """Evaluate Witte's equations on the signed declination line."""
        return _facade_module().uranian_declination_picture_profile(
            values, equations, latitude_deg=latitude_deg, orb_deg=orb_deg,
        )

    def uranian_evaluate_longitude_equation(
        self, equation: UranianLongitudeEquation, factors: Iterable[UranianFactor],
    ) -> UranianLongitudeEquationResult:
        """Evaluate a mixed-layer longitude picture from supplied factors."""
        return _facade_module().uranian_evaluate_longitude_equation(equation, factors)

    def uranian_equation_search(
        self, equation: UranianLongitudeEquation, start_jd_ut1: float, end_jd_ut1: float, *,
        natal_jd_ut1: float, latitude_deg: float, longitude_deg: float, **options,
    ) -> UranianEquationSearch:
        """Search event time for contacts in a complete mixed-layer picture."""
        return _facade_module().uranian_equation_search(
            equation, start_jd_ut1, end_jd_ut1, natal_jd_ut1=natal_jd_ut1,
            latitude_deg=latitude_deg, longitude_deg=longitude_deg, reader=self._reader, **options,
        )

    def uranian_synodic_lunation(self, natal_jd_ut1: float, ordinal: int = 0) -> UranianSynodicLunation:
        """Return the symbolic life year's natal Moon-Sun elongation cycle."""
        return _facade_module().uranian_synodic_lunation(natal_jd_ut1, ordinal, reader=self._reader)

    def uranian_lunation_profection(
        self, natal_jd_ut1: float, target_jd_ut1: float, latitude_deg: float, longitude_deg: float,
        *, factors: Iterable[str] | None = None,
    ) -> UranianLunationProfection:
        """Map a target instant to Witte's synodic profection arc."""
        return _facade_module().uranian_lunation_profection(
            natal_jd_ut1, target_jd_ut1, latitude_deg, longitude_deg, factors=factors, reader=self._reader,
        )

    def uranian_daily_lunar_chart(
        self, jd_ut1: float, latitude_deg: float, longitude_deg: float,
        *, factors: Iterable[str] | None = None,
    ) -> UranianDailyLunarChart:
        """Cast the five wheels and mirror points of Witte's daily lunar chart."""
        return _facade_module().uranian_daily_lunar_chart(
            jd_ut1, latitude_deg, longitude_deg, factors=factors, reader=self._reader,
        )

    def uranian_birth_time_rectification(
        self, birth_start_jd_ut1: float, birth_end_jd_ut1: float,
        latitude_deg: float, longitude_deg: float, equations: Iterable[UranianRectificationEquation],
        *, step_minutes: float = 5.0, max_evaluations: int = 5000,
    ) -> UranianRectificationResult:
        """Test Witte's event equations against a bounded birth window."""
        return _facade_module().uranian_birth_time_rectification(
            birth_start_jd_ut1, birth_end_jd_ut1, latitude_deg, longitude_deg, equations,
            step_minutes=step_minutes, max_evaluations=max_evaluations, reader=self._reader,
        )

    def uranian_rectification_solar_estimate(
        self, witnesses: Iterable[UranianRectificationSolarWitness],
    ) -> UranianRectificationSolarEstimate:
        """Combine selected progressed-Sun and event-arc witnesses."""
        return _facade_module().uranian_rectification_solar_estimate(witnesses)

    def uranian_solar_arc_declination_parallels(
        self, natal_jd_ut1: float, target_jd_ut1: float, *, factors: Iterable[str] | None = None,
        natal_location: tuple[float, float] | None = None, orb_deg: float = 1.0,
    ) -> UranianSolarArcDeclinationProfile:
        """Find Witte's solar-directed parallels for a dated natal chart."""
        return _facade_module().uranian_solar_arc_declination_parallels(
            natal_jd_ut1, target_jd_ut1, factors=factors, natal_location=natal_location,
            orb_deg=orb_deg, reader=self._reader,
        )

    def uranian_declination_parallels_from_geometry(
        self, factors: Iterable[UranianDeclinationFactor], *, solar_arc_deg: float,
        obliquity_deg: float, orb_deg: float = 1.0,
    ) -> UranianSolarArcDeclinationProfile:
        """Calculate Witte's declination contacts from supplied natal factors."""
        return _facade_module().uranian_declination_parallels_from_geometry(
            factors, solar_arc_deg=solar_arc_deg, obliquity_deg=obliquity_deg, orb_deg=orb_deg,
        )

    def uranian_solve_declination_arcs(
        self, factor: UranianDeclinationFactor, target_declination_deg: float, *, obliquity_deg: float,
    ) -> UranianDeclinationArcSolutions:
        """Find the arcs that direct a factor to a signed declination."""
        return _facade_module().uranian_solve_declination_arcs(
            factor, target_declination_deg, obliquity_deg=obliquity_deg,
        )

    def uranian_forecast_profile(
        self, natal_jd_ut1: float, target_jd_ut1: float, latitude_deg: float, longitude_deg: float, **options,
    ) -> UranianForecastProfile:
        """Compute and compare the four Hamburg timing layers."""
        return _facade_module().uranian_forecast_profile(
            natal_jd_ut1, target_jd_ut1, latitude_deg, longitude_deg, reader=self._reader, **options,
        )

    def uranian_personal_daily_horoscope(
        self, natal_jd_ut1: float, target_jd_ut1: float, latitude_deg: float, longitude_deg: float, **options,
    ) -> UranianPersonalDailyHoroscope:
        """Cast Witte's personal daily meridian at the birthplace."""
        return _facade_module().uranian_personal_daily_horoscope(
            natal_jd_ut1, target_jd_ut1, latitude_deg, longitude_deg, reader=self._reader, **options,
        )

    def uranian_activation_search(
        self, target: float | UranianAxisTerm | UranianSensitivePoint | UranianPictureProfile,
        movers: Iterable[str], start_jd_ut1: float, end_jd_ut1: float, *,
        natal_jd_ut1: float, latitude_deg: float, longitude_deg: float, **options,
    ) -> UranianActivationSearch:
        """Search a fixed Hamburg picture axis for timing contacts."""
        return _facade_module().uranian_activation_search(
            target, movers, start_jd_ut1, end_jd_ut1, natal_jd_ut1=natal_jd_ut1,
            latitude_deg=latitude_deg, longitude_deg=longitude_deg, reader=self._reader, **options,
        )

    def harmonic(self, chart, number: float):
        """Compute an integer cyclic harmonic or zero-Aries continuous multiplier."""
        return _facade_module().calculate_harmonic(
            chart.longitudes(include_nodes=False), number
        )

    def harmonic_transit_forecast(
        self,
        natal_longitudes,
        transit_samples,
        policy,
    ):
        """Evaluate sampled mixed-origin harmonic transit configurations."""
        return _facade_module().mixed_origin_harmonic_transit_forecast(
            natal_longitudes,
            transit_samples,
            policy,
        )

    def profection(
        self,
        natal_asc: float,
        natal_dt: datetime,
        current_dt: datetime,
        natal_positions: dict[str, float] | None = None,
        *,
        civil_timezone: str | None = None,
        leap_day_policy=None,
        ambiguous_time_policy=None,
        interval_policy="equal_twelfths_of_civil_anniversary_year",
        activation_orb: float = 5.0,
    ):
        """Compute the current annual profection and dated month chronology."""
        facade = _facade_module()
        return facade.profection_schedule(
            natal_asc,
            natal_dt,
            current_dt,
            natal_positions,
            civil_timezone=civil_timezone,
            leap_day_policy=leap_day_policy,
            ambiguous_time_policy=ambiguous_time_policy,
            interval_policy=interval_policy,
            activation_orb=activation_orb,
        )

    def profection_chronology(
        self,
        natal_asc: float,
        natal_dt: datetime,
        current_dt: datetime,
        *,
        civil_timezone: str | None = None,
        leap_day_policy=None,
        ambiguous_time_policy=None,
        interval_policy="equal_twelfths_of_civil_anniversary_year",
    ):
        """Return the engine-owned dated monthly profection receipt."""

        return _facade_module().profection_chronology(
            natal_asc,
            natal_dt,
            current_dt,
            civil_timezone=civil_timezone,
            leap_day_policy=leap_day_policy,
            ambiguous_time_policy=ambiguous_time_policy,
            interval_policy=interval_policy,
        )

    def profection_activation_truth(
        self,
        profected_asc_longitude: float,
        natal_positions: dict[str, float] | None,
        activation_orb: float = 5.0,
    ):
        """Return raw natal-body activation truth for a profected Ascendant."""

        return _facade_module().profection_activation_truth(
            profected_asc_longitude,
            natal_positions,
            activation_orb,
        )

    def firdaria(self, natal_dt: datetime, natal_chart, natal_houses=None):
        """Compute the Firdaria from birth."""
        facade = _facade_module()
        if natal_houses is None:
            raise ValueError("natal_houses is required to determine sect")
        sun = natal_chart.planets.get("Sun")
        if sun is None:
            raise ValueError("Sun not found in natal chart - include it when calling chart()")
        day = facade.is_day_chart(sun.longitude, natal_houses.asc)
        return facade.firdaria(facade.jd_from_datetime(natal_dt), day)

    def decennials(
        self,
        natal_dt: datetime,
        natal_chart,
        natal_houses=None,
        *,
        levels: int = 2,
        policy=None,
    ):
        """Compute the Decennials sequence from birth."""
        facade = _facade_module()
        if natal_houses is None:
            raise ValueError("natal_houses is required to determine sect")
        sun = natal_chart.planets.get("Sun")
        if sun is None:
            raise ValueError("Sun not found in natal chart - include it when calling chart()")
        day = facade.is_day_chart(sun.longitude, natal_houses.asc)
        longitudes = natal_chart.longitudes(include_nodes=False)
        positions = {
            planet: longitudes[planet]
            for planet in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
        }
        return facade.decennials(
            facade.jd_from_datetime(natal_dt),
            positions,
            day,
            levels=levels,
            policy=policy,
        )

    def decennial_sequence_truth(
        self,
        natal_positions: dict[str, float],
        is_day_chart: bool,
    ):
        """Return raw sect-light Decennial sequence assembly truth."""

        return _facade_module().decennial_sequence_truth(
            natal_positions,
            is_day_chart,
        )

    def current_decennials(
        self,
        natal_dt: datetime,
        current_dt: datetime,
        natal_chart,
        natal_houses=None,
        *,
        levels: int = 2,
        policy=None,
    ):
        """Compute the active Decennials major and sub-period at a target date."""
        facade = _facade_module()
        if natal_houses is None:
            raise ValueError("natal_houses is required to determine sect")
        sun = natal_chart.planets.get("Sun")
        if sun is None:
            raise ValueError("Sun not found in natal chart - include it when calling chart()")
        day = facade.is_day_chart(sun.longitude, natal_houses.asc)
        longitudes = natal_chart.longitudes(include_nodes=False)
        positions = {
            planet: longitudes[planet]
            for planet in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
        }
        return facade.current_decennials(
            facade.jd_from_datetime(natal_dt),
            positions,
            day,
            facade.jd_from_datetime(current_dt),
            levels=levels,
            policy=policy,
        )

    def zodiacal_releasing(
        self,
        lot_longitude: float,
        natal_dt: datetime,
        levels: int = 2,
        *,
        lot_name: str = "Spirit",
        fortune_longitude: float | None = None,
        use_loosing_of_bond: bool = True,
        policy=None,
    ):
        """Generate Zodiacal Releasing periods from a Lot.

        Releasing from Spirit requires ``fortune_longitude``: Valens' start
        shift for a Spirit that shares Fortune's sign depends on it, and the
        core function would otherwise skip that shift without a trace. Call
        ``moira.timelords.zodiacal_releasing`` directly to release from Spirit
        deliberately without Fortune.
        """
        facade = _facade_module()
        if lot_name == "Spirit" and fortune_longitude is None:
            raise ValueError(
                "zodiacal_releasing from Spirit requires fortune_longitude; "
                "the Spirit start shift depends on Fortune's sign"
            )
        return facade.zodiacal_releasing(
            lot_longitude,
            facade.jd_from_datetime(natal_dt),
            levels=levels,
            lot_name=lot_name,
            fortune_longitude=fortune_longitude,
            use_loosing_of_bond=use_loosing_of_bond,
            policy=policy,
        )

    def zr_fortune_angularity_truth(
        self,
        period_sign: str,
        fortune_sign: str | None,
    ):
        """Return raw Fortune-relative angularity truth for one ZR sign."""

        return _facade_module().zr_fortune_angularity_truth(
            period_sign,
            fortune_sign,
        )

    def vimshottari_dasha(
        self,
        natal_chart,
        natal_dt: datetime,
        levels: int = 2,
        ayanamsa_system: str | None = None,
    ):
        """Compute the Vimshottari Dasha sequence from birth."""
        facade = _facade_module()
        system = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        moon = natal_chart.planets.get("Moon")
        if moon is None:
            raise ValueError("Moon not found in natal chart - include it when calling chart()")
        return facade.vimshottari(
            moon.longitude,
            facade.utc_to_ut1(facade.jd_from_datetime(natal_dt)),
            levels=levels,
            ayanamsa_system=system,
        )

    def vimshottari_dasha_by_nakshatra_time(
        self,
        natal_dt: datetime,
        levels: int = 2,
        ayanamsa_system: str | None = None,
        *,
        year_basis: str | None = None,
    ) -> VimshottariNakshatraTimeResult:
        """Compute the BPHS 46.16 birth balance from the Moon's transit time."""
        facade = _facade_module()
        return vimshottari_by_nakshatra_time(
            facade.utc_to_ut1(facade.jd_from_datetime(natal_dt)),
            levels=levels,
            ayanamsa_system=ayanamsa_system,
            year_basis=year_basis,
            reader=self._reader,
        )

    def almuten_of_degree(self, longitude: float, is_day: bool) -> str:
        """Compute the essential almuten of a zodiacal degree under the
        legacy moira_legacy_v1 count (Egyptian bounds, Dorothean
        triplicity); moira.dignities.almuten_of_degree_determination
        gives Lilly's 1647 table by default."""
        return _facade_module().almuten_of_degree(longitude, is_day)

    def almuten_figuris(
        self,
        chart,
        houses,
        prenatal_syzygy_lon: float | None = None,
        day_ruler: str | None = None,
        hour_ruler: str | None = None,
        strict: bool = False,
        *,
        geo_latitude: float | None = None,
        geo_longitude: float | None = None,
    ) -> str:
        """
        Compute the Almuten Figuris for a natal chart under the legacy
        moira_legacy_v1 count: essential dignities at Sun, Moon,
        Ascendant, Lot of Fortune and prenatal syzygy plus house, day-ruler
        and hour-ruler points (accidental weights not traced to a source; see
        moira.dignities.AlmutenDoctrine). Lilly's 1647 count is
        moira.dignities.almuten_figuris_determination (its default).
        If prenatal_syzygy_lon, day_ruler, or hour_ruler are not passed,
        they are resolved from the chart and house coordinates. A failed
        resolution is never dropped: the underlying error propagates, and a
        ruler that cannot be resolved raises ValueError: the rulers need the
        birthplace (``geo_latitude``/``geo_longitude``, else ``geo_lat``/
        ``geo_lon`` on ``houses`` or ``latitude``/``longitude`` on ``chart``;
        Moira's own house and chart vessels carry none) and a planetary hour
        containing the birth instant. Before 6.9.9 a chart without those
        coordinates was silently counted with no day/hour-ruler points. Since 6.9.9 ``strict`` has no effect and is
        kept only so existing calls keep working; before 6.9.9
        ``strict=False`` silently counted without the unresolved input.
        """
        del strict  # retained for call compatibility; resolution is always strict
        facade = _facade_module()
        lons = chart.longitudes(include_nodes=False)
        day = facade.is_day_chart(lons.get("Sun", 0.0), houses.asc)
        jd_utc = chart.jd_ut
        jd_ut1: float | None = None

        def chart_ut1() -> float:
            nonlocal jd_ut1
            if jd_ut1 is None:
                jd_ut1 = facade.utc_to_ut1(jd_utc)
            return jd_ut1

        # 1. Resolve the prenatal syzygy degree if not provided.
        if prenatal_syzygy_lon is None:
            from .transits import prenatal_syzygy
            from .planets import planet_at
            reader = getattr(chart, "_reader", None)
            jd_syzygy, phase = prenatal_syzygy(chart_ut1(), reader=reader)
            if phase == "New Moon":
                prenatal_syzygy_lon = planet_at("Sun", jd_syzygy, reader=reader).longitude
            else:
                prenatal_syzygy_lon = planet_at("Moon", jd_syzygy, reader=reader).longitude

        # 2. Resolve whichever of the day and hour rulers was not provided.
        if day_ruler is None or hour_ruler is None:
            lat = geo_latitude
            if lat is None:
                lat = getattr(houses, "geo_lat", getattr(chart, "latitude", None))
            lon = geo_longitude
            if lon is None:
                lon = getattr(houses, "geo_lon", getattr(chart, "longitude", None))
            if lat is None or lon is None:
                raise ValueError(
                    "almuten_figuris cannot resolve the planetary day/hour ruler: "
                    "no geographic latitude and longitude; pass geo_latitude and "
                    "geo_longitude, or day_ruler and hour_ruler"
                )
            reader = getattr(chart, "_reader", None)
            from .planetary_hours import _planetary_hours_from_utc
            ph_day = _planetary_hours_from_utc(jd_utc, lat, lon, reader=reader)
            if hour_ruler is None:
                found_hour = ph_day.hour_at(chart_ut1())
                if found_hour is None:
                    raise ValueError(
                        "almuten_figuris cannot resolve the hour ruler: no planetary "
                        "hour contains the birth instant; pass hour_ruler"
                    )
                hour_ruler = found_hour.ruler
            if day_ruler is None:
                if not ph_day.hours:
                    raise ValueError(
                        "almuten_figuris cannot resolve the day ruler: the planetary "
                        "day has no hours; pass day_ruler"
                    )
                day_ruler = ph_day.hours[0].ruler

        return facade.almuten_figuris(
            lons,
            houses.cusps,
            day,
            prenatal_syzygy_lon=prenatal_syzygy_lon,
            day_ruler=day_ruler,
            hour_ruler=hour_ruler,
        )

    def huber_house_chart(
        self, house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
    ) -> HuberChart:
        """Project tropical natal placements and signs onto equal Koch house degrees."""
        return _facade_module().huber_house_chart(house_cusps, planet_longitudes)

    def huber_moon_node_chart(
        self, natal_ascendant_deg: float, true_north_node_deg: float,
        planet_longitudes: Mapping[str, float],
    ) -> HuberChart:
        """Construct the reflected Moon Node Chart using natal tropical positions."""
        return _facade_module().huber_moon_node_chart(
            natal_ascendant_deg, true_north_node_deg, planet_longitudes,
        )

    def huber_click_horoscope(
        self, first_house_cusps: HouseCusps, first_planet_longitudes: Mapping[str, float],
        second_house_cusps: HouseCusps | None = None,
        second_planet_longitudes: Mapping[str, float] | None = None,
        *, mode: HuberClickMode = "house_house",
    ) -> HuberClickHoroscope:
        """Find conjunction and opposition clicks between aligned Huber chart layers."""
        return _facade_module().huber_click_horoscope(
            first_house_cusps, first_planet_longitudes,
            second_house_cusps, second_planet_longitudes, mode=mode,
        )

    def huber_integration_chart(
        self, house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
    ) -> HuberIntegrationChart:
        """Return the House and Moon Node overlay and Huber Integration aspects."""
        return _facade_module().huber_integration_chart(house_cusps, planet_longitudes)

    def huber_family_model(
        self, house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
    ) -> HuberFamilyModel:
        """Return the Huber Family Model's natal placements and aspect paths."""
        return _facade_module().huber_family_model(house_cusps, planet_longitudes)

    def huber_house_zones(self, house_cusps):
        """Compute Huber golden-section zone boundaries for a house frame."""
        return _facade_module().house_zones(house_cusps)

    def huber_dynamic_counting(
        self, house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
    ) -> HuberDynamicCounting:
        """Tally the Huber sign and house scores for a tropical Koch chart."""
        return _facade_module().huber_dynamic_counting(house_cusps, planet_longitudes)

    def huber_dynamic_quadrants(
        self, house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
    ) -> HuberDynamicQuadrants:
        """Overlay the four Huber dynamic quadrants to obtain the planetary sequence."""
        return _facade_module().huber_dynamic_quadrants(house_cusps, planet_longitudes)

    def huber_partner_dynamic_quadrants(
        self, first_house_cusps: HouseCusps, first_planet_longitudes: Mapping[str, float],
        second_house_cusps: HouseCusps, second_planet_longitudes: Mapping[str, float],
    ) -> HuberPartnerDynamicQuadrants:
        """Compare two Dynamic Quadrants sequences on the same nine-phase axis."""
        return _facade_module().huber_partner_dynamic_quadrants(
            first_house_cusps, first_planet_longitudes, second_house_cusps, second_planet_longitudes,
        )

    def huber_local_horoscope(
        self, natal_chart: ChartContext, latitude: float, longitude: float,
    ) -> HuberLocalHoroscope:
        """Overlay natal zodiac positions on Greenwich-anchored Koch houses."""
        return _facade_module().huber_local_horoscope(natal_chart, latitude, longitude)

    def huber_local_age_point(
        self, horoscope: HuberLocalHoroscope, age_years: float | None = None, *,
        start_age: float = 0.0, end_age: float = CYCLE_YEARS, birth_date: date | None = None,
    ) -> HuberLocalAgePoint:
        """Compare the ordinary Age Point in the natal and destination frames."""
        return _facade_module().huber_local_age_point(
            horoscope, age_years, start_age=start_age, end_age=end_age, birth_date=birth_date,
        )

    def huber_seven_rays(
        self, natal_ascendant_deg: float, natal_midheaven_deg: float, planet_longitudes: Mapping[str, float],
    ) -> HuberSevenRays:
        """Calculate the eight Huber rays from the natal angles and point longitudes."""
        return _facade_module().huber_seven_rays(natal_ascendant_deg, natal_midheaven_deg, planet_longitudes)

    def huber_lifeclock(
        self, house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
        *, start_age: float = 0.0, end_age: float = CYCLE_YEARS,
        age_years: float | None = None, birth_date: date | None = None,
    ) -> LifeClockResult:
        """Calculate the exact LifeClock timeline and optional sample positions."""
        return _facade_module().huber_lifeclock(
            house_cusps, planet_longitudes, start_age=start_age, end_age=end_age,
            age_years=age_years, birth_date=birth_date,
        )

    def huber_nodal_age_point(self, age_years: float, true_north_node_deg: float) -> AgePointPosition:
        """Return the retrograde Age Point in the lunar-node house frame."""
        return _facade_module().huber_nodal_age_point(age_years, true_north_node_deg)

    def huber_temperament_age_point(self, age_years: float, house_cusps: HouseCusps) -> AgePointPosition:
        """Return the Age Point position in the published temperament spiral."""
        return _facade_module().huber_temperament_age_point(age_years, house_cusps)

    def huber_age_point(self, age_years: float, house_cusps, *, include_intensity: bool = False):
        """Compute the Huber Age Point for a caller-supplied house frame.

        ``include_intensity`` opts in to the unverified editorial intensity
        curve value (default off since 6.9.9).
        """
        return _facade_module().age_point(
            age_years, house_cusps, include_intensity=include_intensity
        )

    def huber_age_point_contacts(
        self,
        house_cusps,
        planet_longitudes: dict[str, float],
        orb: float = 2.0,
        start_age: float = 0.0,
        end_age: float = 72.0,
        step_years: float = 1.0 / 12.0,
    ):
        """Scan bounded Huber Age Point contacts against named chart points."""
        return _facade_module().age_point_contacts(
            house_cusps,
            planet_longitudes,
            orb=orb,
            start_age=start_age,
            end_age=end_age,
            step_years=step_years,
        )

    def huber_dynamic_intensity(self, house: int, fraction: float):
        """Evaluate the Huber Dynamic Intensity Curve by house fraction."""
        return _facade_module().dynamic_intensity(house, fraction)

    def huber_intensity_at(self, longitude: float, house_cusps):
        """Evaluate Huber dynamic intensity at an ecliptic longitude."""
        return _facade_module().intensity_at(longitude, house_cusps)

    def huber_chart_intensity_profile(
        self,
        points: dict[str, float],
        house_cusps,
    ):
        """Score named chart points against the Huber Dynamic Intensity Curve."""
        return _facade_module().chart_intensity_profile(points, house_cusps)

    def nine_parts(
        self,
        asc: float,
        planets: dict[str, float],
        is_night_chart: bool,
        policy=None,
    ):
        """Compute the seven Hermetic lots of Paulus Alexandrinus (Introduction
        ch. 23) from caller-supplied chart truth; the unsourced Sword and Node
        extension lots only when ``policy`` opts in. The name ``nine_parts``
        is historical: no source groups these lots as Abu Ma'shar's "nine
        parts"."""
        if policy is None:
            policy = _nine_parts.DEFAULT_NINE_PARTS_POLICY
        return _nine_parts.nine_parts_abu_mashar(
            asc,
            planets,
            is_night_chart,
            policy=policy,
        )
