"""`model/record.py` («Like an IDE»): which sessions the app records, which state each
entry takes at a read of the list (open, lost, hidden), which lost entries are drawn, which are kept, and when the
record is due to be written. Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # a row or an entry, changed

import pytest                                                                # cases

from ade.model import carry, own, record                                     # a move; the claim policy; under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # the states, an entry, the record
from ade.model.session import Row                                            # what a read gives

T, NOW = 1794508000000, 1_800_000_000.0                                      # a made-up start (ms); the wall clock
FOLDER = "/made-up-config"                                                   # the config folder the record is under


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                              # unique per n


def background(short: str, n: int, pid: "int | None" = 4242, first: "int | None" = None) -> Row:
    """A listed background row of the conversation `n`, placed by `first` (None: its own start)."""
    entry = {"id": short, "kind": "background", "cwd": "/home/user/project-1", "startedAt": T + n, "pid": pid,
             "sessionId": sid(n), "name": f"made-up {short}", "state": "done", "status": "idle"}
    row = row_from_entry({k: v for k, v in entry.items() if v is not None})  # as `Sessions` reads it
    return replace(row, first_started_at=first)                              # placed


def interactive(n: int, pid: int = 5151, session: bool = True) -> Row:
    """A listed interactive row of the conversation `n` (with no `sessionId`, keyed by its pid)."""
    entry = {"kind": "interactive", "cwd": "/home/user/project-2", "startedAt": T + n, "pid": pid}
    return row_from_entry({**entry, **({"sessionId": sid(n)} if session else {})})  # as `Sessions` reads it


def empty() -> Record:
    """A first start's record."""
    return Record(FOLDER, {})                                                # nothing recorded


def keys(rows) -> frozenset:
    """The rows' keys: every one claimed as the app's own (only own rows are recorded)."""
    return frozenset(row.key for row in rows)                                # all of them


def states(rec: Record) -> dict:
    """Each conversation's state, by its id."""
    return {k: e.state for k, e in rec.entries.items()}                      # read back


def test_what_a_program_calls_a_session_is_in_no_entry():
    # Catches: a conversation's subject on the disk, in its program's words, at the first read or at a later one.
    named = replace(background("0000000a", 0xA), said_name=True)             # shown by a name its program told
    first = record.merge(empty(), [named], NOW, whole=True, first_read=True, claimed=keys([named]))
    later = record.merge(first, [named], NOW + 5, whole=True, first_read=False, claimed=keys([named]))
    assert [rec.entries[sid(0xA)].name for rec in (first, later)] == [None, None]


def test_a_source_that_lists_every_session_leaves_none_asleep():
    # Catches: a row that nothing can open, drawn asleep or kept in the history for ever.
    rows = [background("0000000a", 0xA), background("0000000b", 0xB)]
    rec = record.merge(empty(), rows, NOW, whole=True, first_read=True, claimed=keys(rows))
    left = record.only_listed(rec, rows[1:])                                 # the first is not there any more
    assert set(left.entries) == {sid(0xB)} and left.entries[sid(0xB)] == rec.entries[sid(0xB)]
    assert record.only_listed(rec, rows) == rec                              # nothing else changes


def test_a_listed_row_is_recorded_open_with_what_it_lists_and_a_pid_row_is_not():
    # Catches: a session that is not recorded (it cannot come back), one recorded with the start it was not placed by
    # (it would move at the next start), or a row keyed by its pid recorded (it names no conversation to resume).
    rows = [background("0000000a", 0xA, first=T - 5), interactive(0xB), interactive(0xC, pid=5252, session=False)]
    rec = record.merge(empty(), rows, NOW, whole=True, first_read=True, claimed=keys(rows))  # own (B)
    assert rec.pending == {"pid:5252"}                                       # held by its key, not an entry (B)
    assert rec.entries == {
        sid(0xA): Entry(session_id=sid(0xA), id="0000000a", pid=4242, kind="background", name="made-up 0000000a",
                        label=None, cwd="/home/user/project-1", first_started_at=T - 5, last_listed=NOW, state=OPEN,
                        hidden_at=None),
        sid(0xB): Entry(session_id=sid(0xB), id=None, pid=5151, kind="interactive", name=None, label=None,
                        cwd="/home/user/project-2", first_started_at=T + 0xB, last_listed=NOW, state=OPEN,
                        hidden_at=None)}
    assert rec.folder == FOLDER                                              # the folder it is written under, kept


