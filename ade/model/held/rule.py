"""Which of the open views the app may close by itself, which it opens again when it starts, and in which a turn has
to be ended before a person's stop closes them. Pure.

A view that is closed gives its memory back, and the session goes on in the CLI's server; so a view is closed only when
there are more than `MOST`, when nothing can be lost by it, and after a long rest. In doubt it stays: `MOST` is a wish,
not a wall.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # one open view, as the rule sees it
from typing import Iterable                                                  # all of them

from ade.model.terminal.program_status import BLOCKED, DONE, ERROR, IDLE, WORKING  # what its program says

MOST = 8                                                                     # views open in all: a first guess, to tune
REST_S = 30 * 60.0                                                           # without use, before one of too many goes
LEFT_S = 10.0                                                                # after one of no session was left
AT_REST = (IDLE, DONE, ERROR)                                                # said by a program that does nothing now
BUSY = (WORKING, BLOCKED)                                                    # what is opened again at the next start
SIGN_IN = "auth"                                                             # the kind of a wait with no work behind it


@dataclass(frozen=True)
class Open:
    """One open view. `state` is what its program said last, None for one that never said anything: it may be working.
    `kept` says that its session goes on without it and can be opened again."""
    key: str                                                                 # its row's
    state: str | None                                                        # one of the protocol's five
    shown: bool                                                              # a page shows it
    unsent: bool                                                             # a person's words wait in it
    kept: bool                                                               # by the CLI's server, under a known id
    used: float                                                              # when something last happened to it
    passing: bool = False                                                    # it shows no session of the list: nobody
                                                                             # comes back to it


def goes_on(state: str | None, kind: str | None) -> bool:
    """Whether a session that said this has a turn that goes on, or can go on, once its terminal is closed. One that
    waits for a sign-in has nobody to work for, and no key ends its wait."""
    return state == WORKING or (state == BLOCKED and kind != SIGN_IN)


def may_close(view: Open) -> bool:
    """Whether nothing is lost with this view: no work, no question, no words of a person, no session."""
    return view.kept and view.state in AT_REST and not view.shown and not view.unsent  # each alone keeps it open


def to_close(views: Iterable[Open], now: float) -> tuple[str, ...]:
    """The keys of the views to close now: those of no session that no page shows, then as many as there are over
    `MOST`, those that rest longest first."""
    views = tuple(views)                                                     # counted, then sorted
    left = tuple(one.key for one in views if one.passing and not one.shown and now - one.used >= LEFT_S)  # by a person
    if left:                                                                 # they may be enough
        return left
    resting = sorted((one for one in views if may_close(one) and now - one.used >= REST_S), key=lambda one: one.used)
    return tuple(one.key for one in resting[:max(0, len(views) - MOST)])     # often none, though there are too many


def to_reopen(last: Iterable[tuple[str, str | None]], shown: str | None) -> tuple[str, ...]:
    """The keys to open again at a start, in order: the one the person was looking at, then those that worked or waited
    for them when the app ended. `last` is each session's key and last state."""
    last = tuple(last)                                                       # read twice
    first = tuple(key for key, _ in last if key == shown)                    # none when it is not one of these
    return first + tuple(key for key, state in last if state in BUSY and key != shown)  # the rest waits for a click
