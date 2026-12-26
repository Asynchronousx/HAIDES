"""Whether words of the person's stand in a session's terminal, typed and not sent: they end with its program, and a
move to another account (`usecases/carry`) ends that. Told by the keys that went through the app (`Hands`), of which only
the kind is kept. Some of those keys leave it open whether the words are there still (an arrow, Escape): then the input
line itself is read, in a terminal that nobody sees, for a CLI whose line the app can read. What was typed in another
program's terminal is not known here.
"""
from __future__ import annotations

from typing import Callable                                                  # the size of the pane that shows it

from ade.adapters.source_port import SessionSource                           # an account
from ade.model.session import Row                                            # a session
from ade.model.source import own_row                                         # as its own CLI has it
from ade.usecases import pane_held                                           # a terminal that the app keeps
from ade.usecases.hands import Hands                                         # what was pressed, by its kind
from ade.usecases.sources import Sources                                     # the accounts
from ade.usecases.unseen import NotOpened, Unseen                            # a terminal for a look


class Unsent:
    """The question, asked now."""

    def __init__(self, hands: Hands, unseen: Unseen, sources: Sources, size: Callable[[str], tuple[int, int]]):
        """Nothing is asked. `size`: of the pane that shows a session, by its key."""
        self._hands, self._unseen, self._sources, self._size = hands, unseen, sources, size

    async def waits(self, row: Row) -> bool:
        """Whether words may wait there. Where that cannot be told they do: nothing is thrown away unsaid."""
        if row.pid is None or not self._hands.waiting(row.key):              # nothing runs, or nothing was typed
            return False
        source = self._sources.of(row.key)
        there = True if pane_held.is_held(source) else await self._read(source, row)
        if there is False:
            self._hands.sent(row.key)                                        # they went by a key that says nothing of it
        return there is not False

    def over(self, key: str) -> None:
        """The person lets go of them."""
        self._hands.sent(key)

    async def _read(self, source: SessionSource, row: Row) -> bool | None:
        """What the line says; None: it cannot be read."""
        turns = source.turns
        if turns is None:
            return None
        try:
            async with self._unseen.on(source, own_row(row), self._size(row.key), turns.unsent) as (_view, screen):
                return turns.unsent(screen())
        except (NotOpened, ValueError):                                      # no terminal; it runs elsewhere too
            return None
