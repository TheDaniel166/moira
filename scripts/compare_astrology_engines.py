"""Replay version-pinned, offline astrology comparisons outside engine CI."""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

from compare_swetest import (
    CACHE_PATH,
    PASS_THRESHOLD,
    _angular_diff,
    _parse_armc_iterations,
    _parse_iterations,
    equatorial_azimuthal_geometry,
)
from moira._house_quality import strictly_ordered_cusp_cycle
from moira.aspects import find_aspects
from moira.coordinates import angular_distance
from moira.dasha import dasha_balance, vimshottari
from moira.houses import calculate_houses, houses_from_armc
from moira.julian import julian_day, tt_to_ut, ut_to_tt
from moira.midpoints import calculate_midpoints
from moira.obliquity import true_obliquity
from moira.profections import annual_profection
from moira.sidereal import Ayanamsa, UserDefinedAyanamsa, ayanamsa_with_truth, nakshatra_of, sidereal_to_tropical
from moira.timelords import DEFAULT_TIMELORD_POLICY, firdaria, zodiacal_releasing
from moira.varga import VargaPlacementProfile, varga_sign


ZODIACS_VERSION = "3.0.0"
LIBEPHEMERIS_VERSION = "4.0.0"
ASTROLOG_REVISION = "5bf172ea231c4b6ea3d7e09ca307571354a41e8a"
HOUSE_CODES = {
    "whole": "W", "placidus": "P", "porphyry": "O", "equal": "E",
    "equal-mc": "EM", "vehlow": "V", "koch": "K", "regiomontanus": "R",
    "campanus": "C", "topocentric": "T", "alcabitius": "B", "morinus": "M",
    "meridian": "X",
}
MAJOR_ORBS = {0: 8, 60: 4, 90: 7, 120: 7, 180: 8}
NAMED_AYANAMSAS = {
    "lahiri": Ayanamsa.LAHIRI, "fagan-bradley": Ayanamsa.FAGAN_BRADLEY,
    "krishnamurti": Ayanamsa.KRISHNAMURTI, "raman": Ayanamsa.RAMAN,
    "yukteswar": Ayanamsa.YUKTESHWAR,
}
SIDEREAL_EPOCHS = ("1995-01-01", "2000-01-01", "2024-01-01", "2050-01-01")


def require(condition: bool, message: str) -> None:
    """Fail the command on a missing or incorrect comparison."""
    if not condition:
        raise ValueError(message)


def cusp_residual(left: list | tuple, right: list | tuple) -> float:
    """Return the maximum circular cusp residual in degrees."""
    require(len(left) == len(right) == 12, "Expected two twelve-cusp cycles")
    require(all(math.isfinite(x) for x in (*left, *right)), "Non-finite house cusp")
    return max(_angular_diff(a, b) for a, b in zip(left, right))


def aspect_inputs() -> list[dict]:
    """Build binary-exact orb boundary and motion inputs for the major aspects."""
    cases = []
    step = 1 / 1024
    for angle, orb in MAJOR_ORBS.items():
        side = -1 if angle == 180 else 1
        for name, difference, speed, expected in (
            ("inside", angle + side * (orb - step), 1.25, "separating"),
            ("boundary", angle + side * orb, 1.25, "separating"),
            ("outside", angle + side * (orb + step), 1.25, "absent"),
            ("applying", angle + side * step, 0.25, "applying"),
            ("stationary", angle + side * step, 0.75, "stationary"),
            ("exact", angle, 1.25, "exact"),
        ):
            # Reverse the relative rate on the lower side of opposition.
            b_speed = 1.5 - speed if side < 0 else speed
            cases.append({
                "name": f"{angle}/{name}", "expectation": expected,
                "a": {"lon": 359.75, "speed": 0.75},
                "b": {"lon": (359.75 + difference) % 360, "speed": b_speed},
            })
    return cases


