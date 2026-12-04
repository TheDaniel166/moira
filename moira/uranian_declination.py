"""Witte's solar directions at fixed natal ecliptic latitude."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from fractions import Fraction
from math import asin, degrees, radians, sin, sqrt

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
    natal_declination_deg: float | Fraction | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Declination factor name must be nonempty")
        longitude = _degrees(self.longitude_deg, "natal ecliptic longitude")
        latitude = float(_signed_latitude(self.latitude_deg, "natal ecliptic latitude"))
        radix = self.natal_declination_deg
        if radix is not None:
            declination = _signed_latitude(radix, "natal declination")
            object.__setattr__(self, "natal_declination_deg", declination if isinstance(radix, Fraction) else float(declination))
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
    _natal_ratio: tuple[int, int] | None = field(default=None, repr=False, compare=False, kw_only=True)
    _directed_ratio: tuple[int, int] | None = field(default=None, repr=False, compare=False, kw_only=True)

    @property
    def exact_natal_declination_deg(self) -> float | Fraction:
        """Return the natal declination used to evaluate contacts."""
        if self._natal_ratio is not None:
            return Fraction(*self._natal_ratio)
        supplied = self.natal.natal_declination_deg
        return self.natal_declination_deg if supplied is None else supplied

    @property
    def exact_directed_declination_deg(self) -> float | Fraction:
        """Return the directed declination used to evaluate contacts."""
        if self._directed_ratio is not None:
            return Fraction(*self._directed_ratio)
        return self.directed_declination_deg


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


def _signed_latitude(value: float | Fraction, label: str) -> Fraction:
    angle = _degrees(value, label)
    if not -90 <= angle <= 90:
        raise ValueError(f"{label} must lie in [-90°, 90°]")
    return angle


def _obliquity(value: float) -> Fraction:
    angle = _degrees(value, "obliquity")
    if not 0 <= angle <= 90:
        raise ValueError("Obliquity must lie in [0°, 90°]")
    return angle


def _orb(value: float) -> Fraction:
    angle = _degrees(value, "declination orb")
    if angle < 0:
        raise ValueError("Declination orb must be nonnegative")
    return angle


def _fold_declination(angle: Fraction) -> Fraction:
    if abs(angle) <= 90:
        return angle
    return 180 - angle if angle > 0 else -180 - angle


def _declination(longitude: Fraction, latitude: Fraction, obliquity: Fraction) -> Fraction:
    if obliquity == 0:
        return latitude
    if abs(latitude) == 90:
        return (90 - obliquity) if latitude > 0 else (obliquity - 90)
    if longitude % 180 == 90:
        # A solstice longitude lies in the rotation plane. Rotate its
        # signed latitude in degrees before folding it about either pole.
        tilt = obliquity if longitude % 360 == 90 else -obliquity
        return _fold_declination(latitude + tilt)
    if longitude % 180 == 0 and (latitude == 0 or obliquity == 90):
        # Both equinoxes are on the equator; sin(pi) rounding must not
        # place the 180-degree direction in a nonzero hemisphere.
        return Fraction(0)
    return Fraction(ecliptic_to_equatorial(
        _display_longitude(longitude, _CIRCLE), float(latitude), float(obliquity),
    )[1])


def _declination_profile(
    factors: tuple[UranianDeclinationFactor, ...], solar_arc: Fraction, obliquity: Fraction, orb: Fraction,
) -> UranianSolarArcDeclinationProfile:
    positions: list[UranianDirectedDeclination] = []
    natal_declinations: list[Fraction] = []
    directed_declinations: list[Fraction] = []
    for factor in factors:
        longitude, latitude = Fraction(factor.longitude_deg), Fraction(factor.latitude_deg)
        supplied_radix = factor.natal_declination_deg
        radix = _declination(longitude, latitude, obliquity) if supplied_radix is None else Fraction(supplied_radix)
        directed_longitude = longitude + solar_arc
        directed = _declination(directed_longitude, latitude, obliquity)
        natal_declinations.append(radix)
        directed_declinations.append(directed)
        positions.append(UranianDirectedDeclination(
            factor, float(radix), _display_longitude(directed_longitude, _CIRCLE), float(directed),
            _natal_ratio=radix.as_integer_ratio() if radix != float(radix) else None,
            _directed_ratio=directed.as_integer_ratio() if directed != float(directed) else None,
        ))

    contacts = []
    for mover, directed in zip(positions, directed_declinations):
        for receiver, radix in zip(positions, natal_declinations):
            for kind in DeclinationAspectKind:
                if not _hemisphere_eligible(kind, directed, radix):
                    continue
                offset = directed - radix if kind is DeclinationAspectKind.PARALLEL else directed + radix
                if abs(offset) <= orb:
                    contacts.append(UranianDeclinationContact(mover, receiver, kind, float(offset)))
    contacts.sort(key=lambda contact: contact.orb_deg)
    return UranianSolarArcDeclinationProfile(
        _display_longitude(solar_arc, _CIRCLE), float(obliquity), float(orb), tuple(positions), tuple(contacts),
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
        Fraction(progressed_sun) - Fraction(natal_sun), Fraction(true_obliquity(ut_to_tt(natal))), orb,
    )
    return replace(
        profile, natal_jd_ut1=natal, target_jd_ut1=target, progressed_jd_ut1=progressed,
        natal_sun_deg=natal_sun, progressed_sun_deg=progressed_sun, natal_location=natal_location,
    )


def _cos_declination(angle: Fraction) -> float:
    return sin(radians(float(90 - abs(angle))))


def _sinc_degrees(angle: Fraction) -> float:
    argument = radians(float(angle))
    return sin(argument) / argument if argument else 1.0


def _interior_longitudes(
    latitude: Fraction, obliquity: Fraction, target: Fraction, low: Fraction, high: Fraction,
) -> tuple[float, float]:
    if obliquity == 90 and target == 0:
        return 0.0, 180.0
    cos_latitude = _cos_declination(latitude)
    if target == latitude:
        # At delta = beta the inverse reduces to tan(beta) tan(epsilon/2).
        half_tilt = obliquity / 2
        tan_latitude = sin(radians(float(latitude))) / cos_latitude
        scale = tan_latitude * _sinc_degrees(half_tilt) / _cos_declination(half_tilt)
        linear_longitude = float(half_tilt * Fraction(scale))
        sine_longitude = radians(linear_longitude)
        # Near the equinox retain the degree scale even if radians underflow.
        # Near a solstice the half-angle calculation below is better conditioned.
        if abs(sine_longitude) <= 0.5:
            arcsine_scale = asin(sine_longitude) / sine_longitude if sine_longitude else 1.0
            longitude = linear_longitude * arcsine_scale
            return longitude, 180 - longitude

    # If theta measures longitude from a solstice, sin²(theta/2) is
    # |sin(delta) - sin(extremum)| / (2 cos(beta) sin(epsilon)).
    # Use the sine-difference identity and cancel the radians scale first.
    # This avoids subtracting nearly equal sines at either tangency.
    if target - low < high - target:
        solstice, extremum = 270, low
    else:
        solstice, extremum = 90, high
    half_gap = abs(target - extremum) / 2
    half_chord_squared = (
        float(half_gap / obliquity)
        * (_sinc_degrees(half_gap) / _sinc_degrees(obliquity))
        * (_cos_declination((target + extremum) / 2) / cos_latitude)
    )
    distance = 2 * degrees(asin(sqrt(min(1.0, half_chord_squared))))
    return solstice - distance, solstice + distance


def uranian_solve_declination_arcs(
    factor: UranianDeclinationFactor, target_declination_deg: float | Fraction, *, obliquity_deg: float,
) -> UranianDeclinationArcSolutions:
    """Find Witte's forward solar arcs reaching one signed declination.

    Invert the spherical relation on both sides of a solstice. Return
    both roots in one revolution, one at a tangent, or none when out of
    reach. A constant matching direction admits every arc.
    """
    if not isinstance(factor, UranianDeclinationFactor):
        raise ValueError("Provide a typed Uranian declination factor")
    target = _signed_latitude(target_declination_deg, "target declination")
    obliquity = _obliquity(obliquity_deg)
    latitude = Fraction(factor.latitude_deg)
    low = _declination(Fraction(270), latitude, obliquity)
    high = _declination(Fraction(90), latitude, obliquity)
    result = UranianDeclinationArcSolutions(factor, float(target), float(obliquity), ())
    if obliquity == 0 or abs(latitude) == 90:
        constant = low if isinstance(target_declination_deg, Fraction) else Fraction(float(low))
        return replace(result, all_arcs=target == constant)
    if target < low or target > high:
        return result
    if target == low:
        longitudes = (270.0,)
    elif target == high:
        longitudes = (90.0,)
    else:
        longitudes = _interior_longitudes(latitude, obliquity, target, low, high)
    arcs = [
        UranianDeclinationArc(
            _display_longitude(Fraction(longitude) - Fraction(factor.longitude_deg), _CIRCLE),
            _display_longitude(Fraction(longitude), _CIRCLE),
        )
        for longitude in longitudes
    ]
    return replace(result, arcs=tuple(sorted(arcs, key=lambda arc: arc.solar_arc_deg)))
