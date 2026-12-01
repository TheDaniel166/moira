"""Emit exact C++ hexadecimal literals from the frozen coefficient words."""
from array import array
from pathlib import Path
import sys
import tarfile


BODIES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 301)


def materialize(archive: Path, destination: Path) -> None:
    """Unpack the fixed set of inputs into the CMake build directory."""
    with tarfile.open(archive, "r:xz") as package:
        files = {member.name: member for member in package.getmembers()}

        def payload(name):
            with package.extractfile(files.pop(name)) as file:
                return file.read()

        for name in ("catalog.cpp", "grouped_data.hpp"):
            (destination / name).write_bytes(payload(name))
        for body in BODIES:
            stem = f"body_{body}"
            source = payload(stem + ".cpp").decode("utf-8")
            before, rest = source.split("@ANCHORS@\n")
            middle, after = rest.split("@CORRECTIONS@\n")
            with (destination / (stem + ".cpp")).open("w", encoding="utf-8", newline="\n") as file:
                for prefix, field in ((before, "anchors"), (middle, "corrections")):
                    file.write(prefix)
                    values = array("d")
                    values.frombytes(payload(f"{stem}_{field}.f64"))
                    if values.itemsize != 8:
                        raise RuntimeError("the coefficient archive requires binary64")
                    if sys.byteorder != "little":
                        values.byteswap()
                    for index in range(0, len(values), 6):
                        file.write("    " + ", ".join(value.hex() for value in values[index:index + 6]) + ",\n")
                file.write(after)
        if files:
            raise RuntimeError(f"unexpected coefficient entries: {sorted(files)}")


if __name__ == "__main__":
    materialize(Path(sys.argv[1]), Path(sys.argv[2]))
