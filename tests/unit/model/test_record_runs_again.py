"""`model/record.py`: a session the person hid while Claude Code listed it (`held`) comes back when it runs again.
A held background entry is reopened by a whole read that lists it with a process while its last whole read, made
after the hide, listed none; never by its hide's own stop, never for an interactive row; `reopened` names the keys a
merge took out of the hide. Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # an entry changed

from ade.model import record                                                 # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.record import HIDDEN, OPEN, Entry, Record                     # the states, an entry, the record
from ade.model.session import Row                                            # what a read gives

T, HID = 1794508000000, 1_800_000_000.0                                      # a made-up start (ms); the hide's instant
SHORT, SID = "0000000b", "00000000-0000-4000-8000-00000000000b"              # the session's short id and conversation


def held(pid: "int | None", last_listed: float, kind: str = "background") -> Entry:
    """The entry the person hid at `HID` while listed, last listed at `last_listed` with `pid`, labelled."""
    short = SHORT if kind == "background" else None                         # an interactive one has no short id
    return Entry(SID, short, pid, kind, "made-up name", "made-up label", "/home/user/project-1", T, last_listed,
                 HIDDEN, HID, True)                                          # hidden, held


def listed(pid: "int | None", kind: str = "background") -> Row:
    """The session's row as a read lists it, with `pid` (None: stopped), placed by its first start."""
    entry = {"kind": kind, "cwd": "/home/user/project-1", "startedAt": T + 7, "sessionId": SID, "name": "made-up name",
             **({"id": SHORT, "state": "working", "status": "busy"} if kind == "background" else {})}
    row = row_from_entry({**entry, **({"pid": pid} if pid is not None else {})})  # as `Sessions` reads it
    return replace(row, first_started_at=T)                                  # placed by its first start


def merged(entry: Entry, row: Row, now: float = HID + 20, whole: bool = True) -> Record:
    """The record of `entry` after one read that lists `row`."""
    return record.merge(Record("/made-up-config", {SID: entry}), [row], now, whole, False)  # not the first read


def test_a_held_entry_listed_stopped_after_the_hide_then_running_is_open_again_with_its_label():
    # Catches: a session the person hid kept hidden after it was resumed (from the agent view, another terminal).
    before = Record("/made-up-config", {SID: held(None, HID + 10)})          # listed stopped after the hide
    after = record.merge(before, [listed(4343)], HID + 20, True, False)      # listed running
    e = after.entries[SID]                                                   # its entry now
    assert (e.state, e.held, e.hidden_at, e.pid, e.label, e.first_started_at) == (OPEN, False, None, 4343,
                                                                                   "made-up label", T)
    assert record.reopened(before, after) == {SHORT}                         # its key, shown on its own


def test_the_hides_own_reads_never_reopen_it():
    # Catches: the hide bringing its own row back: the stop's read lists the old process (the mark comes first), or a
    # read at the hide's own instant lists none and the next one a process.
    for entry in (held(4242, HID - 30), held(4242, HID + 10), held(None, HID)):  # old process; at the hide's instant
        after = merged(entry, listed(4242))                                  # listed with a process
        assert (after.entries[SID].state, after.entries[SID].held) == (HIDDEN, True), entry
        assert record.reopened(Record("/made-up-config", {SID: entry}), after) == frozenset()


def test_a_stopped_entry_whose_last_whole_read_came_before_the_hide_stays_hidden():
    # Catches: a process a partial read listed before the hide (the record unchanged by it) taken for a resume.
    after = merged(held(None, HID - 30), listed(5000))                       # last whole read: before the hide
    assert (after.entries[SID].state, after.entries[SID].pid) == (HIDDEN, 5000)  # refreshed, still hidden


def test_a_held_entry_listed_stopped_again_or_interactive_stays_hidden():
    # Catches: a stopped session shown again by a read that lists it stopped, or another terminal's session (always
    # listed with a process) shown again at once.
    stopped = merged(held(None, HID + 10), listed(None))                     # still stopped
    other = merged(held(5151, HID + 10, "interactive"), listed(5252, "interactive"))  # another terminal's
    assert [r.entries[SID].state for r in (stopped, other)] == [HIDDEN, HIDDEN]


def test_a_read_that_is_not_whole_reopens_nothing():
    # Catches: a held session shown again by a read that failed or dropped a misshapen entry (it proves nothing).
    entry = held(None, HID + 10)                                             # listed stopped after the hide
    assert merged(entry, listed(4343), whole=False).entries[SID] == entry    # unchanged
