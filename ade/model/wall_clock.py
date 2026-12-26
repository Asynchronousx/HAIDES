"""A wall clock that is wrong for a while (a dead battery, a wrong year, a time set by hand) must not empty the history.
Pure.

What is hidden leaves the record thirty days later by the wall clock, the only one that goes on while the computer is
off. So each read of the list compares that clock with the app's own running time, which nobody sets: where the two
moved apart by more than a day since the read before, or the clock stands more than a day away from the last instant
the record knows, it was set, or the computer was away; which of the two instants is right nobody can tell. Nothing is
let go then, nor until the app ran for one more day: what is overdue even so has been hidden long enough.

What was hidden in this run, while the clock stood as it did before it was set, is dated anew by as much as the clock
moved: how long ago that was, the app's own time says. So it counts its thirty days from there, after a new start too.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # a look at the clocks; an entry dated anew

from ade.model.record import Record                                          # the instants it holds

APART_S = 24 * 3600.0                                                        # more than this between the clocks: a jump
WAIT_S = 24 * 3600.0                                                         # of the app's own running time after one


@dataclass(frozen=True)
class Check:
    """One look at both clocks."""
    wall: float                                                              # wall-clock seconds
    ran: float                                                               # monotonic seconds of this run
    since: float | None = None                                               # when this run began, as the wall clock
    #                                                                          has it since it was last set; None: unread
    jumped_at: float | None = None                                           # the last jump, monotonic; None: none that
    #                                                                          still counts

    @property
    def trusted(self) -> bool:
        """Whether the wall clock may let something go."""
        return self.jumped_at is None


def begun(record: Record, ran: float) -> Check | None:
    """What the first read of a run is compared with: the newest instant the record holds, as if it were now; None
    for one that holds nothing."""
    known = [at for e in record.entries.values() for at in (e.last_listed, e.hidden_at) if at is not None]
    return Check(max(known), ran) if known else None


def looked(record: Record, last: Check | None, wall: float, ran: float) -> tuple[Record, Check]:
    """Both clocks read again after `last`: the record, with what was hidden in this run dated by the clock as it
    stands now, and this look. At every read of the list, so that a clock set wrong and right again between two checks
    of the record is seen too."""
    if last is None:                                                         # nothing to compare with
        return record, Check(wall, ran, wall)
    moved = (wall - last.wall) - (ran - last.ran)                            # by how much somebody set it
    if abs(moved) <= APART_S:                                                # both went on together
        over = last.jumped_at is not None and ran - last.jumped_at >= WAIT_S  # a day of running since a jump
        return record, Check(wall, ran, wall if last.since is None else last.since, None if over else last.jumped_at)
    since = wall if last.since is None else last.since + moved               # it moves with what is dated anew, so that
    return _dated(record, last, moved), Check(wall, ran, since, ran)         # the way back finds it; a day long none goes


def _dated(record: Record, last: Check, moved: float) -> Record:
    """What was hidden in this run between `last.since` and the look `last`, later by `moved`."""
    if last.since is None:                                                   # nothing was, yet
        return record
    until = last.wall + 60.0                                                 # a hide may come just after a look
    ours = {sid: replace(e, hidden_at=e.hidden_at + moved) for sid, e in record.entries.items()
            if e.hidden_at is not None and last.since <= e.hidden_at <= until}
    return replace(record, entries={**record.entries, **ours}) if ours else record