def techniques_receipt(cases: dict) -> dict:
    """Check shared rule arithmetic after aligning inputs and time bases."""
    birth = 2451545.0
    require([len(cases[key]) for key in ("midpoints", "profections", "firdaria", "releasing", "jyotish", "dashas")]
            == [7, 72, 4, 3, 108, 8], "Incomplete technique corpus")
    counts: dict[str, int] = {}
    for row in cases["midpoints"]:
        a, b = row["a"], row["b"]
        moira, = calculate_midpoints({"Sun": a, "Moon": b})
        if abs(a - b) == 180:
            require(moira.longitude == 120 and row["longitude"] == (a + 90) % 360,
                    f"Antipodal midpoint policy {row}")
        else:
            require(_angular_diff(moira.longitude, row["longitude"]) <= 1e-10, f"Midpoint {row}")
        key = "midpoint_antipodal_policy_cases" if abs(a - b) == 180 else "midpoint_cases"
        counts[key] = counts.get(key, 0) + 1
    for row in cases["profections"]:
        actual = annual_profection(row["origin"], row["age"])
        ref = row["result"]
        require((actual.profected_house, actual.profected_sign.lower(), actual.lord_of_year)
                == (ref["house"], ref["sign"], ref["ruler"]), f"Annual profection {row}")
    counts["annual_profection_cases"] = len(cases["profections"])

    firdaria_year = DEFAULT_TIMELORD_POLICY.firdaria_year.year_days
    for row in cases["firdaria"]:
        variant = "standard" if row["variant"] == "abu-mashar" else "bonatti"
        moira = firdaria(birth, row["sect"] == "day", variant=variant)
        reference = [period for major in row["periods"] for period in (major, *major["subPeriods"])]
        require(len(moira) == len(reference) == 58, f"Firdaria corpus {row['sect']}/{variant}")
        for actual, ref in zip(moira, reference):
            require(actual.planet == ref["lord"] and max(
                abs((actual.start_jd - birth) / firdaria_year - ref["startAge"]),
                abs((actual.end_jd - birth) / firdaria_year - ref["endAge"]),
            ) <= 1e-9, f"Firdaria {row['sect']}/{variant} {ref}")
        counts["firdaria_periods"] = counts.get("firdaria_periods", 0) + len(moira)

    for row in cases["releasing"]:
        moira = zodiacal_releasing(row["origin"], birth, levels=2, lot_name="Fortune")
        moira = [period for period in moira if period.start_jd - birth < row["endDays"]]
        require(len(moira) == len(row["periods"]), f"Releasing corpus size at {row['origin']}")
        for actual, ref in zip(moira, row["periods"]):
            require((actual.level, actual.sign.lower(), actual.ruler, actual.is_loosing_of_bond)
                    == (ref["level"], ref["sign"], ref["ruler"], ref["loosingOfTheBond"])
                    and actual.start_jd - birth == ref["startDays"] and actual.end_jd - birth == ref["endDays"],
                    f"Releasing at longitude {row['origin']}: {ref}")
        counts["releasing_periods"] = counts.get("releasing_periods", 0) + len(moira)
        counts["releasing_bond_jumps"] = counts.get("releasing_bond_jumps", 0) + sum(p.is_loosing_of_bond for p in moira)

    sidereal = UserDefinedAyanamsa(24)
    for row in cases["jyotish"]:
        lon = row["longitude"]
        tropical = sidereal_to_tropical(lon, birth, sidereal)
        nak = nakshatra_of(tropical, birth, sidereal)
        ref = row["nakshatra"]
        require((nak.nakshatra_index, nak.pada, nak.nakshatra_lord) == (ref["index"], ref["pada"], ref["lord"]),
                f"Nakshatra {row}")
        navamsa = varga_sign(lon, 9, profile=VargaPlacementProfile.BPHS_SANTHANAM)
        require(navamsa.sign_index == row["navamsa"]["signIndex"], f"Navamsa {row}")
    counts["nakshatra_and_navamsa_inputs"] = len(cases["jyotish"])

    max_days = 0.0
    for row in cases["dashas"]:
        basis = {"julian": "julian_365.25", "savana": "savana_360"}[row["yearLength"]]
        tropical = sidereal_to_tropical(row["longitude"], birth, sidereal)
        lord, years = dasha_balance(tropical, birth, sidereal, year_basis=basis)
        require(lord == row["balance"]["lord"] and abs(years - row["balance"]["years"]) <= 1e-10,
                f"Vimshottari birth balance {row['longitude']}/{basis}")
        actual = vimshottari(tropical, birth, 2, sidereal, year_basis=basis)
        require(len(actual) == len(row["periods"]) == 9, "Vimshottari major-period count")
        for major, ref in zip(actual, row["periods"]):
            future_children = [child for child in ref["children"] if child["end"] > 0]
            require(len(major.sub) == len(future_children), "Vimshottari child count after clipping at birth")
            for period, witness in [(major, ref), *zip(major.sub, future_children)]:
                residual = max(
                    abs(period.start_jd - birth - max(0, witness["start"])),
                    abs(period.end_jd - birth - witness["end"]),
                    abs(period.full_start_jd - birth - witness["start"]),
                )
                require(period.planet == witness["lord"] and period.year_days == row["yearDays"]
                        and residual <= 1e-7, f"Vimshottari {row['longitude']}/{basis} {witness}")
                max_days = max(max_days, residual)
                counts["vimshottari_periods"] = counts.get("vimshottari_periods", 0) + 1
    return {**counts, "vimshottari_birth_balances": len(cases["dashas"]),
            "vimshottari_max_seconds": max_days * 86400}


