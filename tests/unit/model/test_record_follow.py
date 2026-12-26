"""`model/record.py`: the name and the pin follow the row («A `/clear` or a `/branch` keeps the row, so it keeps what
the person gave the row»). At a whole read that gives an own row a new conversation (`continued`, the rows
`model.own.same_row` claims), the new conversation's entry takes the entry left's label, copied, and its pin, moved;
the entry left goes to the history as before. Pure: every expected value is written out here.
"""
from ade.model import own, record                                            # the claim policy; under test
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # the states, an entry, the record
from tests.unit.model.test_record import FOLDER, NOW, T, background, interactive, sid  # rows as a read gives them

LABEL, PIN = "my parser", NOW - 30                                           # what the person gave the row


def left(n: int, kind: str, state: str = OPEN, short: "str | None" = None, pid: "int | None" = None,
         label: "str | None" = LABEL, pinned: "float | None" = PIN, listed: float = NOW - 9) -> Entry:
    """The entry of the conversation `n`, last listed as `kind` at `listed`, named and pinned by the person (a hidden
    entry holds no pin)."""
    hidden_at = NOW - 5 if state == HIDDEN else None                         # hidden a moment ago
    return Entry(sid(n), short, pid, kind, None, label, "/home/user/project-1", T, listed, state, hidden_at,
                 pinned_at=None if state == HIDDEN else pinned)              # its pin, unless hidden


def record_of(*entries: Entry) -> Record:
    """A record of these entries."""
    return Record(FOLDER, {e.session_id: e for e in entries})                # by conversation


def read(rec: Record, rows: list, first: bool = False, claimed: "frozenset | None" = None) -> Record:
    """One whole read merged at `NOW`, claimed by the real policy unless `claimed` is given."""
    claimed = own.claimed(rec, rows, (), 0.0) if claimed is None else claimed  # the same row's new conversation
    return record.merge(rec, rows, NOW, whole=True, first_read=first, claimed=claimed)  # the record after it


def named(rec: Record, n: int) -> tuple:
    """The conversation `n`'s state, label and pin."""
    entry = rec.entries[sid(n)]                                              # its entry
    return entry.state, entry.label, entry.pinned_at                         # what the person gave it, and where


def test_a_background_clear_copies_the_label_and_moves_the_pin_to_the_new_conversation():
    # Catches: a renamed, pinned row that loses its name and its pin at a `/clear` (the person's «General» read by the
    # new conversation's first prompt), or a pin left on the entry left too (two pinned entries for one row).
    rec = record_of(left(0xA, "background", short="0000000a"))               # named, pinned
    out = read(rec, [background("0000000a", 0xA2)])                          # the same short id, a new conversation
    assert named(out, 0xA2) == (OPEN, LABEL, PIN)                            # the row's name and pin, its instant kept
    assert named(out, 0xA) == (HIDDEN, LABEL, None)                          # the history still names it
    assert record.pins(out) == {sid(0xA2): PIN}                              # one pin


def test_an_interactive_clear_carries_by_its_pid():
    # Catches: a plain terminal the person named that loses its name at a `/clear` (its key changes too).
    rec = record_of(left(0xB, "interactive", pid=5151))                      # named, pinned
    out = read(rec, [interactive(0xB2, pid=5151)])                           # the same pid, a new conversation
    assert named(out, 0xB2) == (OPEN, LABEL, PIN) and named(out, 0xB) == (HIDDEN, LABEL, None)


def test_a_row_of_another_kind_takes_nothing_even_when_claimed():
    # Catches: a stranger's row named and pinned because it happens to hold an own row's pid.
    rec = record_of(left(0xA, "background", short="0000000a", pid=5151), left(0xB, "interactive", pid=4242))
    rows = [interactive(0xA2, pid=5151), background("0000000b", 0xB2, pid=4242)]  # each the other kind's
    out = read(rec, rows, claimed=frozenset(row.key for row in rows))        # own by another claim
    assert named(out, 0xA2) == (OPEN, None, None) and named(out, 0xB2) == (OPEN, None, None)


def test_an_entry_left_hidden_or_lost_gives_nothing():
    # Catches: a closed own session's name and pin handed to whatever row reuses its short id.
    rec = record_of(left(0xA, "background", HIDDEN, short="0000000a"), left(0xC, "background", LOST, short="0000000c"))
    rows = [background("0000000a", 0xA2), background("0000000c", 0xC2)]     # their short ids, new conversations
    out = read(rec, rows, claimed=frozenset(row.key for row in rows))        # own by another claim
    assert named(out, 0xA2) == (OPEN, None, None) and named(out, 0xC2) == (OPEN, None, None)
    assert named(out, 0xC) == (HIDDEN, LABEL, None)                          # no row can draw it: in the history


def test_a_conversation_with_its_own_entry_keeps_its_own_label_and_pin():
    # Catches: a woken conversation listed under an own row's short id renamed after the entry that row leaves.
    rec = record_of(left(0xA, "background", short="0000000a"),
                    left(0xC, "background", LOST, short="0000000e", label="older", pinned=None))  # its own entry
    out = read(rec, [background("0000000a", 0xC)], claimed=frozenset({"0000000a"}))  # C listed under a's short id
    assert named(out, 0xC) == (OPEN, "older", None) and named(out, 0xA) == (HIDDEN, LABEL, None)


