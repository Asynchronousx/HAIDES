"""A session that came from another account as a copy and had no prompt since (`usecases/carry`): it has no conversation of
its own on the disk, and once its process has ended its CLI opens it empty. So it is opened, restarted and woken as it was
begun: by the line of a move, from the file it came with, which its entry in the record names (`Entry.origin`). The new
copy takes its place, as in any move.
"""
from __future__ import annotations

from typing import Awaitable, Callable                                       # the steps of a move

from ade.model import pane                                                   # the cards while one is opened anew
from ade.model.carry import Under, sent_in                                            # one move
from ade.model.session import Row                                            # a session
from ade.model.source import conversation_of, own_row                        # a row across the accounts
from ade.usecases.carry_checks import Checks, name_of                        # what is asked before
from ade.usecases.carry_steps import NotMoved, Steps                         # the small reads


class Anew:
    """Such sessions, one at a time each."""

    def __init__(self, steps: Steps, checks: Checks, keep: Callable, alone: Callable[[], Awaitable[Callable[[], None]]],
                 does: Callable[[Under, bool], Awaitable[Row]]):
        """`keep` runs a task to its end, `alone` waits until no move is under way, `does` is the move itself."""
        self._s, self._a, self._c = steps, steps.a, checks                   # the small reads; the parts; the questions
        self._keep, self._alone, self._does = keep, alone, does
        self._anew: set[str] = set()                                         # conversations being opened anew

    def renews(self, row: Row, restart: bool = False) -> bool:
        """Whether to open `row` is to begin it anew: it came from another account, nothing was sent in it as far as is
        known, and its process has ended (or is ended by a `restart`): its CLI would open it empty."""
        return (restart or row.pid is None) and row.kind == "background" and self._c.origin(row) is not None

    def renew(self, row: Row) -> None:
        """Open it so, in the background; the pane says how that ends."""
        self._keep(self._renewed(row))

    async def again(self, row: Row) -> Row:
        """The same, waited for: the row in its place. `NotMoved` in words."""
        name, free = conversation_of(row), await self._alone()
        self._anew.add(name)
        try:
            under = await self._beginning(row)
            return row if under is None else await self._does(under, True)
        finally:
            self._anew.discard(name)
            free()

    async def _renewed(self, row: Row) -> None:
        """`again`, with its words on the card; one that has a file of its own by now is opened as any other."""
        if conversation_of(row) in self._anew:                               # pressed twice
            return
        self._anew.add(conversation_of(row))                                 # before anything is waited for
        self._card(row, pane.card(pane.WAKING))
        try:
            new = await self.again(row)
        except NotMoved as error:
            return self._card(row, pane.wake_failed(str(error)))
        if new is not row or self._a.hub.view.selected != row.key:           # it stands there; or nobody looks
            return
        if row.recorded and self._a.wake is not None:                        # asleep, with a file of its own
            return self._a.wake.wake(row)
        await self._a.terminal.attach_now(row)

    async def _beginning(self, row: Row) -> Under | None:
        """What begins `row` anew in its own account; None: it has a file of its own by now, and is as any other."""
        origin, there = self._c.origin(row), self._a.sources.of(row.key)
        if origin is None:                                                   # done by another press meanwhile
            return None
        if await self._c.written(row):
            record = self._a.sessions.record_of(row.key)
            record.change(lambda now: sent_in(now, own_row(row).session_id))
            await record.save()
            return None
        await self._c.usable(there)
        return Under(row.key, conversation_of(row), there.source.id, row.cwd, origin.file, False,
                     int(self._a.clock.now() * 1000), name_of(row), self._s.known(row.key), origin.conversation,
                     place=await self._c.place(row))

    def _card(self, row: Row, card) -> None:
        """What the pane says of it, where it is looked at and no terminal is shown; in a window of its own, when it has
        one."""
        own = None if self._a.apart is None else self._a.apart.pane(row.key)
        if own is not None:
            return own.put_card(card)
        if self._a.hub.view.selected == row.key and self._a.terminal.kind is None:
            self._a.terminal.put_card(card)
