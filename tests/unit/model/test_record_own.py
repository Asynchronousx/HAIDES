"""`model/record.py` under the own rule: the record holds exactly the app's own conversations
and the keys of own rows with no conversation yet; only own rows are seen. Pure: every expected value is written here.
"""
from dataclasses import replace                                              # a row placed

from ade.model import record                                                 # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.record import HIDDEN, OPEN, Entry, Record                     # the states, an entry, the record
from ade.model.session import Row                                            # what a read gives

T, NOW = 1794508000000, 1_800_000_000.0                                      # a made-up start (ms); the wall clock
FOLDER = "/made-up-config"                                                   # the config folder of the record


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                              # unique per n


def background(short: str, n: "int | None") -> Row:
    """A listed background row of the conversation `n` (None: it names none yet), placed by its own start."""
    entry = {"id": short, "kind": "background", "cwd": "/home/user/project-1", "startedAt": T, "pid": 4242,
             "state": "done", "status": "idle", **({"sessionId": sid(n)} if n is not None else {})}
    return replace(row_from_entry(entry), first_started_at=T)                # placed


def interactive(n: "int | None", pid: int = 5151) -> Row:
    """A listed interactive row of the conversation `n` (None: keyed by its pid)."""
    entry = {"kind": "interactive", "cwd": "/home/user/project-2", "startedAt": T, "pid": pid,
             **({"sessionId": sid(n)} if n is not None else {})}
    return replace(row_from_entry(entry), first_started_at=T)                # placed


def empty() -> Record:
    """A first start's record."""
    return Record(FOLDER, {})                                                # nothing own


def test_a_listed_conversation_with_no_entry_is_not_recorded_unless_claimed():
    # Catches: the old rule (every listed conversation recorded, a plain terminal's included) left in the merge.
    rows = [background("0000000a", 0xA), interactive(0xB)]
    assert record.merge(empty(), rows, NOW, whole=True, first_read=True).entries == {}
    rec = record.merge(empty(), rows, NOW, whole=True, first_read=True, claimed=frozenset({"0000000a"}))
    assert list(rec.entries) == [sid(0xA)] and rec.entries[sid(0xA)].state == OPEN


def test_an_own_conversation_is_refreshed_at_every_read_whatever_its_row_key():
    # Catches: an own session lost when its row's key changes (woken under another short id, brought here).
    rec = record.merge(empty(), [interactive(0xA)], NOW, whole=True, first_read=True,
                       claimed=frozenset({f"sid:{sid(0xA)}"}))
    rec = record.merge(rec, [background("000000b1", 0xA)], NOW + 5, whole=True, first_read=False)
    assert (rec.entries[sid(0xA)].kind, rec.entries[sid(0xA)].id, rec.entries[sid(0xA)].state) == \
        ("background", "000000b1", OPEN)


def test_a_claimed_row_with_no_conversation_is_a_pending_key_until_its_conversation_shows():
    # Catches: the person's own start with an empty prompt missing from the list while it names no conversation, or
    # lost the moment its `sessionId` shows.
    rec = record.merge(empty(), [background("0000000e", None)], NOW, whole=True, first_read=True,
                       claimed=frozenset({"0000000e"}))
    assert (rec.entries, rec.pending) == ({}, frozenset({"0000000e"}))
    rec = record.merge(rec, [background("0000000e", None)], NOW + 1, whole=True, first_read=False)
    assert rec.pending == {"0000000e"}                                       # kept while listed
    rec = record.merge(rec, [background("0000000e", 0xE)], NOW + 2, whole=True, first_read=False)
    assert (list(rec.entries), rec.pending) == ([sid(0xE)], frozenset())     # moved to an entry


def test_a_pending_key_leaves_at_the_first_whole_read_that_no_longer_lists_it():
    # Catches: a row that ended before naming a conversation kept for ever, or dropped by a read that proves nothing.
    rec = replace(empty(), pending=frozenset({"pid:7202", "0000000e"}))
    assert record.merge(rec, [], NOW, whole=False, first_read=False).pending == {"pid:7202", "0000000e"}
    assert record.merge(rec, [interactive(None, pid=7202)], NOW, whole=True, first_read=False).pending == {"pid:7202"}


