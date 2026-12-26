"""A leading that is over: the reason that each conversation which had it reads from then on, and what goes on of its
orders. Kept in memory for each conversation; after a new start only the session that `lead.json` names is known.
"""
from __future__ import annotations

import asyncio                                                               # the end of a look under way
from dataclasses import dataclass                                            # an end
from datetime import datetime                                                # an instant on the person's clock
from typing import Mapping, NamedTuple                                       # a caller's ids; one that led

from ade.model.control import is_session                                     # whose call it is
from ade.model.lead_end import Left, Why, former_words, left_of              # the words
from ade.usecases.order_desk import OVER, OrderDesk                          # its orders

WAIT_S = 2.0                                                                 # an order that is being typed is waited for
KEPT = 200                                                                   # conversations: the oldest go


class _One(NamedTuple):
    """A conversation that leads no more."""
    variable: str                                                            # where its CLI tells its id
    why: Why
    at: str                                                                  # the time of day


class Former:
    """Those that led. One per backend."""

    def __init__(self):
        """Nobody has led."""
        self._ones: dict[str, _One] = {}                                     # by its CLI's id
        self.closed: str | None = None                                       # the row that led when the app was closed

    def over(self, own: str, variable: str, why: Why, at: float) -> None:
        """The conversation `own` leads no more since `at`, by the wall clock."""
        self._ones.pop(own, None)                                            # the last end counts, as the newest
        self._ones[own] = _One(variable, why, datetime.fromtimestamp(at).strftime("%H:%M"))
        for old in list(self._ones)[:-KEPT]:
            del self._ones[old]

    def leads(self, own: str, key: str) -> None:
        """It leads again."""
        self._ones.pop(own, None)
        self.closed = None if self.closed == key else self.closed

    def words(self, ids: Mapping[str, str], key: str | None) -> str | None:
        """What the caller with these `ids`, of the row `key`, reads; None: it has never led."""
        for own, one in self._ones.items():
            if is_session(ids, one.variable, own):
                return former_words(one.why, one.at)
        return former_words(Why.CLOSED, "") if key is not None and key == self.closed else None


@dataclass
class Ending:
    """The end of one leading, its last look perhaps still under way."""
    desk: OrderDesk
    task: asyncio.Task                                                       # `desk.end()`

    async def left(self) -> Left:
        """What goes on and what was dropped. An order whose keys are being typed at this moment is waited for, a little."""
        await asyncio.wait({self.task}, timeout=WAIT_S)                      # it goes on if that is not enough
        return left_of(self.desk.orders(), OVER)
