"""Validate a saved historical LOLA replay against the read-only NumPy capture.

The eight rows were captured in b316d256. The old west-positive sky basis,
near-side cut, and corner-based tile selection describe the historical model.
Supply a JSON list of {"index": zero_based_case, "calc": degrees} records from
that implementation (e.g. the de39f3e4 replay). The reader-bound model is
checked independently in integration/test_lola_query_width_oracle.py.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path


_BASELINE = Path(__file__).with_name("oracle_lunar_limb_baseline.json")
_BASELINE_SHA256_LF = "6d145d4a473261b33634b0b307e68ca233cf34193b8480b2581fca000ffad796"
_ORACLE_TOLERANCE_DEG = 1e-6


def historical_cases() -> list[dict]:
    """Guard input and output bytes independently of the checkout's line endings."""
    payload = _BASELINE.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(payload).hexdigest() != _BASELINE_SHA256_LF:
        raise AssertionError(
            "Historical lunar-limb baseline differs from the archived capture"
        )
    return json.loads(payload)


def validate_historical_replay(rows: list[dict]) -> None:
    """Check every recorded case once, retaining the original degree tolerance."""
    cases = historical_cases()
    indices = [row["index"] for row in rows]
    if any(type(i) is not int for i in indices) or sorted(indices) != list(
        range(len(cases))
    ):
        raise AssertionError("Expected exactly one replay for every historical case")
    for row in rows:
        i = row["index"]
        expected = cases[i]["output"]
        actual = row["calc"]
        if (
            isinstance(actual, bool)
            or not isinstance(actual, (float, int))
            or not math.isclose(
                actual, expected, rel_tol=0.0, abs_tol=_ORACLE_TOLERANCE_DEG
            )
        ):
            raise AssertionError(
                f"Historical case {i} expected {expected} degrees, got {actual}"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path, help="Archived NumPy replay JSON")
    replay = json.loads(parser.parse_args().replay.read_text(encoding="utf-8"))
    validate_historical_replay(replay)
    print(
        f"Verified {len(replay)} historical cases within {_ORACLE_TOLERANCE_DEG:g} degrees."
    )
