"""Witte's solar directions at fixed natal ecliptic latitude."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from fractions import Fraction

from .constants import Body
from .coordinates import ecliptic_to_equatorial
from .declination_aspects import DeclinationAspectKind, DeclinationAspectPolicy, _hemisphere_eligible
from .houses import _local_angles_at
from .julian import ut_to_tt
from .nodes import mean_node, true_node
from .obliquity import true_obliquity
from .planets import all_planets_at, planet_at
from .spk_reader import KernelReader, get_reader
from .uranian import UranianBody, all_uranian_at, uranian_at
from .uranian_lunar import _life_year
from .uranian_pictures import _CIRCLE, _degrees, _display_longitude
from .uranian_timing import _factor_names, _location

__all__ = [
    "UranianDeclinationFactor", "UranianDirectedDeclination", "UranianDeclinationContact",
    "UranianSolarArcDeclinationProfile", "UranianDeclinationArc", "UranianDeclinationArcSolutions",
    "uranian_solar_arc_declination_parallels", "uranian_declination_parallels_from_geometry",
    "uranian_solve_declination_arcs",
]

_WITTE_DIRECTIONS = "https://astrax.de/pdf/03_Leichte%20Berechnung%20der%20Deklination.pdf#page=3"
_WITTE_TABLES = "https://astrax.de/pdf/23_Berechnung%20der%20Deklinationen%20mit%20Hilfe%20zweier%20Tab.pdf"
_DEFAULT_ORB = DeclinationAspectPolicy().orb
_ANGLES = {"MC", "ASC"}


@dataclass(frozen=True, slots=True)
class UranianDeclinationFactor:
    """One natal ecliptic direction with an optional independently tabulated declination."""

    name: str
    longitude_deg: float
    latitude_deg: float
    natal_declination_deg: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Declination factor name must be nonempty")
        longitude = _degrees(self.longitude_deg, "natal ecliptic longitude")
        latitude = _signed_latitude(self.latitude_deg, "natal ecliptic latitude")
        if self.natal_declination_deg is not None:
            declination = _signed_latitude(self.natal_declination_deg, "natal declination")
            object.__setattr__(self, "natal_declination_deg", declination)
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "longitude_deg", _display_longitude(longitude, _CIRCLE))
        object.__setattr__(self, "latitude_deg", latitude)


@dataclass(frozen=True, slots=True)
class UranianDirectedDeclination:
    """The unchanged latitude, natal declination, and solar-directed coordinates."""

    natal: UranianDeclinationFactor
    natal_declination_deg: float
    directed_longitude_deg: float
    directed_declination_deg: float


@dataclass(frozen=True, slots=True)
class UranianDeclinationContact:
    """One directed-to-natal parallel or contra-parallel and its signed offset."""

    directed: UranianDirectedDeclination
    radix: UranianDirectedDeclination
    kind: DeclinationAspectKind
    signed_offset_deg: float

    @property
    def orb_deg(self) -> float:
        """Return the magnitude of the offset from the exact relationship."""
        return abs(self.signed_offset_deg)


@dataclass(frozen=True, slots=True)
class UranianSolarArcDeclinationProfile:
    """Solar-directed positions and their admitted radix declination contacts."""

    solar_arc_deg: float
    obliquity_deg: float
    orb_deg: float
    positions: tuple[UranianDirectedDeclination, ...]
    contacts: tuple[UranianDeclinationContact, ...]
    natal_jd_ut1: float | None = None
    target_jd_ut1: float | None = None
    progressed_jd_ut1: float | None = None
    natal_sun_deg: float | None = None
    progressed_sun_deg: float | None = None
    sources: tuple[str, str] = (_WITTE_DIRECTIONS, _WITTE_TABLES)
    natal_location: tuple[float, float] | None = None


@dataclass(frozen=True, slots=True)
class UranianDeclinationArc:
    """One longitude and forward arc that reach a signed declination."""

    solar_arc_deg: float
    directed_longitude_deg: float


@dataclass(frozen=True, slots=True)
class UranianDeclinationArcSolutions:
    """The distinct roots in one revolution, or a constant matching declination."""

    factor: UranianDeclinationFactor
    target_declination_deg: float
    obliquity_deg: float
    arcs: tuple[UranianDeclinationArc, ...]
    all_arcs: bool = False
    source: str = _WITTE_DIRECTIONS


def _signed_latitude(value: float, label: str) -> float:
    angle = _degrees(value, label)
    if not -90 <= angle <= 90:
        raise ValueError(f"{label} must lie in [-90°, 90°]")
    return float(angle)


def _obliquity(value: float) -> float:
    angle = _degrees(value, "obliquity")
    if not 0 <= angle <= 90:
        raise ValueError("Obliquity must lie in [0°, 90°]")
    return float(angle)


def _orb(value: float) -> Fraction:
    angle = _degrees(value, "declination orb")
    if angle < 0:
        raise ValueError("Declination orb must be nonnegative")
    return angle


def _declination(longitude: float, latitude: float, obliquity: float) -> float:
    if obliquity == 0:
        return latitude
    if abs(latitude) == 90:
        return (90 - obliquity) if latitude > 0 else (obliquity - 90)
    if longitude % 180 == 0 and (latitude == 0 or obliquity == 90):
        # Both equinoxes are on the equator; sin(pi) rounding must not
        # place the 180-degree direction in a nonzero hemisphere.
        return 0.0
    return ecliptic_to_equatorial(longitude, latitude, obliquity)[1]


def _declination_profile(
    factors: tuple[UranianDeclinationFactor, ...], solar_arc: Fraction, obliquity: float, orb: Fraction,
) -> UranianSolarArcDeclinationProfile:
    positions = []
    for factor in factors:
        radix = factor.natal_declination_deg
        if radix is None:
            radix = _declination(factor.longitude_deg, factor.latitude_deg, obliquity)
        directed_longitude = _display_longitude(Fraction(factor.longitude_deg) + solar_arc, _CIRCLE)
        directed = _declination(directed_longitude, factor.latitude_deg, obliquity)
        positions.append(UranianDirectedDeclination(factor, radix, directed_longitude, directed))

    contacts = []
    for mover in positions:
        directed = Fraction(mover.directed_declination_deg)
        for receiver in positions:
            radix = Fraction(receiver.natal_declination_deg)
            for kind in DeclinationAspectKind:
                if not _hemisphere_eligible(kind, directed, radix):
                    continue
                offset = directed - radix if kind is DeclinationAspectKind.PARALLEL else directed + radix
                if abs(offset) <= orb:
                    contacts.append(UranianDeclinationContact(mover, receiver, kind, float(offset)))
    contacts.sort(key=lambda contact: contact.orb_deg)
    return UranianSolarArcDeclinationProfile(
        _display_longitude(solar_arc, _CIRCLE), obliquity, float(orb), tuple(positions), tuple(contacts),
    )


def uranian_declination_parallels_from_geometry(
    factors: Iterable[UranianDeclinationFactor], *, solar_arc_deg: float,
    obliquity_deg: float, orb_deg: float = _DEFAULT_ORB,
) -> UranianSolarArcDeclinationProfile:
    """Apply Witte's arc to a supplied radix at fixed ecliptic latitudes.

    One reference obliquity serves both charts. A supplied natal
    declination provides the radix target for that factor. Each directed
    factor is compared with every natal factor, including its own radix.
    The shared hemisphere convention and an inclusive orb govern admission.
    """
    factors = tuple(factors)
    if not factors or any(not isinstance(factor, UranianDeclinationFactor) for factor in factors):
        raise ValueError("Provide typed Uranian declination factors")
    if len({factor.name.casefold() for factor in factors}) != len(factors):
        raise ValueError("Declination factor names must be unique")
    return _declination_profile(
        factors, _degrees(solar_arc_deg, "solar arc"), _obliquity(obliquity_deg), _orb(orb_deg),
    )


def uranian_solar_arc_declination_parallels(
    natal_jd_ut1: float, target_jd_ut1: float, *, factors: Iterable[str] | None = None,
    natal_location: tuple[float, float] | None = None, orb_deg: float = _DEFAULT_ORB,
    reader: KernelReader | None = None,
) -> UranianSolarArcDeclinationProfile:
    """Compute Witte's directed declinations for a dated natal chart.

    Take the true solar arc from one ephemeris day per UT1 birthday year
    and interpolate through the actual year. Keep natal ecliptic latitudes
    and natal true obliquity for the directions. A location adds the
    local Ascendant and Midheaven to the default factors.
    """
    natal = float(_degrees(natal_jd_ut1, "natal UT1 Julian date"))
    target = float(_degrees(target_jd_ut1, "target UT1 Julian date"))
    if target < natal:
        raise ValueError("Declination target must be at or after birth")
    orb = _orb(orb_deg)
    if natal_location is not None:
        if not isinstance(natal_location, (tuple, list)) or len(natal_location) != 2:
            raise ValueError("Natal location must contain latitude and longitude")
        natal_location = _location(*natal_location)
    names = _factor_names(factors)
    if natal_location is None:
        if factors is not None and _ANGLES.intersection(names):
            raise ValueError("Natal location is required for ASC or MC")
        names = tuple(name for name in names if name not in _ANGLES)
    if not names:
        raise ValueError("Select at least one declination factor")
    reader = reader if reader is not None else get_reader()
    age, birthday, next_birthday = _life_year(natal, target)
    progressed = natal + age + (target - birthday) / (next_birthday - birthday)
    planets = [Body.SUN, *(name for name in names if name in Body.ALL_PLANETS and name != Body.SUN)]
    natal_planets = all_planets_at(natal, bodies=planets, reader=reader)
    natal_sun = natal_planets[Body.SUN].longitude
    progressed_sun = natal_sun if natal == progressed else planet_at(Body.SUN, progressed, reader=reader).longitude
    positions = {name: (planet.longitude, planet.latitude) for name, planet in natal_planets.items()}
    positions["Aries Point"] = 0.0, 0.0
    if Body.MEAN_NODE in names:
        positions[Body.MEAN_NODE] = mean_node(natal).longitude, 0.0
    if Body.TRUE_NODE in names:
        positions[Body.TRUE_NODE] = true_node(natal, reader=reader).longitude, 0.0
    if natal_location is not None and _ANGLES.intersection(names):
        angles = _local_angles_at(natal, *natal_location)
        positions.update(ASC=(angles.asc, 0.0), MC=(angles.mc, 0.0))
    hypothetical = tuple(name for name in names if name in UranianBody.HAMBURG)
    if len(hypothetical) == 1:
        name = hypothetical[0]
        point = uranian_at(name, natal, reader=reader)
        positions[name] = point.longitude, point.latitude
    elif hypothetical:
        bodies = all_uranian_at(natal, reader=reader)
        positions.update((name, (bodies[name].longitude, bodies[name].latitude)) for name in hypothetical)

    profile = _declination_profile(
        tuple(UranianDeclinationFactor(name, *positions[name]) for name in names),
        Fraction(progressed_sun) - Fraction(natal_sun), true_obliquity(ut_to_tt(natal)), orb,
    )
    return replace(
        profile, natal_jd_ut1=natal, target_jd_ut1=target, progressed_jd_ut1=progressed,
        natal_sun_deg=natal_sun, progressed_sun_deg=progressed_sun, natal_location=natal_location,
    )


def uranian_solve_declination_arcs(
    factor: UranianDeclinationFactor, target_declination_deg: float, *, obliquity_deg: float,
) -> UranianDeclinationArcSolutions:
    """Find Witte's forward solar arcs reaching one signed declination.

    Search the rising and falling longitude branches of the same
    spherical relation that computes the declination. Return both roots
    in one revolution, one at a tangent, or none when out of reach. A
    constant matching direction admits every arc.
    """
    if not isinstance(factor, UranianDeclinationFactor):
        raise ValueError("Provide a typed Uranian declination factor")
    target = _signed_latitude(target_declination_deg, "target declination")
    obliquity = _obliquity(obliquity_deg)

    def at(longitude: float) -> float:
        return _declination(longitude, factor.latitude_deg, obliquity)

    low, high = at(270), at(90)
    result = UranianDeclinationArcSolutions(factor, target, obliquity, ())
    if target < low or target > high:
        return result
    if low == high:
        return replace(result, all_arcs=True)

    def root(left: float, right: float, rises: bool) -> float:
        while True:
            middle = left + (right - left) / 2
            value = at(middle)
            if value == target:
                return middle
            if middle in (left, right):
                return min((left, right), key=lambda point: abs(at(point) - target))
            if (value < target) == rises:
                left = middle
            else:
                right = middle

    if target == low:
        longitudes = (270.0,)
    elif target == high:
        longitudes = (90.0,)
    else:
        longitudes = (root(-90.0, 90.0, True), root(90.0, 270.0, False))
    arcs = [
        UranianDeclinationArc(
            _display_longitude(Fraction(longitude) - Fraction(factor.longitude_deg), _CIRCLE),
            _display_longitude(Fraction(longitude), _CIRCLE),
        )
        for longitude in longitudes
    ]
    return replace(result, arcs=tuple(sorted(arcs, key=lambda arc: arc.solar_arc_deg)))
