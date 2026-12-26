"""What a described CLI's own record of a session says of its turns, by the table `[answer]` of its file
(`model/cli_answer`): a file below the account's folder, or what one of its lines prints. Read only.
"""
from __future__ import annotations

import asyncio                                                               # the disk, off the loop
import json                                                                  # what a line prints
from dataclasses import dataclass, replace                                   # where a list ended; what the file says beside
from glob import escape                                                      # an id is no pattern
from pathlib import Path                                                     # the record
from typing import Awaitable, Callable, Mapping                              # a line run; an entry

from ade.adapters.record_file import FileMark, read_turns                    # a file's end
from ade.adapters.source_port import BEGINNING                               # a session with nothing before it
from ade.model.cli_answer import Answer                                      # the table
from ade.model.row import Row                                                # a session
from ade.model.turns import Record, record                                   # what is told

COUNTS = (50, 200, 800)                                                      # entries asked for, until the last turn is whole


@dataclass(frozen=True)
class ListMark:
    """Where a list ended when it was read."""
    id: str                                                                  # the session, by its CLI's id
    newest: str                                                              # its newest entry's own id; "": there was none


class HeldTurns:
    """`TurnSource` of one CLI on one account."""

    def __init__(self, answer: Answer, folder: Callable[[], str],
                 printed: Callable[[tuple[str, ...]], Awaitable[str | None]]):
        """Nothing is read yet. `folder`: where the account keeps its files; `printed`: what one of its lines prints,
        None when it fails."""
        self._answer, self._folder, self._printed = answer, folder, printed
        self._paths: dict[str, Path] = {}                                    # an id → its file: it does not move

    async def read(self, row: Row, mark: object = None) -> Record | None:
        """The session's last turns; those of the record that `mark` is of, when one is given. None: there is no record,
        or it cannot be read."""
        id = mark.id if isinstance(mark, ListMark) else row.raw.get("id")    # as its CLI calls it
        try:
            if isinstance(mark, FileMark):
                found = await asyncio.to_thread(read_turns, Path(mark.path), self._answer.events, mark)
            elif not isinstance(id, str) or not id:                          # not told yet
                return None
            else:
                found = await (self._listed(id, mark) if self._answer.listed else self._filed(id, mark))
        except (OSError, ValueError):                                        # gone, refused, or no list
            return None
        return None if found is None else replace(found, plain=self._answer.rests(found.mode),
                                                  unasked=self._answer.asks_nobody(found.freedom))

    async def closed(self, row: Row) -> bool | None:
        """Not asked of a record: such a CLI says itself when its turn is over."""
        return None

    async def untold(self, row: Row) -> bool:
        """Whether something of the person's own is loaded there that may ask and not say so."""
        if not self._answer.untold and not self._answer.untold_here:         # nothing can
            return False
        return await asyncio.to_thread(self._any, row.cwd)

    def asks_plainly(self) -> bool:
        """Not where its mode decides it, which only a record tells."""
        return self._answer.rests(None)

    def unsent(self, screen: bytes) -> bool | None:
        """Not told: its terminal is kept, and what was typed there is known."""
        return None

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _any(self, here: str) -> bool:
        """Whether one of the paths of `untold` is there."""
        places = [(Path(self._folder()), self._answer.untold), (Path(here), self._answer.untold_here)]
        return any(next(iter(folder.glob(path)), None) is not None for folder, paths in places for path in paths)

    async def _filed(self, id: str, mark: object) -> Record | None:
        """From its file."""
        path = self._paths.get(id) or await asyncio.to_thread(self._found, id)
        if path is None:                                                     # nothing was written yet
            return None
        self._paths[id] = path
        since = FileMark(str(path), 0) if mark is BEGINNING else None        # all of it is new, or nothing is
        return await asyncio.to_thread(read_turns, path, self._answer.events, since)

    def _found(self, id: str) -> Path | None:
        """The newest file of this name."""
        there = Path(self._folder()).glob(self._answer.file.replace("{id}", escape(id)))
        return max(there, key=lambda path: path.stat().st_mtime, default=None)

    async def _listed(self, id: str, mark: object) -> Record | None:
        """From what its line prints, the newest first."""
        mark = ListMark(id, "") if mark is BEGINNING else mark
        for count in COUNTS:
            said = await self._printed(tuple(word.replace("{count}", str(count)).replace("{id}", id)
                                              for word in self._answer.listed))
            entries = _entries(said, self._answer.at)
            ids = [str(entry.get(self._answer.entry, "")) for entry in entries]
            known = mark is None or not mark.newest or mark.newest in ids    # where the mark is, is seen
            new = 0 if mark is None or not known else ids.index(mark.newest) if mark.newest else len(ids)
            told = [event for place, entry in reversed(list(enumerate(entries)))  # the oldest first
                    for event in self._answer.events(entry, place < new)]
            found = record(told, ListMark(id, ids[0] if ids else ""))
            if len(entries) < count or known and len(found.turns) > 1:       # it has no more; or the last turn is whole
                break
        return found


def _entries(said: str | None, at: str) -> list[Mapping[str, object]]:
    """The entries in what was printed, below the key `at`. `ValueError` when it is no list."""
    value = json.loads(said if said is not None else "")                     # nothing printed is no list either
    for key in filter(None, at.split(".")):
        value = value[key] if isinstance(value, Mapping) and key in value else None
    if not isinstance(value, list):
        raise ValueError("no list of entries")
    return [one for one in value if isinstance(one, Mapping)]
