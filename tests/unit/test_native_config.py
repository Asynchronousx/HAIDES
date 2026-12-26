"""The builder's configuration of a native build (`packaging/native_config.py`), for each system of the table: what all
packages share, with this machine's places, the system's own part, and no feed unless one is given
(`test_native_feed.py`). Nothing is built; the expected values are written out here.
"""
import json                                                                  # the whole configuration as text
from pathlib import Path                                                     # files

import pytest                                                                # one case a system

from tests.unit.native_scripts import REPO, VALUES, native_config, systems   # the configuration, the table

OUT = Path("/made/up/out")                                                   # a build's folder
PLACES = native_config.Places(OUT)                                           # its parts
ROWS = pytest.mark.parametrize("row", systems.SYSTEMS, ids=lambda row: row.name)  # each system


def made(row) -> dict:
    """The configuration of `row` with made-up values."""
    return native_config.configuration(row, VALUES, OUT / "electron.zip", PLACES)  # as the build asks


def sources(config: dict) -> "dict[str, str]":
    """The files put in the resources: the name there → where it comes from."""
    return {item["to"]: item["from"] for item in config["extraResources"]}   # by its name


@ROWS
def test_every_place_is_this_machines_and_nothing_is_published(row):
    # Catches: a path of the container left in (the builder finds no file, or another's), a feed named by a native build.
    config = made(row)                                                       # the whole of it
    text = json.dumps(config)                                                # every value
    assert '"/src/' not in text and '"/out/' not in text and "{work}" not in text  # none of the container's
    assert config["publish"] is None and "electronDownload" not in config    # nothing published, nothing fetched
    assert config["electronDist"] == str(OUT / "electron.zip")               # the one fetched by its pin
    assert config["directories"] == {"output": str(OUT / "packages")}        # its own folder
    assert (config["appId"], config["copyright"]) == ("dev.example.orchard", "Copyright 2026 The Orchard team")
    assert config["extraMetadata"]["name"] == "orchard"                      # the product's


@ROWS
def test_the_resources_are_the_shared_ones_with_this_systems_notices(row):
    # Catches: another system's third-party notices in a package, a licence left out, a picture nothing reads.
    found = sources(made(row))                                               # name → source
    assert found["THIRD_PARTY_NOTICES.md"] == str(OUT / "work" / "THIRD_PARTY_NOTICES.md")  # written for this one
    assert (found["backend"], found["LICENSE"]) == (str(OUT / "dist" / "backend"), str(REPO / "LICENSE"))  # as shared
    wanted = {"backend", "product.json", "LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"}  # in every package
    assert found.keys() - wanted == ({"icon.png"} if row.name == "linux" else set())  # the window's picture


def test_the_containers_own_part_stays_with_its_system():
    # Catches: a build that asks for the container's packages on another system (the builder refuses, or makes them).
    linux, others = made(systems.LINUX), [made(systems.MACOS), made(systems.WINDOWS)]  # the three
    assert linux["linux"]["executableName"] == "orchard"                     # its part, filled as in the container
    for config in [linux, *others]:                                          # the packages' formats
        assert not {"appImage", "deb", "rpm", "toolsets"} & config.keys()    # none is made here
    assert not any("linux" in config for config in others)                   # nor the part itself


def test_the_app_is_signed_by_no_one_and_says_so():
    # Catches: an app that this processor refuses to start (no signature at all), or a hardened runtime under a
    # signature that names no team: the system then refuses the app's own libraries.
    config = made(systems.MACOS)                                             # its part
    assert config["mac"]["identity"] == "-" and config["mac"]["hardenedRuntime"] is False  # by hand, no team
    assert config["mac"]["icon"] == str(OUT / "work" / "icon.icns")          # made at the build
    assert [target["target"] for target in config["mac"]["target"]] == ["dmg", "zip"]  # both
    assert config["dmg"]["writeUpdateInfo"] is False                         # no feed to describe


def test_the_installer_asks_nothing_and_keeps_what_the_person_made():
    # Catches: an installer that asks for an administrator, writes for everyone, puts an icon on the desktop unasked,
    # takes the person's data away with the app, or keeps over 100 MB of itself on the disk for good.
    config = made(systems.WINDOWS)                                           # its part
    nsis = config["nsis"]                                                    # the installer's
    assert (nsis["oneClick"], nsis["perMachine"], nsis["allowElevation"], nsis["packElevateHelper"]) == (True, False, False, False)
    assert (nsis["createDesktopShortcut"], nsis["createStartMenuShortcut"]) == (False, True)  # one place, the menu
    assert nsis["deleteAppDataOnUninstall"] is False                         # what was made stays
    hook = REPO / "packaging" / "installer.nsh"                              # it takes away the copy the builder keeps
    assert nsis["include"] == str(hook) and "!macro customInstall\n" in hook.read_text(encoding="utf-8")  # by its name there
    assert config["win"]["requestedExecutionLevel"] == "asInvoker"           # the app itself asks for nothing
    assert [target["target"] for target in config["win"]["target"]] == ["nsis", "zip"]  # both


def test_a_rows_names_are_filled_with_the_products():
    # Catches: a package or a program named after the slug where the name is meant, or the other way round.
    assert native_config.filled(systems.MACOS.folder, VALUES) == "mac-arm64/Orchard.app"  # as the builder names it
    assert native_config.filled(systems.WINDOWS.backend, VALUES) == "orchard"  # what is typed is the slug
    assert [native_config.filled(name, VALUES) for name in systems.WINDOWS.packages] == [
        "Orchard-1.2.3-windows-x64-setup.exe", "Orchard-1.2.3-windows-x64.zip"]  # written out
