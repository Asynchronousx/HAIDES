"""The native build's tools, none of them the machine's own: the interpreter that is frozen, Node, Electron's zip and
the builder, each fetched by the pin of the system's row (`systems.py`) and kept in the build's own folder, so that a
second build fetches nothing. Nothing is installed on the machine.

A file is kept only when its SHA-256 is the pinned one, and asked again when it is not there; a folder is made again
when what it was made from has changed (`fresh`). Standard library only.
"""
from __future__ import annotations

import hashlib                                                               # what a file and a list are
import os                                                                    # the tools' environment
import shutil                                                                # a folder made again
import subprocess                                                            # pip, npm
import tarfile                                                               # the archives of two systems
import urllib.request                                                        # the publishers' files
import zipfile                                                               # those of the third
from dataclasses import dataclass                                            # where things are
from pathlib import Path                                                     # files
from typing import Callable, Sequence                                        # what fills a folder; a command line

from systems import ELECTRONS, Fetched, System                               # a row, a pinned archive

HERE = Path(__file__).resolve().parent                                       # packaging/
STAMP = ".made-from"                                                         # in a folder: what it was made from


class BuildError(RuntimeError):
    """The build cannot go on: the message says what and where."""


@dataclass(frozen=True)
class Tools:
    """The programs the build runs, each by its whole path."""
    python: Path                                                             # the interpreter that is frozen
    npm: tuple[str, ...]                                                     # npm, run by the pinned Node
    builder: tuple[str, ...]                                                 # electron-builder, run by it too
    electron: Path                                                           # the zip of this system's Electron


def sha256(path: Path) -> str:
    """The SHA-256 of a file, in hex."""
    with open(path, "rb") as stream:                                         # read in parts
        return hashlib.file_digest(stream, "sha256").hexdigest()             # hex


def fetched(url: str, digest: str, folder: Path) -> Path:
    """The file at `url`, in `folder` under its own name; fetched when it is not there with the hash `digest`, and
    refused (`BuildError`, nothing kept) when what comes has another."""
    path = folder / url.rsplit("/", 1)[-1].replace("%2B", "+")               # as its publisher names it
    if path.is_file() and sha256(path) == digest:                            # fetched before
        return path                                                          # as it is
    folder.mkdir(parents=True, exist_ok=True)                                # the build's own
    part = path.with_name(path.name + ".part")                               # never the name of a whole file
    print(f"native: fetching {path.name}", flush=True)                       # said
    with urllib.request.urlopen(url, timeout=60) as answer, open(part, "wb") as stream:  # noqa: S310  a pinned address
        shutil.copyfileobj(answer, stream)                                   # to the disk
    found = sha256(part)                                                     # what came
    if found != digest:                                                      # another file
        part.unlink()                                                        # nothing is kept
        raise BuildError(f"{path.name} has the SHA-256 {found}, not the pinned {digest}")  # both said
    part.replace(path)                                                       # whole, and the right one
    return path                                                              # to be unpacked


def fresh(folder: Path, made_from: str, fill: "Callable[[Path], None]") -> Path:
    """`folder`, filled by `fill` when it was not made from `made_from` (a text that names everything it depends on);
    one that failed half way is made again."""
    stamp = folder / STAMP                                                   # written last
    if stamp.is_file() and stamp.read_text(encoding="utf-8") == made_from:   # as it was made
        return folder                                                        # used again
    if folder.exists():                                                      # another version's, or half of one
        shutil.rmtree(folder)                                                # the build's own folder
    folder.mkdir(parents=True)                                               # empty
    fill(folder)                                                             # may raise: no stamp then
    stamp.write_text(made_from, encoding="utf-8")                            # whole
    return folder                                                            # ready


def unpacked(archive: Path, to: Path) -> None:
    """`archive`, a tar or a zip of a publisher, unpacked in `to`."""
    if archive.suffix == ".zip":                                             # the third system's
        with zipfile.ZipFile(archive) as opened:                             # names are kept under `to`
            opened.extractall(to)                                            # it holds no mode and no link
        return                                                               # done
    with tarfile.open(archive) as opened:                                    # links and modes
        opened.extractall(to, filter="data")                                 # nothing may leave `to`


def ran(line: "Sequence[str | Path]", cwd: Path, env: "dict[str, str] | None" = None) -> None:
    """One command of the build, its output passed through; `BuildError` when it fails."""
    words = [str(word) for word in line]                                     # paths as text
    print("native: $ " + " ".join(words), flush=True)                        # what runs
    code = subprocess.run(words, cwd=cwd, env=env, check=False, stdin=subprocess.DEVNULL).returncode  # to its end
    if code:                                                                 # it said why
        raise BuildError(f"{Path(words[0]).name} ended with code {code}")    # the build stops here


