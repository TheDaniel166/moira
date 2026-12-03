"""
Internal Vedic-method mixin for the public Moira facade.

These wrappers preserve the public ``Moira`` convenience surface while
delegating Panchanga, Pancha Pakshi, Shadbala, Jaimini, Ashtakavarga, and
Varga computation to their owning modules.
"""

from __future__ import annotations

import importlib
import sys
from contextlib import nullcontext
from datetime import datetime
from datetime import date
from fractions import Fraction
from typing import Any
from .spk_reader import MissingEphemerisKernelError, use_reader_override

_shadbala = importlib.import_module("moira.shadbala")
_varga = importlib.import_module("moira.varga")
_panchanga = importlib.import_module("moira.panchanga")
_daily_panchanga = importlib.import_module("moira.daily_panchanga")
_special_lagnas = importlib.import_module("moira.special_lagnas")
_pushkara = importlib.import_module("moira.pushkara")
_khara = importlib.import_module("moira.khara_divisions")
_prashna = importlib.import_module("moira.prashna")
_choghadiya = importlib.import_module("moira.choghadiya")
_lunar_month = importlib.import_module("moira.lunar_month")
_observances = importlib.import_module("moira.observances")
_gochara_dated = importlib.import_module("moira.gochara_dated")
_gochara_windows = importlib.import_module("moira.gochara_windows")
_avasthas = importlib.import_module("moira.avasthas")
_sayanadi_dated = importlib.import_module("moira.sayanadi_dated")
_named_muhurta = importlib.import_module("moira.named_muhurta")
_special_muhurta = importlib.import_module("moira.special_muhurta")
_panchanga_shuddhi = importlib.import_module("moira.panchanga_shuddhi")
_muhurta_search = importlib.import_module("moira.muhurta_search")
_pancha_pakshi = importlib.import_module("moira.pancha_pakshi")


def _facade_module() -> Any:
    """Return the loaded public facade module for compatibility globals."""

    return sys.modules[f"{__package__}.facade"]


