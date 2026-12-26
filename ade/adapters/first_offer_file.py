"""`first_offer.json`: whether the first start's offer stands (`usecases/first_offer`). One of the modules that write files
(guard). One small object, `{"version": 1, "offer": "open"}` or `"over"`, under the data folder.

With no such file the folder itself says whether this is a first start: every run of every version left a file of its own
there (`record.json`, the app's list, at its first read), so a folder that holds one is of somebody who updates.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # the file

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is
from ade.model.first_offer import NEW, OPEN, OVER                            # what a read says

OFFER_FILE, OFFER_VERSION = "first_offer.json", 1                            # under the data folder; its shape
_BOUND = 4096                                                                # bytes


def _read(path: Path) -> str:
    """The read itself, in a worker thread."""
    try:
        with path.open("rb") as handle:                                      # one bounded read
            data = json.loads(handle.read(_BOUND).decode("utf-8"))           # as stored
        return OPEN if isinstance(data, dict) and data.get("offer") == OPEN else OVER  # anything else is an answer
    except FileNotFoundError:                                                # never written
        return OVER if _used(path.parent) else NEW                           # an earlier version's folder, or a new one
    except (OSError, ValueError, RecursionError):                            # unreadable, or no JSON
        return OVER                                                          # never asked twice for a damaged file


def _used(folder: Path) -> bool:
    """Whether an earlier run left a file of the app's own in the data folder, one set aside too (`….json.unreadable-…`)."""
    try:
        return any(".json" in one.name and not one.name.startswith(".") for one in folder.iterdir())  # not a temporary one
    except FileNotFoundError:                                                # the folder itself was never made
        return False                                                         # a first start


def _write(path: Path, offer: str) -> None:
    """The write itself, in a worker thread: whole, to a temporary name beside it (mode 0600), flushed to disk, then moved
    over `path`; no temporary file is left behind whatever fails."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)               # the app's own folder
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")  # mode 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:                 # closed whatever happens
            handle.write(json.dumps({"version": OFFER_VERSION, "offer": offer}) + "\n")  # the whole content
            handle.flush()                                                   # out of Python's buffer
            os.fsync(handle.fileno())                                        # onto the disk
        moved(temporary, path)                                               # atomic on one file system
    except BaseException:                                                    # anything went wrong
        try:
            os.unlink(temporary)                                             # no temporary file is left behind
        except FileNotFoundError:                                            # already moved or gone
            pass                                                             # nothing to remove
        raise                                                                # the cause, as raised


class FirstOfferFile:
    """`first_offer.json`: read once at the start, before anything else is kept; written at most twice in its life."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the file is

    async def read(self) -> str:
        """`open` or `over` as stored; with no file, `new` when nothing of the app's is kept there, else `over`. A folder
        the system refuses to list raises `OSError`."""
        return await asyncio.to_thread(_read, self._path())                  # off the loop

    async def write(self, offer: str) -> None:
        """Keep `open` or `over`, whole and atomically; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), offer)                 # off the loop

    def _path(self) -> Path:
        """`<data folder>/first_offer.json`."""
        return self._env.app_dirs().data / OFFER_FILE                        # beside `record.json`
