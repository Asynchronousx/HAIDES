"""Whether the session that leads has heard what HAIDES typed into it: each line that tells it of an answer, a refusal or
the person's word is looked for in its CLI's own record, as an order is. One that is not there after thirty seconds is
typed once more; after that the person is told, and it is never typed a third time.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # a line
from typing import Awaitable, Callable, Hashable, Sequence                   # what a line tells of

from ade.model.row import Row                                                # the session that leads
from ade.model.turns import Record                                           # what its record says

TAKEN_S = 30.0                                                               # until a typed line stands in the record
TRIES = 2                                                                    # how often one thing is told at most


@dataclass
class _Line:
    """A line that was typed into it."""
    text: str
    mark: object                                                             # where the record ended before it
    items: tuple[Hashable, ...]                                              # what it tells of: orders' numbers, commands
    at: float                                                                # when it was typed, or could last take none


class LeadLine:
    """The lines of one leading."""

    def __init__(self):
        """None was typed."""
        self.out: _Line | None = None                                        # typed, and not seen in the record yet
        self._lost: list[_Line] = []                                         # never seen there
        self._tries: dict[Hashable, int] = {}                                # how often each thing was told in vain
        self._looked: tuple[tuple, float] = ((), 0.0)                        # when a lost one was last looked for

    @property
    def owed(self) -> bool:
        """Whether a line is looked for still."""
        return self.out is not None or bool(self._lost)

    @property
    def unheard(self) -> tuple[Hashable, ...]:
        """What it has not heard, and nobody tells it again."""
        return tuple(dict.fromkeys(item for line in self._lost for item in line.items))

    def typed(self, text: str, mark: object, items: Sequence[Hashable], now: float) -> None:
        """A line was typed."""
        self.out = _Line(text, mark, tuple(items), now)

    def anew(self, item: Hashable) -> None:
        """There is something new to tell of it, or it knows: what was lost before counts no more."""
        self._tries.pop(item, None)
        for line in self._lost:
            line.items = tuple(one for one in line.items if one != item)
        self._lost = [line for line in self._lost if line.items]

    def moved(self) -> None:
        """It goes on with another account, where its record is another file: nothing can be looked for."""
        self.out, self._lost = None, []

    async def look(self, row: Row | None, read: Callable[[object], Awaitable[Record | None]],
                   now: float) -> tuple[Hashable, ...]:
        """Look for what was typed; what is to be told once more."""
        await self._look_for_lost(row, read, now)
        line = self.out
        if line is None:
            return ()
        if row is None or row.waiting_for is not None:                       # not read, or it asks: it can take nothing
            line.at = now
            return ()
        record = await read(line.mark)
        if record is None or record.given(line.text) is not None:            # heard, or nobody can tell
            self.out = None
            for item in line.items:
                self._tries.pop(item, None)
            return ()
        if now - line.at < TAKEN_S:
            return ()
        self.out = None
        for item in line.items:
            self._tries[item] = self._tries.get(item, 0) + 1
        lost = tuple(item for item in line.items if self._tries[item] >= TRIES)
        if lost:
            self._lost.append(_Line(line.text, line.mark, lost, now))
        return tuple(item for item in line.items if item not in lost)

    async def _look_for_lost(self, row: Row | None, read: Callable[[object], Awaitable[Record | None]],
                             now: float) -> None:
        """One may show late, or the person has been there since: then nothing is said of it any more."""
        seen = () if row is None else (row.state, row.status, row.pid, row.waiting_for)
        if not self._lost or row is None or seen == self._looked[0] and now - self._looked[1] < TAKEN_S:
            return
        self._looked = seen, now
        left = []
        for line in self._lost:
            record = await read(line.mark)
            if record is not None and record.given(line.text) is None and not record.persons():
                left.append(line)
        self._lost = left
