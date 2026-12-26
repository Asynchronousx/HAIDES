"""A move of a session to another account as it is kept while it lasts (`model/carry`): `carry.json` in the app's data
folder, so that an app that ends in the middle of one finds it at its next start and ends it, or takes it back
(`usecases/carry`). It holds names of sessions, folders and paths: nothing of a conversation's content. One of the
modules that write files (guard: `tests/guard/rules_outside.py`, `WRITERS`).

The file is private to the person (mode 0600 in a folder of mode 0700), written whole to a temporary name in the same
folder, flushed to disk and moved into place, as `groups_file` writes its own. One that cannot be read, or has another
shape, says nothing: no move is then known, and the next one writes it anew. Both run in a worker thread.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from dataclasses import asdict                                               # a move as an object
from pathlib import Path                                                     # the file

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is
from ade.model.carry import Kept, Look, Under                                # what is kept

CARRY_FILE, CARRY_VERSION = "carry.json", 1                                  # under the data folder; its shape
_BOUND = 4 * 1024 * 1024                                                     # bytes


def _under(data: object) -> Under | None:
    """The move of the file; `TypeError` or `KeyError` for another shape."""
    if data is None:                                                         # none is under way
        return None
    look = data["look"]                                                      # known once the new one came
    return Under(**{**data, "known": tuple(data["known"]), "look": None if look is None else Look(**look)})


def _read(path: Path) -> Kept:
    """The read itself, in a worker thread."""
    try:
        with path.open("rb") as handle:                                      # one open, one bounded read
            data = json.loads(handle.read(_BOUND).decode("utf-8"))           # text, then an object
        if data["version"] != CARRY_VERSION:                                 # a later build's
            return Kept()
        return Kept(_under(data["under"]), tuple(_under(one) for one in data["late"]))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):  # none yet, or no such file
        return Kept()


def _write(path: Path, kept: Kept) -> None:
    """The write itself, in a worker thread."""
    under = None if kept.under is None else asdict(kept.under)               # plain values
    late = [asdict(one) for one in kept.late]                                # those nobody knows of yet
    text = json.dumps({"version": CARRY_VERSION, "under": under, "late": late}, indent=1) + "\n"
    replaced(path, text)


def replaced(path: Path, text: str) -> None:
    """In a worker thread: `text` is the file `path`, whole: written to a temporary name beside it (mode 0600), flushed to
    disk, then moved over it; no temporary file is left behind whatever fails. `lines_file` writes by it too."""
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


class CarryFile:
    """`carry.json`: read once at the start, written before and after each step of a move."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the file is

    async def read(self) -> Kept:
        """What the last run kept; nothing with no file, or with one that cannot be read."""
        return await asyncio.to_thread(_read, self._path())                  # off the loop

    async def write(self, kept: Kept) -> None:
        """Keep it, whole and atomically; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), kept)                  # off the loop

    def _path(self) -> Path:
        """`<data folder>/carry.json`."""
        return self._env.app_dirs().data / CARRY_FILE                        # beside `groups.json`
