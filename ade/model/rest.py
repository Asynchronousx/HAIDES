"""Whether a session is at rest, so that HAIDES may type a line into it: what its row says. Pure. Its CLI's own record
has to say the same (`model/turns`), and nothing of the person's may stand in its terminal (`usecases/typing_rule`).
"""
from __future__ import annotations

from typing import NamedTuple                                                # what is told

from ade.model.row import Row                                                # a session
from ade.model.session import quiet_at_work, waits_on_own                    # stopped by Escape, or between two steps; its
                                                                             # turn over, what it started at work

STOPPED = "a person stopped it"
MOVING = "it is on its way to another account"
ASKS = "it asks the person something"
AT_WORK = "it is at work"
SILENT, UNSAID = "it does not say what it does", "it has not said yet what it does"
UNBEGUN = "it has had no prompt yet: a person gives it the first one"
_OVER = {"stopped": STOPPED, "failed": "it ended with an error", "error": "its last turn failed: a person goes on there"}
_RESTS = ("done", "idle", "blocked")                                         # a turn that is over; `blocked`: as below


class Rest(NamedTuple):
    """Whether a line may be typed now, ever, and why not."""
    now: bool
    ever: bool = True
    why: str = ""


def runs_on(row: Row) -> bool:
    """Whether its turn is over and a command that it started runs on, as a server does: so Claude Code lists it, `done`
    or, where its last words say that it goes on, `working`. Its record has the last word on whether another turn
    began."""
    return row.state == "done" and row.status == "busy" or waits_on_own(row)


def begins(row: Row) -> bool:
    """Whether it has had no prompt yet and its CLI says that it is there for its first one, with nothing asked. A copy
    that came from another account is drawn `done`: what stands in its record is the other one's, and it is not told."""
    return row.has_prompt is False and row.pid is not None and row.status == "idle" and row.waiting_for is None \
        and row.state in ("blocked", "idle")


def rest_of(row: Row) -> Rest:
    """What the row says. A question at the end of a turn is no hindrance: `blocked` with nothing it waits for. Nor is a
    session that Claude Code lists at work with a quiet process: so it lists one whose turn ended with «I wait for the
    answer», which is what a session that leads says. Whether it is between two steps of a turn, its record tells. Nor
    is a command of its own that runs on after its turn, as a server does: it is listed `done` and `busy` then,
    or it is `waits_on_own`."""
    if row.moving:                                                           # stopped here, not there yet
        return Rest(False, True, MOVING)
    if row.kind == "interactive":                                            # not in HAIDES's hands
        return Rest(False, False, "it is open in another terminal")
    if row.recorded:                                                         # its CLI does not list it
        return Rest(False, False, "it is asleep since HAIDES or the computer stopped")
    if row.state in _OVER:
        return Rest(False, False, _OVER[row.state])
    if row.has_prompt is False and not begins(row):                          # a line of ours would be its first
        return Rest(False, True, UNBEGUN)
    if row.waiting_for is not None:                                          # a box is open
        return Rest(False, True, ASKS)
    if row.state not in _RESTS and not quiet_at_work(row) and not waits_on_own(row):
        return Rest(False, True, AT_WORK if row.state == "working" else SILENT)
    if row.pid is not None and row.status != "idle" and not runs_on(row):    # it runs, and says something else
        return Rest(False, True, AT_WORK if row.status == "busy" else UNSAID)
    return Rest(True)


def goes_on(row: Row) -> bool:
    """Whether a turn is under way there, as the row says: it is at work, or in the middle of its work it asks. The
    process alone does not tell: it is `busy` too with a command that runs on after the turn."""
    return row.waiting_for is not None or row.state == "working" and not quiet_at_work(row) \
        and not waits_on_own(row)
