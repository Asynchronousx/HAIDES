"""The next start of the app with two sources that each keep a record: what was open in each comes back, asleep, and
goes on with its own CLI; one record that is damaged, or that is read late, costs nothing of the other. Would catch: a
session of one account resumed in the other (the conversation would go on under the wrong login), every session of a
source gone from the list after a damaged file, or a source with no history whose sessions are taken for gone.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # an ability more, or less

from ade import launcher                                                     # the start and the end
from ade.model.record import HIDDEN, LOST, Entry, Record                     # what an earlier run kept
from tests.fakes.record_store import FakeRecordStore                         # the records two starts share
from tests.usecases.rig import DROP, Rig                                     # a field left out; Claude Code alone
from tests.usecases.test_two_records import begun, do, history, sid          # one command; a start's reads
from tests.usecases.two_rig import (A, ALL, B, OTHER, THERE, beside, both, drawn, elsewhere, entry, its,  # the lists
                                    there)


async def last_run(tmp_path, *names, **kept) -> FakeRecordStore:
    """The records of a run that ended with A open in both accounts, the second one's under `names[0]`, if given."""
    rig, _other = both(tmp_path / "before", [entry(A)], there(A), **kept)    # the same conversation in both
    await begun(rig)
    for name in names:                                                       # the person's own name for it
        await do(rig, "rename", session=its(A), label=name)
    return rig.adapters.record                                               # the two files


async def on_the_clock(rig, steps: int = 4) -> None:
    """A wake's task, its reads, and the list's own rule after it."""
    for _ in range(steps):                                                   # half a second at a time
        await rig.settle()
        await rig.clock.advance(0.5)


def test_what_was_open_in_either_comes_back_asleep_and_goes_on_with_its_own_cli(tmp_path):
    """Neither is listed at the next start. ↵ on the second account's: its CLI resumes it in its folder, under the name
    the person gave it; Claude Code, which holds a copy of the same conversation, runs nothing."""
    async def case():
        store = await last_run(tmp_path, "made-up label")
        rig, other = both(tmp_path, [], record=store)                        # the machine was restarted
        await begun(rig)
        rig.join()
        asleep = [(row["key"], row["recorded"], row["name"]) for row in rig.hub.state()["rows"]]
        run = other.run

        async def resumed(line):
            """The resume, then its session listed under another short id."""
            other.rows = (there(B, sessionId=sid(A)),)
            return await run(line)
        other.run = resumed
        await do(rig, "select", session=its(A), open=True)                   # ↵
        await on_the_clock(rig)
        return asleep, other.lines, rig.hub.view.selected, drawn(rig), [n for n, _ in rig.cli.calls if n != "list_raw"]
    asleep, lines, selected, rows, here = asyncio.run(case())
    assert asleep == [(A, True, f"made-up text {A}"), (its(A), True, "made-up label")]
    assert [(line.argv, line.cwd) for line in lines] == [
        ((OTHER, "resume", sid(A), "--name", "made-up label"), THERE)] and here == []
    assert selected == its(B) and rows == [A, its(B)]                        # followed there; the first one sleeps on


def test_a_damaged_record_costs_its_own_source_alone(tmp_path):
    """The second account's file cannot be read: said once with its name, and its sessions come back from the copy of the last
    write; the first one's session comes back as ever."""
    async def case():
        store = await last_run(tmp_path)
        store.of(OTHER).unreadable = "made-up damage"                        # half a file
        rig, _other = both(tmp_path, [], there(B), record=store)
        await begun(rig)
        said = [fields for kind, fields in rig.log.events if kind == "record.unreadable"]
        await do(rig, "hide", session=its(B))                                # its record works on
        return said, drawn(rig), await history(rig), list(store.of(OTHER).record.entries), rig.sessions.records()[1][1].trouble
    said, rows, away, kept, told = asyncio.run(case())
    assert [(one["name"], "record-made-up.json.unreadable-" in one["error"]) for one in said] == [("Made-up CLI", True)]
    assert "Made-up CLI's sessions was damaged and is back" in told          # what the start says of it in the window
    assert rows == [A, its(A)] and away == [its(sid(B))] and sorted(kept) == sorted([sid(B), sid(A)])  # both back