def test_an_open_entry_seen_leaving_between_two_whole_reads_is_hidden_at_once():
    # Catches: a session closed while the app watched (an /exit, a closed terminal) drawn asleep for good.
    rows = [background("0000000a", 0xA), interactive(0xB)]                   # own (B)
    rec = record.merge(empty(), rows, NOW, whole=True, first_read=True, claimed=keys(rows))
    rec = record.merge(rec, [background("0000000a", 0xA)], NOW + 5, whole=True, first_read=False)
    assert states(rec) == {sid(0xA): OPEN, sid(0xB): HIDDEN} and rec.entries[sid(0xB)].hidden_at == NOW + 5


def test_an_open_entry_not_listed_at_the_first_whole_read_is_lost():
    # Catches: what was open when the app or the machine stopped never coming back, or coming back hidden.
    rows = [background("0000000a", 0xA), interactive(0xB)]                   # own (B)
    kept = record.merge(empty(), rows, NOW, whole=True, first_read=True, claimed=keys(rows))
    rec = record.merge(kept, [background("0000000a", 0xA)], NOW + 60, whole=True, first_read=True)  # a new start
    assert states(rec) == {sid(0xA): OPEN, sid(0xB): LOST} and rec.entries[sid(0xB)].hidden_at is None
    assert rec.entries[sid(0xB)].last_listed == NOW                          # when it was listed, as it was


def test_a_lost_entry_listed_again_is_open_and_a_hidden_one_stays_hidden_while_not_listed():
    # Catches: a woken session still drawn asleep beside its listed row; a hidden entry brought back by a new start.
    lost = Record(FOLDER, {sid(0xB): Entry(sid(0xB), None, None, "interactive", None, None, "/home/user/project-2",
                                           T, NOW - 99, LOST, None),
                           sid(0xC): Entry(sid(0xC), "0000000c", None, "background", None, None, "/home/user/p",
                                           T, NOW - 99, HIDDEN, NOW - 50)})
    rec = record.merge(lost, [interactive(0xB)], NOW, whole=True, first_read=True)
    assert states(rec) == {sid(0xB): OPEN, sid(0xC): HIDDEN}


def test_a_read_that_is_not_whole_changes_nothing():
    # Catches: a running session whose entry did not parse taken for one that ended (hidden, or drawn asleep).
    rows = [background("0000000a", 0xA), interactive(0xB)]                   # own (B)
    rec = record.merge(empty(), rows, NOW, whole=True, first_read=True, claimed=keys(rows))
    assert record.merge(rec, [background("0000000a", 0xA)], NOW + 5, whole=False, first_read=False) == rec
    assert record.merge(rec, [], NOW + 5, whole=False, first_read=True) == rec  # a failed first read


def test_a_conversation_listed_twice_is_recorded_as_its_background_row():
    # Catches: a brought session (its interactive row still listed beside the background one) recorded as the
    # interactive row, whose key will not be listed once the bring ends.
    rows = [interactive(0xA), replace(background("000000b1", 0xA), first_started_at=None)]
    rec = record.merge(empty(), rows, NOW, whole=True, first_read=True, claimed=keys(rows[:1]))  # own (B)
    assert (rec.entries[sid(0xA)].kind, rec.entries[sid(0xA)].id) == ("background", "000000b1")


def test_an_interactive_clear_hides_the_old_conversation():
    # Catches: every `/clear` in a plain terminal leaving one more asleep row (the same pid, a new conversation).
    rec = record.merge(empty(), [interactive(0xA)], NOW, whole=True, first_read=True, claimed=keys([interactive(0xA)]))
    same = own.claimed(rec, [interactive(0xA2)], (), 0.0)                    # the same row's new conversation (B)
    rec = record.merge(rec, [interactive(0xA2)], NOW + 5, whole=True, first_read=False, claimed=same)  # pid 5151
    assert states(rec) == {sid(0xA): HIDDEN, sid(0xA2): OPEN}


def test_a_background_clear_hides_the_old_conversation():
    # Catches: a background `/clear` (the same short id, a new conversation) leaving the old one drawn under that id.
    rec = record.merge(empty(), [background("0000000a", 0xA)], NOW, whole=True, first_read=True,
                       claimed=frozenset({"0000000a"}))                      # own (B)
    cleared = replace(background("0000000a", 0xA2), key="0000000a", id="0000000a")  # the same short id
    same = own.claimed(rec, [cleared], (), 0.0)                              # the same row's new conversation (B)
    rec = record.merge(rec, [cleared], NOW + 5, whole=True, first_read=False, claimed=same)
    assert states(rec) == {sid(0xA): HIDDEN, sid(0xA2): OPEN}


