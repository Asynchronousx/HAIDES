"""The inspection of a natively built app (`packaging/native_inspect.py`) names what is missing, what is another
content and what may never be there, on a made-up app of each system; a whole one has nothing to say. The rules of the
window's archive are the container's and are checked with it (`test_inspect_packages.py`).
"""
import json                                                                  # an archive's table
import re                                                                    # the marks
import shutil                                                                # the page's copy
import struct                                                                # its two headers
import sys                                                                   # a tool taken away

import pytest                                                                # one case a system

from tests.unit.native_scripts import REPO, VALUES, native_config, native_inspect, systems  # the inspection

ROWS = pytest.mark.parametrize("row", systems.SYSTEMS, ids=lambda row: row.name)  # each system
LISTING = "\n".join(sorted(native_inspect.app_modules()))                    # every module of the app, one a line


def made(tmp_path, row):
    """A whole app of `row` with next to nothing in it: (its folder, the build's places, the freezer's files)."""
    places = native_config.Places(tmp_path / "out")                          # the build's folder
    app = tmp_path / "app"                                                   # the app itself
    root = app / row.resources                                               # its resources
    inside = root / "backend" / "_internal"                                  # the frozen folder's top
    shutil.copytree(REPO / "ade" / "web", inside / "ade" / "web")            # the page
    shutil.copytree(REPO / "ade" / "clis", inside / "ade" / "clis")          # the CLIs' files
    program = root / "backend" / (native_config.filled(row.backend, VALUES) + row.ending)  # what is started
    program.write_bytes(b"program")                                          # there
    for name in ("product.json", "pyproject.toml"):                          # the backend's two
        shutil.copy(REPO / name, inside)                                     # as they are
    for package, names in row.libraries:                                     # what no analysis finds
        (inside / package).mkdir()                                           # its folder
        for name in names:                                                   # each file
            (inside / package / name).write_bytes(b"library")                # there
    for name in ("LICENSE", "NOTICE", "product.json"):                       # the app's own three
        shutil.copy(REPO / name, root)                                       # as they are
    places.work.mkdir(parents=True)                                          # what the build wrote
    for place in (places.work, root):                                        # the notices and their copy
        (place / "THIRD_PARTY_NOTICES.md").write_text("notices of this system", encoding="utf-8")  # the same
    if "icon.png" not in row.without:                                        # a window that takes a picture
        (root / "icon.png").write_bytes(b"picture")                          # there
    for name in ("LICENSE.electron.txt", "LICENSES.chromium.html"):          # Electron's two
        (app / row.texts / name).write_text("its licence", encoding="utf-8")  # where this system has them
    return app, places, native_inspect.files_under(root / "backend")         # as frozen


@ROWS
def test_a_whole_app_has_nothing_to_say(row, tmp_path):
    # Catches: a rule that no real app can keep, or one that holds for one system alone.
    app, places, frozen = made(tmp_path, row)                                # as a build leaves it
    backend = app / row.resources / "backend"                                # the frozen folder
    assert native_inspect.backend_wrong(backend, row, VALUES, frozen, LISTING) == []  # whole
    assert native_inspect.resources_wrong(app, row, places) == []            # whole


@ROWS
def test_what_is_missing_from_the_backend_is_named(row, tmp_path):
    # Catches: a page without one of its files, a CLI the app no longer knows, a module that no import reaches, a
    # library or a program that is not there: each is an app that starts and then fails.
    app, _places, frozen = made(tmp_path, row)                               # whole, then spoilt
    backend = app / row.resources / "backend"                                # the frozen folder
    (backend / "_internal" / "ade" / "clis" / "codex.toml").unlink()         # a CLI's file
    (backend / "_internal" / "ade" / "web" / "index.html").write_text("another page", encoding="utf-8")  # changed
    (backend / "_internal" / "pyproject.toml").write_text("", encoding="utf-8")  # no version in it
    program = backend / (native_config.filled(row.backend, VALUES) + row.ending)  # what is started
    program.unlink()                                                         # gone
    listing = LISTING.replace("ade.adapters.descriptions", "")               # a module left out
    wrong = native_inspect.backend_wrong(backend, row, VALUES, frozen, listing)  # asked
    assert f"backend: no program {program.name}" in wrong                    # by its name
    assert "backend/clis: codex.toml is missing" in wrong                    # each in words
    assert "backend/web: index.html has another content" in wrong
    assert "backend: pyproject.toml is not the repository's" in wrong
    assert "backend: the module ade.adapters.descriptions is not in the program" in wrong
    assert f"backend: {program.name} differs from what was frozen" in wrong  # the freezer had made it


