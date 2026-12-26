"""The hashed list of wheels of each system whose app is built natively (`systems.py`): the names and versions of the
container's own list, `requirements.txt`, then the row's `pins`, each wheel fetched for that system and named by its
SHA-256, so that every system freezes the same versions of the same libraries.

    .venv/bin/python packaging/native_lock.py

It runs on any system (a wheel is fetched, never installed) and writes `requirements-<system>.txt` into this folder. Run
it when a pin changes, after `packaging/build.py lock`; `native.py` never runs it.
"""
from __future__ import annotations

import re                                                                    # the pins of the container's list
import subprocess                                                            # pip
import sys                                                                   # this interpreter; the module path
import tempfile                                                              # the wheels, for a moment
from pathlib import Path                                                     # the lists

HERE = Path(__file__).resolve().parent                                       # packaging/
sys.path.insert(0, str(HERE))                                                # this folder's own modules
import build_inside                                                          # noqa: E402  a wheel's name, version, hash
import systems                                                               # noqa: E402  the table

PIN = re.compile(r"^([A-Za-z0-9._-]+==[A-Za-z0-9.]+) \\$", re.MULTILINE)     # `name==version \`
HEAD = ("# Written by `packaging/native_lock.py`: the versions of requirements.txt and what this system needs beside\n"
        "# them, wheels only, one hash per wheel. Do not edit.\n")           # the file's first two lines


def fetched(system: systems.System, pins: "list[str]", to: Path) -> None:
    """The wheel of each of `pins` for `system`, in the folder `to`; an exit when pip finds none."""
    line = [sys.executable, "-m", "pip", "download", "--disable-pip-version-check", "--quiet", "--only-binary", ":all:",
            "--no-deps", "--platform", system.wheels, "--python-version", "3.14", "--implementation", "cp"]
    for abi in ("cp314", "abi3", "none"):                                    # what this interpreter loads
        line += ["--abi", abi]                                               # each kind of wheel
    subprocess.run([*line, "--dest", str(to), *pins], check=True)            # every one, or none


def written(system: systems.System) -> Path:
    """`requirements-<system>.txt`, made again from the container's list; its path."""
    pins = PIN.findall((HERE / "requirements.txt").read_text(encoding="utf-8")) + list(system.pins)  # the whole list
    with tempfile.TemporaryDirectory(prefix="wheels-") as folder:            # gone afterwards
        fetched(system, pins, Path(folder))                                  # each wheel
        rows = sorted(build_inside.wheel_row(path) for path in Path(folder).glob("*.whl"))  # (name, version, hash)
    if len(rows) != len(pins):                                               # two pins of one name, or a wheel missing
        raise SystemExit(f"native_lock: {len(pins)} pins gave {len(rows)} wheels for {system.name}")  # said
    text = HEAD + "".join(f"{name}=={version} \\\n    --hash=sha256:{digest}\n" for name, version, digest in rows)
    path = HERE / system.requirements                                        # beside the container's
    path.write_text(text, encoding="utf-8", newline="\n")                    # the same bytes on every system
    return path                                                              # said by `main`


def main() -> int:
    """Every list but the container's own; 0 when written."""
    for system in systems.SYSTEMS:                                           # each row
        if system.pins:                                                      # the first has none: its list is build.py's
            print(f"native_lock: {written(system).name} written")            # said
    return 0                                                                 # done


if __name__ == "__main__":                                                   # `python packaging/native_lock.py`
    sys.exit(main())                                                         # the exit code
