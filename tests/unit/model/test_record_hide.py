"""`model/record.py`: the person's hide, which
keeps an entry hidden while Claude Code lists it; the restore, the forget, the take back of a hide whose stop failed;
the row the selection goes to; the hidden entries, last hidden first; the rows drawn, hidden ones out and labels on.
Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # a row or an entry, changed

import pytest                                                                # a refusal

from ade.model import record                                                 # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # the states, an entry, the record
from ade.model.session import Row                                            # what a read gives

T, NOW = 1794508000000, 1_800_000_000.0                                      # a made-up start (ms); the wall clock
DAY = 24 * 3600                                                              # seconds
FOLDER = "/made-up-config"                                                   # the config folder the record is under


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                              # unique per n


def background(short: str, n: int, pid: "int | None" = 4242, state: str = "working", name: str = "") -> Row:
    """A listed background row of the conversation `n`."""
    entry = {"id": short, "kind": "background", "cwd": "/home/user/project-1", "startedAt": T + n, "pid": pid,
             "sessionId": sid(n), "name": name or f"made-up {short}", "state": state, "status": "idle"}
    return row_from_entry({k: v for k, v in entry.items() if v is not None})  # as `Sessions` reads it


def listed(*rows: Row) -> Record:
    """The record after a first whole read of `rows`."""
    return record.merge(Record(FOLDER, {}), rows, NOW, whole=True, first_read=True,
                        claimed=frozenset(r.key for r in rows))           # every row own (B), open


def test_a_label_is_kept_by_a_merge_of_the_same_conversation_under_another_key():
    # Catches: a label lost at a read, even at a read that lists its
    # conversation under another key (a wake of an interactive row lists it as a background row).
    rec = listed(background("0000000a", 0xA))                                # open
    rec = Record(FOLDER, {sid(0xA): replace(rec.entries[sid(0xA)], label="my parser")})  # labelled
    woken = background("0000000f", 0xA)                                      # the same conversation, another key
    after = record.merge(rec, [woken], NOW + 5, whole=True, first_read=False)
    assert after.entries[sid(0xA)].label == "my parser" and after.entries[sid(0xA)].id == "0000000f"


def test_an_entry_the_person_hid_stays_hidden_while_listed_its_fields_refreshed():
    # Catches: a stopped background session hidden by `d` reopened by the next read, since Claude Code
    # still lists it (`done`, no pid); or its listed fields frozen at the hide.
    rec = record.hidden_by_person(listed(background("0000000a", 0xA)), sid(0xA), NOW, listed=True)
    once = record.merge(rec, [background("0000000a", 0xA, pid=None, state="done")], NOW + 2, True, False)
    twice = record.merge(once, [background("0000000a", 0xA, pid=None, state="done", name="renamed")], NOW + 4,
                         True, False)
    e = twice.entries[sid(0xA)]
    assert (e.state, e.held, e.hidden_at, e.pid, e.name, e.last_listed) == (HIDDEN, True, NOW, None, "renamed", NOW + 4)


def test_an_entry_hidden_because_it_left_the_list_reopens_when_listed_again():
    # Catches: an `/exit` or a closed terminal kept hidden for good once resumed in a terminal (today's rule kept).
    rec = record.merge(listed(background("0000000a", 0xA)), [], NOW + 2, True, False)  # left the list: hidden
    back = record.merge(rec, [background("0000000a", 0xA)], NOW + 4, True, False)  # listed again
    assert rec.entries[sid(0xA)].state == HIDDEN and back.entries[sid(0xA)].state == OPEN


def test_a_hidden_entry_still_listed_stays_past_thirty_days_and_leaves_thirty_days_after_once_unlisted():
    # Catches: a listed hidden entry pruned after 30 days, then recorded anew as open (back in the list).
    rec = record.hidden_by_person(listed(background("0000000a", 0xA)), sid(0xA), NOW, listed=True)
    later = NOW + 31 * DAY                                                   # thirty-one days on
    still = record.merge(rec, [background("0000000a", 0xA, pid=None, state="done")], later, True, False)
    kept = record.kept(still, later, {}, FOLDER)                             # listed: kept
    gone = record.merge(kept, [], later + 1, True, False)                    # no longer listed
    assert sid(0xA) in kept.entries and gone.entries[sid(0xA)].held is False  # from now on as any hidden entry
    assert sid(0xA) not in record.kept(gone, later + 2, {}, FOLDER).entries  # hidden 31 days ago: dropped


def test_the_hide_of_an_unlisted_entry_is_not_held_and_a_take_back_restores_the_entry_as_it_was():
    # Catches: an asleep row hidden as if listed (held for ever); a failed stop that leaves the entry hidden.
    rec = record.merge(listed(background("0000000a", 0xA)), [], NOW + 1, True, True)  # lost: asleep
    hid = record.hidden_by_person(rec, sid(0xA), NOW + 2, listed=False)
    assert (hid.entries[sid(0xA)].state, hid.entries[sid(0xA)].held) == (HIDDEN, False)
    assert record.put_back(hid, rec.entries[sid(0xA)]) == rec                 # exactly as before the hide
    assert record.hidden_by_person(rec, sid(0xF), NOW, listed=False) == rec  # no entry: unchanged


def test_a_restore_puts_an_unlisted_entry_lost_and_a_listed_one_open_and_refuses_an_unknown_id():
    # Catches: a restored unlisted entry written open (hidden again at the next read) instead of lost
    # (drawn asleep); a listed one left hidden; an id that names no hidden entry taken as a success.
    rec = record.hidden_by_person(listed(background("0000000a", 0xA)), sid(0xA), NOW, listed=True)
    lost, opened = record.restored(rec, sid(0xA), listed=False), record.restored(rec, sid(0xA), listed=True)
    assert (lost.entries[sid(0xA)].state, lost.entries[sid(0xA)].hidden_at, lost.entries[sid(0xA)].held) == (
        LOST, None, False)
    assert (opened.entries[sid(0xA)].state, opened.entries[sid(0xA)].held) == (OPEN, False)
    with pytest.raises(LookupError, match="no hidden session has the id 00000000-0000-4000-8000-0000000000ff"):
        record.restored(rec, sid(0xFF), listed=False)
    with pytest.raises(LookupError):                                         # open: not hidden
        record.restored(listed(background("0000000b", 0xB)), sid(0xB), listed=True)


def test_forgotten_drops_the_entry_and_nothing_else():
    # Catches: a forget that keeps the entry (the history lists it again), or that drops another one.
    rec = record.hidden_by_person(listed(background("0000000a", 0xA), background("0000000b", 0xB)), sid(0xA), NOW,
                                  listed=False)
    assert set(record.forgotten(rec, sid(0xA)).entries) == {sid(0xB)} and record.forgotten(rec, sid(0xF)) == rec


@pytest.mark.parametrize("before, after, key, expected", [
    (["a", "b", "c"], ["a", "c"], "b", "c"),                                 # the row under it
    (["a", "b", "c"], ["a", "b"], "c", "b"),                                 # the last row: the one above
    (["a", "b", "c"], ["c"], "b", "c"),                                      # the one under, the one above gone
    (["a", "b"], ["a"], "b", "a"), (["b"], [], "b", None), (["a"], ["a"], "z", None)])
def test_the_selection_goes_to_the_row_under_the_hidden_one_or_the_one_above(before, after, key, expected):
    # Catches: a selection left on a row that is no longer drawn, or moved to the top of the list.
    assert record.next_selected(before, after, key) == expected


def test_the_hidden_entries_last_hidden_first_and_the_drawn_rows_without_them_with_their_labels():
    # Catches: a hidden row drawn, counted or notified; a label not on its row; the history in another order.
    a, b, c = background("0000000a", 0xA), background("0000000b", 0xB), background("0000000c", 0xC)
    rec = record.hidden_by_person(listed(a, b, c), sid(0xA), NOW + 1, listed=True)
    rec = record.hidden_by_person(rec, sid(0xC), NOW + 2, listed=True)
    rec = Record(FOLDER, {**rec.entries, sid(0xB): replace(rec.entries[sid(0xB)], label="mine")},
                 frozenset({"pid:1"}))                                       # the pid row own by its key (B)
    assert [e.session_id for e in record.hidden_entries(rec)] == [sid(0xC), sid(0xA)]  # the last hidden first
    shown = record.visible_rows(rec, [a, b, c, replace(a, key="pid:1", session_id=None)])
    assert [(r.key, r.label) for r in shown] == [("0000000b", "mine"), ("pid:1", None)]
    assert record.as_row(replace(rec.entries[sid(0xB)], state=LOST)).label == "mine"  # a drawn row's label too


def test_an_entry_without_the_held_field_reads_as_not_held():
    # Catches: an `Entry` built with ten fields (no `held`) refused, or held by default.
    e = Entry(sid(1), "0000000a", None, "background", None, None, "/home/user/p", 1, NOW, HIDDEN, NOW)
    assert e.held is False
