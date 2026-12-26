"""The first start's one offer: the sessions that run outside the app, brought into its list with one press. What the line
says, and what stands where they were once they are added. Pure.
"""
from __future__ import annotations

from typing import Iterable, TypedDict                                       # the sessions; a JSON shape

from ade.model.row import Row                                                # a session

NEW, OPEN, OVER = "new", "open", "over"                                      # nothing of the app's is kept yet; offered and
                                                                             # not answered; never again
ADD, LATER = "add", "not-now"                                                # the two answers


class OfferState(TypedDict):
    """The line as a page draws it: how many run outside, then the two answers."""
    count: int                                                               # one or more
    words: str                                                               # `3 sessions run outside HAIDES`
    add: str                                                                 # what adds them says
    later: str                                                               # what leaves them says


def offered(count: int) -> OfferState | None:
    """The line for `count` sessions outside the app; None: there is none, and no line."""
    if count < 1:                                                            # nothing to bring in
        return None                                                          # nothing is said
    one = count == 1                                                         # it, or them
    return OfferState(count=count,
                      words="1 session runs outside HAIDES" if one else f"{count} sessions run outside HAIDES",
                      add="add it" if one else "add them", later="not now")  # small, as every button


def added(rows: Iterable[Row]) -> str:
    """What was done, and what a session of a plain terminal still waits for: it stands in the list, and opens here once
    it is closed there."""
    there = tuple(rows)                                                      # those that joined the list
    done = "1 session added" if len(there) == 1 else f"{len(there)} sessions added"  # how many
    away = sum(row.kind == "interactive" for row in there)                   # open in a plain terminal
    if not away:                                                             # each opens with a press
        return done                                                          # nothing more to know
    which = "It is open in a terminal, and opens" if len(there) == 1 else "One that is open in a terminal opens"  # whose
    return f"{done}. {which} here once it is closed there."                  # as its row and its card say