def test_a_library_no_analysis_finds_is_asked_for(tmp_path):
    # Catches: a frozen app that opens no terminal on the system that needs those two files.
    app, _places, frozen = made(tmp_path, systems.WINDOWS)                   # the system with libraries
    backend = app / "resources" / "backend"                                  # its frozen folder
    (backend / "_internal" / "winpty" / "OpenConsole.exe").unlink()          # one of the two
    wrong = native_inspect.backend_wrong(backend, systems.WINDOWS, VALUES, frozen, LISTING)  # asked
    assert "backend: no winpty/OpenConsole.exe" in wrong                     # named


@ROWS
def test_what_may_not_be_in_the_resources_is_named(row, tmp_path):
    # Catches: a package for one person that looks for updates, Electron's own app, another system's notices, the licence
    # texts gone. A build with a feed has checks of its own (`test_native_feed.py`).
    app, places, _frozen = made(tmp_path, row)                               # whole, then spoilt
    root = app / row.resources                                               # its resources
    for name in ("app-update.yml", "package-type", "default_app.asar"):      # never here
        (root / name).write_text("", encoding="utf-8")                       # there
    (root / "THIRD_PARTY_NOTICES.md").write_text("notices of another system", encoding="utf-8")  # changed
    (app / row.texts / "LICENSES.chromium.html").unlink()                    # Chromium's
    wrong = native_inspect.resources_wrong(app, row, places)                 # asked
    assert {"resources: app-update.yml names an update", "resources: package-type names an update",
            "resources: default_app.asar is Electron's own app",
            "resources: THIRD_PARTY_NOTICES.md is missing or another text"} < set(wrong)  # each in words
    assert any(line.startswith("no LICENSES.chromium.html in ") for line in wrong)  # and where it was looked for


@ROWS
def test_electrons_own_switches_are_every_packages(row, tmp_path):
    # Catches: a build where one of them was turned (a program that runs any script it is handed, or no longer keeps
    # its page's code whole), the wrong file read, or a file that carries none taken for a program of Electron's.
    app = tmp_path / "app"                                                   # a made-up app
    file = app / (row.fuses or native_config.filled(row.window, VALUES))     # where this system keeps them
    file.parent.mkdir(parents=True)                                          # its folder
    carried = lambda wire: b"code" + native_inspect.FUSED + bytes((1, len(wire))) + wire.encode() + b"more code"  # one
    file.write_bytes(carried(systems.FUSES))                                 # as Electron ships them
    assert native_inspect.fuses_wrong(app, row, VALUES) == []                # the same
    other = "0" + systems.FUSES[1:]                                          # the first one turned
    file.write_bytes(carried(other))                                         # in this package
    assert native_inspect.fuses_wrong(app, row, VALUES) == [f"window: Electron's fuses are ['{other}'], not {systems.FUSES}"]
    file.write_bytes(carried(systems.FUSES) + carried(other))                # a program for two processors
    assert native_inspect.fuses_wrong(app, row, VALUES) != []                # the second is read too
    file.write_bytes(b"another program")                                     # not Electron's
    assert native_inspect.fuses_wrong(app, row, VALUES) == [f"window: Electron's fuses are not there, not {systems.FUSES}"]


def test_a_person_is_given_the_named_files_and_nothing_of_an_update(tmp_path):
    # Catches: a build that says it is whole with an installer missing or empty, or with a feed beside it.
    (tmp_path / "A-setup.exe").write_bytes(b"")                              # empty
    (tmp_path / "latest-mac.yml").write_text("version: 1", encoding="utf-8")  # a feed's file
    (tmp_path / "A.zip.blockmap").write_bytes(b"map")                        # a feed's other file
    assert sorted(native_inspect.packages_wrong(tmp_path, ["A-setup.exe", "A.zip"])) == [
        "packages: A.zip.blockmap describes an update", "packages: latest-mac.yml describes an update",
        "packages: no A-setup.exe", "packages: no A.zip"]                    # written out


@pytest.mark.parametrize(("home", "written"), [
    ("C:\\Users\\Orchard Keeper", ["C:\\Users\\Orchard Keeper\\x", "C:/Users/Orchard Keeper/x", "C:\\\\Users\\\\Orchard Keeper"]),
    ("/Users/orchardkeeper", ["/Users/orchardkeeper/x"])])                   # the two other systems' ways
