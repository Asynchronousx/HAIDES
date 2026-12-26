"""What Claude Code's transcript of a session says of its turns (`model/claude/turns`). Read only, and only its end."""
from __future__ import annotations

import asyncio                                                               # the disk, off the loop
import os                                                                    # a file's size and time
from dataclasses import replace                                              # what the permission mode says
from pathlib import Path                                                     # the transcript
from typing import Awaitable, Callable, NamedTuple                           # who finds one; what is kept

from ade.adapters.record_file import FileMark, newest_lines, read_turns      # a file's end
from ade.adapters.source_port import BEGINNING                               # a session with nothing before it
from ade.model.claude.input_line import unsent                               # what stands on its input line
from ade.model.claude.turns import UNASKED, closed, events                   # what a line tells
from ade.model.row import Row                                                # a session
from ade.model.turns import Record                                           # what is told

END_BYTES = 16 * 1024                                                        # read at each look at a session at work
FIND_AGAIN = 10                                                              # looks at a file that is not written any more


class _End(NamedTuple):
    """A transcript's end as last looked at."""
    path: Path
    stamp: tuple[int, int] | None                                            # its size, and when it was written
    since: int                                                               # the start of the process it was judged for
    over: bool | None                                                        # what it said
    still: int                                                               # looks since it was written


def _looked(row: Row, kept: _End) -> _End:
    """The file as it is now, and what its end says; that of `kept` where nothing changed. For a thread."""
    now = os.stat(kept.path)
    stamp = (now.st_size, now.st_mtime_ns)                                   # before the read: what comes later is new
    if (stamp, row.started_at) == (kept.stamp, kept.since):
        return kept._replace(still=kept.still + 1)
    still = kept.still if kept.stamp is None else 0                          # its first look: as it was dealt
    return _End(kept.path, stamp, row.started_at, closed(newest_lines(kept.path, END_BYTES), row.started_at), still)


class ClaudeTurns:
    """`TurnSource` over the transcripts of one account."""

    def __init__(self, find: Callable[[str], Awaitable[Path | None]]):
        """Nothing is read yet. `find`: a conversation's transcript, of this account."""
        self._find = find
        self._ends: dict[tuple[str, str], _End] = {}                         # a conversation in its folder → its end

    async def read(self, row: Row, mark: object = None) -> Record | None:
        """The session's last turns; those of the transcript that `mark` is of, when one is given. None: there is no
        transcript, or it cannot be read."""
        try:
            path = Path(mark.path) if isinstance(mark, FileMark) else await self._find(row.session_id or "")
            if path is None:                                                 # no prompt yet
                return None
            mark = FileMark(str(path), 0) if mark is BEGINNING else mark
            found = await asyncio.to_thread(read_turns, path, events, mark if isinstance(mark, FileMark) else None)
        except (OSError, ValueError):                                        # gone, refused; a row without a conversation
            return None
        return replace(found, unasked=found.freedom == UNASKED)

    async def closed(self, row: Row) -> bool | None:
        """By the last `END_BYTES` of its transcript (`model.claude.turns.closed`), read again only once it was written. A
        transcript that is not written any more may have moved with its session: every `FIND_AGAIN` looks at such a one it
        is looked for again, and at once when the session's folder is another."""
        key = (row.session_id or "", row.cwd)
        kept = self._ends.get(key)
        try:
            if kept is None or kept.still >= FIND_AGAIN:
                path = await self._find(row.session_id or "")
                if path is None:                                             # no prompt yet
                    return None
                still = len(self._ends) % FIND_AGAIN if kept is None else 0  # not all of them at one read
                kept = kept._replace(still=still) if kept is not None and kept.path == path else \
                    _End(path, None, 0, None, still)
            self._ends[key] = found = await asyncio.to_thread(_looked, row, kept)
            return found.over
        except (OSError, ValueError):                                        # gone, refused; a row without a conversation
            self._ends.pop(key, None)
            return None

    async def untold(self, row: Row) -> bool:
        """Nothing asks in Claude Code without its list saying so."""
        return False

    def asks_plainly(self) -> bool:
        """Its list says of any session when it asks."""
        return True

    def unsent(self, screen: bytes) -> bool | None:
        """Whether words stand on its input line."""
        return unsent(screen)
