"""Continuous longitude model from Ptolemy's Almagest I, III–V, and IX–XI.

This historical table reconstruction supplies the two chart epochs and
geocentric tropical longitudes for Western annual revolutions.
"""

from __future__ import annotations

from cmath import phase, rect
from math import degrees, radians, sqrt
from typing import NamedTuple

from .constants import Body
from .coordinates import ecliptic_to_equatorial


def _sexagesimal(degrees_part: int, *parts: int) -> float:
    """Evaluate an angle or motion written in base 60."""
    return degrees_part + sum(value / 60**place for place, value in enumerate(parts, 1))


# Almagest III.1–2, III.4 and III.7. The exact period governs the mean
# longitude rate. III.2 tabulates that rate rounded to sexagesimal places.
MEAN_SOLAR_YEAR_DAYS = 31_557_312 / 86_400
_SOLAR_DAILY_MOTION = 360 / MEAN_SOLAR_YEAR_DAYS
_MEAN_SUN_AT_EPOCH = _sexagesimal(330, 45)
_SUN_APOGEE = _sexagesimal(65, 30)
_DEFERENT_RADIUS = 60.0

# The epoch is 1 Thoth, 1 Nabonassar, noon at Alexandria. Its conventional
# UT1 placement follows van Gent, 747 BCE Feb 26 Julian at 09:42:26 UT1.
EPOCH_JD_UT1 = 1_448_637.5 + (9 * 3600 + 42 * 60 + 26) / 86_400
_ALEXANDRIA_LONGITUDE = 30.0
OBLIQUITY = _sexagesimal(23, 51, 20)

# IV.3–4 and IV.7–8, with the second-anomaly geometry of V.2–6.
_MEAN_MOON_AT_EPOCH = _sexagesimal(41, 22)
_MOON_MOTION_LONGITUDE = _sexagesimal(13, 10, 34, 58, 33, 30, 30)
_MOON_ANOMALY_AT_EPOCH = _sexagesimal(268, 49)
_MOON_MOTION_ANOMALY = _sexagesimal(13, 3, 53, 56, 17, 51, 59)
_MOON_ECCENTRICITY = _sexagesimal(10, 19)
_MOON_DEFERENT = _sexagesimal(49, 41)
_MOON_EPICYCLE = _sexagesimal(5, 15)


class _PlanetTheory(NamedTuple):
    """Mean elements and planar deferent and epicycle radii for a planet."""

    body: str
    mean_longitude_at_epoch: float
    motion_longitude: float
    anomaly_at_epoch: float
    motion_anomaly: float
    apogee_at_epoch: float
    eccentricity: float
    epicycle: float


# IX.3–4 gives the mean motions and epoch elements. The IX.5–6, IX.9,
# X.1–2, X.7–8 and XI.1–7 geometry gives the radii in units of 60.
_PLANETS = (
    _PlanetTheory(
        Body.MERCURY, _MEAN_SUN_AT_EPOCH, _SOLAR_DAILY_MOTION,
        _sexagesimal(21, 55), _sexagesimal(3, 6, 24, 6, 59, 35, 50),
        _sexagesimal(181, 10), 3.0, _sexagesimal(22, 30),
    ),
    _PlanetTheory(
        Body.VENUS, _MEAN_SUN_AT_EPOCH, _SOLAR_DAILY_MOTION,
        _sexagesimal(71, 7), _sexagesimal(0, 36, 59, 25, 53, 11, 28),
        _sexagesimal(46, 10), _sexagesimal(1, 15), _sexagesimal(43, 10),
    ),
    _PlanetTheory(
        Body.MARS, _sexagesimal(3, 32), _sexagesimal(0, 31, 26, 36, 53, 51, 33),
        _sexagesimal(327, 13), _sexagesimal(0, 27, 41, 40, 19, 20, 58),
        _sexagesimal(106, 40), 6.0, _sexagesimal(39, 30),
    ),
    _PlanetTheory(
        Body.JUPITER, _sexagesimal(184, 41), _sexagesimal(0, 4, 59, 14, 26, 46, 31),
        _sexagesimal(146, 4), _sexagesimal(0, 54, 9, 2, 46, 26),
        _sexagesimal(152, 9), _sexagesimal(2, 45), _sexagesimal(11, 30),
    ),
    _PlanetTheory(
        Body.SATURN, _sexagesimal(296, 43), _sexagesimal(0, 2, 0, 33, 31, 28, 51),
        _sexagesimal(34, 2), _sexagesimal(0, 57, 7, 43, 41, 43, 40),
        _sexagesimal(224, 10), _sexagesimal(3, 25), _sexagesimal(6, 30),
    ),
)