def zodiacs_receipt(vendor: Path, node: str) -> dict:
    """Run the synthetic house, aspect, and sidereal comparisons."""
    manifest = vendor / "node_modules/@zodiacs/engine/package.json"
    version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    require(version == ZODIACS_VERSION, f"Expected Zodiacs.org Engine {ZODIACS_VERSION}, got {version}")
    inputs = {
        "houses": [
            {"armc": armc, "latitude": latitude, "obliquity": 23.44}
            for armc in (17, 47, 92, 211, 278, 337)
            for latitude in (-60, -45, 0, 52, 60, 75)
        ],
        "aspects": aspect_inputs(),
        "sidereal": [
            {"at": f"{date}T12:00:00Z", "system": name}
            for date in SIDEREAL_EPOCHS for name in ("custom", *NAMED_AYANAMSAS)
        ],
    }
    probe = Path(__file__).with_name("zodiacs_validation_probe.mjs").read_text(encoding="utf-8")
    proc = subprocess.run(
        [node, "--input-type=module", "--eval", probe], cwd=vendor,
        input=json.dumps(inputs), text=True, capture_output=True, check=True, timeout=60,
    )
    output = json.loads(proc.stdout)
    house_max = 0.0
    house_count = policy_count = 0
    moira_polar_placidus_roots = 0
    for row in output["houses"]:
        code = HOUSE_CODES[row["system"]]
        args = row["armc"], row["obliquity"], row["latitude"]
        moira = houses_from_armc(*args, code)
        if row["latitude"] == 75:
            require(row["fallback"] == "whole", f"Zodiacs.org Whole Sign polar policy {row}")
            whole_cusps = [(row["cusps"][0] + 30 * house) % 360 for house in range(12)]
            require(row["cusps"][0] % 30 == 0 and cusp_residual(row["cusps"], whole_cusps) <= 1e-10,
                    f"Zodiacs.org Whole Sign fallback cusps {row}")
            if code == "P" and row["armc"] == 92:
                require(not moira.fallback and strictly_ordered_cusp_cycle(moira.cusps),
                        f"Moira polar Placidus root {row}")
                moira_polar_placidus_roots += 1
            else:
                require(moira.effective_system == "O" and moira.fallback, f"Moira polar policy {row}")
                require(cusp_residual(moira.cusps, houses_from_armc(*args, "O").cusps) <= 1e-10,
                        f"Moira polar Porphyry {row}")
            policy_count += 1
            continue
        require(row["fallback"] is None and not moira.fallback, f"Unexpected fallback {row}")
        residual = cusp_residual(row["cusps"], moira.cusps)
        require(residual <= 1e-6, f"House residual {residual * 3600:.6f} arcsec for {row}")
        house_max = max(house_max, residual)
        house_count += 1
    require((house_count, policy_count) == (390, 12), "Incomplete Zodiacs.org house corpus")

    require({d["angle"]: d["orb"] for d in output["orbs"]} == MAJOR_ORBS, "Aspect orb policy changed")
    aspect_max = 0.0
    exact_count = 0
    require(len(output["aspects"]) == len(inputs["aspects"]), "Incomplete aspect corpus")
    for row in output["aspects"]:
        case = row["name"]
        a, b = row["a"], row["b"]
        found = find_aspects({"Mercury": a["lon"], "Mars": b["lon"]}, orbs=MAJOR_ORBS, tier=0,
                             speeds={"Mercury": a["speed"], "Mars": b["speed"]})
        residual = abs(angular_distance(a["lon"], b["lon"]) - row["distance"])
        expect = row["expectation"]
        if expect == "absent":
            require(not found and row["type"] is None, f"Out-of-orb aspect {case}")
        else:
            require(len(found) == 1 and found[0].aspect.lower() == row["type"], f"Aspect identity {case}")
            aspect = found[0]
            residual = max(residual, abs(aspect.orb - row["orb"]))
            zodiacs_motion = "separating" if expect == "exact" else expect
            moira_motion = {"applying": True, "separating": False}.get(expect)
            require(row["motion"] == zodiacs_motion and aspect.applying is moira_motion
                    and aspect.stationary == (expect == "stationary"), f"Aspect motion {row}")
            exact_count += expect == "exact"
        require(residual <= 1e-9, f"Aspect residual {residual} deg for {case}")
        aspect_max = max(aspect_max, residual)

    require(len(output["sidereal"]) == len(inputs["sidereal"]), "Incomplete sidereal corpus")
    custom_count = 0
    custom_max = {"mean": 0.0, "true": 0.0}
    named_max: dict[str, float] = {}
    for row in output["sidereal"]:
        name = row["system"]
        tt = row["tt"]
        require(tt == julian_day(int(row["at"][:4]), 1, 1, 12), f"Unexpected TT epoch for {row}")
        system = UserDefinedAyanamsa(24) if name == "custom" else NAMED_AYANAMSAS[name]
        for mode in ("mean", "true") if name == "custom" else ("mean",):
            truth = ayanamsa_with_truth(tt_to_ut(tt), system, mode)
            require(abs(truth.jd_tt - tt) <= 1e-9, f"Unmatched TT for {row}")
            residual = 3600 * _angular_diff(truth.ayanamsa_deg, row[mode])
            require(math.isfinite(residual), f"Non-finite ayanamsa residual for {row}")
            if name == "custom":
                # Allow different ecliptic-precession reductions and nutation series.
                require(residual <= 0.01, f"Custom ayanamsa residual {residual:.6f} arcsec for {row}")
                custom_count += 1
                custom_max[mode] = max(custom_max[mode], residual)
            else:
                named_max[name] = max(named_max.get(name, 0), residual)
    return {
        "version": version, "house_cases": house_count, "max_cusp_arcsec": house_max * 3600,
        "polar_policy_cases": policy_count, "moira_polar_placidus_roots": moira_polar_placidus_roots,
        "aspect_cases": len(output["aspects"]),
        "aspect_exact_motion_policy_cases": exact_count, "max_aspect_error_deg": aspect_max,
        "custom_ayanamsa_cases": custom_count, "custom_ayanamsa_max_arcsec": custom_max,
        "named_ayanamsa_diagnostic_cases": len(named_max) * len(SIDEREAL_EPOCHS),
        "named_ayanamsa_mean_max_arcsec": named_max,
        "techniques": techniques_receipt(output["techniques"]),
    }


