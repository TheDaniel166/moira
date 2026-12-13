"""Optical bending of outgoing rays in the Sinclair two-layer atmosphere.

Sources: Hohenkerk & Sinclair, NAO Technical Note 63 (1985), Sections 2–4,
and Corbard et al. (2019), Section 5.1. The radius integral uses a fourth-root
change of variable to regularize and resolve grazing rays.
This model uses surface meteorology and a fixed lapse rate. It does not
predict terrain visibility, ducting, or local temperature inversions.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Literal


MODEL = "sinclair_optical_two_layer"
WAVELENGTH_MICRON = 0.574
LAPSE_RATE_K_PER_M = 0.0065
_TROPOPAUSE_M = 11_000.0
_ATMOSPHERE_TOP_M = 80_000.0
_EARTH_RADIUS_M = 6_378_120.0
_WATER_EXPONENT = 18.36
_DRY_AIR_MOLAR_MASS = 28.966
_WATER_MOLAR_MASS = 18.016
_GAS_CONSTANT = 8314.36
_WATER_REFRACTIVITY = 11.2684e-6
_DRY_REFRACTIVITY = (
    287.604 + 1.6288 / WAVELENGTH_MICRON**2 + 0.0136 / WAVELENGTH_MICRON**4
) * (273.15 / 1013.25) * 1e-6
_LAYER_PANELS = 48
# Four-point Gauss–Legendre rule on [-1, 1].
_INNER_NODE = math.sqrt((3 - 2 * math.sqrt(6 / 5)) / 7)
_OUTER_NODE = math.sqrt((3 + 2 * math.sqrt(6 / 5)) / 7)
_INNER_WEIGHT = (18 + math.sqrt(30)) / 36
_OUTER_WEIGHT = (18 - math.sqrt(30)) / 36
_QUADRATURE = (
    (-_OUTER_NODE, _OUTER_WEIGHT), (-_INNER_NODE, _INNER_WEIGHT),
    (_INNER_NODE, _INNER_WEIGHT), (_OUTER_NODE, _OUTER_WEIGHT),
)


@dataclass(frozen=True, slots=True)
class SkyRefraction:
    """Applied optical correction and the domain decision at this observer."""

    geometric_altitude_deg: float
    correction_deg: float
    status: Literal["disabled", "applied", "below_model_horizon", "outside_model_environment"]
    minimum_geometric_altitude_deg: float | None = None

    @property
    def altitude_deg(self) -> float:
        """Return the reported altitude, including the correction when applied."""
        return self.geometric_altitude_deg + self.correction_deg


def _ray_samples(observer_height, latitude, pressure, temperature, water_pressure):
    gravity = 9.784 * (
        1 - 0.0026 * math.cos(math.radians(2 * latitude)) - 2.8e-7 * observer_height
    )
    hydrostatic = gravity * _DRY_AIR_MOLAR_MASS / _GAS_CONSTANT
    exponent = hydrostatic / LAPSE_RATE_K_PER_M
    dry_adjustment = (
        (1 - _WATER_MOLAR_MASS / _DRY_AIR_MOLAR_MASS)
        * exponent / (_WATER_EXPONENT - exponent) * water_pressure
    )
    dry = _DRY_REFRACTIVITY * (pressure + dry_adjustment) / temperature
    wet = (_DRY_REFRACTIVITY * dry_adjustment + _WATER_REFRACTIVITY * water_pressure) / temperature

    def troposphere(height):
        local_temperature = temperature - LAPSE_RATE_K_PER_M * height
        ratio = local_temperature / temperature
        dry_index = dry * ratio ** (exponent - 1)
        wet_index = wet * ratio ** (_WATER_EXPONENT - 1)
        gradient = -LAPSE_RATE_K_PER_M / local_temperature * (
            (exponent - 1) * dry_index - (_WATER_EXPONENT - 1) * wet_index
        )
        return dry_index - wet_index, gradient

    tropopause = _TROPOPAUSE_M - observer_height
    top = _ATMOSPHERE_TOP_M - observer_height
    index_at_tropopause, _ = troposphere(tropopause)
    inverse_scale_height = hydrostatic / (temperature - LAPSE_RATE_K_PER_M * tropopause)

    def stratosphere(height):
        refractivity = index_at_tropopause * math.exp(-inverse_scale_height * (height - tropopause))
        return refractivity, -inverse_scale_height * refractivity

    observer_radius = _EARTH_RADIUS_M + observer_height
    observer_refractivity = dry - wet
    observer_optical_radius = observer_radius * (1 + observer_refractivity)
    samples = []
    for start, stop, layer in ((0, tropopause, troposphere), (tropopause, top, stratosphere)):
        start_root = start ** 0.25
        step = (stop ** 0.25 - start_root) / _LAYER_PANELS
        for panel in range(_LAYER_PANELS):
            center = start_root + (panel + 0.5) * step
            for node, weight in _QUADRATURE:
                root = center + node * step * 0.5
                height = root**4
                refractivity, gradient = layer(height)
                index = 1 + refractivity
                difference = height * index + observer_radius * (refractivity - observer_refractivity)
                radius_squared_delta = difference * (2 * observer_optical_radius + difference)
                samples.append((radius_squared_delta, -gradient / index * 2 * root**3 * step * weight))
    return observer_optical_radius, samples


def reduce_sky_refraction(
    geometric_altitude_deg: float,
    *,
    requested: bool,
    pressure_mbar: float,
    temperature_c: float,
    relative_humidity: float,
    observer_height_m: float,
    latitude_deg: float,
) -> SkyRefraction:
    """Invert the observed-ray integral for a known airless topocentric altitude.

    Rays are traced outward from the astronomical horizon up to the zenith.
    The geometric altitude at the grazing ray is weather-dependent and can
    be below zero. A lower ray, or an environment outside the optical model's
    terrestrial operating domain, leaves the altitude airless.
    """
    if not requested:
        return SkyRefraction(geometric_altitude_deg, 0.0, "disabled")
    column = _optical_column(observer_height_m, latitude_deg, pressure_mbar, temperature_c,
                             relative_humidity)
    if column is None:
        return SkyRefraction(geometric_altitude_deg, 0.0, "outside_model_environment")
    return _apply_column(geometric_altitude_deg, column)


def _optical_column(observer_height_m, latitude_deg, pressure_mbar, temperature_c,
                    relative_humidity):
    """Prepare one static station atmosphere for either direction of the ray map."""
    if not (
        0 < pressure_mbar <= 1100
        and -60 <= temperature_c <= 50
        and 0 <= relative_humidity <= 1
        and -500 <= observer_height_m <= 9000
        and -90 <= latitude_deg <= 90
    ):
        return None

    temperature = temperature_c + 273.15
    water_pressure = relative_humidity * (temperature / 247.1) ** _WATER_EXPONENT
    if water_pressure >= pressure_mbar:
        return None
    return _ray_samples(
        observer_height_m, latitude_deg, pressure_mbar, temperature, water_pressure,
    )


def _bend(apparent_deg, column):
    """Trace one outward ray from the supported apparent sky."""
    optical_radius, samples = column
    apparent = math.radians(apparent_deg)
    impact = optical_radius * math.cos(apparent)
    offset = (optical_radius * math.sin(apparent)) ** 2
    return math.degrees(impact * math.fsum(
        weight / math.sqrt(delta + offset) for delta, weight in samples
    ))


def _apply_column(geometric_altitude_deg, column):
    """Invert a prepared column using the established bisection convention."""
    def bend(apparent_deg):
        return _bend(apparent_deg, column)

    minimum = -bend(0.0)
    if geometric_altitude_deg < minimum:
        return SkyRefraction(geometric_altitude_deg, 0.0, "below_model_horizon", minimum)
    if geometric_altitude_deg == 90.0:
        return SkyRefraction(geometric_altitude_deg, 0.0, "applied", minimum)

    low = max(0.0, geometric_altitude_deg)
    high = min(90.0, geometric_altitude_deg - minimum)
    for _ in range(28):
        middle = (low + high) * 0.5
        if middle - bend(middle) < geometric_altitude_deg:
            low = middle
        else:
            high = middle
    apparent = (low + high) * 0.5
    return SkyRefraction(geometric_altitude_deg, apparent - geometric_altitude_deg, "applied", minimum)
