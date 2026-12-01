"""
Moira Ephemeris Engine — Swiss Ephemeris House Cusp Validation
===============================================================
Parses the official Swiss Ephemeris test-expectation file (setest/t.exp from
github.com/astrorigin/swisseph) which contains high-precision reference values
for house cusps produced by running the Swiss Ephemeris library itself.

The file is fetched once and cached locally; re-fetch with --refresh.

House systems validated (ihsy & 0xFF = ASCII letter):
  P=Placidus  K=Koch  C=Campanus  R=Regiomontanus
  O=Porphyry  E=Equal  W=Whole Sign

Pass threshold: 0.001° (3.6 arcseconds) — matching Swiss Ephemeris precision
  field in the fixture file.

Usage:
    py -3.14 -X utf8 scripts/compare_swetest.py [--refresh] [--offline]

    --refresh   re-download t.exp from GitHub (otherwise use cached copy)
    --offline   skip download; use only cached copy
"""

import re
import sys
import os
import urllib.request
from typing import Any

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from moira._house_quality import strictly_ordered_cusp_cycle
from moira.houses import HouseCusps, calculate_houses, houses_from_armc
from moira.julian import ut_to_tt
from moira.obliquity import true_obliquity

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

TEXP_URL   = "https://raw.githubusercontent.com/astrorigin/swisseph/master/setest/t.exp"
CACHE_PATH = os.path.join(os.path.dirname(__file__), "..", "tests", "fixtures", "swe_t.exp")
PASS_THRESHOLD = 1e-3  # degrees (matches Swiss Ephemeris precision field)

# House system letters we support and want to test
SUPPORTED = set("PKCROEWBMTVXHUYNFLQ")

# ---------------------------------------------------------------------------
# Download / cache
# ---------------------------------------------------------------------------

