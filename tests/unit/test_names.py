"""The name `haides` wherever a person or the system sees one: the app's three folders, the client's launcher, the log,
the autostart entry, the product's slug, the icons' files, the release files' names and the documents that name a
folder. The Python package keeps its name `ade` (`python -m ade`, the module paths). Expected values are written out
here; the icons' bytes are the ones they had under their old names, but for the four drawings recoloured in the
palette (task p9c2e1) and what the icon script made of them.
"""
import hashlib                                                               # an icon's bytes
import importlib.util                                                        # build_inside.py, by its path
import json                                                                  # product.json, the builder's file
import sys                                                                   # an absolute program for the launcher
from pathlib import Path                                                     # files

import pytest                                                                # parametrised cases

from ade.adapters import autostart, client_launcher, log                     # the two file names, the launcher
from ade.adapters.env import APP_NAME, Env                                   # the folders' segment

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
ICONS = REPO / "packaging" / "icons"                                         # the icon set
OLD = {                                                                      # each renamed file → its sha256 now
    "hicolor/128x128/apps/haides.png": "90ca08632d3c8cf309e035223f2048309f1718974661ecce368816df560fce21",
    "hicolor/16x16/apps/haides.png": "d01faf0f9904c0ea43b696717e15d024e689ebfae8be89361a49c0c1cb58a460",
    "hicolor/24x24/apps/haides.png": "11865c39616ceb1c0801591fcb37b264ea717d194ba40ec4380a7b6c7d40e087",
    "hicolor/256x256/apps/haides.png": "bcbf2a91ad40e539dad76614767b3d902aed3e62968a8c145026f14a099dbbbd",
    "hicolor/32x32/apps/haides.png": "7c38ba06e3b50eb9c1777893c7729144a874f63d3ce6c8d6e69e54ce1e929c4c",
    "hicolor/48x48/apps/haides.png": "a0b6c6af8d3852335eb5fe8b56b7d413a9ae38ba2efb27e97969e912b9c976db",
    "hicolor/512x512/apps/haides.png": "cce026e148cdc0aebd8df06616ec8c0fbef9003c362d968d71ab864c4c86a920",
    "hicolor/64x64/apps/haides.png": "beed9229266d0bbbeb5af90812e18bc9e06604e7e9d1f50d47b2cc5eddd3e5b9",
    "hicolor/scalable/apps/haides.svg": "8c65bc40d34509a2a39141860322424db8773628ad2128047b23a0efb888344b",
    "hicolor/symbolic/apps/haides-symbolic.svg": "266d0135acffde91affe628526d6762b280f5d72efae61ac17f33006bca834f9",
    "src/haides-16.svg": "a5003d05826d85f7e7b297d9e38f95eb682f41f3330288865f9f673ba24b8bfd",
    "src/haides-24.svg": "4fd1f14e5bb2538a0c64cc54c95f3e1f0fd0ea71e71cfea2159deec1f785ec30",
    "src/haides-32.svg": "b592d1ce3c26b72baf4b49dd375119b43eea3420aa82c9aef88f5f6cb3ca9105",
    "src/haides-symbolic.svg": "266d0135acffde91affe628526d6762b280f5d72efae61ac17f33006bca834f9",
    "src/haides.svg": "8c65bc40d34509a2a39141860322424db8773628ad2128047b23a0efb888344b",
}
OLD_FOLDERS = ("~/.config/ade", "~/.local/share/ade", "$XDG_RUNTIME_DIR/ade", "bin/ade")  # what a document must not name


def test_the_app_name_its_folders_the_launcher_the_log_and_the_entry_say_haides(tmp_path):
    # Catches: one folder, the launcher, the log or the autostart entry still named `ade` while the rest says `haides`
    # (a person would find two names on one machine), or a slug that drifts from the backend's folders.
    home, run = tmp_path / "home", tmp_path / "run"                          # a made-up home and runtime folder
    dirs = Env({"HOME": str(home), "XDG_RUNTIME_DIR": str(run)}).app_dirs()  # the XDG fallbacks over that home
    assert APP_NAME == "haides"                                              # the one segment
    assert (dirs.config, dirs.data, dirs.runtime) == (home / ".config" / "haides", home / ".local" / "share" / "haides",
                                                      run / "haides")       # each folder
    done = client_launcher.write(dirs.data / "bin", [sys.executable])        # the launcher, as the shell's mode writes it
    assert done.state == client_launcher.WRITTEN                             # written
    assert sorted(p.name for p in (dirs.data / "bin").iterdir()) == ["haides"]  # `<data>/haides/bin/haides`, alone
    assert (log.FILE_NAME, autostart.FILE_NAME) == ("haides.log", "haides.desktop")  # the two files a person sees
    product = json.loads((REPO / "product.json").read_text(encoding="utf-8"))  # the product's identity
    assert product["slug"] == "haides" == APP_NAME                           # the shell's folders are the backend's


def test_no_icon_file_is_named_ade_and_each_haides_file_keeps_its_bytes():
    # Catches: an icon left under its old name (a desktop entry naming `haides` would find no icon), a drawing changed
    # by the move, or a manifest whose names or sources still say `ade`.
    left = sorted(p.relative_to(ICONS).as_posix() for p in ICONS.rglob("*") if p.is_file() and p.name.startswith("ade"))
    assert left == []                                                        # none left under the old name
    assert {rel: hashlib.sha256((ICONS / rel).read_bytes()).hexdigest() for rel in OLD} == OLD  # the same bytes
    rows = [line.split() for line in (ICONS / "SOURCES.sha256").read_text(encoding="utf-8").splitlines()]  # the manifest
    assert {row[1]: row[0] for row in rows if row[1] in OLD} == OLD          # a row per renamed file, its hash unchanged
    assert [w for row in rows for w in row[1:] if Path(w).name.startswith("ade")] == []  # both columns say `haides`


def test_the_release_files_are_named_by_the_product_name():
    # Catches: a release page showing `ade-0.1.0-…` files beside a product called HAIDES, or a container that looks for
    # other names than the builder wrote (the build would fail at its end).
    builder = json.loads((REPO / "packaging" / "electron-builder.json").read_text(encoding="utf-8"))  # the fixed part
    assert (builder["appImage"]["artifactName"], builder["deb"]["artifactName"], builder["rpm"]["artifactName"]) == (
        "${productName}-${version}-${arch}.${ext}", "${productName}_${version}_${arch}.${ext}",
        "${productName}-${version}.${arch}.${ext}")                          # the builder's own template words
    spec = importlib.util.spec_from_file_location("packaging_build_inside", REPO / "packaging" / "build_inside.py")
    inside = importlib.util.module_from_spec(spec)                           # the container's steps, by path
    spec.loader.exec_module(inside)                                          # defined, nothing run
    config = {"extraMetadata": {"productName": "HAIDES"}}                    # the builder's written configuration
    assert inside.artifact_names(config, "0.1.0", ["appimage", "deb", "rpm"]) == [
        "HAIDES-0.1.0-x86_64.AppImage", "HAIDES_0.1.0_amd64.deb", "HAIDES-0.1.0.x86_64.rpm"]  # in the build's order


@pytest.mark.parametrize("document", ["README.md", "docs/sessions.md", "docs/architecture.md"])
def test_the_documents_name_no_old_folder(document):
    # Catches: a person told to look in `~/.config/ade` or to link `bin/ade` after the folders were renamed.
    text = (REPO / document).read_text(encoding="utf-8")                     # as a person reads it
    assert [old for old in OLD_FOLDERS if old in text] == []                 # none of the old names
