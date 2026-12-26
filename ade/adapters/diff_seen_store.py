"""The sums each session's Diff tab last showed the person (`model/diff_seen`): `diff_seen.json` in the app's data folder,
`{row key: {"added": n, "removed": n}}`. Nothing else about a session is kept. One of the modules that write files
(guard: `tests/guard/rules_outside.py`, `WRITERS`).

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
from typing import Mapping                                                   # what is stored

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is

DIFF_SEEN_FILE = "diff_seen.json"                                            # under the data folder, beside `seen.json`
Mark = tuple[int, int]                                                       # (added, removed) of one row


class DiffSeenStoreError(ValueError):
    """`diff_seen.json` exists and cannot be read as marks; the message names the file and says why."""


def _count(value: object) -> bool:
    """True for a whole number from 0 (never a bool, which Python counts as an int)."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0  # a count of lines


def _marks(data: object, path: Path) -> dict[str, Mark]:
    """The marks of a parsed object: row keys to `{"added", "removed"}` counts, nothing more; anything else raises
    `DiffSeenStoreError` naming the file (the whole file is then read as no mark)."""
    if not isinstance(data, dict):                                           # another shape
        raise DiffSeenStoreError(f"{path}: not a JSON object")               # named
    out = {}                                                                 # row key → mark
    for key, sums in data.items():                                           # each mark
        whole = isinstance(sums, dict) and set(sums) == {"added", "removed"}  # the two fields, no more
        if not key or not whole or not (_count(sums["added"]) and _count(sums["removed"])):  # not a row's sums
            raise DiffSeenStoreError(f"{path}: {key!r} is not a row key with its sums")  # named
        out[key] = (sums["added"], sums["removed"])                          # as stored
    return out                                                               # every mark


def _read(path: Path) -> dict[str, Mark]:
    """The read itself, in a worker thread: nothing kept when there is no file."""
    try:
        text = path.read_text(encoding="utf-8")                              # a small file
    except FileNotFoundError:                                                # never written
        return {}                                                            # no mark
    except (OSError, UnicodeDecodeError) as error:                           # there, but unreadable
        raise DiffSeenStoreError(f"{path}: cannot be read: {error}") from error  # named
    try:
        data = json.loads(text)                                              # the stored value
    except json.JSONDecodeError as error:                                    # damaged
        raise DiffSeenStoreError(f"{path}: not JSON: {error}") from error    # named
    return _marks(data, path)                                                # checked


def _text(marks: Mapping[str, Mark]) -> str:
    """The file's text: every mark with its two named fields, sorted, one field a line."""
    stored = {key: {"added": added, "removed": removed} for key, (added, removed) in marks.items()}  # named fields
    return json.dumps(stored, indent=1, sort_keys=True) + "\n"               # may raise


def _write(path: Path, marks: Mapping[str, Mark]) -> None:
    """The write itself, in a worker thread: whole, to a temporary name in the same folder (mode 0600), flushed to
    disk, then moved over `path`; no temporary file is left behind whatever fails."""
    text = _text(marks)                                                      # may raise: no file yet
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


class DiffSeenStore:
    """`diff_seen.json`: read once at start, written whole when the marks changed (`usecases/diff_seen` says when)."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the file is

    async def read(self) -> dict[str, Mark]:
        """The marks as stored; empty when there is no file. A file that cannot be read, is not JSON, or holds another
        shape raises `DiffSeenStoreError` naming it (the use case reads it as nothing kept)."""
        return await asyncio.to_thread(_read, self._path())                  # off the loop

    async def write(self, marks: Mapping[str, Mark]) -> None:
        """Write every mark whole and atomically, in a worker thread; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), dict(marks))           # a copy, off the loop

    def _path(self) -> Path:
        """`<data folder>/diff_seen.json`."""
        return self._env.app_dirs().data / DIFF_SEEN_FILE                    # beside `seen.json`