def _ray_distance(center: complex, radius: float) -> float:
    """Intersect the positive real ray with a circle enclosing its origin."""
    return center.real + sqrt(radius**2 - center.imag**2)


def _sun_longitude(mean_sun: float) -> float:
    """Place the Sun on its eccentric circle and project from Earth."""
    vector = 2.5 + rect(_DEFERENT_RADIUS, radians(mean_sun - _SUN_APOGEE))
    return (_SUN_APOGEE + degrees(phase(vector))) % 360.0


def _moon_longitude(days: float, mean_sun: float) -> float:
    """Apply the lunar evection geometry using mean anomaly and elongation."""
    mean_moon = (_MEAN_MOON_AT_EPOCH + days * _MOON_MOTION_LONGITUDE) % 360.0
    anomaly = (_MOON_ANOMALY_AT_EPOCH + days * _MOON_MOTION_ANOMALY) % 360.0
    double_elongation = radians(2 * (mean_moon - mean_sun))
    # Rotate the frame to the mean Moon. The deferent center is behind by
    # twice the elongation. The epicycle's mean apogee is referenced to the
    # point opposite that center as seen from Earth (V.5–6).
    deferent_center = rect(_MOON_ECCENTRICITY, -double_elongation)
    epicycle_center = _ray_distance(deferent_center, _MOON_DEFERENT)
    mean_apogee = phase(epicycle_center + deferent_center)
    vector = epicycle_center + rect(_MOON_EPICYCLE, mean_apogee - radians(anomaly))
    return (mean_moon + degrees(phase(vector))) % 360.0


def _planet_longitude(days: float, theory: _PlanetTheory) -> float:
    """Solve the planar equant and epicycle construction for one planet."""
    apogee = (theory.apogee_at_epoch + days / (100 * MEAN_SOLAR_YEAR_DAYS)) % 360.0
    mean = (theory.mean_longitude_at_epoch + days * theory.motion_longitude) % 360.0
    anomaly = (theory.anomaly_at_epoch + days * theory.motion_anomaly) % 360.0
    mean_centrum = radians(mean - apogee)
    offset = theory.eccentricity
    if theory.body == Body.MERCURY:
        equant = offset
        deferent_center = 2 * offset + rect(offset, -mean_centrum)
    else:
        equant = 2 * offset
        deferent_center = offset

    # In the apogee frame, shift the origin to the equant, then rotate
    # onto its ray. The intersection provides the epicycle center. Both
    # the center and the epicycle's offset are then viewed from Earth.
    center_from_ray = (deferent_center - equant) * rect(1.0, -mean_centrum)
    distance = _ray_distance(center_from_ray, _DEFERENT_RADIUS)
    vector = (
        equant + rect(distance, mean_centrum)
        + rect(theory.epicycle, mean_centrum + radians(anomaly))
    )
    return (apogee + degrees(phase(vector))) % 360.0


_EPOCH_SOLAR_RA, _ = ecliptic_to_equatorial(_sun_longitude(_MEAN_SUN_AT_EPOCH), 0.0, OBLIQUITY)


def almagest_chart_data(
    jd_ut1: float, longitude: float,
) -> tuple[float, float, dict[str, float]]:
    """Return mean Sun, local ARMC, and true longitudes for the seven bodies.

    Treat elapsed UT1 days as the uniform mean solar days of the tables.
    Anchor the meridian to the true Sun at the Alexandrian epoch. The
    meridian advances by one turn per elapsed day plus the mean Sun's
    change in longitude, as in the equation of time of Almagest III.9.
    """
    days = jd_ut1 - EPOCH_JD_UT1
    solar_arc = days * _SOLAR_DAILY_MOTION
    mean_sun = (_MEAN_SUN_AT_EPOCH + solar_arc) % 360.0
    armc = (_EPOCH_SOLAR_RA + 360.0 * (days % 1.0) + solar_arc + longitude - _ALEXANDRIA_LONGITUDE) % 360.0
    longitudes = {Body.SUN: _sun_longitude(mean_sun), Body.MOON: _moon_longitude(days, mean_sun)}
    longitudes.update((planet.body, _planet_longitude(days, planet)) for planet in _PLANETS)
    return mean_sun, armc, longitudes
