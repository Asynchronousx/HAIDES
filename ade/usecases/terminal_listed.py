"""The pane's row read again from the list, with the card the pane shows when it cannot be attached: what the attach
rule asks after a rest, before `keys` redoes an attach, and before a click wakes a row. Moved out of
`usecases/terminal`, which was near its budget; both functions use only the list (`usecases/listing`) and the cards
(`model/pane`), never the terminal's own state.
"""
from __future__ import annotations

from ade.adapters.source_port import SessionSource                           # who lists it
from ade.model import pane                                                   # the cards where no pty is shown
from ade.model.session import Row                                            # a session
from ade.model.source import HELD                                            # its terminal is kept open
from ade.model.state import CardState                                        # a card
from ade.usecases.listing import fresh_row, listed_row                       # a row read again from the list


async def fresh_or_card(source: SessionSource, row: Row) -> tuple[Row | None, CardState | None]:
    """The row as the list shows it now, when its process lives; else None and the pane's card."""
    fresh, readable = await fresh_row(source, row)                           # `usecases/listing`
    return fresh, (None if fresh else standing(source, row) if readable else pane.card(pane.UNREAD))  # never on a guess


def standing(source: SessionSource, row: Row) -> CardState:
    """The card of a row with no process here: one that has not begun is started anew, and any other rests."""
    return pane.card(pane.NOT_BEGUN, source=source.source) if row.unbegun else resting(source)


def resting(source: SessionSource) -> CardState:
    """The card of a session with no process here: asleep, or, where only its terminal is closed, not open."""
    return pane.card(pane.NOT_OPEN if source.source.can.open == HELD else pane.ASLEEP)  # it may be at work elsewhere


async def listed_or_card(source: SessionSource, row: Row) -> tuple[Row | None, CardState | None]:
    """The row as the list shows it now, running or not (a click wakes it); else None and the pane's card."""
    listed, readable = await listed_row(source, row)                         # `usecases/listing`
    return listed, (None if listed else pane.card(pane.NOT_LISTED if readable else pane.UNREAD, key=row.key))