def _ensure_cache(refresh: bool, offline: bool) -> str:
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    if os.path.exists(CACHE_PATH) and not refresh:
        print(f"Using cached t.exp ({os.path.getsize(CACHE_PATH)//1024} KB)")
        with open(CACHE_PATH, encoding="utf-8", errors="replace") as f:
            return f.read()
    if offline:
        if os.path.exists(CACHE_PATH):
            with open(CACHE_PATH, encoding="utf-8", errors="replace") as f:
                return f.read()
        raise FileNotFoundError(f"No cached file at {CACHE_PATH} and --offline set")
    print(f"Downloading {TEXP_URL} ...")
    req = urllib.request.Request(TEXP_URL, headers={"User-Agent": "Moira-Validator/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    with open(CACHE_PATH, "wb") as f:
        f.write(data)
    text = data.decode("utf-8", errors="replace")
    print(f"Saved {len(data)//1024} KB to {CACHE_PATH}")
    return text

# ---------------------------------------------------------------------------
# Parse t.exp
# ---------------------------------------------------------------------------

def _parse_iterations(text: str) -> list[dict]:
    """
    Parse ITERATION blocks from TESTCASE 1 of the Houses TESTSUITE (section 6).

    TESTCASE 1 calls swe_houses() which always returns cusps in DEGREES.
    Later test cases (2+) may use SEFLG_RADIANS, producing radian output
    that would give false comparison errors — those are intentionally skipped.

    Identification: TESTCASE 1 blocks have NO 'iflag' field and NO 'isid' field.

    Returns list of dicts:
      jd_ut, hsys (letter), lat, lon, cusps (list of 12 floats, H1..H12)
    """
    # Find the Houses TESTSUITE section
    start = text.find("section-descr: Houses functions")
    if start < 0:
        raise ValueError("Could not find 'Houses functions' section in t.exp")
    end = text.find("\nTESTSUITE", start + 1)
    section = text[start: end if end > 0 else len(text)]

    results = []
    # Split by ITERATION blocks
    blocks = re.split(r"(?=\n\s+ITERATION\b)", section)
    for block in blocks:
        def _get(key):
            m = re.search(rf"^\s+{re.escape(key)}:\s*([^\n#]+)", block, re.M)
            return m.group(1).strip() if m else None

        # Skip blocks that use a non-zero iflag.
        # iflag=0 is equivalent to no flag (swe_houses_ex with no special mode)
        # and produces degree output identical to the no-flag testcase blocks.
        # iflag=8192 returns radians; iflag=65536 is sidereal (ayanamsa required).
        iflag_raw = _get("iflag")
        if iflag_raw is not None and int(iflag_raw) != 0:
            continue
        # Skip sidereal blocks (isid carries ayanamsa ID; separate parse path)
        if _get("isid") is not None:
            continue
        # Skip ARMC-direct blocks (separate parse path via _parse_armc_iterations)
        if _get("armc") is not None:
            continue

        jd_ut = _get("jd_ut")
        ihsy  = _get("ihsy")
        lat   = _get("geolat")
        lon   = _get("geolon")

        if not all([jd_ut, ihsy, lat, lon]):
            continue

        # Decode ihsy: stored as int; lower byte is the ASCII house system letter
        hsys_letter = chr(int(ihsy) & 0xFF)
        if hsys_letter not in SUPPORTED:
            continue

        # Parse 12 cusps (Swiss Ephemeris indices 1..12; index 0 is unused/zero)
        cusps = {}
        for m in re.finditer(r"cusps\[(\d+)\]:\s*([\d.\-]+)", block):
            cusps[int(m.group(1))] = float(m.group(2))
        if not all(i in cusps for i in range(1, 13)):
            continue

        # Sanity check: cusp values should be in degrees (not radians)
        # Maximum radian value for a full circle is 2π ≈ 6.28; reject if max < 7
        if max(cusps[i] for i in range(1, 13) if cusps[i] != 0.0) < 7.0:
            continue  # likely in radians — skip

        results.append({
            "jd_ut": float(jd_ut),
            "hsys":  hsys_letter,
            "lat":   float(lat),
            "lon":   float(lon),
            "cusps": [cusps[i] for i in range(1, 13)],
        })

    return results


def _parse_armc_iterations(text: str) -> list[dict]:
    """
    Parse ARMC-direct ITERATION blocks from the Houses TESTSUITE (section 6.4).

    These blocks (Swiss ``swe_houses_armc()``) supply ARMC directly in degrees
    rather than deriving it from JD + geographic longitude.  The JD_UT is still
    present as ``jd + ut/24`` and is used to compute obliquity independently.

    Returns list of dicts:
      jd_ut, armc (degrees), hsys (letter), lat, lon,
      cusps (list of 12 floats, H1..H12)
    """
    start = text.find("section-descr: Houses functions")
    if start < 0:
        raise ValueError("Could not find 'Houses functions' section in t.exp")
    end = text.find("\nTESTSUITE", start + 1)
    section = text[start: end if end > 0 else len(text)]

    results = []
    blocks = re.split(r"(?=\n\s+ITERATION\b)", section)
    for block in blocks:
        def _get(key):
            m = re.search(rf"^\s+{re.escape(key)}:\s*([^\n#]+)", block, re.M)
            return m.group(1).strip() if m else None

        armc_raw = _get("armc")
        if armc_raw is None:
            continue
        # Guard: ARMC blocks in the fixture carry no iflag or isid
        if _get("iflag") is not None or _get("isid") is not None:
            continue

        jd   = _get("jd")
        ut   = _get("ut")
        ihsy = _get("ihsy")
        lat  = _get("geolat")
        lon  = _get("geolon")

        if not all([jd, ut, ihsy, lat, lon]):
            continue

        hsys_letter = chr(int(ihsy) & 0xFF)
        if hsys_letter not in SUPPORTED:
            continue

        cusps = {}
        for m in re.finditer(r"cusps\[(\d+)\]:\s*([\d.\-]+)", block):
            cusps[int(m.group(1))] = float(m.group(2))
        if not all(i in cusps for i in range(1, 13)):
            continue

        # Sanity: reject if cusp values look like radians (max < 7.0)
        non_zero = [cusps[i] for i in range(1, 13) if cusps[i] != 0.0]
        if non_zero and max(non_zero) < 7.0:
            continue

        jd_ut = float(jd) + float(ut) / 24.0

        results.append({
            "jd_ut": jd_ut,
            "armc":  float(armc_raw),
            "hsys":  hsys_letter,
            "lat":   float(lat),
            "lon":   float(lon),
            "cusps": [cusps[i] for i in range(1, 13)],
        })

    return results


def _parse_gauquelin_iterations(text: str, *, imeth: int | None = 0) -> list[dict]:
    """
    Parse ``swe_gauquelin_sector()`` ITERATION blocks from the Houses TESTSUITE.

    The cached fixture reports Swiss ``gp`` values as sector number plus
    fractional progress through that sector.  The fixture block does not carry
    an explicit body field; Swiss setest uses the Sun for this slice.  Moira's
    integration test therefore treats this parser as a Sun-only oracle corpus.

    Args:
        text: Full ``setest/t.exp`` fixture text.
        imeth: Swiss Gauquelin method number to retain.  ``None`` keeps all
            methods; Moira currently validates method 0 only.

    Returns:
        list of dicts with ``jd_ut``, ``lat``, ``lon``, ``imeth``, and ``gp``.
    """
    start = text.find("section-descr: swe_gauquelin_sector")
    if start < 0:
        raise ValueError("Could not find 'swe_gauquelin_sector' section in t.exp")
    end = text.find("\n  TESTCASE", start + 1)
    section = text[start: end if end > 0 else len(text)]

    results = []
    blocks = re.split(r"(?=\n\s+ITERATION\b)", section)
    for block in blocks:
        def _get(key):
            m = re.search(rf"^\s+{re.escape(key)}:\s*([^\n#]+)", block, re.M)
            return m.group(1).strip() if m else None

        jd_ut = _get("jd_ut")
        lat = _get("geolat")
        lon = _get("geolon")
        method = _get("imeth")
        gp = _get("gp")
        rc = _get("rc")

        if not all([jd_ut, lat, lon, method, gp]):
            continue
        if rc is not None and int(rc) != 0:
            continue

        method_int = int(method)
        if imeth is not None and method_int != imeth:
            continue

        results.append({
            "jd_ut": float(jd_ut),
            "lat": float(lat),
            "lon": float(lon),
            "imeth": method_int,
            "gp": float(gp),
        })

    return results


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _angular_diff(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return d if d <= 180.0 else 360.0 - d


def equatorial_azimuthal_geometry(cusps: tuple[float, ...] | list[float]) -> bool:
    """Require a forward cusp cycle with six diametrically opposite pairs."""
    return strictly_ordered_cusp_cycle(cusps) and all(
        abs(_angular_diff(cusps[i], cusps[i + 6]) - 180.0) <= 1e-7
        for i in range(6)
    )


def build_iteration_index(
    iterations: list[dict],
    *,
    include_armc: bool = False,
) -> dict[tuple[Any, ...], dict]:
    """
    Index Swiss fixture iterations by their identifying coordinates.

    The requested house-system letter remains part of the key because the same
    JD/latitude/longitude tuple appears once per system family in the fixture.
    """
    index: dict[tuple[Any, ...], dict] = {}
    for it in iterations:
        key: tuple[Any, ...]
        if include_armc:
            key = (it["jd_ut"], it["armc"], it["lat"], it["lon"], it["hsys"])
        else:
            key = (it["jd_ut"], it["lat"], it["lon"], it["hsys"])
        index[key] = it
    return index


def oracle_iteration_for_effective_system(
    result: HouseCusps,
    iteration: dict,
    index: dict[tuple[Any, ...], dict],
    *,
    include_armc: bool = False,
) -> dict:
    """
    Return the Swiss oracle row matching the engine's effective public system.

    This preserves runtime truth for lawful fallback cases: if the engine
    served Porphyry under the default polar doctrine, the comparison oracle
    must be the Swiss Porphyry row for the same observing context rather than
    the originally requested supra-critical system row.
    """
    key: tuple[Any, ...]
    if include_armc:
        key = (
            iteration["jd_ut"],
            iteration["armc"],
            iteration["lat"],
            iteration["lon"],
            result.effective_system,
        )
    else:
        key = (
            iteration["jd_ut"],
            iteration["lat"],
            iteration["lon"],
            result.effective_system,
        )
    return index[key]

def _deg_to_zodiac(deg: float) -> str:
    signs = ["Ari","Tau","Gem","Can","Leo","Vir",
             "Lib","Sco","Sag","Cap","Aqu","Pis"]
    deg  = deg % 360.0
    si   = int(deg / 30)
    d    = int(deg - si * 30)
    m    = int((deg - si * 30 - d) * 60)
    return f"{signs[si]}{d:02d}°{m:02d}'"

# ---------------------------------------------------------------------------
# Validate
# ---------------------------------------------------------------------------

def validate(iterations: list[dict]) -> bool:
    """Check each row by numerical agreement or the equatorial geometry rule."""
    by_sys: dict[str, list[float]] = {}
    failures: dict[str, int] = {}
    geometry_count = 0
    index = {
        has_armc: build_iteration_index(
            [row for row in iterations if ("armc" in row) == has_armc],
            include_armc=has_armc,
        )
        for has_armc in (False, True)
    }

    print(f"\n{'JD':>16} {'Sys':>4} {'Lat':>7} {'Lon':>8}  "
          f"{'MaxΔ (°)':>10}  {'Pass':>5}")
    print("-" * 65)

    for it in iterations:
        jd  = it["jd_ut"]
        sys = it["hsys"]
        lat = it["lat"]
        lon = it["lon"]

        has_armc = "armc" in it
        try:
            if has_armc:
                jd_tt    = ut_to_tt(jd)
                obliquity = true_obliquity(jd_tt)
                result   = houses_from_armc(it["armc"], obliquity, lat, sys)
            else:
                result = calculate_houses(jd, lat, lon, sys)
            oracle = oracle_iteration_for_effective_system(
                result,
                it,
                index[has_armc],
                include_armc=has_armc,
            )
            moira_cusps = list(result.cusps)
        except Exception as exc:
            print(f"{jd:>16.4f} {sys:>4} {lat:>7.2f} {lon:>8.2f}  "
                  f"  ERROR: {exc}")
            failures[sys] = failures.get(sys, 0) + 1
            continue

        diffs = [_angular_diff(moira_cusps[i], oracle["cusps"][i]) for i in range(12)]
        max_d = max(diffs)
        geometry = sys == "H" and lat == 0.0 and not strictly_ordered_cusp_cycle(oracle["cusps"])
        if geometry:
            geometry_count += 1
            ok = equatorial_azimuthal_geometry(moira_cusps)
        else:
            ok = max_d <= PASS_THRESHOLD
            by_sys.setdefault(sys, []).append(max_d)
        if not ok:
            failures[sys] = failures.get(sys, 0) + 1

        flag = "GEOMETRY" if geometry and ok else "✓" if ok else "FAIL"
        print(f"{jd:>16.4f} {sys:>4} {lat:>7.2f} {lon:>8.2f}  "
              f"{max_d:>10.6f}  {flag:>5}")

    # Per-system summary
    print(f"\n{'='*65}")
    print("NUMERICAL COMPARISONS by house system")
    print(f"{'System':<18} {'Count':>6} {'Max Δ':>10} {'Mean Δ':>10}  {'Pass':>5}")
    print("-"*65)
    for sys_letter in sorted(by_sys):
        errs = by_sys[sys_letter]
        mx   = max(errs)
        mn   = sum(errs) / len(errs)
        ok   = sys_letter not in failures
        sys_names = {"P":"Placidus","K":"Koch","C":"Campanus","R":"Regiomontanus",
                     "O":"Porphyry","E":"Equal","W":"Whole Sign","B":"Alcabitius",
                     "M":"Morinus","T":"Topocentric","V":"Vehlow","X":"Meridian",
                     "H":"Azimuthal","U":"Krusinski-Pisa","Y":"APC",
                     "N":"Sunshine", "F":"Carter"}
        name = sys_names.get(sys_letter, sys_letter)
        flag = "YES ✓" if ok else "NO  ✗"
        print(f"  {name:<16} {len(errs):>6} {mx:>10.6f} {mn:>10.6f}  {flag:>5}")

    compared = sum(len(errs) for errs in by_sys.values())
    overall_pass = bool(iterations) and not failures
    print(f"\nTotal: {len(iterations)} iterations, {compared} cusp comparisons, "
          f"{geometry_count} equatorial geometry checks, {sum(failures.values())} failures")
    print(f"Verdict: {'ALL PASS ✓' if overall_pass else 'SOME FAILURES — see above ✗'}")
    return overall_pass

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    refresh = "--refresh" in sys.argv
    offline = "--offline" in sys.argv

    print("Moira Ephemeris Engine — Swiss Ephemeris House Cusp Validation")
    print(f"Reference: {TEXP_URL}")
    print(f"Pass threshold: {PASS_THRESHOLD}° ({PASS_THRESHOLD*3600:.1f} arcseconds)")

    text = _ensure_cache(refresh, offline)

    print("Parsing house system iterations from t.exp ...")
    iterations      = _parse_iterations(text)
    armc_iterations = _parse_armc_iterations(text)
    all_iterations  = iterations + armc_iterations
    sys_count = len(set(it["hsys"] for it in all_iterations))
    print(f"Found {len(iterations)} standard + {len(armc_iterations)} ARMC-direct "
          f"= {len(all_iterations)} iterations covering {sys_count} house systems")

    raise SystemExit(0 if validate(all_iterations) else 1)
