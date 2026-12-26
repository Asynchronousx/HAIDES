"""`model/own.py`: which listed rows with no entry become the app's own at a whole read (the
same row's new conversation, a launch's claim, the bring-over's first read) and the bring-over of a record of version 1.
Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # a row placed

from ade.model import own                                                    # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.own import CLAIM_S, LaunchClaim                               # a launch's claim
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # the states, an entry, the record
from ade.model.session import Row                                            # what a read gives

T, NOW = 1794508000000, 1_800_000_000.0                                      # a made-up start (ms); the wall clock
MONO = 500.0                                                                 # the app's monotonic clock
FOLDER = "/made-up-config"                                                   # the config folder of the record
HERE = "/home/user/project-1"                                                # a launch's folder


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                              # unique per n


def background(short: str, n: "int | None", cwd: str = HERE, pid: "int | None" = 4242) -> Row:
    """A listed background row of the conversation `n` (None: it names none yet)."""
    entry = {"id": short, "kind": "background", "cwd": cwd, "startedAt": T, "pid": pid, "state": "done",
             "status": "idle", **({"sessionId": sid(n)} if n is not None else {})}
    return replace(row_from_entry({k: v for k, v in entry.items() if v is not None}), first_started_at=T)  # placed


def interactive(n: "int | None", pid: int = 5151) -> Row:
    """A listed interactive row of the conversation `n` (None: keyed by its pid)."""
    entry = {"kind": "interactive", "cwd": "/home/user/project-2", "startedAt": T, "pid": pid,
             **({"sessionId": sid(n)} if n is not None else {})}
    return replace(row_from_entry(entry), first_started_at=T)                # placed


def kept(n: int, kind: str, state: str = OPEN, short: "str | None" = None, pid: "int | None" = None) -> Entry:
    """An entry of the conversation `n`, last listed as `kind`."""
    return Entry(sid(n), short, pid, kind, None, None, HERE, T, NOW - 9, state, NOW - 5 if state == HIDDEN else None)


def record(*entries: Entry, bring_over: bool = False) -> Record:
    """A record of these entries."""
    return Record(FOLDER, {e.session_id: e for e in entries}, frozenset(), bring_over)  # by conversation


def test_a_background_clear_on_an_own_row_is_own_by_its_short_id():
    # Catches: a `/clear` on a session the app started dropping it from the list (its new conversation has no entry).
    rec = record(kept(0xA, "background", short="0000000a"))
    assert own.same_row(rec, [background("0000000a", 0xA2)]) == {"0000000a"}


def test_an_interactive_clear_on_an_own_row_is_own_by_its_pid():
    # Catches: a `/clear` in a plain terminal the person adopted dropping it from the list (its key changes too).
    rec = record(kept(0xB, "interactive", pid=5151))
    assert own.same_row(rec, [interactive(0xB2, pid=5151)]) == {f"sid:{sid(0xB2)}"}


def test_the_same_row_rule_never_reads_a_hidden_or_lost_entry_nor_one_still_listed():
    # Catches: a stranger claimed because a closed own session's pid or short id was reused, or a second
    # conversation in the same folder claimed while the own one is still listed.
    rec = record(kept(0xB, "interactive", HIDDEN, pid=5151), kept(0xC, "interactive", LOST, pid=5252),
                 kept(0xA, "background", short="0000000a"))
    rows = [interactive(0xB2, pid=5151), interactive(0xC2, pid=5252), background("0000000a", 0xA),
            background("0000000d", 0xD)]
    assert own.same_row(rec, rows) == frozenset()
    assert own.same_row(rec, [background("0000000a", 0xA2, cwd="/elsewhere")]) == {"0000000a"}  # its folder moved


def test_the_same_row_rule_wants_the_same_kind():
    # Catches: an interactive row of a stranger taken for an own background row whose pid it happens to have.
    rec = record(kept(0xA, "background", short="0000000a", pid=5151))
    assert own.same_row(rec, [interactive(0xA2, pid=5151)]) == frozenset()


def test_a_launch_claim_takes_the_new_background_rows_of_its_folder_for_its_time_only():
    # Catches: the person's own start listed late never shown (or shown as «started outside the app»), or a claim
    # that takes a row of another folder, an interactive row, a row it knew, or one listed after its time.
    claim = LaunchClaim(HERE, MONO + CLAIM_S, frozenset({"0000000a"}))
    rows = [background("0000000a", 0xA), background("0000000b", 0xB), background("0000000c", 0xC, cwd="/other"),
            interactive(0xD)]
    assert own.launch_claimed([claim], rows, MONO + 1) == {"0000000b"}
    assert own.launch_claimed([claim], rows, MONO + CLAIM_S + 0.5) == frozenset()  # its time is up


def test_a_claim_is_used_by_the_first_read_that_lists_its_rows_and_ends_with_its_time():
    # Catches: a claim that goes on taking every new row of a folder after it found the launch's own.
    claim = LaunchClaim(HERE, MONO + CLAIM_S, frozenset({"0000000a"}))
    assert own.claims_left([claim], [background("0000000a", 0xA)], MONO + 1) == (claim,)  # nothing new yet
    assert own.claims_left([claim], [background("0000000b", 0xB)], MONO + 1) == ()  # used
    assert own.claims_left([claim], [], MONO + CLAIM_S + 1) == ()             # past


def test_the_first_read_after_a_bring_over_claims_every_background_row_once():
    # Catches: a session started while the app was off (or sent to the background since) leaving the list at the
    # first start after the change, though the person was told background sessions stay.
    rows = [background("0000000a", 0xA), background("0000000e", None), interactive(0xB)]
    assert own.brought_over_claimed(record(bring_over=True), rows) == {"0000000a", "0000000e"}
    assert own.brought_over_claimed(record(), rows) == frozenset()           # no bring-over waits


def test_the_real_policy_is_the_three_rules():
    # Catches: one of the three rules left out of the policy the real app runs.
    rec = record(kept(0xA, "background", short="0000000a"), bring_over=True)
    rows = [background("0000000a", 0xA2), background("0000000b", 0xB, cwd="/other"), interactive(0xC)]
    claim = LaunchClaim("/other", MONO + CLAIM_S, frozenset())
    assert own.claimed(rec, rows, [claim], MONO) == {"0000000a", "0000000b"}
    assert own.claimed(record(), [interactive(0xC)], [], MONO) == frozenset()  # a stranger: never


def test_a_source_that_lists_nothing_from_outside_the_app_lists_only_own_rows():
    # Catches: its sessions gone from the list once its record was lost (nothing else could claim them back).
    rows = [background("0000000a", 0xA), interactive(None), replace(background("0000000b", 0xB), recorded=True)]
    assert own.all_listed(record(), rows, [], MONO) == {"0000000a", "pid:5151"}  # each one read; never one drawn


def test_a_version_one_record_keeps_its_background_entries_and_waits_for_its_first_read():
    # Catches: the person's list emptied at the first start after the change, or sessions of plain terminals kept.
    old = Record(FOLDER, {sid(0xA): kept(0xA, "background", short="0000000a"),
                          sid(0xB): kept(0xB, "interactive", pid=5151),
                          sid(0xC): kept(0xC, "background", LOST, short="0000000c"),
                          sid(0xD): kept(0xD, "interactive", HIDDEN, pid=5252),
                          sid(0xE): kept(0xE, "background", HIDDEN, short="0000000e")})
    new = own.brought_over(old)
    assert sorted(new.entries) == [sid(0xA), sid(0xC), sid(0xE)]
    assert new.entries[sid(0xC)] == old.entries[sid(0xC)] and new.folder == FOLDER
    assert (new.pending, new.bring_over) == (frozenset(), True)
