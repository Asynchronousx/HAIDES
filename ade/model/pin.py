"""The pins of the session list (the person: «Having a lot of session and having some of them becoming more important
would be useful to have a feature that take them on top»). Pure.

A pinned row stands before every row that is not pinned; among the pinned, the last pinned is first (its pin's
wall-clock instant, newest first, the key as tie-break). Every row that is not pinned keeps the order it has
(`model.order`: by its start, or where a hand put it): a read moves no row. There is no limit. A pin belongs to a
conversation (its `sessionId`), as the app's label does (`model.record.pins` gives them); a row keyed by its process
names none and is never pinned.
"""
from __future__ import annotations

from typing import Mapping, Sequence                                         # read-only inputs

from ade.model.session import Row                                            # a row, as ordered
from ade.model.source import conversation_of                                 # told from another account's

NO_CONVERSATION = ("pin: {key} names no conversation (a row known by its process only): nothing was "  # a `pid:` row
                   "pinned")                                                 # said as `hide` says it


def is_pinned(row: Row, pins: Mapping[str, float]) -> bool:
    """Whether `row`'s conversation holds a pin in `pins` (`model.source.conversation_of` → its pin's instant)."""
    return conversation_of(row) in pins                                      # a `pid:` row never


def pinned_first(rows: Sequence[Row], pins: Mapping[str, float]) -> tuple[Row, ...]:
    """`rows`, as `model.session.order_rows` gives them, with the pinned rows first: the last pinned first (`pins`'
    instant, newest first; the key as tie-break), then every other row in the order given. A pin that names no row of
    `rows` changes nothing."""
    pinned = [row for row in rows if is_pinned(row, pins)]                   # the rows with a pin
    rest = [row for row in rows if not is_pinned(row, pins)]                 # the others, as given
    ordered = sorted(pinned, key=lambda row: (-pins[str(conversation_of(row))], row.key))  # the last pinned first
    return (*ordered, *rest)                                                 # the pinned above every other row


def refusal(row: Row) -> str | None:
    """Why `row` may not be pinned, in words, or None: a row keyed by its process names no conversation."""
    return None if row.session_id else NO_CONVERSATION.format(key=row.key)   # only a conversation holds a pin


def next_pin(pinned_now: bool, wanted: bool | None) -> bool:
    """The pin's next state: `wanted` when given, else the other way (one press pins, the next unpins)."""
    return (not pinned_now) if wanted is None else wanted                    # given, or toggled
