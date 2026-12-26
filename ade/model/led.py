"""Which sessions the one that leads the others has at work, for the list and its lens. Pure."""
from __future__ import annotations

from typing import Sequence                                                  # rows

from ade.model.lead_state import ASKS_YOU                                    # an order out whose session asks the person
from ade.model.orders import OUT, State                                      # an order without its answer
from ade.model.row import Row                                                # a session
from ade.model.state import LeadState                                        # what is pushed

_AT_WORK = {one.value for one in (State.WAITS, *OUT)} | {ASKS_YOU}         # as `OrderDesk.out` counts them
WORDS = "leading leads led"                                                  # what finds them all in the filter's line


def led_keys(lead: LeadState | None) -> tuple[str, ...]:
    """The key of the session that leads, then those of the sessions with an order out; none when nobody leads."""
    if lead is None or lead["stopped"]:
        return ()
    return (lead["session"], *(one["session"] for one in lead["given"] if one["state"] in _AT_WORK))


def leading_rows(rows: Sequence[Row], led: Sequence[str], kept: str | None = None) -> tuple[Row, ...]:
    """The rows «Leading» draws: the one that leads, then the others in their order, and the row `kept`; none when
    nobody leads."""
    first = tuple(row for row in rows if led and row.key == led[0])
    if not first:                                                            # nobody, or its session is not listed
        return ()
    return first + tuple(row for row in rows if row.key != led[0] and (row.key in led or row.key == kept))