def test_a_pending_interactive_row_follows_its_pid_when_its_conversation_shows():
    # Catches: an adopted session of a plain terminal (keyed `pid:` until it has a conversation) leaving the list the
    # moment its key becomes `sid:`.
    rec = replace(empty(), pending=frozenset({"pid:7202"}))
    rec = record.merge(rec, [interactive(0xF, pid=7202)], NOW, whole=True, first_read=False)
    assert (list(rec.entries), rec.pending) == ([sid(0xF)], frozenset())


def test_a_whole_read_finishes_a_bring_over_and_one_that_is_not_whole_does_not():
    # Catches: the bring-over's claim of every background row made at every read, or never made after a failed one.
    rec = replace(empty(), bring_over=True)
    assert record.merge(rec, [], NOW, whole=False, first_read=True).bring_over is True
    assert record.merge(rec, [], NOW, whole=True, first_read=True).bring_over is False


def test_only_own_rows_are_seen_a_pending_row_included():
    # Catches: a stranger drawn, counted or notified; an own row with no conversation yet left out.
    entry = Entry(sid(0xA), "0000000a", 4242, "background", None, "mine", "/p", T, NOW, OPEN)
    rec = Record(FOLDER, {sid(0xA): entry}, frozenset({"0000000e"}))
    rows = [background("0000000a", 0xA), background("0000000b", 0xB), background("0000000e", None), interactive(0xC)]
    assert [(r.key, r.label) for r in record.visible_rows(rec, rows)] == [("0000000a", "mine"), ("0000000e", None)]


def test_owns_reads_an_entry_of_any_state_a_pending_key_or_a_drawn_row():
    # Catches: a hidden own row taken for a stranger (`hide` would refuse it, `restore` could not find it).
    hid = Entry(sid(0xA), "0000000a", None, "background", None, None, "/p", T, NOW, HIDDEN, NOW)
    rec = Record(FOLDER, {sid(0xA): hid}, frozenset({"pid:7202"}))
    assert [record.owns(rec, r) for r in (background("0000000a", 0xA), interactive(None, pid=7202),
                                          background("0000000b", 0xB), replace(background("0000000c", 0xC),
                                                                                recorded=True))] == \
        [True, True, False, True]


def test_a_mark_makes_rows_own_at_once_an_entry_or_a_pending_key():
    # Catches: the app's own launch shown only when a later rule happens to claim it.
    rec = record.marked(empty(), [background("0000000a", 0xA), interactive(None, pid=7202)], NOW)
    assert list(rec.entries) == [sid(0xA)] and rec.entries[sid(0xA)].last_listed == NOW
    assert rec.pending == {"pid:7202"}


def test_a_change_of_the_pending_keys_or_of_the_bring_over_is_written_at_once():
    # Catches: an own row with no conversation forgotten by a restart before the next write.
    assert record.due(empty(), replace(empty(), pending=frozenset({"0000000e"})), NOW, NOW + 1) is True
    assert record.due(replace(empty(), bring_over=True), empty(), NOW, NOW + 1) is True


def test_every_change_of_an_entry_keeps_the_pending_keys_and_the_bring_over():
    # Catches: a hide, a label or a prune that drops the own rows with no conversation (they would leave the list).
    entry = Entry(sid(0xA), "0000000a", 4242, "background", None, None, "/p", T, NOW, OPEN)
    rec = Record(FOLDER, {sid(0xA): entry}, frozenset({"0000000e"}), True)
    for changed in (record.hidden(rec, sid(0xA), NOW), record.hidden_by_person(rec, sid(0xA), NOW, True),
                    record.labelled(rec, sid(0xA), "x"), record.put_back(rec, entry),
                    record.forgotten(rec, sid(0xA)), record.kept(rec, NOW, {}, FOLDER),
                    record.restored(record.hidden(rec, sid(0xA), NOW), sid(0xA), True)):
        assert (changed.pending, changed.bring_over) == (frozenset({"0000000e"}), True)