def test_a_source_that_lists_what_was_started_elsewhere_keeps_to_the_apps_own_rule(tmp_path):
    """Claude Code's own second account does: its strangers stay out, as the first one's do."""
    async def case(elsewhere):
        rig, _other = both(tmp_path / str(elsewhere), [entry(A)], there(A), can=replace(ALL, elsewhere=elsewhere),
                           claim=lambda *_: frozenset())                     # a rule that takes none
        await begun(rig)
        return drawn(rig)
    assert asyncio.run(case(True)) == [] and asyncio.run(case(False)) == [its(A)]


def test_a_source_that_joins_while_the_app_runs_reads_its_record_first(tmp_path):
    """An account added again in the settings: what was open in it is there, asleep, and not taken for ended."""
    async def case():
        store = await last_run(tmp_path, "made-up label")
        rig = Rig(tmp_path, [entry(A)], record=store)                        # the first one alone
        await launcher.start(rig.backend)
        beside(rig)                                                          # added; it lists nothing now
        await rig.settle()
        rows = [(row["key"], row["name"]) for row in rig.hub.state()["rows"]]
        await launcher.stop(rig.backend)
        return rows, store.of(OTHER).record.entries[sid(A)].state
    rows, state = asyncio.run(case())
    assert (its(A), "made-up label") in rows and state == "lost"             # asleep: to be woken


def test_a_source_with_no_history_loses_nothing_it_cannot_check(tmp_path):
    """No file says whether its conversations are still there: only what was hidden for thirty days goes."""
    async def case():
        now = 1_800_000_000.0                                                # the fake wall clock
        def one(key, state, hidden_at=None):                                 # of an earlier run
            return Entry(sid(key), key, None, "background", "made-up", None, THERE, 1, now - 9, state, hidden_at)
        day = 86_400
        kept = [one("0000000c", LOST), one("0000000d", HIDDEN, now - day), one("0000000e", HIDDEN, now - 31 * day)]
        store = FakeRecordStore()
        store.of(OTHER).record = Record(None, {e.session_id: e for e in kept})
        rig, _other = both(tmp_path, [], there(A), record=store)
        await begun(rig)
        await rig.clock.advance(3601)                                        # the hour's check too
        await rig.sessions.poll_once(its(A))
        return store.of(OTHER).record, drawn(rig)
    record, rows = asyncio.run(case())
    assert sorted(record.entries) == [sid(A), sid("0000000c"), sid("0000000d")] and record.folder == "/made-up-home"
    assert rows == [its(A), its("0000000c")]                                 # the lost one asleep, at its start's place


def test_a_row_stays_where_it_was_though_its_conversation_is_another_one(tmp_path):
    """`/clear` and a restart of its CLI while the app was closed: the same short id, known by the record alone."""
    async def case():
        store = await last_run(tmp_path)
        late = 1794508999000                                                 # started again, long after B
        rig, _other = both(tmp_path, [entry(B)], there(A, sessionId=sid("000000c1"), startedAt=late), record=store)
        await begun(rig)
        return drawn(rig)
    assert asyncio.run(case()) == [B, A, its(A)]                             # at its first start's place, under B


def test_a_session_with_no_conversation_yet_is_the_apps_own_by_its_key(tmp_path):
    """Listed a moment before it says which it is: drawn, and acted on; its file holds the key as its CLI writes it."""
    async def case(rows, **kept):
        rig, other = both(tmp_path / str(len(kept)), [], *rows, **kept)
        await begun(rig)
        if kept:                                                             # a stranger: opened into the app first
            await do(rig, "adopt", session=its("pid:6161"))
        else:
            await do(rig, "stop", session=its(A))                            # not «outside the app»
        return drawn(rig), other.acts, rig.adapters.record.of(OTHER).record.pending, rig.adapters.record.record.pending
    nameless = there(A, sessionId=DROP)
    assert asyncio.run(case([nameless])) == ([its(A)], [("stop", A)], {A}, frozenset())
    outside = {"can": replace(ALL, elsewhere=True), "claim": lambda *_: frozenset()}  # a rule that takes none
    assert asyncio.run(case([elsewhere(pid=6161, sessionId=DROP)], **outside)) == (
        [its("pid:6161")], [], {"pid:6161"}, frozenset())
