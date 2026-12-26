"""Reads and writes the app's own settings, key map, layout and palette files, and reads the one file a
palette import is given. One of the three modules that write files (guard).

Settings, keys and themes live under the config folder; the layout under the data folder. A file is written whole,
to a temporary name, then moved into place; one that is a link stays a link, and the file it leads to is written. A
settings file the start refused is copied beside it, as found, before the first whole write replaces it
(`set_aside_settings`), under the stamp of the adapters' clock.
"""
from __future__ import annotations

import json                                                                  # every file is JSON
import os                                                                    # fsync, unlink
import stat                                                                  # a regular file?
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # files
from typing import Iterator, Mapping                                         # a copy's names; what is stored

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.clock import Clock                                         # the one reader of the wall clock
from ade.adapters.env import Env                                             # where the folders are
from ade.model.record import stamp                                           # an instant as a file name's stamp

SETTINGS_FILE, KEYS_FILE, LAYOUT_FILE, THEMES_DIR = "settings.json", "keys.json", "layout.json", "themes"
BESIDE = 16                                                                  # what a temporary name adds to its file's
ASIDE_MAX = 9                                                                # copies of one second: the stamp, then -2 … -9
_NAME_MAX = 200                                                              # a palette's file name, in characters
_CLOCK = Clock()                                                             # the instant of a copy's stamp


class StoreError(ValueError):
    """A file of the app that exists and cannot be read as what it should be; the message names the file."""


def _plain_name(name: str) -> str:
    """A palette's name as a plain file name: no folder, no hidden or temporary name, nothing a path could hide."""
    if not isinstance(name, str) or not name or name.startswith(".") or len(name) > _NAME_MAX \
            or any(c in name for c in "/\\\0"):                              # a path, a hidden name, or nothing
        raise StoreError(f"not a plain palette name: {name!r}")              # refused before any file is touched
    return name                                                              # as given


def _load(path: Path) -> dict[str, object] | None:
    """The JSON object stored at `path`; None when there is no such file; `StoreError` naming it otherwise."""
    try:
        text = path.read_text(encoding="utf-8")                              # small files
    except FileNotFoundError:                                                # never written
        return None                                                          # nothing stored
    except (OSError, UnicodeDecodeError) as error:                           # there, but unreadable
        raise StoreError(f"{path}: cannot be read: {error}") from error      # named
    try:
        data = json.loads(text)                                              # the stored value
    except json.JSONDecodeError as error:                                    # damaged
        raise StoreError(f"{path}: not JSON: {error}") from error            # named
    if not isinstance(data, dict):                                           # another shape
        raise StoreError(f"{path}: not a JSON object")                       # named
    return data                                                              # as stored


def _led(path: Path) -> Path:
    """Where `path` leads if it is a link: a person may keep the settings of all their programs in one folder.
    `StoreError` naming both when that folder is not there: a file put in the link's place would be another one."""
    if not path.is_symlink():                                                # the file itself, or none yet
        return path
    target = Path(os.path.realpath(path))                                    # through every link
    if not target.parent.is_dir():                                           # a disk that is not there, say
        raise StoreError(f"{path}: a link to {target}, whose folder is not there")
    return target


def _write(path: Path, data: Mapping[str, object]) -> None:
    """Write `data` whole: to a temporary name in the same folder, flushed to disk, then moved over `path`, so a
    crash leaves the old file or the new one, never half of one. A value that is not JSON is refused first."""
    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False, default=dict) + "\n"  # may raise: no file yet
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)               # the app's own folder
    path = _led(path)                                                        # and the file in it, or behind it
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")  # mode 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:                 # closed whatever happens
            handle.write(text)                                               # the whole content
            handle.flush()                                                   # out of Python's buffer
            os.fsync(handle.fileno())                                        # onto the disk
        moved(temporary, path)                                               # atomic on one file system
    except BaseException:                                                    # anything went wrong
        try:
            os.unlink(temporary)                                             # no temporary file is left behind
        except FileNotFoundError:                                            # already moved or gone
            pass                                                             # nothing to remove
        raise                                                                # the cause, as raised


def _aside_names() -> Iterator[str]:
    """The names a copy of `settings.json` may take, in order: `settings.json.refused-<stamp>` at this second (the
    record store's stamp, UTC), then the same with `-2` … `-ASIDE_MAX`."""
    base = f"{SETTINGS_FILE}.refused-{stamp(_CLOCK.now())}"                  # this second's name
    yield base                                                               # first
    for number in range(2, ASIDE_MAX + 1):                                   # then numbered
        yield f"{base}-{number}"                                             # the same second again


def _copy_aside(path: Path, data: bytes) -> str:
    """`data` written once under the first free name of `_aside_names` beside `path` (mode 0600, flushed to disk),
    never over a file that is there; its name. `StoreError` naming `path` when every name is taken or the system
    refuses; a copy that fails half-way is removed."""
    for name in _aside_names():                                              # the stamp, then numbered
        target = path.with_name(name)                                        # beside the settings
        try:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # new, the person's only
        except FileExistsError:                                              # taken this second
            continue                                                         # the next number
        except OSError as error:                                             # the folder refuses
            raise StoreError(f"{path}: cannot be kept aside as {name}: {error.strerror or error}") from error
        try:
            with os.fdopen(fd, "wb") as handle:                              # closed whatever happens
                handle.write(data)                                           # the bytes as found
                handle.flush()                                               # out of Python's buffer
                os.fsync(handle.fileno())                                    # onto the disk
        except OSError as error:                                             # a full disk, say
            target.unlink(missing_ok=True)                                   # no half copy is left
            raise StoreError(f"{path}: cannot be kept aside as {name}: {error.strerror or error}") from error
        return name                                                          # kept
    raise StoreError(f"{path}: cannot be kept aside: {ASIDE_MAX} copies of this second are there already")


