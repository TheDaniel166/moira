"""Independent source geometry for dated Light Box house witnesses."""

from dataclasses import dataclass
from itertools import accumulate
import math

import erfa
import numpy as np
from numpy.polynomial import Polynomial

from moira.julian import ut_to_tt


@dataclass(frozen=True)
class HouseFrame:
    """Apparent meridian, ecliptic and geographic horizon of a dated observer."""

    armc: float
    epsilon: float
    latitude: float

    @classmethod
    def dated(cls, jd_ut1, latitude, longitude):
        # The already admitted UT1-to-TT policy supplies the model timestamp.
        # ERFA independently reduces both time coordinates to orientation.
        tt = ut_to_tt(jd_ut1)
        apparent = erfa.gst06a(2451545.0, jd_ut1 - 2451545.0, 2451545.0, tt - 2451545.0)
        _, deps = erfa.nut06a(2451545.0, tt - 2451545.0)
        epsilon = erfa.obl06(2451545.0, tt - 2451545.0) + deps
        return cls((math.degrees(apparent) + longitude) % 360, epsilon, latitude)

    def horizon(self):
        theta, phi = map(math.radians, (self.armc, self.latitude))
        meridian = np.array((math.cos(theta), math.sin(theta), 0.0))
        vertical = np.array((0.0, 0.0, 1.0))
        east = np.cross(vertical, meridian)
        north = math.cos(phi) * vertical - math.sin(phi) * meridian
        up = math.sin(phi) * vertical + math.cos(phi) * meridian
        return east, north, up

    def pole(self):
        return np.array((0.0, -math.sin(self.epsilon), math.cos(self.epsilon)))

    def longitude(self, point):
        ecliptic_y = np.array((0.0, math.cos(self.epsilon), math.sin(self.epsilon)))
        return math.degrees(math.atan2(point @ ecliptic_y, point[0])) % 360

    def project_ra(self, ra):
        theta = math.radians(ra)
        return math.degrees(math.atan2(math.sin(theta) / math.cos(self.epsilon), math.cos(theta))) % 360

    def right_ascension(self, longitude):
        lam = math.radians(longitude)
        return math.degrees(math.atan2(math.sin(lam) * math.cos(self.epsilon), math.cos(lam))) % 360

    def rising(self):
        east, _, up = self.horizon()
        line = np.cross(self.pole(), up)
        if line @ east < 0:
            line = -line
        return self.longitude(line)

    def angles(self):
        asc, mc = self.rising(), self.project_ra(self.armc)
        return (asc, (mc + 180) % 360, (asc + 180) % 360, mc)


def equal_cusps(anchor):
    return tuple((anchor + 30 * i) % 360 for i in range(12))


def quadrant_thirds(angles):
    widths = [(right - left) % 360 for left, right in zip(angles, angles[1:] + angles[:1], strict=True)]
    return tuple((left + offset * width / 3) % 360 for left, width in zip(angles, widths, strict=True)
                 for offset in range(3))


def sripati(frame):
    # Sastri I.6–8. Trisect the arcs of the angular centres, then take
    # each opening as the midpoint on the forward arc from the previous centre.
    centers = quadrant_thirds(frame.angles())
    previous = centers[-1:] + centers[:-1]
    cusps = tuple((left + ((right - left) % 360) / 2) % 360
                  for left, right in zip(previous, centers, strict=True))
    return cusps, centers


def alova(frame):
    # Alova's quadratic and virtual-pole offsets. The independent horizon
    # intersection also gives the ordinary chart Ascendant at the actual latitude.
    eps = math.degrees(frame.epsilon)
    absolute_latitude = abs(frame.latitude)
    threshold = 90 - 2 * eps
    correction = max(absolute_latitude - threshold, 0) ** 2 / (4 * eps)
    latitude = math.copysign(absolute_latitude - correction, frame.latitude)
    tangent = math.tan(math.radians(latitude))
    semicircle = tuple(
        HouseFrame(frame.armc + offset, frame.epsilon, math.degrees(math.atan(fraction * tangent))).rising()
        for offset, fraction in ((0, 1), (30, 2 / 3), (60, 1 / 3))
    )
    forward = (
        *semicircle,
        (frame.project_ra(frame.armc) + 180) % 360,
        *(
            (HouseFrame(frame.armc + offset, frame.epsilon, math.degrees(math.atan(fraction * tangent))).rising()
             + 180) % 360
            for offset, fraction in ((-60, 1 / 3), (-30, 2 / 3))
        ),
    )
    return forward + tuple((cusp + 180) % 360 for cusp in forward), latitude


