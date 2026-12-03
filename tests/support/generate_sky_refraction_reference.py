"""Generate cases using the Auer–Standish local zenith angle integral.

Use with SciPy 1.17.1. The source equations are from HMNAO Note 63,
sections 2–4, evaluated independently of both the engine module and its
square-root radius quadrature. This script is for fixture acquisition.
"""

from math import asin, cos, degrees, exp, pi, radians, sin
import sys
import json

from scipy.integrate import quad
from scipy.optimize import brentq


def observed_bend(altitude, pressure, temperature, humidity, height, latitude):
    gravity = 9.784 * (1 - 0.0026 * cos(radians(2 * latitude)) - 0.00000028 * height)
    lapse = 0.0065
    t0 = temperature + 273.15
    delta = 18.36
    gamma = gravity * 28.966 / (8314.36 * lapse)
    pw0 = humidity * (t0 / 247.1)**delta
    factor = (1 - 18.016 / 28.966) * gamma / (delta - gamma)
    wavelength_squared = 0.574**2
    a = (287.604 + 1.6288 / wavelength_squared + 0.0136 / wavelength_squared**2)
    a *= 273.15 / 1013.25
    r0 = 6378120.0 + height
    tropopause = 11000 - height
    upper = 80000 - height

    def lower(h):
        t = t0 - lapse * h
        x = t / t0
        pw = pw0 * x**delta
        term = (pressure + factor * pw0) * x**gamma
        p = term - factor * pw
        n = 1 + 1e-6 * (a * p - 11.2684 * pw) / t
        dp = -lapse / t * (gamma * term - delta * factor * pw)
        dw = -lapse / t * delta * pw
        derivative = 1e-6 * (a * dp - 11.2684 * dw) / t + lapse / t * (n - 1)
        return n, derivative

    n_t, _ = lower(tropopause)
    scale = gamma * lapse / (t0 - lapse * tropopause)

    def higher(h):
        excess = (n_t - 1) * exp(-scale * (h - tropopause))
        return 1 + excess, -scale * excess

    z0 = pi / 2 - radians(altitude)
    if altitude == 90.0:
        return 0.0
    invariant = r0 * lower(0.0)[0] * sin(z0)
    zt = asin(invariant / ((r0 + tropopause) * n_t))
    zs = asin(invariant / ((r0 + upper) * higher(upper)[0]))

    def segment(first_angle, last_angle, first_height, last_height, medium):
        def bend_density(z):
            target = invariant / sin(z)
            d = brentq(
                lambda h: (r0 + h) * medium(h)[0] - target,
                first_height - 1e-5, last_height + 1e-5, xtol=1e-7,
            )
            n, derivative = medium(d)
            radius_term = (r0 + d) * derivative
            return -radius_term / (n + radius_term)

        return quad(bend_density, first_angle, last_angle, epsabs=1e-13, epsrel=1e-10)[0]

    return degrees(segment(zt, z0, 0, tropopause, lower)
                   + segment(zs, zt, tropopause, upper, higher))


def main():
    base = dict(pressure=1010.0, temperature=10.0, humidity=0.0, height=0.0, latitude=50.0)
    grazing = -observed_bend(0, **base)
    scenarios = [
        ("zenith", 90.0, {}),
        ("ordinary", 45.0, {}),
        ("low-altitude", 2.0, {}),
        ("geometric-horizon", 0.0, {}),
        ("visible-negative", -0.4, {}),
        ("grazing-inside", grazing + 1 / 3600, {}),
        ("grazing-outside", grazing - 1 / 3600, {}),
        ("former-singularity", -4.4, {}),
        ("nadir", -90.0, {}),
        ("warm-dry", 3.0, dict(pressure=940.0, temperature=30.0)),
        ("warm-humid", 3.0, dict(pressure=940.0, temperature=30.0, humidity=0.92)),
        ("high-cold", 0.0, dict(pressure=654.0, temperature=-28.0, height=3500.0, latitude=-24.0)),
        ("pressure-limit", 8.0, dict(pressure=1100.0, height=-500.0)),
        ("height-limit", 8.0, dict(pressure=310.0, temperature=-60.0, height=9000.0)),
        ("warm-limit", 8.0, dict(pressure=1000.0, temperature=50.0, humidity=1.0, latitude=0.0)),
    ]
    rows = []
    for name, altitude, parameters in scenarios:
        environment = {**base, **parameters}
        minimum = -observed_bend(0, **environment)
        if altitude < minimum:
            status, observed = "below_model_horizon", altitude
        elif altitude == 90:
            status, observed = "applied", altitude
        else:
            status = "applied"
            observed = brentq(
                lambda a: a - observed_bend(a, **environment) - altitude, 0, 90, xtol=1e-12
            )
        rows.append(dict(case="sky-optical-"+name, geometric_altitude_deg=altitude,
                         apparent_altitude_deg=observed, minimum_geometric_altitude_deg=minimum,
                         status=status, **environment))
    json.dump(rows, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
