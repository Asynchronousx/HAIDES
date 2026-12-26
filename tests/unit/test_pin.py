"""The pins of the session list (`model/pin`, `model/record`'s pin): the order with none, one and several pins, the
rows that are not pinned left exactly in `order_rows`' order, a pin that names no row; the toggle; the refusal of a row
with no conversation. The pin in the record: carried by every read as the label is, ended on each path to hidden,
given back whole by a take back, never brought back by a restore. Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # an entry, changed

import pytest                                                                # cases

from ade.model import record                                                 # the record's rules
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.pin import next_pin, pinned_first, refusal                   # under test
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # the record
from ade.model.session import Row, order_rows                                # what a read gives; the order

T, NOW = 1794508000000, 1_800_000_000.0                                      # a made-up start (ms); the wall clock


def background(n: int) -> Row:
    """A listed background row, started `n` ms after T (a larger n: newer)."""
    return row_from_entry({"id": f"{n:08x}", "kind": "background", "cwd": "/home/user/project-1", "startedAt": T + n,
                           "sessionId": f"00000000-0000-4000-8000-{n:012x}", "name": f"made-up {n}",
                           "state": "done"})                                 # one made-up session


def sid(n: int) -> str:
    """The conversation of `background(n)`."""
    return f"00000000-0000-4000-8000-{n:012x}"                               # as built above


ROWS = order_rows([background(n) for n in (1, 2, 3, 4, 5, 6)])               # newest first: 6, 5, 4, 3, 2, 1
PID = row_from_entry({"kind": "interactive", "cwd": "/home/user/p", "startedAt": T, "pid": 5151})  # `pid:5151`


def keys(rows) -> list[str]:
    """The rows' keys, in order."""
    return [row.key for row in rows]                                         # as drawn


def test_no_pin_leaves_order_rows_untouched():
    # Catches: a pin rule that moves a row when nothing is pinned.
    assert pinned_first(ROWS, {}) == ROWS


def test_one_pin_stands_first_and_the_others_keep_their_order():
    # Catches: a pinned row left at its place, or the rows not pinned reordered around it.
    assert keys(pinned_first(ROWS, {sid(2): NOW})) == ["00000002", "00000006", "00000005", "00000004", "00000003",
                                                       "00000001"]


def test_several_pins_the_last_pinned_first_then_the_rest_in_order():
    # Catches: the pinned ordered by start (not by their pin), the first pinned on top, the rest moved.
    pins = {sid(1): NOW, sid(4): NOW + 5, sid(3): NOW + 2}                   # 4 pinned last, then 3, then 1
    assert keys(pinned_first(ROWS, pins)) == ["00000004", "00000003", "00000001", "00000006", "00000005", "00000002"]


def test_two_pins_of_the_same_instant_go_by_key():
    # Catches: an order that depends on the map's order when two pins tie.
    pins = {sid(5): NOW, sid(2): NOW}                                        # the same instant
    assert keys(pinned_first(ROWS, pins))[:2] == ["00000002", "00000005"]


def test_a_pin_naming_no_drawn_row_changes_nothing():
    # Catches: a pin of a conversation not drawn (asleep elsewhere, hidden, gone) that moves or adds a row.
    assert pinned_first(ROWS, {sid(99): NOW}) == ROWS


def test_a_row_with_no_conversation_is_never_pinned_and_is_refused_in_words():
    # Catches: a `pid:` row pinned by a pin of None, or pinned in silence.
    assert keys(pinned_first((PID, *ROWS), {sid(1): NOW}))[:2] == ["00000001", "pid:5151"]
    assert refusal(PID) == ("pin: pid:5151 names no conversation (a row known by its process only): nothing was "
                            "pinned")
    assert refusal(ROWS[0]) is None


@pytest.mark.parametrize("now, wanted, after", [(False, None, True), (True, None, False), (False, True, True),
                                                (True, True, True), (True, False, False), (False, False, False)])
