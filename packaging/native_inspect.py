"""What a natively built app must hold, read from its files: `native.py` asks before it says that a build is whole. Every
function gives the differences in words, none when there is none; nothing is changed and no process is started.

- the frozen backend whole (`backend_wrong`): its program, every file the freezer made, each module of `ade` in the
  program's archive, and the page, the files that describe the coding CLIs and the product's two as in the repository;
- the resources (`resources_wrong`): the licences, this system's notices, Electron's own two texts, the update feed the
  build was given and no other (`feed_wrong`);
- the window's archive (`window_wrong`), by the rules of the container's packages (`inspect_packages.py`);
- Electron's own switches, its «fuses», as on every other system (`fuses_wrong`);
- the files a person is given (`packages_wrong`): these, and nothing that describes an update but, with a feed, the one
  file its window asks for (`announced_wrong`);
- nothing of the machine it was built on (`private_wrong`): the rule of `scan_private.py`, with the ways the other
  systems write a path, and the folder of the build.
"""
from __future__ import annotations

import getpass                                                               # the account
import json                                                                  # the window's lockfile
import re                                                                    # the marks
from pathlib import Path                                                     # files

import build                                                                 # packaging/build.py: what a feed may name
import inspect_packages                                                      # the rules of the window's archive
import scan_private                                                          # the marks of a machine, the files' bytes
from native_config import NOTICES, REPO, Places, filled                      # where things are
from systems import FUSES, System                                            # Electron's switches, a row

ELECTRON_TEXTS = ("LICENSE.electron.txt", "LICENSES.chromium.html")          # its own two
NEVER = {inspect_packages.TYPE_FILE: "names an update",                      # a system package's kind: none is made here
         "default_app.asar": "is Electron's own app"}                        # what it opens when it is given none
UPDATES = re.compile(r"latest.*\.ya?ml|.*\.blockmap")                        # what the builder writes beside a feed
NO_ONES = ("root", "runner", "runneradmin")                                  # a system's own account, a hosted machine's
FUSED = b"dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX"                                  # the words before Electron's switches in a file


def files_under(root: Path) -> "set[str]":
    """Every file and link under `root`, by its path with `/`."""
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_symlink() or not path.is_dir()}


def same_files(label: str, ours: Path, theirs: Path) -> "list[str]":
    """What differs between the repository's folder `ours` and its copy: a file missing, one more, another content."""
    wanted = {name for name in files_under(ours) if "__pycache__" not in name}  # what the repository has
    found = files_under(theirs) if theirs.is_dir() else set()                # what the package has
    wrong = [f"{label}: {name} is missing" for name in sorted(wanted - found)]  # left out
    wrong += [f"{label}: {name} is not in the repository" for name in sorted(found - wanted)]  # one more
    return wrong + [f"{label}: {name} has another content" for name in sorted(wanted & found)
                    if (ours / name).read_bytes() != (theirs / name).read_bytes()]


def app_modules() -> "set[str]":
    """The name of each module of `ade`, as an import writes it."""
    names = ((path.relative_to(REPO).with_suffix("").as_posix()).replace("/", ".") for path in (REPO / "ade").rglob("*.py"))
    return {name.removesuffix(".__init__") for name in names}                # a package by its own name


def backend_wrong(backend: Path, system: System, values: "dict[str, str]", frozen: "set[str]", listing: str) -> "list[str]":
    """The folder `backend` of the app: `frozen` are the files the freezer made, `listing` the modules in the program's
    archive, one a line."""
    program = backend / (filled(system.backend, values) + system.ending)     # what the window starts
    wrong = [] if program.is_file() else [f"backend: no program {program.name}"]  # its name is a contract
    wrong += [f"backend: {name} differs from what was frozen" for name in sorted(files_under(backend) ^ frozen)]
    inside = backend / "_internal"                                           # the bundle's top folder
    wrong += same_files("backend/web", REPO / "ade" / "web", inside / "ade" / "web")  # the page
    wrong += same_files("backend/clis", REPO / "ade" / "clis", inside / "ade" / "clis")  # each CLI's file
    wrong += [f"backend: {name} is not the repository's" for name in ("product.json", "pyproject.toml")
              if not (inside / name).is_file() or (inside / name).read_bytes() != (REPO / name).read_bytes()]
    wrong += [f"backend: no {package}/{name}" for package, names in system.libraries for name in names
              if not (inside / package / name).is_file()]                    # what no analysis finds
    held = {line.strip() for line in listing.splitlines()}                   # the archive's modules
    return wrong + [f"backend: the module {name} is not in the program" for name in sorted(app_modules() - held)]


def feed_wrong(file: Path, feed: str) -> "list[str]":
    """The `file` in the resources that names the address where the window looks for a newer version: with a `feed`, this
    very address, in the form the window takes (`shell/updates.js`); with none, no such file."""
    if not feed:                                                             # a build for one person, for a test
        return [f"resources: {file.name} names an update"] if file.exists() else []  # its window would ask
    lines = file.read_text(encoding="utf-8").splitlines() if file.is_file() else []  # as the builder wrote it
    return [f"resources: {file.name} does not say «{line}»" for line in ("provider: generic", f"url: {feed}") if line not in lines]


