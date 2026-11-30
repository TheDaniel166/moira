"""Explicit inputs for source-defined Shadbala components.

Raman 1996 articles 30, 47-57 and 75 govern the repaired components.
The retained ingress-based year/month lords and osculating Chesta inputs
are separately identified Moira conventions, not Raman's worked ephemeris.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

SEVEN = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
SAPTAVARGAJA_PROFILES = ("raman_1996", "bphs_santhanam_27")
RAMAN_PROFILE = "raman_graha_bhava_balas_1996"
SHADBALA_PROFILES = ("moira", RAMAN_PROFILE)
_RAMAN_MOTION_BODIES = frozenset(SEVEN) - {"Sun", "Moon"}
_RAMAN_AHARGANA_EPOCH = date(1827, 5, 2)
_RAMAN_AHARGANA_AT_EPOCH = 714_404_096_641


class ShadbalaContextError(ValueError):
    """A full strength cannot be computed from missing/incompatible evidence."""


@dataclass(frozen=True, slots=True)
class ShadbalaHora:
    """Evidence for a Hora derived from the owning sunrise."""

    timezone: str | None
    weekday_lord: str
    hour_index: int

    @property
    def date_basis(self) -> str:
        """Identify the civil or local mean date of sunrise."""
        return "local_mean_time" if self.timezone is None else "civil_timezone"


def _local_datetime(jd, longitude, timezone):
    from .julian import datetime_from_jd, utc_datetime_from_ut1

    if timezone is None and longitude is None:
        raise ShadbalaContextError("local mean time requires observer longitude")
    try:
        if timezone is not None:
            return utc_datetime_from_ut1(jd).astimezone(ZoneInfo(timezone))
        return datetime_from_jd(jd + longitude / 360)
    except (ZoneInfoNotFoundError, TypeError, ValueError, OverflowError) as exc:
        raise ShadbalaContextError("invalid local date basis for Shadbala") from exc


def _derived_hora(jd, sunrise_jd, longitude, timezone):
    from .shadbala import _HORA_SEQUENCE, _WEEKDAY_PLANET

    date = _local_datetime(sunrise_jd, longitude, timezone)
    weekday = _WEEKDAY_PLANET[(date.weekday() + 1) % 7]
    hour = math.floor((jd - sunrise_jd) * 24)
    # Compare to representable boundaries to give exact joins to the next hour.
    if jd >= sunrise_jd + (hour + 1) / 24:
        hour += 1
    elif jd < sunrise_jd + hour / 24:
        hour -= 1
    return (
        _HORA_SEQUENCE[(_HORA_SEQUENCE.index(weekday) + hour) % 7],
        ShadbalaHora(timezone, weekday, hour),
    )


def resolve_shadbala_hora(context, explicit, *, derive=False, timezone=None):
    """Bind the selected Hora to the context used for the strength calculation."""
    if explicit is not None:
        if context.hora_lord not in (None, explicit):
            raise ShadbalaContextError("Shadbala context Hora disagrees with explicit lord")
        if context.hora_lord == explicit and context.hora is None:
            return context
        return replace(context, hora_lord=explicit, hora=None)
    if not derive:
        return context
    if context.hora is not None:
        if context.hora.timezone != timezone:
            raise ShadbalaContextError("Shadbala context Hora uses a different date basis")
        return context
    context.require_complete()
    lord, evidence = _derived_hora(
        context.jd, context.sunrise_jd, context.observer_longitude, timezone,
    )
    if context.hora_lord not in (None, lord):
        raise ShadbalaContextError("Shadbala context Hora disagrees with derived lord")
    return replace(context, hora_lord=lord, hora=evidence)


def _finite_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


@dataclass(frozen=True, slots=True)
class RamanStrengthInputs:
    """Ahargaṇa, tropical Sun, and five (planet, mean, true, śīghrocca) rows."""

    ahargana: int
    sun_tropical_longitude: float
    motion: tuple[tuple[str, float, float, float], ...]
    basis: str = "supplied"
    local_date: date | None = None
    timezone: str | None = None

    def __post_init__(self):
        if type(self.ahargana) is not int or self.ahargana < 1:
            raise ShadbalaContextError("Raman strength requires a positive integer Ahargana")
        if not _finite_number(self.sun_tropical_longitude) or not 0 <= self.sun_tropical_longitude < 360:
            raise ShadbalaContextError("Raman strength requires a tropical Sun longitude")
        if (
            not isinstance(self.motion, tuple)
            or len(self.motion) != 5
            or any(not isinstance(row, tuple) or len(row) != 4 or not isinstance(row[0], str)
                   for row in self.motion)
            or {row[0] for row in self.motion} != _RAMAN_MOTION_BODIES
            or any(not _finite_number(value) or not 0 <= value < 360
                   for row in self.motion for value in row[1:])
        ):
            raise ShadbalaContextError("Raman strength requires five valid raw motion rows")
        if self.basis not in ("supplied", "reader_osculating_projection"):
            raise ShadbalaContextError("unknown Raman input basis")
        if self.basis == "reader_osculating_projection":
            if type(self.local_date) is not date or self.ahargana != (
                _RAMAN_AHARGANA_AT_EPOCH + (self.local_date - _RAMAN_AHARGANA_EPOCH).days
            ):
                raise ShadbalaContextError("Raman Ahargana disagrees with its projected local date")
        elif self.local_date is not None or self.timezone is not None:
            raise ShadbalaContextError("Raman projection date requires reader-derived inputs")

    @property
    def calendar_lords(self) -> tuple[str, str, str]:
        """Raman §§60–62. The zero remainder represents Saturday."""
        from .shadbala import _WEEKDAY_PLANET

        return (
            _WEEKDAY_PLANET[(self.ahargana // 360 * 3) % 7],
            _WEEKDAY_PLANET[(self.ahargana // 30 * 2) % 7],
            _WEEKDAY_PLANET[(self.ahargana - 1) % 7],
        )


def select_raman_context(context, *, timezone=None):
    """Resolve the Raman calendar and raw motion into effective chart evidence."""
    from ._shadbala_components import raman_motion_values

    if context.raman_inputs is None:
        raise ShadbalaContextError("Raman profile requires Ahargana and raw motion evidence")
    if context.declination_frame != "raman_kranti":
        raise ShadbalaContextError("Raman profile requires its Kranti declination convention")
    if (context.raman_inputs.basis == "reader_osculating_projection"
            and context.raman_inputs.timezone != timezone):
        raise ShadbalaContextError("Raman context uses a different local date basis")
    year, month, day = context.raman_inputs.calendar_lords
    motion = raman_motion_values(context.raman_inputs, dict(context.sidereal_longitudes))
    return replace(
        context, abda_lord=year, masa_lord=month, vara_lord=day,
        vara_basis="raman_ahargana", vara_jd_utc=None,
        chesta_values=tuple((p, motion[p]) for p in SEVEN),
    )


@dataclass(frozen=True, slots=True)
class ShadbalaContext:
    """Immutable, same-epoch geometry and motion evidence; angles in degrees.

    Supplied contexts do not query an ephemeris. None solar endpoints mean
    Tribhaga is unavailable: callers can inspect the context, but cannot
    claim a full Shadbala or sufficiency ranking from it.
    """

    jd: float
    ayanamsa_system: str
    sidereal_longitudes: tuple[tuple[str, float], ...]
    declinations: tuple[tuple[str, float], ...]
    chesta_values: tuple[tuple[str, float], ...]
    local_apparent_day_fraction: float
    sunrise_jd: float | None
    sunset_jd: float | None
    next_sunrise_jd: float | None
    abda_lord: str
    masa_lord: str
    vara_lord: str
    hora_lord: str | None = None
    provenance: str = "supplied"
    observer_latitude: float | None = None
    observer_longitude: float | None = None
    longitude_frame: str = "apparent_geocentric_true_ecliptic_of_date_sidereal"
    declination_frame: str = "apparent_geocentric_true_equator_of_date"
    mercury_nature: str = "same_sign_malefic_association"
    vara_basis: str = "supplied"
    vara_jd_utc: float | None = None
    hora: ShadbalaHora | None = None
    raman_inputs: RamanStrengthInputs | None = None

    def __post_init__(self):
        if (
            not _finite_number(self.jd)
            or not isinstance(self.ayanamsa_system, str)
            or not self.ayanamsa_system
        ):
            raise ShadbalaContextError("finite epoch and named ayanamsa required")
        for name, pairs, lower, upper in (
            ("sidereal_longitudes", self.sidereal_longitudes, 0, 360),
            ("declinations", self.declinations, -90, 90),
            ("chesta_values", self.chesta_values, 0, 60),
        ):
            if (
                not isinstance(pairs, tuple)
                or len(pairs) != 7
                or any(not isinstance(p, tuple) or len(p) != 2 for p in pairs)
                or {p for p, _ in pairs} != set(SEVEN)
            ):
                raise ShadbalaContextError(
                    f"{name} must contain seven unique immutable planet pairs"
                )
            for _, value in pairs:
                if (
                    not _finite_number(value)
                    or not lower <= value <= upper
                    or (name == "sidereal_longitudes" and value == upper)
                ):
                    raise ShadbalaContextError(f"invalid {name}")
        f = self.local_apparent_day_fraction
        if not _finite_number(f) or not 0 <= f < 1:
            raise ShadbalaContextError("local apparent solar fraction must be in [0,1)")
        events = (self.sunrise_jd, self.sunset_jd, self.next_sunrise_jd)
        if any(x is not None for x in events):
            if (
                any(not _finite_number(x) for x in events)
                or not events[0] < events[1] < events[2]
                or not events[0] <= self.jd < events[2]
            ):
                raise ShadbalaContextError(
                    "solar events must bracket the epoch in sunrise order"
                )
        for name in ("abda_lord", "masa_lord", "vara_lord", "hora_lord"):
            value = getattr(self, name)
            if value not in SEVEN and not (name == "hora_lord" and value is None):
                raise ShadbalaContextError(f"invalid {name}")
        if self.provenance not in ("supplied", "serving_reader_derived"):
            raise ShadbalaContextError("unknown context provenance")
        if self.raman_inputs is not None:
            if not isinstance(self.raman_inputs, RamanStrengthInputs):
                raise ShadbalaContextError("invalid Raman input evidence")
            self.raman_inputs.__post_init__()
            if self.raman_inputs.basis == "reader_osculating_projection" and (
                self.provenance != "serving_reader_derived"
                or self.sunrise_jd is None
                or self.raman_inputs.local_date != _local_datetime(
                    self.sunrise_jd, self.observer_longitude, self.raman_inputs.timezone,
                ).date()
            ):
                raise ShadbalaContextError("Raman input date disagrees with owning sunrise")
        if self.vara_basis == "civil_utc_midnight":
            from .julian import utc_to_ut1
            from .shadbala import _weekday_lord

            if (not _finite_number(self.vara_jd_utc)
                    or utc_to_ut1(self.vara_jd_utc) != self.jd
                    or _weekday_lord(self.vara_jd_utc) != self.vara_lord):
                raise ShadbalaContextError("civil UTC Vara evidence disagrees with epoch/lord")
        elif self.vara_basis == "raman_ahargana":
            if self.raman_inputs is None or self.vara_jd_utc is not None or (
                (self.abda_lord, self.masa_lord, self.vara_lord) != self.raman_inputs.calendar_lords
            ):
                raise ShadbalaContextError("Raman calendar evidence disagrees with lords")
        elif self.vara_basis != "supplied" or self.vara_jd_utc is not None:
            raise ShadbalaContextError("unknown or inconsistent Vara basis")
        if (
            self.longitude_frame != "apparent_geocentric_true_ecliptic_of_date_sidereal"
            or (
                self.declination_frame != "apparent_geocentric_true_equator_of_date"
                and (self.declination_frame != "raman_kranti" or self.raman_inputs is None)
            )
        ):
            raise ShadbalaContextError("incompatible Shadbala coordinate frame")
        if self.mercury_nature not in (
            "benefic",
            "malefic",
            "same_sign_malefic_association",
        ):
            raise ShadbalaContextError("unknown Mercury nature convention")
        for name, limit in (("observer_latitude", 90), ("observer_longitude", 180)):
            value = getattr(self, name)
            if value is not None and (not _finite_number(value) or abs(value) > limit):
                raise ShadbalaContextError(f"invalid {name}")
        if self.hora is not None:
            if not isinstance(self.hora, ShadbalaHora) or self.sunrise_jd is None:
                raise ShadbalaContextError("derived Hora requires sunrise evidence")
            expected = _derived_hora(
                self.jd, self.sunrise_jd, self.observer_longitude, self.hora.timezone,
            )
            if (self.hora_lord, self.hora) != expected:
                raise ShadbalaContextError("derived Hora evidence disagrees with chart")
        if self.provenance == "serving_reader_derived" and (
            self.observer_latitude is None or self.observer_longitude is None
        ):
            raise ShadbalaContextError(
                "derived context requires its observer provenance"
            )

    @property
    def hora_status(self) -> str:
        """Identify how the applied Hora was resolved."""
        if self.hora is not None:
            return "derived"
        return "supplied" if self.hora_lord is not None else "omitted"

    @property
    def missing_components(self) -> tuple[str, ...]:
        """Explicit unavailability; no zero award stands in for missing events."""
        return ("tribhaga",) if self.sunrise_jd is None else ()

    @property
    def is_day(self) -> bool:
        """Day/night from supplied sunrise geometry, with half-open boundaries."""
        self.require_complete()
        return self.jd < self.sunset_jd

    def require_complete(self) -> None:
        if self.missing_components:
            raise ShadbalaContextError(
                "Shadbala unavailable: missing sunrise/sunset geometry for tribhaga"
            )

    def check_positions(self, jd, system, positions):
        """Reject accidental cross-epoch/frame/chart composition."""
        if jd != self.jd or system != self.ayanamsa_system:
            raise ShadbalaContextError("Shadbala context epoch/ayanamsa mismatch")
        own = dict(self.sidereal_longitudes)
        for planet, lon in positions.items():
            if (
                planet not in own
                or not _finite_number(lon)
                or abs(own[planet] - lon % 360) > 1e-9
            ):
                raise ShadbalaContextError("Shadbala context position mismatch")


def derive_shadbala_context(
    jd: float,
    latitude: float,
    longitude: float,
    *,
    ayanamsa_system: str = "Lahiri",
    hora_lord: str | None = None,
    jd_utc: float | None = None,
    reader=None,
    calculation_profile: str = "moira",
    hora_timezone: str | None = None,
) -> ShadbalaContext:
    """Derive all supporting evidence once through the caller's serving reader.

    Standard Sun horizon -0.8333 degrees; local apparent time from the Sun's
    hour angle. Polar event absence remains visible in missing_components.
    Vara follows civil UTC midnight, matching dated Panchanga. Supply the
    original UTC JD when available; UT1-only callers use the time owner's
    inverse. This weekday convention does not alter the UT1 geometry.
    """
    from .spk_reader import get_reader, use_reader_override
    from .planets import planet_at
    from .sidereal import tropical_to_sidereal
    from .rise_set import find_phenomena, _lst, _body_ra_dec
    from .shadbala import chesta_bala, _dated_chesta_operands, _sankranti_jd, _weekday_lord
    from ._shadbala_components import raman_kranti, raman_motion_values
    from .julian import _ut1_to_utc, utc_to_ut1

    if any(not _finite_number(x) for x in (jd, latitude, longitude)):
        raise ShadbalaContextError("epoch and observer must be finite numbers")
    if abs(latitude) > 90 or abs(longitude) > 180:
        raise ShadbalaContextError("observer outside geographic range")
    if calculation_profile not in SHADBALA_PROFILES:
        raise ShadbalaContextError("unknown Shadbala calculation profile")
    civil_jd = _ut1_to_utc(jd) if jd_utc is None else jd_utc
    if not _finite_number(civil_jd) or utc_to_ut1(civil_jd) != jd:
        raise ShadbalaContextError("UTC weekday epoch must identify the same UT1 instant")
    bound = get_reader() if reader is None else reader
    with use_reader_override(bound):
        planets = {p: planet_at(p, jd, reader=bound) for p in SEVEN}
        positions = {
            p: tropical_to_sidereal(v.longitude, jd, system=ayanamsa_system)
            for p, v in planets.items()
        }
        equatorial = {p: _body_ra_dec(jd, p) for p in SEVEN}
        fraction = ((_lst(jd, longitude) - equatorial["Sun"][0] + 180) % 360) / 360
        events = [
            find_phenomena("Sun", jd + offset, latitude, longitude)
            for offset in (-1.0, 0.0, 1.0)
        ]
        rises = sorted(e["Rise"] for e in events if "Rise" in e)
        sets = sorted(e["Set"] for e in events if "Set" in e)
        before = [r for r in rises if r <= jd]
        after = [r for r in rises if r > jd]
        sunrise = sunset = next_sunrise = None
        if before and after:
            lo, hi = before[-1], after[0]
            setting = [s for s in sets if lo < s < hi]
            if setting:
                sunrise, sunset, next_sunrise = lo, setting[0], hi
        raman_inputs = None
        declinations = tuple((p, equatorial[p][1]) for p in SEVEN)
        declination_frame = "apparent_geocentric_true_equator_of_date"
        if calculation_profile == RAMAN_PROFILE:
            if sunrise is None:
                raise ShadbalaContextError("Raman chart requires a preceding sunrise")
            local_day = _local_datetime(sunrise, longitude, hora_timezone).date()
            ahargana = _RAMAN_AHARGANA_AT_EPOCH + (local_day - _RAMAN_AHARGANA_EPOCH).days
            raman_inputs = RamanStrengthInputs(
                ahargana, planets["Sun"].longitude % 360,
                tuple((p, *_dated_chesta_operands(
                    p, positions[p], positions["Sun"], jd, ayanamsa_system, bound,
                )) for p in SEVEN if p in _RAMAN_MOTION_BODIES),
                basis="reader_osculating_projection",
                local_date=local_day,
                timezone=hora_timezone,
            )
            declinations = tuple((p, raman_kranti(planets[p].longitude)) for p in SEVEN)
            declination_frame = "raman_kranti"
            chesta = raman_motion_values(raman_inputs, positions)
            abda, masa, _ = raman_inputs.calendar_lords
        else:
            chesta = {
                p: chesta_bala(
                    p,
                    planet_sidereal_lon=positions[p],
                    sun_sidereal_lon=positions["Sun"],
                    jd=jd,
                    ayanamsa_system=ayanamsa_system,
                    reader=bound,
                )
                for p in SEVEN
            }
            abda = _weekday_lord(_sankranti_jd(0.0, jd, ayanamsa_system, window_days=370.0))
            masa = _weekday_lord(
                _sankranti_jd(
                    float(int(positions["Sun"] // 30) * 30),
                    jd,
                    ayanamsa_system,
                    window_days=32.0,
                )
            )
        return ShadbalaContext(
            jd,
            ayanamsa_system,
            tuple(positions.items()),
            declinations,
            tuple((p, chesta[p]) for p in SEVEN),
            fraction,
            sunrise,
            sunset,
            next_sunrise,
            abda,
            masa,
            _weekday_lord(civil_jd),
            hora_lord,
            "serving_reader_derived",
            latitude,
            longitude,
            declination_frame=declination_frame,
            vara_basis="civil_utc_midnight",
            vara_jd_utc=civil_jd,
            raman_inputs=raman_inputs,
        )


__all__ = [
    "ShadbalaContext",
    "ShadbalaContextError",
    "derive_shadbala_context",
    "SAPTAVARGAJA_PROFILES",
]
