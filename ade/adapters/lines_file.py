"""The lines that a person has still to see beside a session's terminal (`usecases/kept_lines`): `lines.json` in the app's
data folder, `{"version": 1, "lines": [[<a session>, <the line>], …]}`, so that one that was said while another session
was in front is there after a new start too. It holds names of sessions and of accounts, and nothing that was said in one.

Written as `carry.json` is: private to the person, whole, in one step. One that cannot be read, or has another shape,
says nothing, and the next one writes it anew. Both run in a worker thread.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
from pathlib import Path                                                     # the file
from typing import Mapping                                                   # the lines, by session

from ade.adapters.carry_file import replaced                                 # the write
from ade.adapters.env import Env                                             # where the data folder is

LINES_FILE, LINES_VERSION = "lines.json", 1                                  # under the data folder; its shape
_BOUND = 1024 * 1024                                                         # bytes


def _read(path: Path) -> dict[str, str]:
    """The read itself, in a worker thread."""
    try:
        with path.open("rb") as handle:                                      # one open, one bounded read
            data = json.loads(handle.read(_BOUND).decode("utf-8"))
        if data["version"] != LINES_VERSION:                                 # a later build's
            return {}
        return {session: line for session, line in data["lines"] if isinstance(session, str) and isinstance(line, str)}
    except (OSError, ValueError, TypeError, KeyError, RecursionError):       # none yet, or no such file
        return {}


class LinesFile:
    """`lines.json`: read once at the start, written when a line is added, was seen, or went."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call."""
        self._env = env

    async def read(self) -> dict[str, str]:
        """What the last run left unseen, the oldest first."""
        return await asyncio.to_thread(_read, self._path())

    async def write(self, lines: Mapping[str, str]) -> None:
        """Keep these, whole and atomically; an error of the disk is raised as it is."""
        text = json.dumps({"version": LINES_VERSION, "lines": [list(one) for one in lines.items()]}, indent=1) + "\n"
        await asyncio.to_thread(replaced, self._path(), text)

    def _path(self) -> Path:
        """`<data folder>/lines.json`."""
        return self._env.app_dirs().data / LINES_FILE
