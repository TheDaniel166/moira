"""Read frozen Light Box position references and reduce Cartesian vectors independently."""

import json
import math
from pathlib import Path

import erfa
import numpy as np


_EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "lightbox"
POSITION_REFERENCE = json.loads((_EVIDENCE / "position_reference.json").read_text(encoding="utf-8"))
SKY_REFRACTION_REFERENCE = json.loads((_EVIDENCE / "sky_refraction_reference.json").read_text(encoding="utf-8"))
APPARENT_REFERENCE = json.loads((_EVIDENCE / "chart_horizons_reference.json").read_text(encoding="utf-8"))


def direction_error_arcsec(actual_lon, actual_lat, expected_lon, expected_lat):
    """Compute the great-circle difference, including longitude wrap."""
    delta = math.radians(math.remainder(actual_lon - expected_lon, 360))
    a, b = math.radians(actual_lat), math.radians(expected_lat)
    haversine = math.sin((a - b) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(delta / 2) ** 2
    return math.degrees(2 * math.asin(math.sqrt(haversine))) * 3600


def ecliptic_from_jpl_vector(sample, *, nutation=True):
    """Project a frozen geometric ICRF vector via ERFA IAU 2006/2000A."""
    tt = (2451545.0, sample["jd_tt"] - 2451545.0)
    if nutation:
        rotation = erfa.pnm06a(*tt)
        _, deps = erfa.nut06a(*tt)
    else:
        rotation = erfa.pmat06(*tt)
        deps = 0.0
    epsilon = erfa.obl06(*tt) + deps
    x, y, z = rotation @ np.asarray(sample["xyz_km"])
    ye = y * math.cos(epsilon) + z * math.sin(epsilon)
    ze = -y * math.sin(epsilon) + z * math.cos(epsilon)
    return math.degrees(math.atan2(ye, x)) % 360, math.degrees(math.atan2(ze, math.hypot(x, ye))), math.hypot(x, ye, ze)


def record_position_evidence(record_property, surface, name, residuals):
    record_property(f"lightbox_{surface}", json.dumps({"case": name, "residuals": residuals}))
