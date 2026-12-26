"""`model/session.order_rows` («Rows never move»): the rows by
the start time first seen for the session, newest first, the key as tie-break, whatever the kind and the state. A row
whose state changes keeps its index; a row restarted with a newer `startedAt` keeps its place, because the use case
gives it the start it first saw (`Row.first_started_at`). Every expected order is written out here.
"""
import dataclasses                                                           # a row as the use case judges it

from ade.model import session                                                # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry


def bg(key: str, started: int, state: str = "done", status: "str | None" = "idle", waiting_for: "str | None" = None,
       pid: "int | None" = 4242) -> session.Row:
    """A background row in the recorded shape (Claude Code 2.1.322), started at `started` ms."""
    entry = {"pid": pid, "id": key, "cwd": "/home/user/project-1", "kind": "background", "startedAt": started,
             "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}", "name": f"made-up {key}",
             "status": status, "state": state, "waitingFor": waiting_for}  # the fixture's field order
    return row_from_entry({k: v for k, v in entry.items() if v is not None})  # left-out fields absent


def interactive(started: int) -> session.Row:
    """An interactive row (no id, no state), started at `started` ms."""
    return row_from_entry({"pid": 5151, "cwd": "/home/user/project-2", "kind": "interactive",
                           "startedAt": started, "sessionId": "00000000-0000-4000-8000-0000000000b1"})


ELSEWHERE = "sid:00000000-0000-4000-8000-0000000000b1"                      # the interactive row's key


def keys(rows) -> list:
    """The keys in the list's order."""
    return [r.key for r in session.order_rows(rows)]                         # as the list draws them


def test_every_group_newest_first_by_the_first_start():
    # Catches: an order by group (a «needs you» row on top whatever its start), or a kind sorted apart.
    rows = [bg("0000000a", 10, state="done"),                                # your turn
            bg("0000000b", 50, state="blocked", status="waiting", waiting_for="permission prompt"),  # needs you
            bg("0000000c", 40, state="working", status="busy"),            # working
            bg("0000000d", 60, state="stopped", status=None, pid=None),    # ended
            interactive(30),                                                 # open in another terminal
            bg("0000000e", 20, state="failed", status=None, pid=None)]     # ended
    assert keys(rows) == ["0000000d", "0000000b", "0000000c", ELSEWHERE, "0000000e", "0000000a"]


def test_the_first_start_seen_wins_over_the_listed_one():
    # Catches: a row placed by the `startedAt` the list gives now instead of the first one seen for it.
    old = dataclasses.replace(bg("0000000a", 900), first_started_at=100)    # restarted: listed newer, first seen old
    rows = [old, bg("0000000b", 500), bg("0000000c", 200)]                   # two rows that started in between
    assert keys(rows) == ["0000000b", "0000000c", "0000000a"]                # the restarted row keeps its place


def test_none_reads_the_listed_start():
    # Catches: a row with no first start recorded (a hand-built row, a first poll) dropped to the end or the top.
    assert keys([bg("0000000a", 300), dataclasses.replace(bg("0000000b", 200), first_started_at=None)]) == \
        ["0000000a", "0000000b"]                                             # `None` reads `started_at`


def test_the_key_breaks_a_tie():
    # Catches: an order that depends on the list's own order when two rows started in the same millisecond.
    assert keys([bg("0000000c", 7), bg("0000000a", 7), bg("0000000b", 7)]) == ["0000000a", "0000000b", "0000000c"]


def test_a_row_whose_state_changes_keeps_its_index():
    # Catches: a row that jumps when it turns orange, or when its question is seen (the person: «Rows never move»).
    calm = bg("0000000a", 300)                                               # your turn, the newest
    stages = [bg("0000000b", 200, state="working", status="busy"),           # working
              bg("0000000b", 200, state="blocked", status="waiting", waiting_for="permission prompt"),  # needs you
              dataclasses.replace(bg("0000000b", 200, state="blocked"), has_prompt=True, seen=True),  # seen
              bg("0000000b", 200, state="done"),                             # your turn
              bg("0000000b", 200, state="stopped", status=None, pid=None)]   # ended
    for stage in stages:                                                     # each state in turn
        assert keys([stage, bg("0000000c", 100), calm]) == ["0000000a", "0000000b", "0000000c"]  # index 1 always


def test_a_row_restarted_with_a_newer_start_keeps_its_place():
    # Catches: a restart or a wake that brings a row to the top (whether Claude Code gives it a new start).
    before = [bg("0000000a", 300), bg("0000000b", 200), bg("0000000c", 100)]  # as first listed
    restarted = dataclasses.replace(bg("0000000c", 999), first_started_at=100)  # listed anew, first seen at 100
    assert keys(before) == keys([before[0], before[1], restarted]) == ["0000000a", "0000000b", "0000000c"]


def test_group_order_is_gone():
    # Catches: the group order kept beside the new rule (a second rule for the same list).
    assert not hasattr(session, "GROUP_ORDER")                               # left the model and the lock
