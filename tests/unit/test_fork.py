"""`model/fork.py`: which listed background rows are an own session's fork at a whole read (arrived while the app
runs, the parent by its job file first, by the name only when the file said nothing) and the label each one gets.
Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # a row placed

from ade.model import fork                                                   # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.fork import JobFile                                           # a job file's answer
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # the states, an entry, the record
from ade.model.session import Row                                            # what a read gives

T, MONO = 1794508000000, 500.0                                               # a made-up start (ms); the monotonic clock
HERE, THERE = "/home/user/project-1", "/home/user/project-2"                 # two folders
P, F, G = "0000000a", "0000000f", "0000000e"                                 # a parent, a fork, another fork


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                              # unique per n


def bg(short: str, n: "int | None", name: "str | None" = None, cwd: str = HERE, start: int = T) -> Row:
    """A listed background row of the conversation `n` (None: it names none yet), placed by `start`."""
    entry = {"id": short, "kind": "background", "cwd": cwd, "startedAt": start, "pid": 4242, "state": "done",
             "status": "idle", **({"sessionId": sid(n)} if n is not None else {}), **({"name": name} if name else {})}
    return replace(row_from_entry(entry), first_started_at=start)            # placed


def kept(n: int, state: str = OPEN, name: "str | None" = "General", label: "str | None" = None,
         short: "str | None" = None) -> Entry:
    """An entry of the conversation `n`."""
    return Entry(sid(n), short, None, "background", name, label, HERE, T, 1.0, state, 2.0 if state == HIDDEN else None)


def record(*entries: Entry) -> Record:
    """A record of these entries."""
    return Record("/made-up-config", {e.session_id: e for e in entries})     # by conversation


def parent_row() -> Row:
    """The parent's listed row: `General`, in HERE."""
    return bg(P, 0xA, "General")                                             # an own session's row


def fork_row(short: str = F, n: int = 0xF, name: str = f"General {fork.MARK}", cwd: str = HERE,
             start: int = T + 1000) -> Row:
    """A fork's row: the parent's name and `⑂`, its folder, started a second later by default."""
    return bg(short, n, name, cwd, start)                                    # as Claude Code lists it


def arrived(*rows: Row) -> dict:
    """`seen` for rows first listed by a whole read after the first one, at MONO."""
    return {row.key: MONO for row in rows}                                   # each a new arrival


def claimed(rec: Record, rows, files=None, seen=None) -> dict:
    """`fork_claimed` at MONO, every row arrived unless `seen` says otherwise."""
    return fork.fork_claimed(rec, rows, files or {}, arrived(*rows) if seen is None else seen, MONO)


def test_a_fork_whose_file_names_an_open_own_session_is_claimed():
    # Catches: a `/fork` of an own session left under «elsewhere» though its job file names the parent.
    rows = [parent_row(), fork_row(name="something else")]                   # the name does not fit: the file decides
    assert claimed(record(kept(0xA)), rows, {F: JobFile(sid(0xA))}) == {F: sid(0xA)}


def test_a_parent_with_no_entry_or_a_hidden_or_lost_one_claims_nothing():
    # Catches: a stranger's fork taken in, or the fork of a session the person hid or that sleeps.
    rows, files = [parent_row(), fork_row()], {F: JobFile(sid(0xA))}         # the file names P
    assert claimed(record(), rows, files) == {}                              # P is not own
    assert claimed(record(kept(0xA, HIDDEN)), rows, files) == {}             # hidden
    assert claimed(record(kept(0xA, LOST)), rows, files) == {}               # asleep


def test_a_row_own_already_hidden_or_interactive_is_no_candidate():
    # Catches: a fork the person removed coming back, a row relabelled twice, an interactive row taken for a fork.
    rows, files = [parent_row(), fork_row()], {F: JobFile(sid(0xA))}         # the file names P
    assert claimed(record(kept(0xA), kept(0xF, name=None)), rows, files) == {}  # own already
    assert claimed(record(kept(0xA), kept(0xF, HIDDEN, name=None)), rows, files) == {}  # removed by the person
    other = row_from_entry({"kind": "interactive", "cwd": HERE, "startedAt": T + 5, "pid": 5151, "sessionId": sid(0xC),
                            "name": f"General {fork.MARK}"})                 # an interactive row with the fork's name
    assert claimed(record(kept(0xA)), [parent_row(), other]) == {}           # never a fork


def test_a_row_with_no_session_id_waits():
    # Catches: a row claimed with no conversation, whose label then has no entry to live in (C4).
    rows = [parent_row(), bg(F, None, f"General {fork.MARK}", HERE, T + 1000)]  # no `sessionId` yet
    assert fork.fork_candidates(record(kept(0xA)), rows, arrived(*rows), MONO) == ()


def test_by_name_one_parent_in_the_same_folder_started_before_is_claimed():
    # Catches: a fork whose job file cannot be read (or is not written yet) left out though its name says whose it is.
    rows = [parent_row(), fork_row()]                                        # `General ⑂`, same folder, later
    assert claimed(record(kept(0xA)), rows) == {F: sid(0xA)}                 # no file at all
    assert claimed(record(kept(0xA)), rows, {F: JobFile(None)}) == {F: sid(0xA)}  # a file with no such field


def test_by_name_two_fits_another_folder_or_an_older_row_claims_nothing():
    # Catches: a guess between two sessions of the same name, or a stranger's session that merely has the same name.
    two = [parent_row(), bg("0000000b", 0xB, "General"), fork_row()]         # two own `General` in one folder
    assert claimed(record(kept(0xA), kept(0xB)), two) == {}                  # which one: not said
    assert claimed(record(kept(0xA)), [parent_row(), fork_row(cwd=THERE)]) == {}  # another folder
    assert claimed(record(kept(0xA)), [parent_row(), fork_row(start=T - 1000)]) == {}  # older than the parent


