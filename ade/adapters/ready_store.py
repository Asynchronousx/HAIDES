"""The «ready» marks kept across a start (`model/ready_mark`, `kept`): `ready.json` in the app's data folder,
`{"ready": [row keys], "working": [row keys]}`: the rows ready when it was written, and the rows that read «working»
at the last whole read of the list. Nothing else about a session is kept. One of the modules that write files (guard:
`tests/guard/rules_outside.py`, `WRITERS`).

The file is private to the person (mode 0600 in a folder of mode 0700), written whole to a temporary name in the same
folder, flushed to disk and moved into place, as `seen_store` writes `seen.json`: a crash leaves the old file or the
new one. Both the read and the write run in a worker thread: the loop never waits for the disk.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # the file
from typing import NamedTuple, Sequence                                      # what is stored

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is

READY_FILE = "ready.json"                                                    # under the data folder, beside `seen.json`
_BOUND = 1024 * 1024                                                         # 1 MiB: a real file is two lists of row
                                                                             # keys, a few KiB for hundreds of rows; a
                                                                             # larger one is damage, never read whole


class ReadyStoreError(ValueError):
    """`ready.json` exists and cannot be read as the two lists; the message names the file and says why."""


class ReadyFile(NamedTuple):
    """What `ready.json` holds: the keys of the rows ready, and of the rows that read «working» at the last read."""
    ready: list[str]                                                         # ready when written
    working: list[str]                                                       # «working» at the last whole read


def _keys(data: dict, field: str, path: Path) -> list[str]:
    """The list `field` of a parsed object: non-empty strings, none twice; anything else raises `ReadyStoreError`
    naming the file (the whole file is then read as no mark)."""
    keys = data[field]                                                       # as stored
    if not isinstance(keys, list) or not all(isinstance(key, str) and key for key in keys):  # not row keys
        raise ReadyStoreError(f"{path}: {field} is not a list of row keys")  # named
    if len(set(keys)) != len(keys):                                          # one row twice
        raise ReadyStoreError(f"{path}: {field} names a row twice")          # named
    return list(keys)                                                        # as stored


def _parsed(data: object, path: Path) -> ReadyFile:
    """A parsed file as its two lists: exactly an object with `ready` and `working`; anything else raises
    `ReadyStoreError` naming the file."""
    if not isinstance(data, dict) or set(data) != {"ready", "working"}:      # another shape
        raise ReadyStoreError(f"{path}: an object of ready and working is expected")  # named
    return ReadyFile(_keys(data, "ready", path), _keys(data, "working", path))  # both, checked


def _bounded(path: Path) -> bytes | None:
    """The file's bytes, at most `_BOUND`, or None when there is no file. One binary open and one read of the bound
    plus one byte, rather than a stat then a read: the bound holds before the content is in memory, and a file that
    grows between a stat and the read cannot pass it."""
    try:
        with path.open("rb") as handle:                                      # bytes: the decode comes after the bound
            raw = handle.read(_BOUND + 1)                                    # one byte past the bound tells it apart
    except FileNotFoundError:                                                # never written
        return None                                                          # no file
    except OSError as error:                                                 # there, but unreadable
        raise ReadyStoreError(f"{path}: cannot be read: {error}") from error  # named
    if len(raw) > _BOUND:                                                    # far above any real file: damage
        raise ReadyStoreError(f"{path}: cannot be read: larger than {_BOUND} bytes")  # named, never read whole
    return raw                                                               # within the bound


def _read(path: Path) -> ReadyFile:
    """The read itself, in a worker thread: nothing kept when there is no file. Every failure of the bytes, the text
    or the JSON (nested too deep: `RecursionError`; a number of too many digits: a bare `ValueError`) is a
    `ReadyStoreError` naming the file."""
    raw = _bounded(path)                                                     # at most the bound
    if raw is None:                                                          # never written
        return ReadyFile([], [])                                             # no mark, no row working
    try:
        text = raw.decode("utf-8")                                           # the file's text
    except UnicodeDecodeError as error:                                      # there, but not text
        raise ReadyStoreError(f"{path}: cannot be read: {error}") from error  # named
    try:
        data = json.loads(text)                                              # the stored value
    except json.JSONDecodeError as error:                                    # damaged
        raise ReadyStoreError(f"{path}: not JSON: {error}") from error       # named
    except (RecursionError, ValueError) as error:                            # too deep; a number too long
        raise ReadyStoreError(f"{path}: cannot be read: {error}") from error  # named
    return _parsed(data, path)                                               # checked


def _text(ready: Sequence[str], working: Sequence[str]) -> str:
    """The file's text: both lists as given, one key a line."""
    return json.dumps({"ready": list(ready), "working": list(working)}, indent=1, sort_keys=True) + "\n"  # may raise


def _write(path: Path, ready: Sequence[str], working: Sequence[str]) -> None:
    """The write itself, in a worker thread: whole, to a temporary name in the same folder (mode 0600), flushed to
    disk, then moved over `path`; no temporary file is left behind whatever fails."""
    text = _text(ready, working)                                             # may raise: no file yet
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


class ReadyStore:
    """`ready.json`: read once at start, written whole when the kept lists change (`usecases/ready_mark` says when)."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the file is

    async def read(self) -> ReadyFile:
        """The two lists as stored; both empty when there is no file. A file that cannot be read, is larger than the
        bound, is not JSON, or holds another shape raises `ReadyStoreError` naming it (the use case reads it as
        nothing kept)."""
        return await asyncio.to_thread(_read, self._path())                  # off the loop

    async def write(self, ready: Sequence[str], working: Sequence[str]) -> None:
        """Write both lists whole and atomically, in a worker thread; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), list(ready), list(working))  # copies, off the loop

    def _path(self) -> Path:
        """`<data folder>/ready.json`."""
        return self._env.app_dirs().data / READY_FILE                        # beside `seen.json`
