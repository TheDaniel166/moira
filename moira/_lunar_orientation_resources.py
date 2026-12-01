"""Pinned, fail-closed resources for sovereign lunar orientation."""

from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Sequence

from . import moira_native
from ._kernel_paths import find_kernel


# Official IMCCE INPOP19a TDB SPICE archives. The FK is identical in both.
# https://ftp.imcce.fr/pub/ephem/planets/inpop19a/
_INPOP19A_FRAME = "MOON_PA_INPOP"
_INPOP19A_FRAME_ID = 1900301
_INPOP19A_FK_SHA256 = "0be01f2e875d1d2880fd93ef6d06ffbc19a60c4f0bfe0e47162bcff63a976422"
_INPOP19A_PCK = {
    "m100_p100": (2400256, "0c5189e2d99c4b5a340cf2c5a77d5681118e6f3defdf6af82430a499c35085cd"),
    "m1000_p1000": (24000512, "7a776e8f0aeeba1017fe3c58bc3332e99d4199ce8fe8efc4ac36158e6ec022eb"),
}


class LunarOrientationResourceError(RuntimeError):
    """Base error for absent, drifted, or unsupported orientation assets."""


class LunarOrientationResourceMissingError(LunarOrientationResourceError):
    """Raised when an admitted orientation asset is not installed."""


class LunarOrientationResourceIdentityError(LunarOrientationResourceError):
    """Raised when an installed asset does not match its pinned identity."""


class LunarOrientationCoverageError(LunarOrientationResourceError):
    """Raised when the requested epoch is outside admitted PCK coverage."""


@dataclass(frozen=True, slots=True)
class LunarOrientationResources:
    """Validated PCK resources and frame metadata for lunar orientation."""

    handle: object
    pck_path: Path
    frame_kernel_path: Path
    pck_sha256: str
    frame_kernel_sha256: str
    orientation_model: str
    pa_frame_name: str
    pa_frame_id: int
    target_frame_name: str
    target_frame_id: int
    pa_to_target_matrix: tuple[tuple[float, float, float], ...]
    coverage_start_jd_tdb: float
    coverage_end_jd_tdb: float


