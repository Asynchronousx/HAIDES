"""`restore` and `forget` through the table over the fakes: a hidden entry Claude Code does not list is put back
asleep at its place, selected and woken by its id; one it
lists is shown again and a click's open follows, never a resume (it would start a copy); an outside caller
never wakes one; one wake at a time. `forget` drops an entry for good: Claude Code's own delete first for an entry it
lists, nothing sent for one it does not. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.record import HIDDEN, LOST                                    # the states
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who calls
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.usecases.test_hide import LOW, MID, TOP, drawn, sid, three        # three listed rows, MID running
from tests.usecases.test_recorded_rows import I, KEY_I, L, SID_L, after, before, restarted  # asleep rows
from tests.usecases.wake_rig import DARK, resumed                            # the resume's settings; its lines

OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # an outside caller
WOKEN_L = entry(L, pid=6161, cwd="/home/user/project-9", sessionId=SID_L, state="blocked", status="idle",
                startedAt=1794508000990)                                     # L back under its own short id


def record_of(rig):
    """The record as the fake file holds it."""
    return rig.adapters.record.record                                        # `record.json`, in memory


def hold(rig) -> asyncio.Event:
    """Every resume waits until the event is set."""
    gate, resume = asyncio.Event(), rig.cli.run_resume                       # held; the fake's own

    async def held(line):
        """Recorded once let go."""
        await gate.wait()
        return await resume(line)
    rig.cli.run_resume = held                                                # this rig's `claude` only
    return gate


async def asleep_hidden(tmp_path) -> Rig:
    """The app restarted with L and the interactive row asleep, a page open, L hidden by the person."""
    rig = await restarted(tmp_path, before(), after())                       # L and KEY_I drawn
    rig.adapters.process_end.cli = rig.cli                                   # a wake can run
    rig.join()                                                               # a page
    await rig.table.call("hide", {"session": L}, PAGE_CALLER)                # hidden, asleep
    return rig


def test_restore_of_an_unlisted_entry_draws_it_at_its_place_selects_it_and_wakes_it_by_its_id(tmp_path):
    # Catches: a restored entry written open (hidden again at the next read), not selected, not woken, or
    # woken by anything else than its conversation's id; drawn somewhere else than its place.
    async def body():
        rig = await asleep_hidden(tmp_path)
        gate = hold(rig)                                                     # the wake held at its resume
        rig.cli.outcomes["resume"] = (0, f"backgrounded · {L}\n", "", WOKEN_L)
        answer = await rig.table.call("restore", {"session_id": SID_L}, PAGE_CALLER)
        await rig.settle()
        await rig.sessions.poll_once()                                       # a whole read while the wake runs
        shown, selected = drawn(rig), rig.hub.view.selected
        gate.set()
        for _ in range(4):                                                   # the wake's reads
            await rig.settle(); await rig.clock.advance(0.5)
        return answer["ok"], shown, selected, resumed(rig), record_of(rig).entries[SID_L].state
    ok, shown, selected, lines, state = asyncio.run(body())
    assert ok and shown == ["0000000a", L, KEY_I, "0000000b"] and selected == L
    assert lines == [(["claude", "--resume", SID_L, "--bg", "--name", "made-up text 0000000c", "--settings", DARK],
                      "/home/user/project-9")]
    assert state != HIDDEN


def test_restore_of_a_listed_entry_shows_it_selects_it_and_runs_no_resume(tmp_path):
    # Catches: a listed entry resumed by id (Claude Code starts a copy), or left out of the list.
    async def body():
        rig = await three(tmp_path)
        rig.join()
        await rig.table.call("hide", {"session": MID}, PAGE_CALLER)
        answer = await rig.table.call("restore", {"session_id": sid(MID)}, PAGE_CALLER)
        await rig.settle()
        return answer["ok"], drawn(rig), rig.hub.view.selected, resumed(rig)
    assert asyncio.run(body()) == (True, [TOP, MID, LOW], MID, [])


def test_restore_of_an_id_that_names_no_hidden_entry_is_refused_in_words(tmp_path):
    # Catches: a made-up id answered as a success, or a shown session «restored» (moved).
    async def body():
        rig = await three(tmp_path)
        made_up = await rig.table.call("restore", {"session_id": "00000000-0000-4000-8000-0000000000ff"}, PAGE_CALLER)
        shown = await rig.table.call("restore", {"session_id": sid(TOP)}, PAGE_CALLER)
        return made_up, shown["error"]
    made_up, shown = asyncio.run(body())
    assert made_up == {"ok": False, "error": "restore: no hidden session has the id "
                                             "00000000-0000-4000-8000-0000000000ff"}
    assert shown == f"restore: no hidden session has the id {sid(TOP)}"


def test_restore_while_a_wake_runs_changes_nothing(tmp_path):
    # Catches: an entry put back in the list and then refused (drawn, never woken).
    async def body():
        rig = await asleep_hidden(tmp_path)
        await rig.table.call("hide", {"session": KEY_I}, PAGE_CALLER)        # the second asleep row hidden too
        await rig.table.call("restore", {"session_id": SID_L}, PAGE_CALLER)  # L back, its wake starts
        hold(rig)                                                            # … and held
        await rig.settle()
        answer = await rig.table.call("restore", {"session_id": I}, PAGE_CALLER)  # while it runs
        return answer, record_of(rig).entries[I].state, KEY_I in drawn(rig)
    assert asyncio.run(body()) == ({"ok": False, "error": "a bring is running: wait for its end"}, HIDDEN, False)


def test_an_outside_caller_brings_an_unlisted_entry_back_asleep_and_is_held_by_the_quiet_period(tmp_path):
    # Catches: an outside caller waking a session (a resume is a person's), or moving the selection while
    # the person types.
    async def body():
        rig = await asleep_hidden(tmp_path)
        calls = len(rig.cli.calls)
        lost = await rig.table.call("restore", {"session_id": SID_L}, OUTSIDE)  # no quiet period here
        state, ran = record_of(rig).entries[SID_L].state, [c for c in rig.cli.calls[calls:] if c[0] != "list_raw"]
        page = rig.terminal.join(Sink())
        rig.terminal.report(page, "input", False)                            # the person pressed a key
        quiet = await rig.table.call("restore", {"session_id": SID_L}, OUTSIDE)
        return lost, quiet, state, ran
    lost, quiet, state, ran = asyncio.run(body())
    assert lost["ok"] and ran == []                                          # in the list again, and nothing was started
    assert quiet == {"ok": False, "error": "the person is at the keys of HAIDES now: try again in a few seconds"} and state != HIDDEN


def test_forget_of_an_unlisted_entry_drops_it_and_sends_nothing_to_claude_code(tmp_path):
    # Catches: an unlisted entry that cannot be forgotten (no row to delete), or a `claude rm` run for it.
    async def body():
        rig = await asleep_hidden(tmp_path)
        calls = len(rig.cli.calls)                                           # what was run so far
        answer = await rig.table.call("forget", {"session_id": SID_L}, PAGE_CALLER)
        return answer["ok"], rig.cli.calls[calls:], SID_L in record_of(rig).entries
    assert asyncio.run(body()) == (True, [], False)


def test_forget_of_a_listed_entry_deletes_it_first_then_drops_it_and_a_refused_delete_drops_nothing(tmp_path):
    # Catches: a listed hidden entry dropped while Claude Code keeps it (recorded again, open, at the
    # next read), or dropped although its delete was refused.
    async def body():
        rig = await three(tmp_path)
        await rig.table.call("hide", {"session": MID}, PAGE_CALLER)
        rig.cli.outcomes["remove"] = (1, "", "made-up: refused\n")            # Claude Code keeps it
        refused = await rig.table.call("forget", {"session_id": sid(MID)}, PAGE_CALLER)
        kept = record_of(rig).entries[sid(MID)].state
        remove = rig.cli.remove

        async def removed(session, cwd):
            """Accepted: no longer listed."""
            rig.cli.entries = [entry(TOP), entry(LOW)]
            return await remove(session, cwd)
        rig.cli.remove, rig.cli.outcomes["remove"] = removed, (0, "", "")
        done = await rig.table.call("forget", {"session_id": sid(MID)}, PAGE_CALLER)
        rms = [line.argv[2] for line in rig.cli.lines if line.argv[1] == "rm"]
        return refused, kept, done["ok"], rms, sid(MID) in record_of(rig).entries
    refused, kept, ok, rms, there = asyncio.run(body())
    assert refused == {"ok": False, "error": "made-up: refused"} and kept == HIDDEN
    assert ok and rms == [MID, MID] and there is False


def test_delete_still_deletes_and_its_entry_leaves_the_list_into_the_history(tmp_path):
    # Also holds (as in `tests/usecases/test_record.py`): an accepted delete hides its
    # entry; it is never drawn asleep again and the history holds it until it is forgotten.
    async def body():
        rig = await three(tmp_path)
        remove = rig.cli.remove

        async def removed(session, cwd):
            """Accepted: no longer listed."""
            rig.cli.entries = [entry(TOP), entry(MID)]
            return await remove(session, cwd)
        rig.cli.remove = removed
        answer = await rig.table.call("delete", {"session": LOW}, PAGE_CALLER)
        return answer["ok"], drawn(rig), record_of(rig).entries[sid(LOW)].state
    assert asyncio.run(body()) == (True, [TOP, MID], HIDDEN)


def test_lost_rows_are_still_lost_after_a_restart_of_the_app(tmp_path):
    # Also holds: what was open when the app stopped is drawn asleep (the rule the restore puts an entry in).
    rig = asyncio.run(restarted(tmp_path, before(), after()))
    assert record_of(rig).entries[SID_L].state == LOST and L in drawn(rig)