def test_a_file_naming_a_stranger_wins_over_a_name_that_fits():
    # Catches: the name trusted over the job file, so that a stranger's fork named like an own session is taken in.
    rows = [parent_row(), fork_row()]                                        # the name fits P
    assert claimed(record(kept(0xA)), rows, {F: JobFile(sid(0x99))}) == {}   # the file names someone else


def test_only_a_row_that_arrived_after_the_first_whole_read_and_lately_is_a_candidate():
    # Catches: old forks (or those made while the app was closed) swept in at a start, or one claimed an hour late.
    rows, files, rec = [parent_row(), fork_row()], {F: JobFile(sid(0xA))}, record(kept(0xA))
    first = fork.first_listed({}, rows, True, MONO)                          # the run's first whole read
    assert first == {P: None, F: None}                                       # there before the app
    assert fork.fork_claimed(rec, rows, files, first, MONO + 1) == {}        # never a candidate
    later = fork.first_listed({P: None}, rows, False, MONO)                  # F first listed by a later read
    assert later == {P: None, F: MONO}                                       # its arrival kept
    assert fork.fork_claimed(rec, rows, files, later, MONO + 60) == {F: sid(0xA)}  # within the 60 s
    assert fork.fork_claimed(rec, rows, files, later, MONO + 61) == {}       # too late: elsewhere for the run


def test_the_first_listing_is_kept_dropped_when_unlisted_and_only_for_listed_background_rows():
    # Catches: a row taken for new at every read, a memory that grows for ever, a drawn row counted as listed.
    drawn = replace(bg("0000000d", 0xD), recorded=True)                      # drawn from the record
    other = row_from_entry({"kind": "interactive", "cwd": HERE, "startedAt": T, "pid": 5151})  # interactive
    seen = fork.first_listed({F: 3.0, "0000000c": 4.0}, [fork_row(), drawn, other], False, MONO)
    assert seen == {F: 3.0}                                                  # kept; C dropped; the others never


def label(rec: Record, row: Row, rows, parent: int = 0xA):
    """`fork_label` of `row` whose parent is `parent`."""
    return fork.fork_label(rec, row, rows, sid(parent))                      # the label, or None


def test_the_label_is_the_parents_shown_name_and_fork():
    # Catches: the fork shown under Claude Code's `General ⑂`, or the parent's label ignored.
    rows = [parent_row(), fork_row()]                                        # the two listed
    assert label(record(kept(0xA), kept(0xF, name=None)), rows[1], rows) == "General - Fork"
    assert label(record(kept(0xA, label="Notes"), kept(0xF, name=None)), rows[1], rows) == "Notes - Fork"


def test_a_taken_label_moves_to_the_next_number_and_a_hidden_one_does_not_count():
    # Catches: two rows under one name, among them a sleeping one (C5), or a label held only in the history.
    rows = [parent_row(), fork_row()]                                        # the two listed
    lost = kept(0xC, LOST, name=None, label="General - Fork")                # asleep, drawn with that label
    assert label(record(kept(0xA), lost, kept(0xF, name=None)), rows[1], rows) == "General - Fork 2"
    hid = kept(0xC, HIDDEN, name=None, label="General - Fork")               # hidden: never drawn
    assert label(record(kept(0xA), hid, kept(0xF, name=None)), rows[1], rows) == "General - Fork"


def test_a_label_equal_to_another_rows_id_key_or_name_moves_to_the_next_number():
    # Catches: a label that names two rows for an outside caller (`model.record.checked_label`'s rule).
    named = bg("0000000c", 0xC, "General - Fork")                            # a stranger listed with that name
    rows = [parent_row(), fork_row(), named]                                 # all listed
    assert label(record(kept(0xA), kept(0xF, name=None)), rows[1], rows) == "General - Fork 2"


def test_no_shown_name_too_long_or_a_leading_dash_sets_no_label():
    # Catches: a label made from nothing, one over `LABEL_MAX`, or one Claude Code would read as an option.
    rows = [parent_row(), fork_row()]                                        # the two listed
    assert label(record(kept(0xA, name=None), kept(0xF, name=None)), rows[1], rows) is None  # no shown name
    assert label(record(kept(0xA, name="x" * 74), kept(0xF, name=None)), rows[1], rows) is None  # 81 characters
    assert label(record(kept(0xA, name="-General"), kept(0xF, name=None)), rows[1], rows) is None  # an option


def test_after_nine_no_label_is_set():
    # Catches: a label that grows without end, or one taken twice once the numbers run out.
    rows = [parent_row(), fork_row()]                                        # the two listed
    taken = [kept(0x100 + n, name=None, label="General - Fork" + ("" if n == 1 else f" {n}")) for n in range(1, 10)]
    assert label(record(kept(0xA), *taken, kept(0xF, name=None)), rows[1], rows) is None


def test_two_forks_claimed_in_one_read_are_labelled_oldest_first_each_after_the_other():
    # Catches: two forks of one session both named `General - Fork`.
    rows = [parent_row(), fork_row(G, 0xE, start=T + 2000), fork_row()]      # G newer than F
    rec = record(kept(0xA), kept(0xE, name=None), kept(0xF, name=None))      # both just recorded, no label
    out = fork.fork_labelled(rec, rows, {G: sid(0xA), F: sid(0xA)})          # one read's claims
    assert (out.entries[sid(0xF)].label, out.entries[sid(0xE)].label) == ("General - Fork", "General - Fork 2")
