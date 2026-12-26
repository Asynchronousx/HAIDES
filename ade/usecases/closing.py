"""Tells the page and the window's process what would be lost if the app closed now (`model/held/closing`), so that a
closing window asks its person first, and only then.

The page draws the names from the pushed state (`closing`); the window's process is told how many there are by a line of
its own (`adapters/parent_link`): it must know it also while no page is there to ask, and with nothing to lose it closes
without asking anybody. An app whose sessions all go on without it pushes nothing here and says nothing, ever.
"""
from __future__ import annotations

from typing import Callable, Protocol                                        # the window's process; who leads

from ade.model.held.closing import lost, starting                            # the rule
from ade.model.row import Row                                                # a session
from ade.model.session_name import shown_name                                # what the list calls it
from ade.model.state import LostState                                        # one line of the question
from ade.usecases.held import Held                                           # the terminals the app keeps
from ade.usecases.sessions import Sessions                                   # the rows, with the names a person reads
from ade.usecases.view import ViewHub                                        # the pushed state


class Leads(Protocol):
    """Who leads the others (`usecases/lead`)."""

    def out(self) -> tuple[Row, int] | None:
        """The one that leads, and how many of its orders are out; None: none is."""


class Closing:
    """One per backend."""

    def __init__(self, held: Held, sessions: Sessions, hub: ViewHub, tell: Callable[[int], None] | None):
        """Looks after every read of the rows from now on. `tell` hears how many sessions would lose something, each
        time that is another number; None: no window's process has started this backend."""
        self._held, self._sessions, self._hub, self._tell = held, sessions, hub, tell
        self._told = 0                                                       # what `tell` heard last: none at the start
        self._lead: Leads | None = None                                      # nobody leads
        sessions.on_read(self._read)                                         # a held session's change is a read as well

    def use_lead(self, lead: Leads) -> None:
        """A leading ends with the app: it is named too, while orders of it are out."""
        self._lead = lead

    async def _read(self, _selected: object) -> None:
        """The rows were read: what would be lost now, pushed and told where it is another."""
        now = lost(self._sessions.rows(), self._held.alone())                # hidden rows as well: they end too
        now = [*now, *starting(self._hub.state().get("terminal"))]           # and one that is no row yet
        if self._lead is not None and (out := self._lead.out()) is not None:
            row, orders = out
            words = f"leads the others, {orders} order{'' if orders == 1 else 's'} out"
            now = [*now, LostState(name=shown_name(row), words=words, orange=False, leads=True)]
        if now or "closing" in self._hub.state():                            # the first one makes the key
            self._hub.put("closing", now)                                    # nothing is pushed when it is the same
        if self._tell is not None and len(now) != self._told:                # another number
            self._told = len(now)                                            # said once
            self._tell(self._told)
