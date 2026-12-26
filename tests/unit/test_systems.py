"""The table of the systems the app is built on (`packaging/systems.py`) agrees with every other place that states the
same thing: the container's interpreter and Node, the hashed lists, the checksums of Electron, the window's own pin and
the name under which the window starts the backend. Read from the files; nothing is fetched.
"""
import json                                                                  # the checksums, the window's pin
import re                                                                    # the container's pins

import pytest                                                                # one case a system

from tests.unit.native_scripts import REPO, systems                          # the table
from tests.unit.test_packaging_pins import PIN, disagreements, pins          # a hashed list, read

ROWS = pytest.mark.parametrize("row", systems.SYSTEMS, ids=lambda row: row.name)  # each system


def test_each_system_has_a_row_and_another_is_refused_by_name():
    # Catches: a build on a machine nobody named (another processor), made with the wrong archives.
    assert [systems.here(platform, machine).name for platform, machine in (
        ("linux", "x86_64"), ("darwin", "arm64"), ("win32", "AMD64"))] == ["linux", "macos", "windows"]
    for platform, machine in (("darwin", "x86_64"), ("linux", "aarch64"), ("win32", "ARM64"), ("freebsd15", "amd64")):
        with pytest.raises(LookupError, match=f"{platform} {machine}"):      # said with what it is
            systems.here(platform, machine)                                  # no row


def test_the_interpreter_and_node_are_the_containers():
    # Catches: another Python frozen for one system than for the others, or a pin moved in one of the two places.
    text = (REPO / "packaging" / "Containerfile").read_text(encoding="utf-8")  # what the container fetches
    python, node = systems.LINUX.python, systems.LINUX.node                  # the row of the container's system
    for pin in (python, node):                                               # both archives
        assert f"ADD {pin.url} " in text and pin.sha256 in text, pin.url     # the same address, the same hash
    for row in systems.SYSTEMS:                                              # each system
        assert row.python.url.startswith(systems.PYTHONS), row.name          # the same release and version
        assert row.node.url.startswith(systems.NODES), row.name              # the same version
    assert len({row.python.sha256 for row in systems.SYSTEMS} | {row.node.sha256 for row in systems.SYSTEMS}) == 6  # own


@ROWS
def test_the_hashed_list_is_the_containers_with_the_rows_own(row):
    # Catches: a system frozen with another version of a library, or with one the row does not name.
    ours = (REPO / "packaging" / row.requirements).read_text(encoding="utf-8")  # this system's list
    theirs = (REPO / "packaging" / "requirements.txt").read_text(encoding="utf-8")  # the container's
    assert disagreements(ours, theirs) == {}                                 # the same versions
    assert {**pins(theirs), **pins("\n".join(row.pins))} == pins(ours)       # its own beside them, none missing
    lines = ours.splitlines()                                                # as pip reads it
    for at in (i for i, line in enumerate(lines) if PIN.match(line)):        # each pin
        assert re.fullmatch(r"\s+--hash=sha256:[0-9a-f]{64}", lines[at + 1]), lines[at]  # with its hash


@ROWS
def test_electrons_zip_is_pinned_for_the_windows_version(row):
    # Catches: a new Electron pinned for the container alone: the other systems could not be built.
    version = json.loads((REPO / "shell" / "package.json").read_text(encoding="utf-8"))["devDependencies"]["electron"]
    sums = json.loads((REPO / "packaging" / "electron-checksums.json").read_text(encoding="utf-8"))  # one a zip
    assert re.fullmatch(r"[0-9a-f]{64}", sums[f"electron-v{version}-{row.electron}.zip"])  # there


def test_the_containers_system_is_given_no_package_here():
    # Catches: a second way to make the packages the project releases, which the container alone makes.
    assert systems.LINUX.packages == () and "--dir" in systems.LINUX.flags   # the unpacked folder alone
    for row in (systems.MACOS, systems.WINDOWS):                             # the two built here
        assert len(row.packages) == 2 and "--dir" not in row.flags, row.name  # what a person is given
        assert all(name.startswith("{name}-{version}-" + row.name) for name in row.packages)  # each says its system