def resources_wrong(app: Path, system: System, places: Places, feed: str = "") -> "list[str]":
    """The files beside the backend: the repository's licence, notice and product, this system's notices, the window's
    icon where it has one; Electron's two texts; the update `feed` the build was given; never Electron's own app."""
    root = app / system.resources                                            # the app's resources
    wanted = {"LICENSE": REPO / "LICENSE", "NOTICE": REPO / "NOTICE", "product.json": REPO / "product.json",
              NOTICES: places.work / NOTICES}                                # name → what it must be
    wrong = [f"resources: {name} is missing or another text" for name, source in wanted.items()
             if not (root / name).is_file() or (root / name).read_bytes() != source.read_bytes()]
    has = (root / "icon.png").is_file()                                      # the window's picture
    wrong += ["resources: icon.png"] if has == ("icon.png" in system.without) else []  # there exactly where it serves
    wrong += [f"no {name} in {(app / system.texts).name}" for name in ELECTRON_TEXTS
              if not (app / system.texts / name).is_file()]                  # Electron's own licence, Chromium's
    wrong += feed_wrong(root / inspect_packages.FEED_FILE, feed)             # an update's address
    return wrong + [f"resources: {name} {why}" for name, why in NEVER.items() if (root / name).exists()]


def window_wrong(app: Path, system: System, places: Places) -> "list[str]":
    """The window's archive: its modules, its production packages and no other, each with its licence."""
    header = inspect_packages.archive_header((app / system.resources / "app.asar").read_bytes())  # its table
    copy = places.work / "app"                                               # what it was packed from
    lock = inspect_packages.lock_modules(json.loads((copy / "package-lock.json").read_text(encoding="utf-8")))
    notices = (places.work / NOTICES).read_text(encoding="utf-8")            # a package without a file of its own
    return [*inspect_packages.archive_wrong(header, [path.name for path in copy.glob("*.js")], lock),
            *inspect_packages.archive_licences_wrong(header, lock, notices)]  # the container's two rules


def fuses(file: Path) -> "list[str]":
    """Electron's switches as `file` carries them, once for each processor it is made for: after fixed words, one byte
    for their form, one for their number, then a letter each (`0` off, `1` on, `r` gone)."""
    found, data = [], file.read_bytes()                                      # each row of them; the program
    at = data.find(FUSED)                                                    # the first
    while at >= 0:                                                           # one more
        first = at + len(FUSED) + 2                                          # after the two bytes
        found.append(data[first:first + data[first - 1]].decode("ascii", "replace"))  # as many as it says
        at = data.find(FUSED, first)                                         # another processor's
    return found                                                             # none: not a program of Electron's


def fuses_wrong(app: Path, system: System, values: "dict[str, str]") -> "list[str]":
    """Electron's switches in the app that is built, against the ones every package has."""
    file = app / (system.fuses or filled(system.window, values))             # where this system keeps them
    found = fuses(file) if file.is_file() else []                            # as they are
    return [] if found == [FUSES] else [f"window: Electron's fuses are {found or 'not there'}, not {FUSES}"]


def packages_wrong(folder: Path, names: "list[str]", announced: str = "", version: str = "") -> "list[str]":
    """The files a person is given: each of `names` there and not empty, and nothing that describes an update but, in a
    build with a feed, the file `announced`, which says this `version`."""
    wrong = [f"packages: no {name}" for name in names if not (folder / name).is_file() or not (folder / name).stat().st_size]
    wrong += [f"packages: {path.name} describes an update" for path in folder.iterdir()
              if UPDATES.fullmatch(path.name) and path.name != announced]    # another system's, a map of blocks
    return wrong + (announced_wrong(folder, announced, version) if announced else [])  # what the feed is given


def announced_wrong(folder: Path, name: str, version: str) -> "list[str]":
    """The file `name` that the feed answers with: there, of this `version`, and every file it names one that
    `SHA256SUMS` lists, as in a release of the container's (`build.feed_names_wrong`)."""
    file, sums = folder / name, folder / "SHA256SUMS"                        # the builder's; the build's
    if not file.is_file():                                                   # a release nobody would hear of
        return [f"packages: no {name}, and a feed is named"]                 # said
    text, listed = file.read_text(encoding="utf-8"), sums.read_text(encoding="utf-8") if sums.is_file() else ""  # both
    wrong = [] if f"version: {version}" in text.splitlines() else [f"{name} does not say version {version}"]  # another's
    return [f"packages: {line}" for line in wrong + build.feed_names_wrong(text, listed)]  # each in words


def marks() -> "dict[str, re.Pattern]":
    """The marks of this machine by kind: those of `scan_private.py`, the home folder and the build's folder in each way
    a system writes a path, all of it in one byte a letter and in two. An account that is no person's (`NO_ONES`) has no
    name and no home folder to look for: its name is a word of Chromium's own code, and the makers of the libraries build
    theirs on such a machine too, so that their files hold that very folder."""
    found, places = scan_private.markers(), {"home folder": str(Path.home()), "build folder": str(REPO)}  # both kinds
    if getpass.getuser().lower() in NO_ONES:                                 # a hosted machine, a container
        found = {kind: mark for kind, mark in found.items() if not kind.startswith(("account", "home"))}  # nobody's
        del places["home folder"]                                            # the build's own stays
    for kind, path in places.items():                                        # what is left
        written = {path, path.replace("\\", "/"), path.replace("\\", "\\\\")}  # as it is, with `/`, within a string
        forms = [form.encode(code) for form in sorted(written) for code in ("utf-8", "utf-16-le")]  # one byte, two
        found[f"{kind}, any form"] = re.compile(b"|".join(re.escape(form) for form in forms), re.IGNORECASE)
    return found                                                             # by kind, never printed


def private_wrong(roots: "list[Path]") -> "tuple[list[str], int]":
    """Each file under `roots`, and each member of a zip, that holds a mark of this machine: the file and the kind,
    never the mark; and how many were read."""
    wrong, count, looked = [], 0, marks()                                    # what is found; read; looked for
    for root in roots:                                                       # each tree
        for name, data in scan_private.blobs(root, root.parent):             # each file, each member
            count += 1                                                       # read
            wrong += [f"private: {name}: {kind}" for kind, mark in looked.items() if mark.search(data)]
    return wrong, count                                                      # said by the build