class VedicFacadeMixin:
    """RITE: The Vedic Witness - the layer that routes the public Moira
    surface to Vedic computational techniques without owning their doctrine.

THEOREM: Mixin that provides Vedic astrological convenience wrappers for the
         public ``moira.facade.Moira`` class, delegating each computation to
         the authoritative owning module.

RITE OF PURPOSE:
    VedicFacadeMixin gives Python callers direct, coherent access to the
    Vedic families already admitted through engine/root and REST surfaces:
    Panchanga, Pancha Pakshi, Shadbala, Jaimini, Ashtakavarga, and Varga. It
    does not create new doctrine or route-shaped envelopes.

LAW OF OPERATION:
    Responsibilities:
        - Delegate Vedic computations to facade-module callables.
        - Provide chart-backed helpers only where the chart and houses already
          carry the required source truth.
    Non-responsibilities:
        - Does not implement Vedic calculations itself.
        - Does not derive location truth or create charts.
        - Does not return REST transport envelopes.
    Dependencies:
        - moira.facade (resolved at runtime via sys.modules)
    Structural invariants:
        - All methods delegate to owning module/root callables.

Canon: Moira Sovereign Facade Architecture; moira.panchanga,
       moira.pancha_pakshi, moira.shadbala, moira.jaimini,
       moira.ashtakavarga, moira.varga.

[MACHINE_CONTRACT v1]
{
    "scope": "class",
    "id": "moira._facade_vedic.VedicFacadeMixin",
    "risk": "medium",
    "api": {
        "frozen": [
            "panchanga", "panchanga_profile", "daily_panchanga", "lunar_month_at",
            "observance_catalogue", "evaluate_observance",
            "kuta_profiles", "kp_profiles", "vimshopaka_bala", "vimshopaka_all",
            "special_lagnas", "special_lagnas_for_datetime", "pushkara", "pushkara_for_chart",
            "pancha_pakshi_profiles", "pancha_pakshi_profile_info",
            "pancha_pakshi_uromarisi_constitution_status",
            "pancha_pakshi_astronomical_paksha",
            "pancha_pakshi_nakshatra_bird_mapping",
            "pancha_pakshi_natal_moon_identity",
            "pancha_pakshi_first_eat_bird_mapping",
            "pancha_pakshi_adhikara_bird_mapping",
            "pancha_pakshi_padu_bird_mapping",
            "pancha_pakshi_sookshma_temporal_selection",
            "pancha_pakshi_sookshma_bird_selection",
            "pancha_pakshi_sarasvati_nominal_schedule",
            "pancha_pakshi_sarasvati_schedule_sookshma_selection",
            "pancha_pakshi_schedule_sookshma_temporal_selection",
            "pancha_pakshi_civil_time_sookshma_selection",
            "pancha_pakshi_identity_from_initial_vowel",
            "pancha_pakshi_directed_relationship", "pancha_pakshi_schedule",
            "pancha_pakshi_local_solar_context",
            "pancha_pakshi_fixed_clock_materialization",
            "pancha_pakshi_fixed_clock_current_cell",
            "pancha_pakshi_solar_proportional_materialization",
            "pancha_pakshi_solar_proportional_current_cell",
            "shadbala",
            "shadbala_for_chart", "shadbala_profile", "shadbala_condition",
            "shadbala_network", "bhava_bala", "bhava_bala_for_chart",
            "jaimini_karakas",
            "jaimini_karakas_for_chart", "jaimini_profile",
            "jaimini_pair", "ashtakavarga", "ashtakavarga_for_chart",
            "ashtakavarga_profile", "ashtakavarga_sign_profile",
            "ashtakavarga_transit_strength", "varga", "varga_named",
            "varga_for_chart", "shodashvarga", "shodashvarga_for_chart", "d60_sign",
            "varga_sign", "classical_shodashavarga",
            "ayanamsa", "tropical_to_sidereal", "sidereal_to_tropical",
            "list_ayanamsa_systems"
        ],
        "internal": []
    },
    "state": {"mutable": false, "owners": []},
    "effects": {"signals_emitted": [], "io": [], "mutation": "none"},
    "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
    "failures": {"policy": "propagate"},
    "succession": {"stance": "mixin", "override_points": []},
    "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
}
[/MACHINE_CONTRACT]
    """

    _SHODASHVARGA_SELECTORS: tuple[str, ...] = (
        "hora",
        "chaturthamsha",
        "shashthamsha",
        "saptamsa",
        "ashtamsha",
        "navamsa",
        "dashamansa",
        "dwadashamsa",
        "shodashamsha",
        "vimshamsha",
        "chaturvimshamsha",
        "saptavimshamsha",
        "trimshamsa",
        "khavedamsha",
        "akshavedamsha",
        "shashtiamsha",
    )

    def list_jaimini_profiles(self):
        """Discover bounded Jaimini profiles and explicit research-only candidates."""
        from .jaimini_profile_policy import list_jaimini_profiles
        return list_jaimini_profiles()

    def kalachakra_profiles(self):
        """Discover the bounded Santhanam/BPHS profile without reading a kernel."""
        from .kalachakra import kalachakra_profiles
        return kalachakra_profiles()

    def kalachakra_sequence(self, seed, *, profile_id, levels=2, birth_epoch=None, projection=None):
        """Calculate a supplied seed, binding this reader only for tropical input."""
        from .kalachakra import kalachakra_sequence
        from ._kalachakra_types import admit, KalachakraInputError
        admit(profile_id, levels, seed, birth_epoch, projection)
        if seed is None:
            raise KalachakraInputError("seed must be KalachakraSeed")
        reader = self._reader if seed.basis == "tropical" else None
        return kalachakra_sequence(seed, profile_id=profile_id, levels=levels,
            birth_epoch=birth_epoch, projection=projection, reader=reader)

    def kalachakra_for_datetime(self, birth_dt, *, profile_id, ayanamsa_system, levels=2, projection=None):
        """Derive one lunar seed using this engine's reader after input admission."""
        from .kalachakra import kalachakra_for_datetime
        from ._kalachakra_types import admit, named_ayanamsa, astronomical_epoch, KalachakraEpoch
        epoch = KalachakraEpoch("datetime", birth_dt)
        admit(profile_id, levels, birth_epoch=epoch, projection=projection)
        named_ayanamsa(ayanamsa_system)
        astronomical_epoch(epoch)
        return kalachakra_for_datetime(birth_dt, profile_id=profile_id,
            ayanamsa_system=ayanamsa_system, levels=levels, projection=projection, reader=self._reader)

    def project_kalachakra_sequence(self, sequence, *, birth_epoch, year_basis):
        """Project validated source years without kernel access or an implicit clock."""
        from .kalachakra import project_kalachakra_sequence
        return project_kalachakra_sequence(sequence, birth_epoch=birth_epoch, year_basis=year_basis)

    def current_kalachakra_periods(self, schedule, query_epoch):
        """Find a bounded active line from an existing validated projection."""
        from .kalachakra import current_kalachakra_periods
        return current_kalachakra_periods(schedule, query_epoch)

    def evaluate_chara_profile(self, chart, *, profile_id: str, projection=None):
        """Evaluate source Chara arithmetic with optional explicitly selected clock."""
        from .chara_profiles import evaluate_chara_profile
        return evaluate_chara_profile(chart, profile_id=profile_id, projection=projection)

    def kuta_profiles(self):
        """List the admitted Kuta matching profiles."""
        return _facade_module().kuta_profiles()

    def kuta_match(self, *, profile_id, bride_moon: float, groom_moon: float):
        """Evaluate a named matching tradition from two sidereal Moon longitudes."""
        return _facade_module().kuta_match(profile_id=profile_id, bride_moon=bride_moon, groom_moon=groom_moon)

    def kp_profiles(self):
        """List the admitted KP chart profiles."""
        return _facade_module().kp_profiles()

    def kp_longitude(self, sidereal_longitude: float, *, profile_id="krishnamurti_moira_placidus"):
        """Classify one sidereal longitude in the KP partition."""
        return _facade_module().kp_longitude(sidereal_longitude, profile_id=profile_id)

    def kp_horary_cusp(self, number: int):
        """Find Reader VI's numbered first cusp and its sidereal interval."""
        return _facade_module().kp_horary_cusp(number)

    def kp_chart_for_datetime(self, dt: datetime, latitude: float, longitude: float, *,
                              node_mode, profile_id="krishnamurti_moira_placidus"):
        """Calculate KP planet and cusp chains using this facade's reader."""
        return _facade_module().kp_chart_for_datetime(
            dt, latitude, longitude, node_mode=node_mode, profile_id=profile_id, reader=self._reader,
        )

    def kp_significators(self, *, planet_longitudes, cusp_longitudes, profile_id="krishnamurti_moira_placidus"):
        """Rank house significators from supplied sidereal longitudes."""
        return _facade_module().kp_significators(
            planet_longitudes=planet_longitudes, cusp_longitudes=cusp_longitudes, profile_id=profile_id,
        )

    def kp_significators_for_datetime(self, dt: datetime, latitude: float, longitude: float, *,
                                     node_mode, profile_id="krishnamurti_moira_placidus"):
        """Rank KP significators using this facade's reader and Placidus cusps."""
        return _facade_module().kp_significators_for_datetime(
            dt, latitude, longitude, node_mode=node_mode, profile_id=profile_id, reader=self._reader,
        )

    def kp_ruling_planets(self, *, moon_sidereal_longitude: float, ascendant_sidereal_longitude: float,
                          weekday: int, node_longitudes=None, profile_id="krishnamurti_moira_placidus"):
        """Resolve the five KP roles from a sunrise weekday and supplied longitudes."""
        return _facade_module().kp_ruling_planets(
            moon_sidereal_longitude=moon_sidereal_longitude,
            ascendant_sidereal_longitude=ascendant_sidereal_longitude, weekday=weekday,
            node_longitudes=node_longitudes, profile_id=profile_id,
        )

    def kp_ruling_planets_for_datetime(
        self, dt: datetime, latitude: float, longitude: float, *, timezone: str,
        sunrise_definition=_daily_panchanga.PanchangaSunriseDefinition.RASHTRIYA_UPPER_LIMB,
        node_mode=None, profile_id="krishnamurti_moira_placidus",
    ):
        """Resolve the five KP roles at the given moment using this facade's reader."""
        return _facade_module().kp_ruling_planets_for_datetime(
            dt, latitude, longitude, timezone=timezone, sunrise_definition=sunrise_definition,
            node_mode=node_mode, profile_id=profile_id, reader=self._reader,
        )

    def kp_period_interpretation(
        self, *, planet_longitudes, cusp_longitudes, period_lords, subject,
        profile_id="krishnamurti_moira_placidus",
    ):
        """Interpret supplied Vimshottari lords through the natal KP house links."""
        return _facade_module().kp_period_interpretation(
            planet_longitudes=planet_longitudes, cusp_longitudes=cusp_longitudes,
            period_lords=period_lords, subject=subject, profile_id=profile_id,
        )

    def kp_period_interpretation_for_datetime(
        self, natal_dt: datetime, current_dt: datetime, latitude: float, longitude: float, *,
        node_mode, subject, levels=3, year_basis=None, profile_id="krishnamurti_moira_placidus",
    ):
        """Interpret canonical active Vimshottari periods using this facade's reader."""
        return _facade_module().kp_period_interpretation_for_datetime(
            natal_dt, current_dt, latitude, longitude, node_mode=node_mode, subject=subject, levels=levels,
            year_basis=year_basis, profile_id=profile_id, reader=self._reader,
        )

    def narayana_dasha(
        self, lagna_sidereal_longitude, sidereal_longitudes, *, resolved_strength=None,
        resolved_co_lords=None, birth_jd_ut1=None, year_basis=None,
    ):
        """Build Rath's natal D1 schedule from sidereal placements and strength evidence."""
        from .narayana import narayana_dasha

        return narayana_dasha(
            lagna_sidereal_longitude, sidereal_longitudes, resolved_strength=resolved_strength,
            resolved_co_lords=resolved_co_lords, birth_jd_ut1=birth_jd_ut1, year_basis=year_basis,
        )

    def active_narayana(self, result, query_jd_ut1: float):
        """Locate the active Narayana intervals on the result's declared UT1 clock."""
        from .narayana import active_narayana

        return active_narayana(result, query_jd_ut1)

    def assess_argala(self, chart, *, profile_id: str, references):
        """Assess one source profile without reader access or inferred context."""
        from .argala_assessment import assess_argala
        return assess_argala(chart, profile_id=profile_id, references=references)

    def yoga_extensions_from_longitudes(self, sidereal_longitudes: dict[str, float],
                                       lagna_sidereal_lon: float, *, profile_ids: tuple[str, ...]):
        """Evaluate selected source yoga profiles; no reader or date calculation."""
        from .yoga_extensions import evaluate_yoga_extensions
        return evaluate_yoga_extensions(sidereal_longitudes, lagna_sidereal_lon,
                                        profile_ids=profile_ids)

    def _sidereal_longitudes_from_chart(
        self,
        chart,
        bodies: tuple[str, ...] | list[str],
        *,
        ayanamsa_system: str,
        _jd_ut1: float | None = None,
    ) -> dict[str, float]:
        facade = _facade_module()
        jd_ut1 = (
            facade.utc_to_ut1(chart.jd_ut)
            if _jd_ut1 is None
            else _jd_ut1
        )
        longitudes = chart.longitudes(include_nodes=True)
        result: dict[str, float] = {}
        for body in bodies:
            if body not in longitudes:
                raise KeyError(f"{body} not found in chart")
            result[body] = facade.tropical_to_sidereal(
                longitudes[body],
                jd_ut1,
                system=ayanamsa_system,
            )
        return result

    def ayanamsa(self, jd: float, system=None, mode: str = "true") -> float:
        """Compute ayanamsa for a UT Julian Day using the owning sidereal engine."""
        facade = _facade_module()
        selected_system = facade.Ayanamsa.LAHIRI if system is None else system
        reader = getattr(self, "_reader_obj", None)
        with use_reader_override(reader) if reader is not None else nullcontext():
            return facade.ayanamsa(jd, selected_system, mode)

    def tropical_to_sidereal(
        self,
        tropical_longitude: float,
        jd: float,
        system=None,
        mode: str = "true",
    ) -> float:
        """Convert tropical longitude to sidereal longitude."""
        facade = _facade_module()
        selected_system = facade.Ayanamsa.LAHIRI if system is None else system
        return facade.tropical_to_sidereal(
            tropical_longitude,
            jd,
            system=selected_system,
            mode=mode,
        )

    def sidereal_to_tropical(
        self,
        sidereal_longitude: float,
        jd: float,
        system=None,
        mode: str = "true",
    ) -> float:
        """Convert sidereal longitude to tropical longitude."""
        facade = _facade_module()
        selected_system = facade.Ayanamsa.LAHIRI if system is None else system
        return facade.sidereal_to_tropical(
            sidereal_longitude,
            jd,
            system=selected_system,
            mode=mode,
        )

    def list_ayanamsa_systems(self) -> dict[str, float]:
        """Return the named ayanamsa registry exposed by the sidereal engine."""
        return _facade_module().list_ayanamsa_systems()

    def marriage_election_catalogue(self):
        """Discover source-selected marriage rules and admission evidence."""
        from .muhurta_marriage import marriage_election_catalogue
        return marriage_election_catalogue()

    def assess_marriage_election(self, evidence, **kwargs):
        """Pure marriage assessment; supplied evidence remains caller-owned."""
        from .muhurta_marriage import assess_marriage_election
        return assess_marriage_election(evidence, **kwargs)

    def marriage_election_for_datetime(self, dt: datetime, latitude: float, longitude: float, **kwargs):
        """Resolve marriage evidence using this facade's serving reader."""
        from .muhurta_marriage_dated import marriage_election_for_datetime
        return marriage_election_for_datetime(dt, latitude, longitude, reader=self._reader, **kwargs)

    def marriage_election_windows(self, start: datetime, end: datetime, latitude: float, longitude: float, **kwargs):
        """Resolve bounded marriage intervals using this facade's serving reader."""
        from ._muhurta_marriage_windows import marriage_election_windows
        return marriage_election_windows(start, end, latitude, longitude, reader=self._reader, **kwargs)

    def vastu_election_catalogue(self):
        """Discover the source-specific residential election contract."""
        from .muhurta_vastu import vastu_election_catalogue
        return vastu_election_catalogue()

    def business_election_catalogue(self):
        """Discover MC04 action-specific commerce contracts."""
        from .muhurta_business import business_election_catalogue
        return business_election_catalogue()

    def travel_election_catalogue(self):
        """Discover source-specific travel profiles and component scope."""
        from .muhurta_travel import travel_election_catalogue
        return travel_election_catalogue()

    def assess_travel_election(self, evidence, **kwargs):
        """Assess conditional travel evidence for the declared departure."""
        from .muhurta_travel import assess_travel_election
        return assess_travel_election(evidence, **kwargs)

    def travel_election_for_datetime(self, dt: datetime, latitude: float, longitude: float, **kwargs):
        """Resolve selected travel dependencies with the bound reader."""
        from .muhurta_travel import travel_election_for_datetime
        return travel_election_for_datetime(dt, latitude, longitude, reader=self._reader, **kwargs)

    def travel_election_windows(self, start: datetime, end: datetime, latitude: float, longitude: float, **kwargs):
        """Certify travel rule cells and retain transition uncertainty."""
        from .muhurta_travel import travel_election_windows
        return travel_election_windows(start, end, latitude, longitude, reader=self._reader, **kwargs)

    def assess_business_election(self, evidence, **kwargs):
        """Assess conditional commercial evidence for one named actor."""
        from .muhurta_business import assess_business_election
        return assess_business_election(evidence, **kwargs)

    def compare_business_elections(self, evidence, **kwargs):
        """Retain buyer and seller decisions without averaging."""
        from .muhurta_business import compare_business_elections
        return compare_business_elections(evidence, **kwargs)

    def business_election_for_datetime(self, dt: datetime, latitude: float, longitude: float, **kwargs):
        """Resolve only selected commercial evidence using the bound reader."""
        from .muhurta_business import business_election_for_datetime
        return business_election_for_datetime(dt, latitude, longitude, reader=self._reader, **kwargs)

    def business_election_windows(self, start: datetime, end: datetime, latitude: float, longitude: float, **kwargs):
        """Certify commercial action cells with the bound reader."""
        from .muhurta_business import business_election_windows
        return business_election_windows(start, end, latitude, longitude, reader=self._reader, **kwargs)

    def assess_vastu_election(self, evidence, **kwargs):
        """Assess supplied residential election evidence without a reader."""
        from .muhurta_vastu import assess_vastu_election
        return assess_vastu_election(evidence, **kwargs)

    def vastu_election_for_datetime(self, dt: datetime, latitude: float, longitude: float, **kwargs):
        """Derive residential evidence with this facade's serving reader."""
        from .muhurta_vastu import vastu_election_for_datetime
        return vastu_election_for_datetime(dt, latitude, longitude, reader=self._reader, **kwargs)

    def vastu_election_windows(self, start: datetime, end: datetime, latitude: float, longitude: float, **kwargs):
        """Certify residential rule cells with this facade's serving reader."""
        from .muhurta_vastu import vastu_election_windows
        return vastu_election_windows(start, end, latitude, longitude, reader=self._reader, **kwargs)

    def muhurta_lagna_catalogue(self):
        """Discover source-specific Lagna, Navamsa and strength policies."""
        from .muhurta_lagna import muhurta_lagna_catalogue
        return muhurta_lagna_catalogue()

    def evaluate_muhurta_lagna_strength(self, sidereal_longitudes, **kwargs):
        """Compose inspectable Lagna rules from supplied sidereal truth."""
        from .muhurta_lagna import evaluate_muhurta_lagna_strength
        return evaluate_muhurta_lagna_strength(sidereal_longitudes, **kwargs)

    def muhurta_lagna_for_datetime(self, dt: datetime, latitude: float, longitude: float, **kwargs):
        """Derive one Lagna snapshot using this engine's bound reader."""
        from .muhurta_lagna_dated import muhurta_lagna_for_datetime
        return muhurta_lagna_for_datetime(dt, latitude, longitude, reader=self._reader, **kwargs)

    def muhurta_dosha_catalogue(self):
        """Discover finite dosha profiles and explicitly scoped cancellation rules."""
        from .muhurta_dosha import muhurta_dosha_catalogue
        return muhurta_dosha_catalogue()

    def detect_muhurta_doshas(self, sun_sidereal_longitude, moon_sidereal_longitude, **kwargs):
        """Preserve independent dosha detection and source-specific Parihara evidence."""
        from .muhurta_dosha import detect_muhurta_doshas
        return detect_muhurta_doshas(sun_sidereal_longitude, moon_sidereal_longitude, **kwargs)

    def muhurta_doshas_for_date(self, local_date: date, latitude: float, longitude: float,
            *, timezone: str, necessary_activity=None, policy=None):
        """Compose sunrise-day dosha cells with this engine's existing reader."""
        from .muhurta_dosha import muhurta_doshas_for_date
        return muhurta_doshas_for_date(local_date, latitude, longitude, timezone=timezone,
            necessary_activity=necessary_activity, policy=policy, reader=self._reader)

    def panchanga_shuddhi_catalogue(self):
        """Discover admitted source profiles and historical Karana activities."""
        return _panchanga_shuddhi.panchanga_shuddhi_catalogue()

    def panchanga_shuddhi_from_longitudes(self, sun_sidereal_longitude, moon_sidereal_longitude, **kwargs):
        """Independent source findings from caller-owned inputs, without score migration."""
        return _panchanga_shuddhi.panchanga_shuddhi_from_longitudes(
            sun_sidereal_longitude, moon_sidereal_longitude, **kwargs)

    def panchanga_shuddhi_for_date(self, local_date: date, latitude: float, longitude: float,
            *, timezone: str, natal_nakshatra_index=None,
            policy: _panchanga_shuddhi.PanchangaShuddhiPolicy | None = None):
        """Sunrise-owned source assessment cells using this engine's reader."""
        return _panchanga_shuddhi.panchanga_shuddhi_for_date(local_date, latitude, longitude,
            timezone=timezone, natal_nakshatra_index=natal_nakshatra_index, policy=policy, reader=self._reader)

    def special_muhurta_from_solar_times(self, *, weekday: int, sunrise_jd_ut1=None,
            sunset_jd_ut1=None, half_set_jd_ut1=None, upper_limb_sunset_jd_ut1=None,
            policy: _special_muhurta.SpecialMuhurtaPolicy | None = None):
        """Source-selected Vijaya/Godhuli from caller-owned solar anchors."""
        return _special_muhurta.special_muhurta_from_solar_times(weekday=weekday,
            sunrise_jd_ut1=sunrise_jd_ut1, sunset_jd_ut1=sunset_jd_ut1,
            half_set_jd_ut1=half_set_jd_ut1, upper_limb_sunset_jd_ut1=upper_limb_sunset_jd_ut1, policy=policy)

    def muhurta_yogas_from_longitudes(self, sun_sidereal_longitude: float,
            moon_sidereal_longitude: float, *, weekday: int,
            policy: _special_muhurta.SpecialMuhurtaPolicy | None = None):
        """Selected Muhurta yoga presence, with no reader or ayanamsa conversion."""
        return _special_muhurta.muhurta_yogas_from_longitudes(sun_sidereal_longitude,
            moon_sidereal_longitude, weekday=weekday, policy=policy)

    def special_muhurta_for_date(self, local_date: date, latitude: float, longitude: float,
            *, timezone: str, policy: _special_muhurta.SpecialMuhurtaPolicy | None = None):
        """Seven-name source-selected product using this facade's reader."""
        return _special_muhurta.special_muhurta_for_date(local_date, latitude, longitude,
            timezone=timezone, policy=policy, reader=self._reader)

    def named_muhurta_from_solar_times(
        self, sunrise_jd_ut1: float, sunset_jd_ut1: float | None = None,
        previous_sunset_jd_ut1: float | None = None, *, weekday: int,
        policy: _named_muhurta.NamedMuhurtaPolicy | None = None,
    ) -> _named_muhurta.NamedMuhurtaResult:
        """Named intervals from supplied UT1 solar anchors, Monday=0 weekday."""
        return _named_muhurta.named_muhurta_from_solar_times(
            sunrise_jd_ut1, sunset_jd_ut1, previous_sunset_jd_ut1, weekday=weekday, policy=policy,
        )

    def named_muhurta_for_date(
        self, local_date: date, latitude: float, longitude: float, *, timezone: str,
        policy: _named_muhurta.NamedMuhurtaPolicy | None = None,
    ) -> _named_muhurta.NamedMuhurtaDay:
        """Named intervals for a sunrise date, using this facade's reader."""
        return _named_muhurta.named_muhurta_for_date(
            local_date, latitude, longitude, timezone=timezone, policy=policy, reader=self._reader,
        )

    def sayanadi_avastha(self, planet, sidereal_longitudes, lagna_sidereal_lon,
                         birth_ghati=None, first_syllable_value=None, *, context=None):
        """Source-owned standalone Sayanadi with canonical arithmetic trace."""
        return _avasthas.sayanadi_avastha(planet, sidereal_longitudes, lagna_sidereal_lon,
                                         birth_ghati, first_syllable_value, context=context)

    def evaluate_avasthas(self, sidereal_longitudes, lagna_sidereal_lon, policy=None,
                          node_longitudes=None, sayanadi_context=None):
        """Four classical families, with optional complete Sayanadi context."""
        return _avasthas.evaluate_avasthas(sidereal_longitudes, lagna_sidereal_lon,
                                          policy, node_longitudes, sayanadi_context)

    def avasthas_for_datetime(self, birth, latitude, longitude, *, name,
                              timezone_name=None, policy=None, avastha_policy=None):
        """Birth avasthas and previous-sunrise ghati using this reader."""
        return _sayanadi_dated.avasthas_for_datetime(
            birth, latitude, longitude, name=name, timezone_name=timezone_name,
            policy=policy, avastha_policy=avastha_policy, reader=self._reader,
        )

    def panchanga(self, chart, ayanamsa_system: str | None = None, policy=None):
        """Compute Panchanga truth from a chart's Sun and Moon positions."""
        facade = _facade_module()
        system = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        sun = chart.planets.get("Sun")
        moon = chart.planets.get("Moon")
        if sun is None or moon is None:
            raise ValueError("Sun and Moon must be present in chart for Panchanga")
        return _panchanga._panchanga_from_utc(
            sun.longitude,
            moon.longitude,
            chart.jd_ut,
            ayanamsa_system=system,
            policy=policy,
        )

    def panchanga_profile(self, result):
        """Build the Panchanga profile for an existing Panchanga result."""
        return _facade_module().panchanga_profile(result)

    def lunar_month_at(self, jd_ut1: float, *, policy=None):
        """Source-declared lunation context with this engine's reader."""
        return _lunar_month.lunar_month_at(jd_ut1, policy=policy, reader=self._reader)

    def observance_catalogue(self):
        """Return source admission for the finite observance catalogue."""
        return _observances.observance_catalogue()

    def evaluate_observance(self, rule_id: _observances.ObservanceRuleId,
                            local_date: date, latitude: float, longitude: float, *,
                            timezone: str,
                            fasting_context: _observances.ObservanceFastingContext | None = None,
                            ) -> _observances.ObservanceResult:
        """Evaluate one named local observance using this engine's ephemeris reader."""
        return _observances.evaluate_observance(
            rule_id, local_date, latitude, longitude, timezone=timezone,
            fasting_context=fasting_context, reader=self._reader,
        )

    def find_muhurta_windows(self, start_jd_ut1: float, end_jd_ut1: float, *,
                             janma_moon_sidereal_lon=None, policy=None):
        """Complete bounded sampled Muhurta search using this engine's reader."""
        _muhurta_search._search_arguments(start_jd_ut1, end_jd_ut1,
                                           janma_moon_sidereal_lon, policy)
        return _muhurta_search.find_muhurta_windows(
            start_jd_ut1, end_jd_ut1, janma_moon_sidereal_lon=janma_moon_sidereal_lon,
            policy=policy, reader=self._muhurta_reader(),
        )

    def muhurta_score_for_chart(self, chart, *, janma_moon_sidereal_lon=None,
                                ayanamsa_system="Lahiri", policy=None):
        """Score supplied tropical chart inputs with this reader for live anchors."""
        return _muhurta_search.muhurta_score_for_chart(
            chart, janma_moon_sidereal_lon=janma_moon_sidereal_lon,
            ayanamsa_system=ayanamsa_system, policy=policy, reader=self._muhurta_reader(),
        )

    def _muhurta_reader(self):
        try:
            return self._reader
        except MissingEphemerisKernelError as exc:
            raise _muhurta_search.MuhurtaResourceError(
                "this Moira instance has no Muhurta planetary reader",
            ) from exc

    def gochara_at(self, natal_jd_ut1: float, transit_jd_ut1: float, *,
                   birth_location=None, policy=None):
        """Complete date-derived Gochar with this engine's reader at both epochs."""
        return _gochara_dated.gochara_at(
            natal_jd_ut1, transit_jd_ut1, birth_location=birth_location,
            policy=policy, reader=self._reader,
        )

    def gochara_for_datetimes(self, natal_dt: datetime, transit_dt: datetime, *,
                             birth_location=None, policy=None):
        """Gochar from two aware civil instants, converted once to UT1."""
        return _gochara_dated.gochara_for_datetimes(
            natal_dt, transit_dt, birth_location=birth_location,
            policy=policy, reader=self._reader,
        )

    def gochara_windows(self, natal_jd_ut1, start_jd_ut1, end_jd_ut1, *,
                        birth_location=None, policy=None, search_policy=None, subjects=None):
        """Bounded seven-body sidereal windows using this engine's reader."""
        _gochara_windows._admit(natal_jd_ut1, start_jd_ut1, end_jd_ut1, birth_location,
            _gochara_dated.DEFAULT_GOCHARA_DATE_POLICY if policy is None else policy,
            _gochara_windows.GocharaWindowSearchPolicy() if search_policy is None else search_policy,
            subjects)
        try:
            reader = self._reader
        except MissingEphemerisKernelError as exc:
            raise _gochara_dated.GocharaResourceError("this Moira instance has no Gochar planetary reader") from exc
        return _gochara_windows.gochara_windows(
            natal_jd_ut1, start_jd_ut1, end_jd_ut1, birth_location=birth_location,
            policy=policy, search_policy=search_policy, subjects=subjects, reader=reader)

    def gochara_windows_for_datetimes(self, natal_dt, start_dt, end_dt, *,
                                     birth_location=None, policy=None, search_policy=None, subjects=None):
        """Three aware civil instants, each converted once to UT1."""
        values = (natal_dt, start_dt, end_dt)
        result = self.gochara_windows(*_gochara_windows._civil_epochs(values),
            birth_location=birth_location, policy=policy, search_policy=search_policy, subjects=subjects)
        return _gochara_windows._civil_receipt(result, values)

    @staticmethod
    def gochara_window_capabilities():
        """Discover bounded Gochar window policy without acquiring a kernel."""
        return _gochara_windows.gochara_window_capabilities()

    def daily_panchanga(self, local_date: date, latitude: float, longitude: float,
                        *, timezone: str, policy=None):
        """Compute a sunrise-owned daily Panchanga with this facade's reader."""
        return _daily_panchanga.daily_panchanga(
            local_date, latitude, longitude, timezone=timezone,
            policy=policy, reader=self._reader,
        )

    def choghadiya_from_solar_times(self, *, weekday, sunrise_jd_ut1, sunset_jd_ut1, next_sunrise_jd_ut1):
        """Build the local weekday's two Choghadiya arcs from supplied UT1 anchors."""
        return _choghadiya.choghadiya_from_solar_times(
            weekday=weekday, sunrise_jd_ut1=sunrise_jd_ut1, sunset_jd_ut1=sunset_jd_ut1,
            next_sunrise_jd_ut1=next_sunrise_jd_ut1,
        )

    def choghadiya_for_date(
        self, local_date, latitude, longitude, *, timezone,
        sunrise_definition=_daily_panchanga.PanchangaSunriseDefinition.RASHTRIYA_UPPER_LIMB,
    ):
        """Build a sunrise-owned Choghadiya schedule with the facade reader."""
        return _choghadiya.choghadiya_for_date(
            local_date, latitude, longitude, timezone=timezone,
            sunrise_definition=sunrise_definition, reader=self._reader,
        )

    def prashna_sphutas(self, *, lagna, moon, gulika, sun, rahu):
        """Evaluate the three Prasna Marga sphutas from supplied longitudes."""
        return _prashna.prashna_sphutas(lagna=lagna, moon=moon, gulika=gulika, sun=sun, rahu=rahu)

    def prashna_sphutas_for_datetime(
        self, dt, latitude, longitude, *, timezone, rahu_mode, ayanamsa_system="Lahiri",
        sunrise_definition=_daily_panchanga.PanchangaSunriseDefinition.RASHTRIYA_UPPER_LIMB,
    ):
        """Evaluate the sphutas from a reader-bound question chart and Māndi clock."""
        return _prashna.prashna_sphutas_for_datetime(
            dt, latitude, longitude, timezone=timezone, rahu_mode=rahu_mode,
            ayanamsa_system=ayanamsa_system, sunrise_definition=sunrise_definition, reader=self._reader,
        )

    def special_lagnas(self, sun_sidereal_longitude: float, elapsed_seconds: float):
        """Compute Special Lagnas from a resolved sunrise seed and elapsed time."""
        return _special_lagnas.special_lagnas(sun_sidereal_longitude, elapsed_seconds)

    def special_lagnas_for_datetime(
        self,
        dt: datetime,
        latitude: float,
        longitude: float,
        *,
        timezone: str,
        ayanamsa_system: str = "Lahiri",
        sunrise_definition=_daily_panchanga.PanchangaSunriseDefinition.RASHTRIYA_UPPER_LIMB,
    ):
        """Compute Special Lagnas using this facade's reader for solar evidence."""
        return _special_lagnas.special_lagnas_for_datetime(
            dt, latitude, longitude, timezone=timezone, ayanamsa_system=ayanamsa_system,
            sunrise_definition=sunrise_definition, reader=self._reader,
        )

    def pancha_pakshi_profiles(
        self,
    ) -> tuple[_pancha_pakshi.PanchaPakshiProfileDescriptor, ...]:
        """List named Pancha Pakshi profiles without selecting a default."""
        return _pancha_pakshi.available_pancha_pakshi_profiles()

    def pancha_pakshi_uromarisi_constitution_status(
        self,
    ) -> _pancha_pakshi.PanchaPakshiUromarisiConstitutionStatus:
        """Return public governance metadata without private research data."""

        return _pancha_pakshi.pancha_pakshi_uromarisi_constitution_status()

    def pancha_pakshi_profile_info(
        self,
        profile_id: str,
    ) -> _pancha_pakshi.PanchaPakshiProfileInfo:
        """Describe one explicitly named Pancha Pakshi profile."""
        return _pancha_pakshi.pancha_pakshi_profile_info(profile_id)

    def pancha_pakshi_astronomical_paksha(
        self,
        profile_id: str,
        dt: datetime,
    ) -> _pancha_pakshi.PanchaPakshiAstronomicalPakshaInference:
        """Infer the source-mapped Paksha from geocentric lunar phase."""

        facade = _facade_module()
        return _pancha_pakshi._pancha_pakshi_astronomical_paksha_from_utc(
            profile_id,
            facade.jd_from_datetime(dt),
            reader=self._reader,
        )

    def pancha_pakshi_natal_moon_identity(
        self,
        profile_id: str,
        dt: datetime,
    ) -> _pancha_pakshi.PanchaPakshiNatalMoonIdentity:
        """Apply the named source table through the fixed natal-Moon policy."""

        facade = _facade_module()
        return _pancha_pakshi._pancha_pakshi_natal_moon_identity_from_utc(
            profile_id,
            facade.jd_from_datetime(dt),
            reader=self._reader,
        )

    def pancha_pakshi_nakshatra_bird_mapping(
        self,
        profile_id: str,
        *,
        profile_paksha: _pancha_pakshi.PanchaPakshiPaksha,
        nakshatra_index: int,
    ) -> _pancha_pakshi.PanchaPakshiNakshatraBirdMapping:
        """Return one source-table cell without applying natal-Moon policy."""

        return _pancha_pakshi.pancha_pakshi_nakshatra_bird_mapping(
            profile_id,
            profile_paksha=profile_paksha,
            nakshatra_index=nakshatra_index,
        )

    def pancha_pakshi_padu_bird_mapping(
        self,
        profile_id: str,
        *,
        profile_paksha: _pancha_pakshi.PanchaPakshiPaksha,
        weekday: _pancha_pakshi.PanchaPakshiWeekday,
    ) -> _pancha_pakshi.PanchaPakshiPaduBirdMapping:
        """Return one source-attested Paksha-and-weekday Padu bird."""

        return _pancha_pakshi.pancha_pakshi_padu_bird_mapping(
            profile_id,
            profile_paksha=profile_paksha,
            weekday=weekday,
        )

    def pancha_pakshi_adhikara_bird_mapping(
        self,
        profile_id: str,
        *,
        profile_paksha: _pancha_pakshi.PanchaPakshiPaksha,
        half: _pancha_pakshi.PanchaPakshiHalf,
        weekday: _pancha_pakshi.PanchaPakshiWeekday,
    ) -> _pancha_pakshi.PanchaPakshiAdhikaraBirdMapping:
        """Return the authority bird for the explicitly selected half."""

        return _pancha_pakshi.pancha_pakshi_adhikara_bird_mapping(
            profile_id, profile_paksha=profile_paksha, half=half, weekday=weekday
        )

    def pancha_pakshi_sookshma_temporal_selection(
        self,
        profile_id: str,
        *,
        policy_id: _pancha_pakshi.PanchaPakshiSookshmaSelectorPolicyId,
        parent_activity: _pancha_pakshi.PanchaPakshiActivity,
        elapsed_nazhigai: Fraction,
    ) -> _pancha_pakshi.PanchaPakshiSookshmaSelection:
        """Select one exact Sookshma interval under a caller-named policy."""

        return _pancha_pakshi.pancha_pakshi_sookshma_temporal_selection(
            profile_id,
            policy_id=policy_id,
            parent_activity=parent_activity,
            elapsed_nazhigai=elapsed_nazhigai,
        )

    def pancha_pakshi_sookshma_bird_selection(
        self,
        profile_id: str,
        *,
        policy_id: _pancha_pakshi.PanchaPakshiSookshmaSelectorPolicyId,
        subject_bird: _pancha_pakshi.PanchaPakshiBird,
        parent_activity: _pancha_pakshi.PanchaPakshiActivity,
        elapsed_nazhigai: Fraction,
    ) -> _pancha_pakshi.PanchaPakshiSookshmaBirdSelection:
        """Select subordinate birds for the caller's subject and exact samam offset."""

        return _pancha_pakshi.pancha_pakshi_sookshma_bird_selection(
            profile_id,
            policy_id=policy_id,
            subject_bird=subject_bird,
            parent_activity=parent_activity,
            elapsed_nazhigai=elapsed_nazhigai,
        )

    def pancha_pakshi_sarasvati_nominal_schedule(
        self,
        profile_id: str,
        *,
        profile_paksha: _pancha_pakshi.PanchaPakshiPaksha,
        half: _pancha_pakshi.PanchaPakshiHalf,
        weekday: _pancha_pakshi.PanchaPakshiWeekday,
    ) -> _pancha_pakshi.PanchaPakshiSarasvatiNominalSchedule:
        """Return the five samams of concurrent main bird activities."""

        return _pancha_pakshi.pancha_pakshi_sarasvati_nominal_schedule(
            profile_id, profile_paksha=profile_paksha, half=half, weekday=weekday
        )

    def pancha_pakshi_sarasvati_schedule_sookshma_selection(
        self,
        schedule_profile_id: str,
        selector_profile_id: str,
        *,
        profile_paksha: _pancha_pakshi.PanchaPakshiPaksha,
        half: _pancha_pakshi.PanchaPakshiHalf,
        weekday: _pancha_pakshi.PanchaPakshiWeekday,
        samam_index: int,
        subject_bird: _pancha_pakshi.PanchaPakshiBird,
        elapsed_nazhigai: Fraction,
    ) -> _pancha_pakshi.PanchaPakshiSarasvatiScheduleSookshmaSelection:
        """Select one subordinate bird and activity within an explicit nominal samam."""

        return _pancha_pakshi.pancha_pakshi_sarasvati_schedule_sookshma_selection(
            schedule_profile_id,
            selector_profile_id,
            profile_paksha=profile_paksha,
            half=half,
            weekday=weekday,
            samam_index=samam_index,
            subject_bird=subject_bird,
            elapsed_nazhigai=elapsed_nazhigai,
        )

    def pancha_pakshi_schedule_sookshma_temporal_selection(
        self,
        schedule_profile_id: str,
        selector_profile_id: str,
        *,
        profile_paksha: _pancha_pakshi.PanchaPakshiPaksha,
        half: _pancha_pakshi.PanchaPakshiHalf,
        weekday: _pancha_pakshi.PanchaPakshiWeekday,
        samam_index: int,
        subject_bird: _pancha_pakshi.PanchaPakshiBird,
        selector_policy_id: (
            _pancha_pakshi.PanchaPakshiSookshmaSelectorPolicyId
        ),
        elapsed_nazhigai: Fraction,
    ) -> _pancha_pakshi.PanchaPakshiScheduleSookshmaSelection:
        """Compose one named schedule samam with an explicit selector."""

        return (
            _pancha_pakshi
            .pancha_pakshi_schedule_sookshma_temporal_selection(
                schedule_profile_id,
                selector_profile_id,
                profile_paksha=profile_paksha,
                half=half,
                weekday=weekday,
                samam_index=samam_index,
                subject_bird=subject_bird,
                selector_policy_id=selector_policy_id,
                elapsed_nazhigai=elapsed_nazhigai,
            )
        )

    def pancha_pakshi_civil_time_sookshma_selection(
        self,
        schedule_profile_id: str,
        selector_profile_id: str,
        dt: datetime,
        latitude: float,
        longitude: float,
        *,
        profile_paksha: _pancha_pakshi.PanchaPakshiPaksha,
        subject_bird: _pancha_pakshi.PanchaPakshiBird,
        timing_policy_id: _pancha_pakshi.PanchaPakshiSookshmaTimingPolicyId,
        selector_policy_id: (
            _pancha_pakshi.PanchaPakshiSookshmaSelectorPolicyId
        ),
    ) -> _pancha_pakshi.PanchaPakshiCivilTimeSookshmaSelection:
        """Route one aware instant through explicit timing and selector policy."""

        facade = _facade_module()
        return (
            _pancha_pakshi
            ._pancha_pakshi_civil_time_sookshma_selection_from_utc(
                schedule_profile_id,
                selector_profile_id,
                facade.jd_from_datetime(dt),
                latitude,
                longitude,
                profile_paksha=profile_paksha,
                subject_bird=subject_bird,
                timing_policy_id=timing_policy_id,
                selector_policy_id=selector_policy_id,
                reader=self._reader,
            )
        )

    def pancha_pakshi_first_eat_bird_mapping(
        self,
        profile_id: str,
        *,
        profile_paksha: _pancha_pakshi.PanchaPakshiPaksha,
        half: _pancha_pakshi.PanchaPakshiHalf,
        weekday: _pancha_pakshi.PanchaPakshiWeekday,
    ) -> _pancha_pakshi.PanchaPakshiFirstEatBirdMapping:
        """Return one source generator's weekday first-samam EAT seed."""

        return _pancha_pakshi.pancha_pakshi_first_eat_bird_mapping(
            profile_id,
            profile_paksha=profile_paksha,
            half=half,
            weekday=weekday,
        )

    def pancha_pakshi_identity_from_initial_vowel(
        self,
        profile_id: str,
        initial_vowel: str,
    ) -> _pancha_pakshi.PanchaPakshiInitialVowelIdentity:
        """Resolve a source-scoped aksara identity for a named profile."""
        return _pancha_pakshi.pancha_pakshi_identity_from_initial_vowel(
            profile_id,
            initial_vowel,
        )

    def pancha_pakshi_directed_relationship(
        self,
        profile_id: str,
        subject: _pancha_pakshi.PanchaPakshiBird,
        target: _pancha_pakshi.PanchaPakshiBird,
    ) -> _pancha_pakshi.PanchaPakshiDirectedRelationship:
        """Resolve one stored directed relationship without reciprocity inference."""
        return _pancha_pakshi.pancha_pakshi_directed_relationship(
            profile_id,
            subject,
            target,
        )

    def pancha_pakshi_schedule(
        self,
        profile_id: str,
        *,
        paksha: _pancha_pakshi.PanchaPakshiPaksha,
        half: _pancha_pakshi.PanchaPakshiHalf,
        weekday: _pancha_pakshi.PanchaPakshiWeekday,
    ) -> _pancha_pakshi.PanchaPakshiSchedule:
        """Generate one exact nominal schedule from a named source profile."""
        return _pancha_pakshi.pancha_pakshi_schedule(
            profile_id,
            paksha=paksha,
            half=half,
            weekday=weekday,
        )

    def pancha_pakshi_local_solar_context(
        self,
        profile_id: str,
        dt: datetime,
        latitude: float,
        longitude: float,
        *,
        paksha: _pancha_pakshi.PanchaPakshiPaksha,
    ) -> _pancha_pakshi.PanchaPakshiLocalSolarContext:
        """Route an explicit Paksha through the enclosing local solar day."""

        facade = _facade_module()
        return _pancha_pakshi._pancha_pakshi_local_solar_context_from_utc(
            profile_id,
            facade.jd_from_datetime(dt),
            latitude,
            longitude,
            paksha=paksha,
            reader=self._reader,
        )

    def pancha_pakshi_fixed_clock_materialization(
        self,
        profile_id: str,
        dt: datetime,
        latitude: float,
        longitude: float,
        *,
        paksha: _pancha_pakshi.PanchaPakshiPaksha,
    ) -> _pancha_pakshi.PanchaPakshiFixedClockMaterialization:
        """Materialize fixed offsets from the governing solar-half start."""

        facade = _facade_module()
        return _pancha_pakshi._pancha_pakshi_fixed_clock_materialization_from_utc(
            profile_id,
            facade.jd_from_datetime(dt),
            latitude,
            longitude,
            paksha=paksha,
            reader=self._reader,
        )

    def pancha_pakshi_fixed_clock_current_cell(
        self,
        profile_id: str,
        dt: datetime,
        latitude: float,
        longitude: float,
        *,
        paksha: _pancha_pakshi.PanchaPakshiPaksha,
    ) -> _pancha_pakshi.PanchaPakshiFixedClockCurrentCellSelection:
        """Select the current fixed-clock cell after solar-half routing."""

        facade = _facade_module()
        return _pancha_pakshi._pancha_pakshi_fixed_clock_current_cell_from_utc(
            profile_id,
            facade.jd_from_datetime(dt),
            latitude,
            longitude,
            paksha=paksha,
            reader=self._reader,
        )

    def pancha_pakshi_solar_proportional_materialization(
        self,
        profile_id: str,
        dt: datetime,
        latitude: float,
        longitude: float,
        *,
        paksha: _pancha_pakshi.PanchaPakshiPaksha,
    ) -> _pancha_pakshi.PanchaPakshiSolarProportionalMaterialization:
        """Map nominal offsets proportionally over the governing solar half."""

        facade = _facade_module()
        return _pancha_pakshi._pancha_pakshi_solar_proportional_materialization_from_utc(
            profile_id,
            facade.jd_from_datetime(dt),
            latitude,
            longitude,
            paksha=paksha,
            reader=self._reader,
        )

    def pancha_pakshi_solar_proportional_current_cell(
        self,
        profile_id: str,
        dt: datetime,
        latitude: float,
        longitude: float,
        *,
        paksha: _pancha_pakshi.PanchaPakshiPaksha,
    ) -> _pancha_pakshi.PanchaPakshiSolarProportionalCurrentCellSelection:
        """Select the current cell from the proportional solar-half partition."""

        facade = _facade_module()
        return _pancha_pakshi._pancha_pakshi_solar_proportional_current_cell_from_utc(
            profile_id,
            facade.jd_from_datetime(dt),
            latitude,
            longitude,
            paksha=paksha,
            reader=self._reader,
        )

    def shadbala(
        self,
        sidereal_longitudes: dict[str, float],
        planet_speeds: dict[str, float],
        houses,
        jd: float,
        tithi_number: int,
        vara_lord: str,
        is_day: bool,
        ayanamsa_system: str = "Lahiri",
        hora_lord: str | None = None,
        planet_latitudes: dict[str, float] | None = None,
        *, context=None, policy=None,
    ):
        """Compute Shadbala from caller-supplied sidereal chart truth."""
        return _facade_module().shadbala(
            sidereal_longitudes,
            planet_speeds,
            houses,
            jd,
            tithi_number,
            vara_lord,
            is_day,
            ayanamsa_system=ayanamsa_system,
            hora_lord=hora_lord,
            planet_latitudes=planet_latitudes,
            context=context, policy=policy,
        )

    def shadbala_context(self, jd: float, latitude: float, longitude: float, *,
                         ayanamsa_system: str | None = None, hora_lord: str | None = None,
                         jd_utc: float | None = None, policy=None):
        """Derive immutable Shadbala evidence through this engine's reader."""
        system = ayanamsa_system if ayanamsa_system is not None else (
            'Lahiri' if policy is None else policy.ayanamsa_system
        )
        return _shadbala.derive_shadbala_context(jd, latitude, longitude,
            ayanamsa_system=system, hora_lord=hora_lord,
            jd_utc=jd_utc, reader=self._reader,
            calculation_profile='moira' if policy is None else policy.calculation_profile,
            hora_timezone=None if policy is None else policy.hora_timezone)

    def shadbala_for_chart(
        self,
        chart,
        houses,
        *,
        ayanamsa_system: str | None = None,
        is_day: bool | None = None,
        hora_lord: str | None = None,
        planet_latitudes: dict[str, float] | None = None,
        context=None, policy=None,
        observer_latitude: float | None = None,
        observer_longitude: float | None = None,
    ):
        """Compute Shadbala using an existing chart, houses, and Panchanga truth."""
        facade = _facade_module()
        system = ayanamsa_system if ayanamsa_system is not None else (
            facade.Ayanamsa.LAHIRI if policy is None else policy.ayanamsa_system
        )
        jd_ut1 = facade.utc_to_ut1(chart.jd_ut)
        if context is None:
            if observer_latitude is None or observer_longitude is None:
                raise _shadbala.ShadbalaContextError('chart Shadbala requires observer coordinates or explicit context')
            context = self.shadbala_context(jd_ut1, observer_latitude, observer_longitude,
                ayanamsa_system=system, hora_lord=hora_lord, jd_utc=chart.jd_ut, policy=policy)
        seven = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
        sidereal_longitudes = self._sidereal_longitudes_from_chart(
            chart,
            seven,
            ayanamsa_system=system,
            _jd_ut1=jd_ut1,
        )
        planet_speeds = {
            planet: chart.planets[planet].speed
            for planet in seven
        }
        if planet_latitudes is None:
            planet_latitudes = {
                planet: chart.planets[planet].latitude
                for planet in seven
            }
        panchanga_result = self.panchanga(chart, ayanamsa_system=system)
        vara_lord = (
            context.vara_lord if context.vara_basis == "raman_ahargana"
            else panchanga_result.vara_lord
        )
        day_chart = (
            context.is_day
            if is_day is None
            else is_day
        )
        return facade.shadbala(
            sidereal_longitudes,
            planet_speeds,
            houses,
            jd_ut1,
            panchanga_result.tithi.number,
            vara_lord,
            day_chart,
            ayanamsa_system=system,
            hora_lord=hora_lord,
            planet_latitudes=planet_latitudes,
            context=context, policy=policy,
        )

    def shadbala_profile(self, result):
        """Build the aggregate Shadbala chart profile."""
        return _facade_module().shadbala_chart_profile(result)

    def shadbala_condition(self, planet_result):
        """Build one planet's Shadbala condition profile."""
        return _facade_module().shadbala_condition_profile(planet_result)

    def shadbala_network(self, result, wars=()):
        """Build the Shadbala network profile."""
        return _shadbala.shadbala_network_profile(result, wars)

    def bhava_bala(
        self,
        shadbala_result,
        sidereal_longitudes: dict[str, float],
        houses,
    ):
        """Compute Bhava Bala (house strength, Raman Part II) from an
        existing Shadbala result and the chart truth that produced it."""
        return _facade_module().bhava_bala(
            shadbala_result,
            sidereal_longitudes,
            houses,
        )

    def bhava_bala_for_chart(
        self,
        chart,
        houses,
        *,
        ayanamsa_system: str | None = None,
        is_day: bool | None = None,
        hora_lord: str | None = None,
        planet_latitudes: dict[str, float] | None = None,
        context=None, policy=None,
        observer_latitude: float | None = None,
        observer_longitude: float | None = None,
    ):
        """Compute Bhava Bala using an existing chart and houses, deriving
        the prerequisite Shadbala internally via ``shadbala_for_chart``."""
        facade = _facade_module()
        seven = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
        graha_result = self.shadbala_for_chart(
            chart,
            houses,
            ayanamsa_system=ayanamsa_system,
            is_day=is_day,
            hora_lord=hora_lord,
            planet_latitudes=planet_latitudes,
            context=context, policy=policy,
            observer_latitude=observer_latitude, observer_longitude=observer_longitude,
        )
        sidereal_longitudes = self._sidereal_longitudes_from_chart(
            chart,
            seven,
            ayanamsa_system=graha_result.ayanamsa_system,
        )
        return facade.bhava_bala(graha_result, sidereal_longitudes, houses)

    def jaimini_karakas(
        self,
        sidereal_longitudes: dict[str, float],
        scheme: int = 7,
        policy=None,
    ):
        """Compute Jaimini Chara Karakas from caller-supplied sidereal longitudes."""
        return _facade_module().jaimini_karakas(
            sidereal_longitudes,
            scheme=scheme,
            policy=policy,
        )

    def jaimini_karakas_for_chart(
        self,
        chart,
        *,
        ayanamsa_system: str | None = None,
        scheme: int = 7,
        policy=None,
    ):
        """Compute Jaimini Chara Karakas from an existing chart."""
        facade = _facade_module()
        system = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        bodies = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]
        if scheme == 8 or (policy is not None and getattr(policy, "scheme", scheme) == 8):
            bodies.append("Rahu")
        return facade.jaimini_karakas(
            self._sidereal_longitudes_from_chart(
                chart,
                bodies,
                ayanamsa_system=system,
            ),
            scheme=scheme,
            policy=policy,
        )

    def jaimini_profile(self, result):
        """Build a Jaimini chart profile from a karaka result."""
        return _facade_module().jaimini_chart_profile(result)

    def jaimini_pair(self, result, role_a: str, role_b: str):
        """Build a relation profile for two Jaimini karaka roles."""
        return _facade_module().karaka_pair(result, role_a, role_b)

    def ashtakavarga(
        self,
        sidereal_longitudes: dict[str, float],
        ayanamsa_system: str | None = None,
        policy=None,
    ):
        """Compute Ashtakavarga from caller-supplied sidereal longitudes."""
        return _facade_module().ashtakavarga(
            sidereal_longitudes,
            ayanamsa_system=ayanamsa_system,
            policy=policy,
        )

    def ashtakavarga_for_chart(
        self,
        chart,
        houses,
        *,
        ayanamsa_system: str | None = None,
        policy=None,
    ):
        """Compute Ashtakavarga from an existing chart and Lagna-bearing houses."""
        facade = _facade_module()
        system = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        jd_ut1 = facade.utc_to_ut1(chart.jd_ut)
        longitudes = self._sidereal_longitudes_from_chart(
            chart,
            ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"),
            ayanamsa_system=system,
            _jd_ut1=jd_ut1,
        )
        longitudes["Lagna"] = facade.tropical_to_sidereal(
            houses.asc,
            jd_ut1,
            system=system,
        )
        return facade.ashtakavarga(
            longitudes,
            ayanamsa_system=system,
            policy=policy,
        )

    def ashtakavarga_profile(self, result, policy=None):
        """Build an aggregate Ashtakavarga chart profile."""
        return _facade_module().ashtakavarga_chart_profile(result, policy)

    def ashtakavarga_sign_profile(self, bhinna, sign_idx: int, policy=None):
        """Build one sign's Ashtakavarga strength profile."""
        return _facade_module().sign_strength_profile(bhinna, sign_idx, policy)

    def ashtakavarga_transit_strength(self, planet: str, transit_sign_index: int, bhinna):
        """Return the Ashtakavarga rekha count for a planet transiting a sign."""
        return _facade_module().transit_strength(planet, transit_sign_index, bhinna)

    def _varga_function(self, varga: str, *, d60_method=_varga.D60Method.HARMONIC):
        _varga._require_d60_full_point(d60_method)
        if varga not in self._SHODASHVARGA_SELECTORS:
            raise ValueError(f"unknown varga selector: {varga!r}")
        if d60_method is not _varga.D60Method.HARMONIC:
            if varga != "shashtiamsha":
                raise ValueError("nondefault d60_method applies only to shashtiamsha")
            return lambda longitude: _varga.shashtiamsha(longitude, d60_method=d60_method)
        return getattr(_varga, varga)

    def varga(self, sidereal_longitude: float, divisor: int, name: str = ""):
        """Compute a generic Varga division from a sidereal longitude."""
        return _facade_module().calculate_varga(sidereal_longitude, divisor, name)

    def varga_named(self, sidereal_longitude: float, varga: str, *, d60_method=_varga.D60Method.HARMONIC):
        """Compute one named Varga from a sidereal longitude."""
        return self._varga_function(varga, d60_method=d60_method)(sidereal_longitude)

    def d60_sign(self, sidereal_longitude: float, *, method=_varga.D60Method.HARMONIC):
        """Return an explicitly selected sign-only D60 result."""
        return _varga.d60_sign(sidereal_longitude, method=method)

    def varga_sign(
        self,
        sidereal_longitude: float,
        division: int,
        *,
        profile: _varga.VargaPlacementProfile,
    ) -> _varga.VargaSignPlacement:
        """Select one divisional sign under the explicitly named source profile."""
        return _varga.varga_sign(sidereal_longitude, division, profile=profile)

    def classical_shodashavarga(
        self,
        sidereal_longitude: float,
        *,
        profile: _varga.VargaPlacementProfile,
    ) -> _varga.ClassicalShodashavarga:
        """Calculate the ordered classical sixteen sign placements."""
        return _varga.classical_shodashavarga(sidereal_longitude, profile=profile)

    def vimshopaka_bala(
        self, planet: str, sidereal_longitudes: dict[str, float], group: str = "shodashavarga",
        *, d60_method: _varga.D60Method | None = None,
        placement_profile: _varga.VargaPlacementProfile | None = None,
    ) -> _varga.VimshopakaBala:
        """Score one planet using the selected dignity and varga placement rules."""
        return _varga.vimshopaka_bala(
            planet, sidereal_longitudes, group,
            d60_method=d60_method, placement_profile=placement_profile,
        )

    def vimshopaka_all(
        self, sidereal_longitudes: dict[str, float], group: str = "shodashavarga",
        *, d60_method: _varga.D60Method | None = None,
        placement_profile: _varga.VargaPlacementProfile | None = None,
    ) -> dict[str, _varga.VimshopakaBala]:
        """Score all supplied planets using the selected varga placement rules."""
        return _varga.vimshopaka_all(
            sidereal_longitudes, group, d60_method=d60_method, placement_profile=placement_profile,
        )

    def varga_for_chart(
        self,
        chart,
        body: str,
        varga: str,
        *,
        ayanamsa_system: str | None = None,
        d60_method=_varga.D60Method.HARMONIC,
    ):
        """Compute one named Varga for one body in an existing chart."""
        function = self._varga_function(varga, d60_method=d60_method)
        facade = _facade_module()
        system = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        sidereal = self._sidereal_longitudes_from_chart(
            chart,
            (body,),
            ayanamsa_system=system,
        )[body]
        return function(sidereal)

    def khara_divisions(self, moon_sidereal_longitude, lagna_sidereal_longitude):
        """Count the 64th Navamsa from the Moon and the 22nd Drekkana from Lagna."""
        return _khara.khara_divisions(moon_sidereal_longitude, lagna_sidereal_longitude)

    def khara_divisions_for_chart(self, chart, *, tropical_lagna, ayanamsa_system="Lahiri"):
        """Use a chart's geocentric Moon and its co-epoch tropical Lagna."""
        if "Moon" in chart.planets and chart.planets["Moon"].is_topocentric:
            raise ValueError("Khara divisions require a geocentric Moon")
        jd_ut1 = _facade_module().utc_to_ut1(chart.jd_ut)
        moon = self._sidereal_longitudes_from_chart(
            chart, ("Moon",), ayanamsa_system=ayanamsa_system, _jd_ut1=jd_ut1,
        )["Moon"]
        lagna = self.tropical_to_sidereal(
            _varga._normalize_longitude(tropical_lagna), jd_ut1, system=ayanamsa_system,
        )
        return self.khara_divisions(moon, lagna)

    def pushkara(self, sidereal_longitude: float, *, bhaga_profile: _pushkara.PushkaraBhagaProfile):
        """Evaluate both Pushkara techniques for one input sidereal longitude."""
        return _pushkara.pushkara(sidereal_longitude, bhaga_profile=bhaga_profile)

    def pushkara_for_chart(
        self, chart, body: str, *, bhaga_profile: _pushkara.PushkaraBhagaProfile,
        ayanamsa_system: str = "Lahiri",
    ):
        """Evaluate the selected body's sidereal longitude in an existing chart."""
        value = self._sidereal_longitudes_from_chart(chart, (body,), ayanamsa_system=ayanamsa_system)[body]
        return self.pushkara(value, bhaga_profile=bhaga_profile)

    def shodashvarga(self, sidereal_longitude: float, *, d60_method=_varga.D60Method.HARMONIC):
        """Compute Moira's admitted Shodashvarga set for one sidereal longitude."""
        _varga._require_d60_full_point(d60_method)
        if d60_method is not _varga.D60Method.HARMONIC:
            # Source profiles own strict circular normalization. Give every
            # division the same canonical input, including the left wrap limit.
            sidereal_longitude = _varga.d60_sign(sidereal_longitude, method=d60_method).longitude
        return {
            selector: self._varga_function(
                selector, d60_method=d60_method if selector == "shashtiamsha" else _varga.D60Method.HARMONIC,
            )(sidereal_longitude)
            for selector in self._SHODASHVARGA_SELECTORS
        }

    def shodashvarga_for_chart(
        self,
        chart,
        body: str,
        *,
        ayanamsa_system: str | None = None,
        d60_method=_varga.D60Method.HARMONIC,
    ):
        """Compute Moira's admitted Shodashvarga set for one chart body."""
        _varga._require_d60_full_point(d60_method)
        facade = _facade_module()
        system = facade.Ayanamsa.LAHIRI if ayanamsa_system is None else ayanamsa_system
        sidereal = self._sidereal_longitudes_from_chart(
            chart,
            (body,),
            ayanamsa_system=system,
        )[body]
        return self.shodashvarga(sidereal, d60_method=d60_method)
