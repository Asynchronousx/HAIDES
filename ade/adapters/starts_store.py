"""What is kept of the starts a person made (`model/starts`): `starts.json` in the app's data folder, `{"version": 1,
"folders": [{"folder", "source"}…], "accounts": [{"source", "model", "effort", "recent"}…], "default"}`, the last start
at the end of each list, `default` only where the person chose a default account. It is there from the first start with
two accounts on, never with one; an older version of the app never looks at it. Paths, ids of accounts and a CLI's words
for its models: no prompt, no login. One of the modules that write files (guard: `tests/guard/rules_outside.py`,
`WRITERS`).

The file is private to the person (mode 0600 in a folder of mode 0700), written whole to a temporary name in the same
folder, flushed to disk and moved into place, as `sources_store` writes the list of accounts: a crash leaves the old
file or the new one. A file that cannot be read, is not JSON, or holds another shape is set aside, never overwritten:
renamed `starts.json.unreadable-<stamp>`, the stamp given by the caller, and read as nothing kept. Both the read and the
write run in a worker thread: the loop never waits for the disk.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # the file
from typing import NamedTuple                                                # a read's answer

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is
from ade.model.starts import Starts, parsed, stored                          # what is kept, and its shape

STARTS_FILE = "starts.json"                                                  # under the data folder


class StartsRead(NamedTuple):
    """What a read gives: what is kept, and, when the file could not be read, why and where it was set aside."""
    starts: Starts                                                           # empty with no file, or one set aside
    set_aside: str | None                                                    # `starts.json.unreadable-<stamp>: why`


def _read(path: Path, stamp: str) -> StartsRead:
    """The read itself, in a worker thread: nothing kept when there is no file; one that cannot be read is renamed with
    `stamp`. A rename the system refuses raises `OSError` (the caller then writes nothing over the file)."""
    try:
        return StartsRead(parsed(json.loads(path.read_text(encoding="utf-8"))), None)  # as stored
    except FileNotFoundError:                                                # never written
        return StartsRead(Starts(), None)                                    # nothing yet
    except (OSError, ValueError, RecursionError) as error:                   # unreadable, not JSON, another shape
        aside = path.with_name(f"{path.name}.unreadable-{stamp}")            # beside it
        moved(path, aside)                                                   # renamed; may raise
        return StartsRead(Starts(), f"{aside.name}: {error}")                # nothing, and why


def _write(path: Path, starts: Starts) -> None:
    """The write itself, in a worker thread: whole, to a temporary name in the same folder (mode 0600), flushed to
    disk, then moved over `path`; no temporary file is left behind whatever fails."""
    text = json.dumps(stored(starts), indent=1) + "\n"                       # ASCII, a name's odd bytes too; may raise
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


class StartsStore:
    """`starts.json`: read once, when it is first needed; written whole after a start, or a choice, of the person's."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the file is

    async def read(self, stamp: str) -> StartsRead:
        """What is kept, nothing when there is no file. A file that cannot be read as one is renamed
        `starts.json.unreadable-<stamp>` and read as nothing kept, with why; a rename the system refuses raises
        `OSError`."""
        return await asyncio.to_thread(_read, self._path(), stamp)           # off the loop

    async def write(self, starts: Starts) -> None:
        """Write it whole and atomically, in a worker thread. What could not be read again raises `ValueError` with
        nothing written; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), starts)                # off the loop

    def _path(self) -> Path:
        """`<data folder>/starts.json`."""
        return self._env.app_dirs().data / STARTS_FILE                       # beside `sources.json`