def environment(out: Path) -> "dict[str, str]":
    """The process's environment with each tool's cache in the build's folder, so that nothing is left on the machine
    beside it."""
    cache = out / "cache"                                                    # one folder for all
    return {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PIP_CACHE_DIR": str(cache / "pip"),
            "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PYINSTALLER_CONFIG_DIR": str(cache / "pyinstaller"),
            "npm_config_cache": str(cache / "npm"), "npm_config_update_notifier": "false",
            "ELECTRON_BUILDER_CACHE": str(cache / "electron-builder")}       # nsis, the dmg's maker


def interpreter(system: System, out: Path) -> Path:
    """The interpreter of the row, with the freezer and the app's libraries installed in it, each by its hash."""
    wanted = HERE / system.requirements                                      # this system's list
    archive = fetched(system.python.url, system.python.sha256, out / "fetched")  # by its pin

    def fill(folder: Path) -> None:
        """The archive, then the wheels."""
        unpacked(archive, folder)                                            # one top folder, `python/`
        ran([folder / system.python.program, "-I", "-m", "pip", "install", "--quiet", "--no-warn-script-location",
             "--require-hashes", "--only-binary", ":all:", "--no-deps", "-r", wanted], folder, environment(out))
    folder = fresh(out / "python", f"{system.python.sha256}\n{sha256(wanted)}\n", fill)  # both name it
    return folder / system.python.program                                    # a whole path


def node(system: System, out: Path) -> "tuple[str, str]":
    """Node and npm's own script, from the pinned archive: `(node, npm-cli.js)`, whole paths."""
    pin: Fetched = system.node                                               # its archive
    archive = fetched(pin.url, pin.sha256, out / "fetched")                  # by its pin
    folder = fresh(out / "node", f"{pin.sha256}\n", lambda to: unpacked(archive, to))  # one top folder
    return str(folder / pin.program), str(folder / system.npm)               # no shell script between


def builder(npm: "tuple[str, str]", out: Path) -> Path:
    """electron-builder exactly as `package-lock.json` says, no install script run: its own script."""
    lock = HERE / "package-lock.json"                                        # the container's too

    def fill(folder: Path) -> None:
        """The two manifests, then what the lock names."""
        for name in ("package.json", "package-lock.json"):                   # the container's own two
            shutil.copy(HERE / name, folder)                                 # npm reads them where it installs
        ran([*npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"], folder, with_node(npm, out))  # as pinned
    folder = fresh(out / "tools", f"{sha256(lock)}\n", fill)                 # the lock names it
    return folder / "node_modules" / "electron-builder" / "cli.js"           # run by the pinned Node


def with_node(npm: "tuple[str, str]", out: Path) -> "dict[str, str]":
    """The tools' environment, the pinned Node first on the PATH (the builder starts it, and npm, by name)."""
    env = environment(out)                                                   # every cache in the build's folder
    return {**env, "PATH": os.pathsep.join([str(Path(npm[0]).parent), env.get("PATH", "")])}  # before the machine's


def without_its_own_app(archive: Path, to: Path) -> None:
    """Electron's zip without the app it opens when it is given none and without its note of a version, which the
    builder takes away only from a zip it has fetched itself; every other entry as it is, links and modes with it."""
    with zipfile.ZipFile(archive) as source, zipfile.ZipFile(to, "w") as target:  # an entry carries its own method
        for entry in source.infolist():                                      # in the same order
            if entry.filename != "version" and not entry.filename.endswith("/default_app.asar"):  # the two
                target.writestr(entry, source.read(entry), compresslevel=1)  # quickly: it is unpacked at once


def electron(system: System, version: str, digest: str, out: Path) -> Path:
    """Electron's zip for the row, at the shell's pinned `version`, by its pinned hash, ready for the builder."""
    name = f"electron-v{version}-{system.electron}.zip"                      # one a system
    archive = fetched(ELECTRONS.format(version=version, name=name), digest, out / "fetched")  # by its pin
    return fresh(out / "electron", f"{digest}\n", lambda to: without_its_own_app(archive, to / name)) / name  # the rest


def tools(system: System, version: str, digest: str, out: Path) -> Tools:
    """Every tool of the build, fetched and ready."""
    npm = node(system, out)                                                  # Node, npm's script
    return Tools(python=interpreter(system, out), npm=npm, builder=(npm[0], str(builder(npm, out))),
                 electron=electron(system, version, digest, out))            # whole paths
