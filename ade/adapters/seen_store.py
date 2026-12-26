"""The app's one store of facts about sessions («needs you» is what was not seen yet; who waits and since
when): `seen.json` in the app's data folder, `{"marks": {row key: turns}, "waits":
{row key: {"since": wall-clock seconds, "turns": turns or null}}}`. A mark's `turns` is the number of `user` and
`assistant` lines a row's conversation held when the person looked at its question; a wait is when the app first saw
the row orange in its present wait, and the turns then. A file written before the waits, `{row key: turns}`, still
loads: its marks, no wait. Nothing else about a session is kept. One of the modules that write files (guard:
`tests/guard/rules_outside.py`, `WRITERS`).

The file is private to the person (mode 0600 in a folder of mode 0700), written whole to a temporary name in the same
folder, flushed to disk and moved into place, as `settings_store` writes: a crash leaves the old file or the new one.
Both the read and the write run in a worker thread: the loop never waits for the disk.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import math                                                                  # a finite instant
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # the file
from typing import Mapping, NamedTuple                                       # what is stored

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is

SEEN_FILE = "seen.json"                                                      # under the data folder, beside the layout
Wait = tuple[float, int | None]                                              # (since, turns then) of one wait


class SeenStoreError(ValueError):
    """`seen.json` exists and cannot be read as marks and waits; the message names the file and says why."""


class SeenFile(NamedTuple):
    """What `seen.json` holds: the marks and the waits, each by row key."""
    marks: dict[str, int]                                                    # row key → turns when looked at
    waits: dict[str, Wait]                                                   # row key → (since, turns then)


def _marks(data: object, path: Path) -> dict[str, int]:
    """The marks of a parsed object: row keys to whole numbers from 0; anything else raises `SeenStoreError` naming
    the file (the whole file is then read as no mark)."""
    if not isinstance(data, dict):                                           # another shape
        raise SeenStoreError(f"{path}: not a JSON object")                   # named
    for key, turns in data.items():                                          # each mark
        if not key or isinstance(turns, bool) or not isinstance(turns, int) or turns < 0:  # not a row key's count
            raise SeenStoreError(f"{path}: {key!r} is not a row key with a count of turns")  # named
    return dict(data)                                                        # as stored


def _wait(key: str, value: object) -> Wait | None:
    """One wait as stored, `{"since": number, "turns": whole number from 0 or null}`, or None when it is not one."""
    if not key or not isinstance(value, dict) or set(value) != {"since", "turns"}:  # the two fields, no more
        return None                                                          # not a wait
    since, turns = value["since"], value["turns"]                            # its two values
    if isinstance(since, bool) or not isinstance(since, (int, float)) or not math.isfinite(since):  # an instant
        return None                                                          # not a wait
    if turns is not None and (isinstance(turns, bool) or not isinstance(turns, int) or turns < 0):  # a count or null
        return None                                                          # not a wait
    return since, turns                                                      # as stored


def _waits(data: object, path: Path) -> dict[str, Wait]:
    """The waits of a parsed object; anything else raises `SeenStoreError` naming the file."""
    if not isinstance(data, dict):                                           # another shape
        raise SeenStoreError(f"{path}: waits is not an object")              # named
    out = {}                                                                 # row key → wait
    for key, value in data.items():                                          # each wait
        wait = _wait(key, value)                                             # checked
        if wait is None:                                                     # damaged
            raise SeenStoreError(f"{path}: {key!r} is not a wait (since, turns)")  # named
        out[key] = wait                                                      # kept
    return out                                                               # as stored


def _parsed(data: object, path: Path) -> SeenFile:
    """A parsed file as marks and waits: the shape with waits (`marks` an object), else the earlier one (an object
    of marks, no wait)."""
    if not (isinstance(data, dict) and isinstance(data.get("marks"), dict)):  # written before the waits
        return SeenFile(_marks(data, path), {})                              # its marks, no wait
    if set(data) != {"marks", "waits"}:                                      # another shape
        raise SeenStoreError(f"{path}: an object of marks and waits is expected")  # named
    return SeenFile(_marks(data["marks"], path), _waits(data["waits"], path))  # both, checked


def _read(path: Path) -> SeenFile:
    """The read itself, in a worker thread: nothing kept when there is no file."""
    try:
        text = path.read_text(encoding="utf-8")                              # a small file
    except FileNotFoundError:                                                # never written
        return SeenFile({}, {})                                              # no mark, no wait
    except (OSError, UnicodeDecodeError) as error:                           # there, but unreadable
        raise SeenStoreError(f"{path}: cannot be read: {error}") from error  # named
    try:
        data = json.loads(text)                                              # the stored value
    except json.JSONDecodeError as error:                                    # damaged
        raise SeenStoreError(f"{path}: not JSON: {error}") from error        # named
    return _parsed(data, path)                                               # checked


def _text(marks: Mapping[str, int], waits: Mapping[str, Wait]) -> str:
    """The file's text: both parts, sorted, one field a line."""
    stored = {key: {"since": since, "turns": turns} for key, (since, turns) in waits.items()}  # named fields
    return json.dumps({"marks": dict(marks), "waits": stored}, indent=1, sort_keys=True) + "\n"  # may raise


def _write(path: Path, marks: Mapping[str, int], waits: Mapping[str, Wait]) -> None:
    """The write itself, in a worker thread: whole, to a temporary name in the same folder (mode 0600), flushed to
    disk, then moved over `path`; no temporary file is left behind whatever fails."""
    text = _text(marks, waits)                                               # may raise: no file yet
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)               # the app's own folder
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


class SeenStore:
    """`seen.json`: read once at start, written whole at each new mark and when a wait starts or ends."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the file is

    async def read(self) -> SeenFile:
        """The marks and the waits as stored; both empty when there is no file. A file that cannot be read, is not
        JSON, or holds another shape raises `SeenStoreError` naming it (the use case reads it as nothing kept)."""
        return await asyncio.to_thread(_read, self._path())                  # off the loop

    async def write(self, marks: Mapping[str, int], waits: Mapping[str, Wait]) -> None:
        """Write both whole and atomically, in a worker thread; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), dict(marks), dict(waits))  # copies, off the loop

    def _path(self) -> Path:
        """`<data folder>/seen.json`."""
        return self._env.app_dirs().data / SEEN_FILE                         # beside `layout.json`
