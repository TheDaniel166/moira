"""Require a successful release candidate for the commit being published."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import release  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Verify the candidate result without running any release suites."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("sha")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository):
        parser.error("expected an owner/repository")
    if not re.fullmatch(r"[0-9a-f]{40}", args.sha):
        parser.error("expected a full commit SHA")
    try:
        run = release.require_passing_candidate(args.repository, args.sha)
    except release.ReleaseError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Verified release candidate run {run['id']} for {args.sha}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