def savard(frame):
    # Prime-vertical points at declination thirds. The projection stays in
    # the north–south plane through each point and on its oriented half.
    east, north, up = frame.horizon()
    phi = math.radians(frame.latitude)
    ratios = [math.sin(phi * step / 3) / math.sin(phi) if phi else step / 3 for step in (1, 2)]
    a, b = map(math.asin, ratios)
    pole = frame.pole()
    points = (0, a, b, math.pi / 2, math.pi - b, math.pi - a)
    first_half = []
    for angle in points:
        cut = east * math.cos(angle) - up * math.sin(angle)
        intersection = cut - (cut @ pole) / (north @ pole) * north
        first_half.append(frame.longitude(intersection))
    return tuple(first_half + [(cusp + 180) % 360 for cusp in first_half])


def makransky(frame, declination):
    # Six equal intervals on each half of the solar day/night cycle. The
    # projected cusp is on the same side of the horizon as its solar point.
    east, north, up = frame.horizon()
    phi, delta = map(math.radians, (frame.latitude, declination))
    half_day = math.acos(-math.tan(phi) * math.tan(delta))
    sun_hours = (*np.linspace(-half_day, half_day - 2 * math.pi, 7)[:-1],
                 *np.linspace(half_day, -half_day, 7)[:-1])
    cusps = []
    for i, hour in enumerate(sun_hours):
        ra = math.radians(frame.armc) - hour
        sun = np.array((math.cos(delta) * math.cos(ra), math.cos(delta) * math.sin(ra), math.sin(delta)))
        intersection = np.cross(frame.pole(), np.cross(north, sun))
        axis = east if i in (0, 6) else up
        direction = 1 if (intersection @ axis) * (sun @ axis) > 0 else -1
        cusps.append(frame.longitude(direction * intersection))
    return tuple(cusps)


def pullen(frame, system):
    asc, ic, _, mc = frame.angles()
    first_quadrant = (ic - asc) % 360
    q = min(first_quadrant, 180 - first_quadrant)
    expanded = 180 - q
    if system == "PSD":
        # Pullen's width offsets (-1, -1/2, +1/2, +1) about 30°.
        amplitude = (90 - q) / 2
        narrow = (30 - amplitude / 2, 30 - amplitude, 30 - amplitude / 2) if q >= 30 else (q / 2, 0, q / 2)
        wide = (30 + amplitude / 2, 30 + amplitude, 30 + amplitude / 2)
    else:
        # Eliminate the base width, then solve Pullen's quartic directly.
        roots = Polynomial((-expanded, -2 * expanded, 0, 2 * q, q)).roots()
        (ratio,) = [float(root.real) for root in roots if abs(root.imag) < 1e-10 and root.real > 0]
        base = q / (1 + 2 * ratio)
        narrow = (base * ratio, base, base * ratio)
        wide = (base * ratio**3, base * ratio**4, base * ratio**3)
    widths = (narrow + wide if first_quadrant < 90 else wide + narrow) * 2
    return tuple(value % 360 for value in accumulate(widths[:-1], initial=asc))


def alcabitius(frame):
    # Measure the hour arc directly between the rising point and upper
    # transit, then trisect each equatorial quadrant and project at zero pole.
    asc = frame.rising()
    rise = (frame.right_ascension(asc) - frame.armc) % 360
    night = 180 - rise
    a, b, c, d = (frame.armc + delta for delta in (rise / 3, 2 * rise / 3, rise + night / 3, rise + 2 * night / 3))
    first_half = (asc, frame.project_ra(c), frame.project_ra(d), frame.project_ra(frame.armc + 180),
                  frame.project_ra(a + 180), frame.project_ra(b + 180))
    return first_half + tuple((cusp + 180) % 360 for cusp in first_half)