def _finite_number(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LunarOrientationResourceIdentityError(f"{name} must be numeric")
    result = float(value)
    if not math.isfinite(result):
        raise LunarOrientationResourceIdentityError(f"{name} must be finite")
    return result


@lru_cache(maxsize=1)
def _manifest() -> dict[str, object]:
    try:
        payload = json.loads(
            files("moira.data")
            .joinpath("lunar_orientation_de440.json")
            .read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as exc:
        raise LunarOrientationResourceIdentityError(
            "packaged lunar-orientation manifest is unreadable"
        ) from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise LunarOrientationResourceIdentityError(
            "unsupported lunar-orientation manifest schema"
        )
    for key in ("pck", "frame_kernel", "target_frame", "orientation_model"):
        if key not in payload:
            raise LunarOrientationResourceIdentityError(
                f"lunar-orientation manifest is missing {key!r}"
            )
    return payload


def _legacy_lunar_limb_path(filename: str) -> Path:
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        return Path(local_appdata) / "Moira" / "lunar_limb" / "kernels" / filename
    return Path.home() / ".cache" / "moira" / "lunar_limb" / "kernels" / filename


def _resolve_resource(filename: str) -> Path:
    primary = find_kernel(filename)
    if primary.is_file():
        return primary
    legacy = _legacy_lunar_limb_path(filename)
    if legacy.is_file():
        return legacy
    raise LunarOrientationResourceMissingError(
        f"required lunar-orientation resource is not installed: {filename}; "
        "run moira-download-kernels --lunar-orientation"
    )


@lru_cache(maxsize=8)
def _verified_identity(path_text: str, expected_bytes: int, expected_sha256: str) -> str:
    path = Path(path_text)
    try:
        byte_length = path.stat().st_size
    except OSError as exc:
        raise LunarOrientationResourceMissingError(
            f"required lunar-orientation resource is unavailable: {path.name}"
        ) from exc
    if byte_length != expected_bytes:
        raise LunarOrientationResourceIdentityError(
            f"lunar-orientation resource byte length mismatch: {path.name}"
        )
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as exc:
        raise LunarOrientationResourceIdentityError(
            f"lunar-orientation resource could not be hashed: {path.name}"
        ) from exc
    actual = digest.hexdigest()
    if actual != expected_sha256:
        raise LunarOrientationResourceIdentityError(
            f"lunar-orientation resource SHA-256 mismatch: {path.name}"
        )
    return actual


def _matrix(value: object) -> tuple[tuple[float, float, float], ...]:
    if not isinstance(value, list) or len(value) != 3:
        raise LunarOrientationResourceIdentityError("PA-to-ME matrix must be 3x3")
    rows = tuple(
        tuple(_finite_number("PA-to-ME matrix value", item) for item in row)
        for row in value
        if isinstance(row, list) and len(row) == 3
    )
    if len(rows) != 3:
        raise LunarOrientationResourceIdentityError("PA-to-ME matrix must be 3x3")
    for left in range(3):
        for right in range(3):
            dot = sum(rows[left][axis] * rows[right][axis] for axis in range(3))
            expected = 1.0 if left == right else 0.0
            if not math.isclose(dot, expected, rel_tol=0.0, abs_tol=2.0e-15):
                raise LunarOrientationResourceIdentityError(
                    "PA-to-ME matrix is not orthonormal"
                )
    return rows


def _open_lunar_pck(path: Path, frame_id: int):
    """Open a pinned ICRF Type 2 orientation kernel and check its descriptors."""
    handle = None
    try:
        handle = moira_native.open_pck_kernel(str(path))
        summaries = handle.catalog().get("summaries", [])
        if not summaries or any(
            tuple(item.get("descriptor", ()))[2:5] != (frame_id, 1, 2)
            for item in summaries
        ):
            raise ValueError("unexpected frame class, inertial frame, or data type")
        coverage = tuple(float(value) for value in handle.coverage(frame_id))
    except Exception as exc:
        if handle is not None:
            handle.close()
        raise LunarOrientationResourceIdentityError(
            f"admitted lunar binary PCK could not be validated: {path.name}"
        ) from exc
    return handle, coverage


@lru_cache(maxsize=8)
def inpop19a_lunar_orientation_resources(directory: Path, release: str) -> LunarOrientationResources:
    """Load the matching IMCCE principal-axis PCK and FK beside an INPOP19a SPK."""
    stem = f"inpop19a_TDB_{release}_spice"
    pck_path = directory / f"{stem}.bpc"
    frame_path = directory / f"{stem}.tf"
    pck_bytes, expected_pck_sha256 = _INPOP19A_PCK[release]
    pck_sha256 = _verified_identity(str(pck_path), pck_bytes, expected_pck_sha256)
    fk_sha256 = _verified_identity(str(frame_path), 541, _INPOP19A_FK_SHA256)
    handle, coverage = _open_lunar_pck(pck_path, _INPOP19A_FRAME_ID)
    return LunarOrientationResources(
        handle=handle,
        pck_path=pck_path,
        frame_kernel_path=frame_path,
        pck_sha256=pck_sha256,
        frame_kernel_sha256=fk_sha256,
        orientation_model="IMCCE INPOP19a lunar principal-axis orientation",
        pa_frame_name=_INPOP19A_FRAME,
        pa_frame_id=_INPOP19A_FRAME_ID,
        target_frame_name=_INPOP19A_FRAME,
        target_frame_id=_INPOP19A_FRAME_ID,
        pa_to_target_matrix=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        coverage_start_jd_tdb=coverage[0],
        coverage_end_jd_tdb=coverage[1],
    )


@lru_cache(maxsize=1)
def lunar_orientation_resources() -> LunarOrientationResources:
    manifest = _manifest()
    pck = manifest["pck"]
    frame_kernel = manifest["frame_kernel"]
    target = manifest["target_frame"]
    if not isinstance(pck, dict) or not isinstance(frame_kernel, dict) or not isinstance(target, dict):
        raise LunarOrientationResourceIdentityError(
            "lunar-orientation manifest resource entries must be objects"
        )
    if (
        pck.get("frame_class_id") != 31008
        or pck.get("inertial_frame_id") != 1
        or pck.get("data_type") != 2
        or pck.get("frame_name") != "MOON_PA_DE440"
        or target.get("frame_id") != 31009
        or target.get("frame_name") != "MOON_ME_DE440_ME421"
        or target.get("relative_frame") != "MOON_PA_DE440"
        or target.get("axes") != [3, 2, 1]
        or target.get("direction") != "relative_frame_to_target_frame"
    ):
        raise LunarOrientationResourceIdentityError(
            "lunar-orientation manifest frame contract is not admitted"
        )
    pck_path = _resolve_resource(str(pck["filename"]))
    frame_path = _resolve_resource(str(frame_kernel["filename"]))
    pck_digest = _verified_identity(
        str(pck_path.resolve()), int(pck["byte_length"]), str(pck["sha256"])
    )
    frame_digest = _verified_identity(
        str(frame_path.resolve()),
        int(frame_kernel["byte_length"]),
        str(frame_kernel["sha256"]),
    )
    handle, coverage = _open_lunar_pck(pck_path, 31008)
    return LunarOrientationResources(
        handle=handle,
        pck_path=pck_path,
        frame_kernel_path=frame_path,
        pck_sha256=pck_digest,
        frame_kernel_sha256=frame_digest,
        orientation_model=str(manifest["orientation_model"]),
        pa_frame_name=str(pck["frame_name"]),
        pa_frame_id=int(pck["frame_class_id"]),
        target_frame_name=str(target["frame_name"]),
        target_frame_id=int(target["frame_id"]),
        pa_to_target_matrix=_matrix(target["matrix"]),
        coverage_start_jd_tdb=coverage[0],
        coverage_end_jd_tdb=coverage[1],
    )


def _multiply(
    left: Sequence[Sequence[float]],
    right: Sequence[Sequence[float]],
) -> tuple[tuple[float, float, float], ...]:
    return tuple(
        tuple(sum(left[row][axis] * right[axis][column] for axis in range(3)) for column in range(3))
        for row in range(3)
    )


def lunar_me_rotation(jd_tdb: float) -> tuple[tuple[float, float, float], ...]:
    """Rotate J2000 into the admitted DE440 mean-Earth frame."""
    return lunar_orientation_rotation(jd_tdb, lunar_orientation_resources())


def inpop19a_de421_me_rotation(
    jd_tdb: float, resources: LunarOrientationResources,
) -> tuple[tuple[float, float, float], ...]:
    """Rotate J2000 into the DE421 ME terrain axes using the INPOP19a PCK."""
    from .coordinates import rot_x_axis, rot_y_axis, rot_z_axis

    if resources.target_frame_name != _INPOP19A_FRAME:
        raise LunarOrientationResourceIdentityError("INPOP19a principal-axis assets required")
    # Rambaux et al. (2026), section 3.2, equation 10 and Appendix A.
    # The reflector fit is a passive PA-to-DE421-ME rotation in arcseconds.
    # https://doi.org/10.1051/0004-6361/202555962
    x, y, z = (math.radians(angle / 3600.0) for angle in (-0.2769, -78.6358, -67.7316))
    pa_to_me = _multiply(_multiply(rot_x_axis(x), rot_y_axis(y)), rot_z_axis(z))
    return _multiply(pa_to_me, lunar_orientation_rotation(jd_tdb, resources))


def lunar_orientation_rotation(
    jd_tdb: float, resources: LunarOrientationResources,
) -> tuple[tuple[float, float, float], ...]:
    """Rotate J2000 into the body-fixed frame declared by the selected assets."""
    epoch = _finite_number("jd_tdb", jd_tdb)
    if not resources.coverage_start_jd_tdb <= epoch <= resources.coverage_end_jd_tdb:
        raise LunarOrientationCoverageError(
            f"lunar orientation epoch is outside {resources.pck_path.name} coverage"
        )
    try:
        j2000_to_pa = resources.handle.rotation_matrix(epoch, resources.pa_frame_id)
    except (IndexError, ValueError, OverflowError) as exc:
        raise LunarOrientationCoverageError(
            "lunar orientation epoch is outside binary PCK coverage"
        ) from exc
    return _multiply(resources.pa_to_target_matrix, j2000_to_pa)


__all__ = [
    "LunarOrientationCoverageError",
    "LunarOrientationResourceError",
    "LunarOrientationResourceIdentityError",
    "LunarOrientationResourceMissingError",
]