def test_the_next_pin_is_the_one_asked_or_else_the_other_way(now, wanted, after):
    # Catches: a second press that pins again, or a `pinned` given that toggles.
    assert next_pin(now, wanted) is after


def entry(n: int, state: str = OPEN, pinned_at: float | None = None) -> Entry:
    """The entry of `background(n)`, in `state`."""
    return Entry(sid(n), f"{n:08x}", 4242, "background", f"made-up {n}", None, "/home/user/project-1", T + n, NOW,
                 state, NOW if state == HIDDEN else None, pinned_at=pinned_at)


def test_a_pin_survives_two_whole_reads_and_a_restart_asleep():
    # Catches: the pin dropped by the entry rebuilt at every read (`_recorded`), or by the lost state of a restart.
    rec = record.pinned(Record("/c", {sid(1): entry(1)}), sid(1), NOW)       # pinned
    for _ in range(2):                                                       # two reads that list it
        rec = record.merge(rec, [replace(background(1), first_started_at=T + 1)], NOW + 1, True, False)
    assert rec.entries[sid(1)].pinned_at == NOW and record.pins(rec) == {sid(1): NOW}
    asleep = record.merge(rec, [], NOW + 2, True, True)                      # the first read after a start lists none
    assert asleep.entries[sid(1)].state == LOST and record.pins(asleep) == {sid(1): NOW}


def test_each_path_to_hidden_ends_the_pin():
    # Catches: a hidden entry that keeps its pin, so that the history's restore brings it back pinned.
    rec = record.pinned(Record("/c", {sid(1): entry(1)}), sid(1), NOW)       # pinned, open
    ended = record.merge(rec, [], NOW + 1, True, False)                      # left the list while watched
    deleted = record.hidden(rec, sid(1), NOW + 1)                            # an accepted delete
    by_hand = record.hidden_by_person(rec, sid(1), NOW + 1, listed=True)     # the person's hide
    for out in (ended, deleted, by_hand):                                    # each path
        assert out.entries[sid(1)].state == HIDDEN and out.entries[sid(1)].pinned_at is None
        assert record.pins(out) == {}                                        # nothing drawn pinned
        assert record.restored(out, sid(1), listed=True).entries[sid(1)].pinned_at is None  # back, not pinned


def test_a_take_back_gives_the_pin_back_with_the_whole_entry():
    # Catches: a hide whose stop failed that leaves the row unpinned.
    before = entry(1, pinned_at=NOW)                                         # pinned
    hid = record.hidden_by_person(Record("/c", {sid(1): before}), sid(1), NOW + 1, listed=True)
    assert record.put_back(hid, before).entries[sid(1)] == before            # exactly as it was


def test_a_pin_is_set_cleared_and_never_put_on_a_hidden_entry_or_none():
    # Catches: a pin on another entry, a cleared pin left behind, a hidden entry pinned (restored pinned later).
    rec = Record("/c", {sid(1): entry(1), sid(2): entry(2, HIDDEN)})          # one open, one hidden
    on = record.pinned(rec, sid(1), NOW)                                     # pinned
    assert on.entries[sid(1)].pinned_at == NOW and on.entries[sid(2)] == rec.entries[sid(2)]
    assert record.pinned(on, sid(1), None).entries[sid(1)].pinned_at is None  # unpinned
    assert record.pinned(rec, sid(2), NOW) == rec and record.pinned(rec, sid(9), NOW) == rec  # hidden; none
    assert record.pins(Record("/c", {sid(2): entry(2, HIDDEN, NOW)})) == {}  # a hidden pin is never drawn


def test_a_pin_counts_as_a_change_to_write_at_once():
    # Catches: a pin kept only in memory until «last listed» is due ten minutes later (lost at a crash).
    rec = Record("/c", {sid(1): entry(1)})                                   # as written
    assert record.due(rec, record.pinned(rec, sid(1), NOW), NOW, NOW + 1) is True
