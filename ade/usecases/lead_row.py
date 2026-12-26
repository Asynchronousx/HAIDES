"""The row of the session that leads the others says it when its person is asked something, and when it waits for the
answers to its orders (`model/lead_row`): it follows the pushed `lead`, as `usecases/called` follows the count, and has
the list read once more at each change, so that the dot, the count, the notice and its sound come at once and all from
the one reading of a row.
"""
from __future__ import annotations

from ade.adapters.clock import Clock                                         # what is done soon
from ade.model.lead_row import asked, awaits                                 # the words; an order out; pure
from ade.model.state import State                                            # what is pushed
from ade.usecases.sessions import Sessions                                   # who reads the rows
from ade.usecases.view import ViewHub                                        # who pushes


class LeadRow:
    """One per backend."""

    def __init__(self, hub: ViewHub, sessions: Sessions, clock: Clock):
        """Nothing is asked and no order is out. It follows every push from now on."""
        self._sessions, self._clock = sessions, clock
        self._asked: dict[str, str] = {}                                     # the row that asks → its words
        self._awaits: frozenset[str] = frozenset()                           # the row with an order out
        sessions.use_asked(lambda key: (self._asked.get(key, ""), key in self._awaits))  # at every read of a row
        hub.subscribe(self._pushed)                                          # as a page does

    def _pushed(self, state: State) -> None:
        """A push: another question, or none any more; the first order out, or the last one answered."""
        now, out = asked(state.get("lead")), awaits(state.get("lead"))
        if (now, out) != (self._asked, self._awaits):                        # most pushes change something else
            keys = {*self._asked, *self._awaits, *now, *out}
            self._asked, self._awaits = now, out
            self._clock.call_later(0, lambda: self._read(keys))              # not in the middle of a push

    async def _read(self, keys: set[str]) -> None:
        """Those rows read again."""
        try:
            await self._sessions.poll_of(keys)
        except LookupError:                                                  # its account has left meanwhile
            pass                                                             # and its rows with it