def libephemeris_receipt(vendor: Path) -> dict:
    """Recheck the Azimuthal corpus at identical ARMC and true obliquity."""
    wheel = vendor / "libephemeris-wheel"
    require((wheel / "libephemeris").is_dir(), f"Install LibEphemeris in {wheel}")
    sys.path.insert(0, str(wheel))
    import libephemeris as lib

    require(lib.__version__ == LIBEPHEMERIS_VERSION, f"Expected LibEphemeris {LIBEPHEMERIS_VERSION}")
    lib.set_network_policy("sealed")
    lib.set_auto_spk_download(False)
    fixture = Path(CACHE_PATH).read_text(encoding="utf-8")
    summary = {"version": lib.__version__}
    for label, parser in (("standard", _parse_iterations), ("armc", _parse_armc_iterations)):
        counts = {"comparable": 0, "equatorial_geometry": 0}
        max_swiss = max_moira = 0.0
        for row in parser(fixture):
            if row["hsys"] != "H":
                continue
            jd, latitude = row["jd_ut"], row["lat"]
            eps = true_obliquity(ut_to_tt(jd))
            if "armc" in row:
                moira = houses_from_armc(row["armc"], eps, latitude, "H")
            else:
                moira = calculate_houses(jd, latitude, row["lon"], "H")
            cusps, _ = lib.houses_armc(moira.armc, latitude, eps, b"H")
            swiss_residual = cusp_residual(cusps, row["cusps"])
            require(swiss_residual <= PASS_THRESHOLD, f"LibEphemeris/Swiss fixture residual for {row}")
            max_swiss = max(max_swiss, swiss_residual)
            if latitude == 0 and not strictly_ordered_cusp_cycle(row["cusps"]):
                require(not strictly_ordered_cusp_cycle(cusps) and equatorial_azimuthal_geometry(moira.cusps),
                        f"Azimuthal equatorial geometry for {row}")
                counts["equatorial_geometry"] += 1
            else:
                residual = cusp_residual(cusps, moira.cusps)
                require(residual <= PASS_THRESHOLD, f"LibEphemeris/Moira residual for {row}")
                max_moira = max(max_moira, residual)
                counts["comparable"] += 1
        expected = (198, 18) if label == "standard" else (204, 12)
        require(tuple(counts.values()) == expected, f"Incomplete LibEphemeris {label} corpus")
        summary[label] = {**counts, "max_vs_swiss_arcsec": max_swiss * 3600,
                          "max_vs_moira_arcsec": max_moira * 3600}
    return summary