def lost_record() -> Record:
    """Two lost entries (a background one and an interactive one), an open one and a hidden one."""
    return Record(FOLDER, {
        sid(0xA): Entry(sid(0xA), "0000000a", None, "background", "made-up a", None, "/home/user/project-1", T + 1,
                        NOW - 9, LOST, None),
        sid(0xB): Entry(sid(0xB), None, None, "interactive", None, None, "/home/user/project-2", T + 2, NOW - 9, LOST,
                        None),
        sid(0xC): Entry(sid(0xC), "0000000c", 4242, "background", None, None, "/home/user/p", T + 3, NOW, OPEN, None),
        sid(0xD): Entry(sid(0xD), "0000000d", None, "background", None, None, "/home/user/p", T + 4, NOW - 9, HIDDEN,
                        NOW - 5)})


def test_only_lost_entries_are_drawn_whose_conversation_and_key_no_listed_row_has():
    # Catches: an open or hidden entry drawn; a woken session drawn asleep beside its listed row (its conversation
    # listed under another key, or as a row of the other kind); a recorded row sharing a key with a listed row
    # (two rows, one key: the page, `find_row` and the selection would mix them up).
    rec = lost_record()
    assert [e.session_id for e in record.drawn(rec, [background("0000000c", 0xC)])] == [sid(0xA), sid(0xB)]
    assert [e.session_id for e in record.drawn(rec, [background("000000f1", 0xB)])] == [sid(0xA)]  # B woken
    assert [e.session_id for e in record.drawn(rec, [interactive(0xA)])] == [sid(0xB)]  # A open in a terminal
    other = replace(background("0000000a", 0x1A), key="0000000a", id="0000000a")  # its short id, another conversation
    assert [e.session_id for e in record.drawn(rec, [other])] == [sid(0xB)]


def test_a_drawn_entry_is_a_recorded_row_that_runs_nothing():
    # Catches: a recorded row with a process, a state, a raw entry or the wrong key (it would be attached, judged,
    # or resumed under another id).
    rec = lost_record()
    rows = [record.as_row(rec.entries[sid(0xA)]), record.as_row(rec.entries[sid(0xB)])]
    assert rows == [
        Row(key="0000000a", kind="background", cwd="/home/user/project-1", started_at=T + 1, id="0000000a",
            session_id=sid(0xA), name="made-up a", pid=None, state=None, status=None, waiting_for=None, raw={},
            first_started_at=T + 1, recorded=True),
        Row(key=f"sid:{sid(0xB)}", kind="background", cwd="/home/user/project-2", started_at=T + 2, id=None,
            session_id=sid(0xB), name=None, pid=None, state=None, status=None, waiting_for=None, raw={},
            first_started_at=T + 2, recorded=True)]


def test_the_first_start_is_found_by_the_key_first_then_by_the_conversation():
    # Catches: a row that moves at a new start of the app (its first start forgotten), or a row given another
    # conversation's start when its own key names an entry.
    rec = lost_record()
    assert record.first_start(rec, "0000000a", sid(0x99)) == T + 1           # by its key
    assert record.first_start(rec, "000000f1", sid(0xB)) == T + 2            # by its conversation
    assert record.first_start(rec, "000000f1", sid(0x99)) is None            # neither


def test_a_hidden_entry_leaves_thirty_days_after_it_was_hidden():
    # Catches: a record that grows for ever, or a hidden entry dropped before the history could show it.
    rec = lost_record()
    day = 24 * 3600                                                          # seconds
    kept = record.kept(rec, NOW - 5 + 30 * day - 1, {}, FOLDER)              # a second before
    gone = record.kept(rec, NOW - 5 + 30 * day, {}, FOLDER)                  # at thirty days
    assert sid(0xD) in kept.entries and sid(0xD) not in gone.entries and len(gone.entries) == 3


@pytest.mark.parametrize("folder, found, left", [
    (FOLDER, {sid(0xC): True, sid(0xA): False, sid(0xB): True}, [sid(0xB), sid(0xC), sid(0xD)]),  # vouched: pruned
    ("/another-config", {sid(0xC): True, sid(0xA): False, sid(0xB): True}, [sid(0xA), sid(0xB), sid(0xC), sid(0xD)]),
    (FOLDER, {sid(0xC): False, sid(0xA): False, sid(0xB): False}, [sid(0xA), sid(0xB), sid(0xC), sid(0xD)]),
    (FOLDER, {sid(0xA): False}, [sid(0xA), sid(0xB), sid(0xC), sid(0xD)]),   # no listed session checked
], ids=["vouched", "another-folder", "blind", "unchecked"])
def test_a_gone_file_prunes_only_when_the_check_vouches_for_its_folder(folder, found, left):
    # Catches: every entry dropped for good by a check that looked in another config folder, or in one where not
    # even a listed session's file is found (a wrong `CLAUDE_CONFIG_DIR`).
    assert sorted(record.kept(lost_record(), NOW, found, folder).entries) == left