def test_the_home_folder_is_found_in_each_way_it_is_written(home, written, monkeypatch, tmp_path):
    # Catches: the builder's own folder in a published file, written with `/`, inside a string, or in two bytes a letter.
    monkeypatch.setattr(native_inspect.scan_private, "markers", lambda: {})  # these marks alone
    monkeypatch.setattr(native_inspect.Path, "home", lambda: home)           # a made-up person's
    (tmp_path / "app").mkdir()                                               # what is read
    for number, text in enumerate(written):                                  # each way
        (tmp_path / "app" / f"{number}.bin").write_bytes(b"\0" + text.encode("utf-8") + b"\0")  # one byte a letter
        (tmp_path / "app" / f"{number}w.bin").write_bytes(b"\0" + text.encode("utf-16-le") + b"\0")  # two
    wrong, count = native_inspect.private_wrong([tmp_path / "app"])          # asked
    assert count == 2 * len(written)                                         # each file read
    assert {re.sub(r"^private: app.(\d+w?)\.bin: .*$", r"\1", line) for line in wrong} == {
        f"{number}{kind}" for number in range(len(written)) for kind in ("", "w")}  # each found, the kind said


def test_the_builders_name_is_looked_for_where_the_private_tool_is_left_out(monkeypatch, tmp_path):
    # Catches: a build that ends before its scan in the public tree, which has no `tools/rewrite.py`, or one that takes
    # an account's name for a public one there.
    monkeypatch.setitem(sys.modules, "rewrite", None)                        # `from rewrite import …` fails, as it does there
    monkeypatch.setattr(native_inspect.scan_private.getpass, "getuser", lambda: "orchardkeeper")  # a made-up person's
    (tmp_path / "app").mkdir()                                               # what is read
    (tmp_path / "app" / "a.bin").write_bytes(b"\0by OrchardKeeper\0")        # their name, in a file of the app
    wrong, count = native_inspect.private_wrong([tmp_path / "app"])          # asked
    assert (count, len(wrong)) == (1, 1) and wrong[0].endswith("a.bin: account name"), wrong  # found, by its kind


@pytest.mark.parametrize("account", ["runneradmin", "runner", "root"])
def test_a_hosted_machines_home_is_nobodys_and_the_builds_folder_is_still_looked_for(account, monkeypatch, tmp_path):
    # Catches: a build that fails on a hosted machine because a library was made on another one like it, or one that
    # lets the build's own folder through there.
    home = f"C:\\Users\\{account}"                                           # as the system names it
    monkeypatch.setitem(sys.modules, "rewrite", None)                        # the public tree, as such a machine has it
    monkeypatch.setattr(native_inspect.getpass, "getuser", lambda: account)  # no person's
    monkeypatch.setattr(native_inspect.Path, "home", lambda: home)           # its folder
    (tmp_path / "app").mkdir()                                               # what is read
    (tmp_path / "app" / "library.pyd").write_bytes(f"{home}\\.cargo\\registry\\src\\a.rs".encode())  # its maker's path
    (tmp_path / "app" / "ours.bin").write_bytes(str(REPO).encode() + b"/ade/x.py")  # this build's
    assert native_inspect.private_wrong([tmp_path / "app"])[0] == ["private: app/ours.bin: build folder, any form"]  # one


def test_the_windows_archive_is_read_with_the_containers_rules(tmp_path):
    # Catches: an archive nobody looked into: a module left out, a package nobody asked for.
    places = native_config.Places(tmp_path / "out")                          # the build's folder
    (places.work / "app").mkdir(parents=True)                                # the copy it was packed from
    (places.work / "app" / "main.js").write_text("", encoding="utf-8")       # its one module
    (places.work / "app" / "package-lock.json").write_text('{"packages": {}}', encoding="utf-8")  # no package
    (places.work / "THIRD_PARTY_NOTICES.md").write_text("", encoding="utf-8")  # nothing to say
    table = json.dumps({"files": {"package.json": {}, "other.js": {},        # what the archive holds
                                  "node_modules": {"files": {"a": {"files": {}}}}}}).encode("utf-8")
    (tmp_path / "app" / "resources").mkdir(parents=True)                     # the app
    (tmp_path / "app" / "resources" / "app.asar").write_bytes(struct.pack("<4I", 4, 0, 0, len(table)) + table)
    wrong = native_inspect.window_wrong(tmp_path / "app", systems.WINDOWS, places)  # asked
    assert any("other.js" in line for line in wrong) and any("node_modules" in line for line in wrong), wrong  # both