def astrolog_receipt(source: Path, command: list[str]) -> dict:
    """Compare the native Śrīpati and Pullen house calculations."""
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    require(revision == ASTROLOG_REVISION, f"Expected Astrolog revision {ASTROLOG_REVISION}, got {revision}")
    rows = []
    results = []
    for armc in (17, 47, 92, 211, 278, 337):
        for latitude in (-60, -45, 0, 52, 60):
            for code in ("SP", "PSD", "PSR"):
                eps = 23.44
                moira = houses_from_armc(armc, eps, latitude, code)
                require(not moira.fallback, f"Astrolog comparison encountered Moira fallback {code}")
                rows.append(f"{code} {armc} {eps} {latitude} {moira.asc:.17g} {moira.mc:.17g}\n")
                results.append(moira.cusps)
    proc = subprocess.run(command, input="".join(rows), text=True, capture_output=True, check=True, timeout=60)
    received = proc.stdout.splitlines()
    require(len(received) == len(rows), "Incomplete Astrolog house corpus")
    maximum = 0.0
    for row, actual, moira in zip(rows, received, results):
        residual = cusp_residual([float(x) for x in actual.split()], moira)
        require(residual <= 1e-6, f"Native Astrolog residual {residual * 3600:.6f} arcsec for {row.strip()}")
        maximum = max(maximum, residual)
    return {"source_revision": revision, "house_cases": len(rows), "max_cusp_arcsec": maximum * 3600}


def main() -> None:
    """Print an offline comparator receipt, or exit nonzero on a failed check."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", type=Path, required=True, help="directory containing pinned npm and wheel installs")
    parser.add_argument("--node", default="node", help="Node executable")
    parser.add_argument("--astrolog-source", type=Path, required=True, help="pinned Astrolog source checkout")
    parser.add_argument("--astrolog-command", nargs=argparse.REMAINDER, required=True,
                        help="command for the compiled Astrolog probe; must be last")
    args = parser.parse_args()
    if not args.astrolog_command:
        parser.error("--astrolog-command requires an executable")
    os.environ["MOIRA_NO_DOWNLOAD"] = "1"
    try:
        receipt = {
            "zodiacs": zodiacs_receipt(args.vendor.resolve(), args.node),
            "libephemeris": libephemeris_receipt(args.vendor.resolve()),
            "astrolog": astrolog_receipt(args.astrolog_source, args.astrolog_command),
        }
    except (ValueError, OSError, ImportError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Validation failed: {exc}\n{getattr(exc, 'stderr', '') or ''}")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