def _import_text(path: str, data: bytes, max_bytes: int) -> str:
    """The text of an import file read as `data` (at most `max_bytes` + 1 bytes), or `StoreError` naming it."""
    if len(data) > max_bytes:                                                # over the bound
        raise StoreError(f"{path}: larger than {max_bytes} bytes")           # named
    if b"\0" in data:                                                        # a binary file
        raise StoreError(f"{path}: not text")                                # named
    try:
        return data.decode("utf-8-sig")                                      # a leading BOM is not text
    except UnicodeDecodeError as error:                                      # another encoding, or binary
        raise StoreError(f"{path}: not UTF-8 text") from error               # named


class SettingsStore:
    """The app's files. Every method is small and synchronous: the files are a few kilobytes."""

    def __init__(self, env: Env):
        """Folders are resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # config and data folders

    def load_settings(self) -> dict[str, object]:
        """`settings.json` as stored; `{}` when there is none. Checked by `model.settings.validate`, not here."""
        return _load(self._env.app_dirs().config / SETTINGS_FILE) or {}      # a damaged file raises, named

    def save_settings(self, data: Mapping[str, object]) -> None:
        """Write `settings.json`."""
        _write(self._env.app_dirs().config / SETTINGS_FILE, data)            # whole, then moved into place

    def set_aside_settings(self) -> str | None:
        """Copy `settings.json` as found, byte for byte, beside it as `settings.json.refused-<stamp>` (the adapters'
        clock, to the second, UTC; `-2` … `-9` when taken), mode 0600, flushed to disk; the file itself stays where it
        is until `save_settings` replaces it. The copy's name; None when there is no settings file (nothing to keep).
        `StoreError` naming the file when it cannot be read or the copy cannot be written: then nothing is written."""
        path = self._env.app_dirs().config / SETTINGS_FILE                   # the person's file
        try:
            data = path.read_bytes()                                         # as found: never decoded
        except FileNotFoundError:                                            # a first start, or gone since
            return None                                                      # nothing to keep
        except OSError as error:                                             # there, but unreadable
            raise StoreError(f"{path}: cannot be read, so it cannot be kept aside: {error.strerror or error}") \
                from error                                                   # named
        return _copy_aside(path, data)                                       # beside it, never over a file

    def load_layout(self) -> dict[str, object]:
        """`layout.json` as stored (`model.view.to_layout`'s shape); `{}` when there is none or it is unreadable:
        a start then opens the home state."""
        try:
            return _load(self._env.app_dirs().data / LAYOUT_FILE) or {}      # as stored
        except StoreError:                                                   # damaged: the home state
            return {}                                                        # the next save replaces it

    def save_layout(self, data: Mapping[str, object]) -> None:
        """Write `layout.json`."""
        _write(self._env.app_dirs().data / LAYOUT_FILE, data)                # whole, then moved into place

    def load_keys(self) -> dict[str, object] | None:
        """`keys.json` as stored, or None when there is none (the default map applies). Checked by
        `model.keymap.validate`, not here."""
        return _load(self._env.app_dirs().config / KEYS_FILE)                # a damaged file raises, named

    def list_themes(self) -> list[str]:
        """The names of the palette files under `themes/`, without `.json`, sorted."""
        folder = self._env.app_dirs().config / THEMES_DIR                    # where palettes are kept
        there = self._env.extended(folder, _NAME_MAX + BESIDE)               # however long a palette's name is
        if not there.exists():                                               # none imported yet
            return []                                                        # nothing listed
        if not there.is_dir():                                               # something else has the name
            raise StoreError(f"{folder}: not a folder")                      # named
        return sorted(p.name[:-len(".json")] for p in there.iterdir()        # every palette file
                      if p.name.endswith(".json") and not p.name.startswith(".") and p.is_file())

    def read_theme(self, name: str) -> dict[str, object]:
        """One palette file as stored. Raises `StoreError` when it is missing or not a JSON object."""
        data = _load(self._theme(name))                                      # never a path
        if data is None:                                                     # no such file
            raise StoreError(f"themes/{name}.json: no such palette")         # named
        return data                                                          # as stored

    def write_theme(self, name: str, data: Mapping[str, object]) -> None:
        """Write `themes/<name>.json`; `name` is a plain file name, never a path."""
        _write(self._theme(name), data)                                      # whole

    def read_import_file(self, path: str, max_bytes: int) -> str:
        """The single file a palette import is given, as text, read as data and bounded in size. Raises
        `StoreError` when it is missing, larger than `max_bytes` or not text."""
        there = self._env.extended(Path(path))                               # however long it is
        try:
            mode = os.stat(there).st_mode                                    # links followed: the file itself
        except OSError as error:                                             # missing, or not reachable
            raise StoreError(f"{path}: no such file" if isinstance(error, FileNotFoundError)
                             else f"{path}: {error.strerror}") from error    # named
        if not stat.S_ISREG(mode):                                           # a folder, a pipe, a device
            raise StoreError(f"{path}: not a regular file")                  # a pipe would block the read
        with open(there, "rb") as handle:                                    # read only
            return _import_text(path, handle.read(max_bytes + 1), max_bytes)  # one byte more tells «too large»

    def _theme(self, name: str) -> Path:
        """`themes/<name>.json`, `name` a plain file name (`StoreError` for any other)."""
        file = self._env.app_dirs().config / THEMES_DIR / f"{_plain_name(name)}.json"  # beside the others
        return self._env.extended(file, BESIDE)                              # and so its temporary name