def written() -> Record:
    """A record as last written: one open entry."""
    return Record(FOLDER, {sid(0xA): Entry(sid(0xA), "0000000a", 4242, "background", "made-up a", None,
                                           "/home/user/project-1", T, NOW, OPEN, None)})


@pytest.mark.parametrize("change", [
    dict(id="0000000b"), dict(pid=None), dict(kind="interactive"), dict(name="renamed"), dict(label="mine"),
    dict(cwd="/home/user/p"), dict(first_started_at=T - 1), dict(state=HIDDEN), dict(hidden_at=NOW)])
def test_a_field_other_than_last_listed_is_due_at_once(change):
    # Catches: a change of state or of a name left unwritten until the next ten minutes (lost at a crash).
    old = written()                                                          # as on disk
    new = Record(FOLDER, {sid(0xA): replace(old.entries[sid(0xA)], **change)})
    assert record.due(old, new, NOW, NOW + 1) is True


def test_an_entry_added_or_removed_is_due_at_once_and_last_listed_alone_every_ten_minutes():
    # Catches: the record written at every poll (the disk woken every second), or never once only «last listed»
    # moves (an entry's age wrong after a crash by more than ten minutes).
    old = written()                                                          # as on disk
    added = Record(FOLDER, {**old.entries, sid(0xB): replace(old.entries[sid(0xA)], session_id=sid(0xB))})
    listed = Record(FOLDER, {sid(0xA): replace(old.entries[sid(0xA)], last_listed=NOW + 30)})
    assert record.due(old, added, NOW, NOW + 1) and record.due(old, Record(FOLDER, {}), NOW, NOW + 1)
    assert record.due(old, old, NOW, NOW + 3600) is False                    # nothing changed
    assert record.due(old, listed, NOW, NOW + 599) is False                  # under ten minutes
    assert record.due(old, listed, NOW, NOW + 600) is True                   # at ten minutes
    assert record.due(old, listed, None, NOW + 1) is True                    # never written by this run


def test_an_accepted_delete_hides_its_entry():
    # Catches: a session deleted in the app coming back asleep at the next start (`claude rm` keeps the file).
    rec = record.hidden(written(), sid(0xA), NOW + 3)
    assert states(rec) == {sid(0xA): HIDDEN} and rec.entries[sid(0xA)].hidden_at == NOW + 3
    assert record.hidden(rec, sid(0xA), NOW + 9) == rec                      # hidden once: its instant kept
    assert record.hidden(rec, sid(0x99), NOW + 9) == rec                     # an unknown conversation: nothing


def test_the_stamp_of_a_record_set_aside_is_the_utc_instant():
    # Catches: a stamp read from a clock of its own (only `adapters/clock` reads one) or one that a name cannot hold.
    assert record.stamp(1_800_000_000.75) == "20270115T080000Z"


def moved_in_without_a_prompt() -> Record:
    """A record with one own session that came from another account and got no prompt since."""
    rec = record.merge(empty(), [background("0000000a", 0xA)], NOW, whole=True, first_read=True,
                       claimed=frozenset({"0000000a"}))
    entry = replace(rec.entries[sid(0xA)], origin=record.Origin("b0", "/made-up/first.jsonl"))
    return replace(rec, entries={sid(0xA): entry})


def test_one_that_came_and_has_no_file_yet_is_kept_and_what_it_came_with_too():
    # Catches: an entry taken for a conversation that is gone, because its CLI writes its file at the first prompt.
    other = background("0000000b", 0xB)                                      # one whose file the same look finds
    rec = record.merge(moved_in_without_a_prompt(), [other], NOW + 5, whole=True, first_read=True,
                       claimed=frozenset({"0000000b"}))                      # after a restart
    files = {sid(0xA): False, sid(0xB): True}
    kept = record.kept(rec, NOW + 9, files, FOLDER)
    assert kept.entries[sid(0xA)].origin == record.Origin("b0", "/made-up/first.jsonl")
    gone = record.kept(carry.sent_in(rec, sid(0xA)), NOW + 9, files, FOLDER)  # as any other from its first prompt
    assert sid(0xA) not in gone.entries


def test_one_that_came_says_nothing_while_it_waits_for_its_next_prompt():
    # Catches: «waiting for your first prompt» on a conversation that has prompts.
    waits = replace(background("0000000a", 0xA), state="blocked", waiting_for=None, has_prompt=False)
    [row] = record.visible_rows(moved_in_without_a_prompt(), [waits])
    assert row.state == "done"
    [other] = record.visible_rows(carry.sent_in(moved_in_without_a_prompt(), sid(0xA)), [waits])
    assert other.state == "blocked"                                          # a new one of the person's says it still