def test_of_two_entries_left_on_the_same_row_the_one_listed_last_gives():
    # Catches: the older name of a row taken over the one the person saw last, or both entries' pins moved.
    rec = record_of(left(0xA, "background", short="0000000a", label="old one", pinned=NOW - 40, listed=NOW - 20),
                    left(0xB, "background", short="0000000a", label="new one", pinned=NOW - 30, listed=NOW - 9))
    out = read(rec, [background("0000000a", 0xC)], first=True)
    assert named(out, 0xC) == (OPEN, "new one", NOW - 30)                    # the one listed last gave
    assert named(out, 0xB) == (HIDDEN, "new one", None) and named(out, 0xA) == (HIDDEN, "old one", None)


def test_a_conversation_whose_row_runs_another_one_is_in_the_history_also_when_an_older_program_left_it_lost():
    # Catches: a conversation in neither list nor history, for its row is drawn with the one that followed it (0.1.1
    # kept it lost when the `/clear` came while the app was closed); one that is merely asleep taken for it.
    rec = record_of(left(0xA, "background", LOST, short="0000000a"), left(0xD, "background", LOST, short="0000000d"),
                    left(0xB, "background", short="0000000a", label="now", pinned=None))
    rows = [background("0000000a", 0xB)]                                     # the row, and what it has run since
    out = read(rec, rows)
    assert named(out, 0xA)[0] == HIDDEN and named(out, 0xB)[0] == OPEN
    assert named(out, 0xD)[0] == LOST and [entry.id for entry in record.drawn(out, rows)] == ["0000000d"]


def test_one_entry_left_gives_once_to_the_first_row_listed():
    # Catches: one pin moved to two rows (two pinned entries for one pin), or the second row named after the first.
    rec = record_of(left(0xB, "interactive", pid=5151))                      # named, pinned
    rows = [interactive(0xB2, pid=5151), interactive(0xB3, pid=5151)]        # two rows on its pid
    assert own.same_row(rec, rows) == {f"sid:{sid(0xB2)}"}                   # the first only
    out = read(rec, rows, claimed=frozenset(row.key for row in rows))        # both own by another claim
    assert named(out, 0xB2) == (OPEN, LABEL, PIN) and named(out, 0xB3) == (OPEN, None, None)


def test_a_read_that_is_not_whole_or_claims_nothing_carries_nothing():
    # Catches: a carry from a read that proves nothing, or one the claim policy did not make own.
    rec = record_of(left(0xA, "background", short="0000000a"))               # named, pinned
    rows = [background("0000000a", 0xA2)]                                    # the same row, a new conversation
    assert record.merge(rec, rows, NOW, whole=False, first_read=False, claimed=frozenset({"0000000a"})) == rec
    out = read(rec, rows, claimed=frozenset())                               # no claim
    assert sid(0xA2) not in out.entries and named(out, 0xA) == (HIDDEN, LABEL, None)  # not own: nothing taken


def test_a_mark_takes_nothing_from_an_entry_left():
    # Catches: a wake's copy, a restore, an adopt or a launch named and pinned after an own row (`marked`).
    rec = record_of(left(0xA, "background", short="0000000a"))               # named, pinned, open
    out = record.marked(rec, [background("0000000a", 0xA2)], NOW)            # marked own, as a launch does
    assert named(out, 0xA2) == (OPEN, None, None) and named(out, 0xA) == (OPEN, LABEL, PIN)


def test_the_first_read_after_a_start_carries_for_a_background_row_and_draws_nothing_asleep():
    # Catches: a background row whose conversation changed while the app was closed losing its name and pin, or the
    # lost entry left keeping a pin no row draws.
    rec = record_of(left(0xA, "background", short="0000000a"))               # open when the app stopped
    rows = [background("0000000a", 0xA2)]                                    # a new conversation on its short id
    out = read(rec, rows, first=True)                                        # the first whole read
    assert named(out, 0xA2) == (OPEN, LABEL, PIN) and named(out, 0xA) == (HIDDEN, LABEL, None)
    assert record.drawn(out, rows) == ()                                     # its key is the listed row's


def test_the_first_read_after_a_start_carries_nothing_for_an_interactive_row():
    # Catches: another process given an old plain terminal's pid after a reboot handed its name and its pin.
    rec = record_of(left(0xB, "interactive", pid=5151))                      # open when the app stopped
    rows = [interactive(0xB2, pid=5151)]                                     # the same pid, maybe another process
    out = read(rec, rows, first=True)                                        # the first whole read: claimed as today
    assert named(out, 0xB2) == (OPEN, None, None) and named(out, 0xB) == (LOST, LABEL, PIN)
    drawn = record.drawn(out, rows)                                          # the entry left, asleep
    assert [(record.as_row(e).key, record.as_row(e).label) for e in drawn] == [(f"sid:{sid(0xB)}", LABEL)]
