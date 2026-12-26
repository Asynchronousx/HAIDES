"""`hide` through the table over the fakes («d always hides»): the entry marked hidden before the stop's read,
taken back when the stop fails, one publish after; a
row of another terminal and an asleep row hidden with no stop; a hidden row drawn, counted, notified and gone to by
`w` nowhere; the selection to the row under it, only while still on the hidden row. The fake `claude stop` keeps the
entry listed, as Claude Code does (a stopped background session stays listed). Every expected value is
written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # the failures of a stop

from ade.model.command_line import CliError, CliResult, CommandLine          # a stop that cannot start
from ade.model.record import HIDDEN, OPEN, Record                            # the states; the record
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who calls
from tests.usecases.rig import Rig, Sink, entry, interactive                 # the real wiring over the fakes
from tests.usecases.test_recorded_rows import KEY_I, L, SID_L, after, before, restarted  # an asleep row

TOP, MID, LOW = "0000000c", "0000000b", "0000000a"                           # the list's order, newest first
WORKING = {"state": "working", "status": "busy"}                             # a running row at work
WAITS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # a row that needs you
OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # an outside caller


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def drawn(rig) -> list:
    """The keys of the pushed rows."""
    return [r["key"] for r in rig.hub.state()["rows"]]                       # what the person sees


def stops(rig) -> list:
    """The ids `claude stop` was run with."""
    return [line.argv[2] for line in rig.cli.lines if line.argv[1] == "stop"]  # in order


def _record(rig) -> Record:
    """The record as the fake file holds it (written whenever a state changed)."""
    return rig.adapters.record.record                                        # `record.json`, in memory


async def three(tmp_path, selected: str = MID, **mid) -> Rig:
    """TOP, MID (running, at work), LOW listed, MID selected, the record loaded."""
    rig = Rig(tmp_path, [entry(TOP), entry(MID, **(mid or WORKING)), entry(LOW)])
    await rig.sessions.load_record()                                         # a first start: written from here on
    await rig.sessions.poll_once()                                           # all three recorded
    await rig.table.call("select", {"session": selected}, PAGE_CALLER)       # the person's selection
    return rig


def test_hide_of_a_running_row_stops_it_hides_it_and_the_selection_goes_to_the_row_under_it(tmp_path):
    # Catches: `d` that leaves the row in the list, runs Claude Code's delete, hides with no stop, or leaves the
    # selection on a row that is no longer drawn.
    async def body():
        rig = await three(tmp_path)
        answer = await rig.table.call("hide", {"session": MID}, PAGE_CALLER)
        return answer, stops(rig), drawn(rig), rig.hub.view.selected, _record(rig).entries[sid(MID)]
    answer, stopped, keys, selected, e = asyncio.run(body())
    assert answer["ok"] and stopped == [MID] and keys == [TOP, LOW] and selected == LOW
    assert (e.state, e.held) == (HIDDEN, True)                               # hidden while Claude Code lists it


FAILED_STOPS = [((1, "", "made-up: the session refused to stop\n"), "made-up: the session refused to stop"),
                ((None, "", ""), "`claude stop 0000000b` did not answer in time"),
                (CliError("claude could not start", CliResult(CommandLine(("claude", "stop", MID), "/home/user/p"),
                          127, "", "claude could not start in /home/user/p: made-up")),
                 "claude could not start in /home/user/p: made-up")]


@pytest.mark.parametrize("outcome, words", FAILED_STOPS, ids=["refused", "no-answer", "no-claude"])
def test_a_failed_stop_hides_nothing_and_is_said_in_claude_code_s_words(tmp_path, outcome, words):
    # Catches: a row hidden whose process still runs (out of sight, still working), a failure taken
    # for a success, or the mark made before the stop left in place.
    async def body():
        rig = await three(tmp_path)
        rig.cli.outcomes["stop"] = outcome                                   # the stop fails
        answer = await rig.table.call("hide", {"session": MID}, PAGE_CALLER)
        return answer, drawn(rig), rig.hub.view.selected, _record(rig).entries[sid(MID)].state
    assert asyncio.run(body()) == ({"ok": False, "error": words}, [TOP, MID, LOW], MID, OPEN)


def test_a_row_of_another_terminal_and_an_asleep_row_are_hidden_with_no_stop(tmp_path):
    # Catches: a stop sent to a session the app did not start (it cannot stop it), or to one with no process.
    async def body():
        rig = await restarted(tmp_path, before(), [*after(), interactive(startedAt=1794508000500)])  # L asleep
        rig.join()                                                           # a page
        one = await rig.table.call("hide", {"session": KEY_I}, PAGE_CALLER)  # another terminal's
        two = await rig.table.call("hide", {"session": L}, PAGE_CALLER)      # asleep
        e_i, e_l = _record(rig).entries["00000000-0000-4000-8000-0000000000b1"], _record(rig).entries[SID_L]
        return one["ok"], two["ok"], stops(rig), drawn(rig), (e_i.state, e_i.held), (e_l.state, e_l.held)
    ok_i, ok_l, stopped, keys, i, lost = asyncio.run(body())
    assert ok_i and ok_l and stopped == [] and KEY_I not in keys and L not in keys
    assert i == (HIDDEN, True) and lost == (HIDDEN, False)                   # listed: held; asleep: not


def test_a_hidden_row_counts_nowhere_and_w_never_goes_to_it(tmp_path):
    # Catches: a hidden row still in «n need you», in the folder table, or the target of `w`.
    async def body():
        rig = Rig(tmp_path, [entry(TOP, **WAITS), entry(MID, cwd="/home/user/project-3", **WAITS), entry(LOW)])
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        await rig.table.call("select", {"session": LOW}, PAGE_CALLER)
        await rig.table.call("hide", {"session": MID}, PAGE_CALLER)          # MID needs you, alone in project-3
        goes = [await rig.table.call("next-waiting", {}, PAGE_CALLER) for _ in range(2)]  # TOP, then nowhere
        folders = [f["path"] for f in rig.hub.state()["panels"]["folders"]]
        return rig.hub.state()["need_you"], goes, folders
    need, goes, folders = asyncio.run(body())
    assert need == 1 and goes[0]["result"]["selected"] == TOP and "/home/user/project-3" not in folders
    assert goes[1] == {"ok": False, "error": "no other session needs you"}  # never MID


def test_a_working_row_hidden_gives_no_finished_event_and_the_push_after_the_command_lacks_it(tmp_path):
    # Catches: «<name> finished» shown for the row just hidden (the stop's own read saw it go from
    # working to your turn), or the row drawn until the next poll.
    async def body():
        rig = await three(tmp_path)
        stop = rig.cli.stop                                                  # the fake's own

        async def stopped(session, cwd):
            """The stop ends its work: listed `done`, no process, as Claude Code lists a stopped session."""
            rig.cli.entries = [entry(TOP), entry(MID, pid=None), entry(LOW)]  # its turn now
            return await stop(session, cwd)                                  # recorded
        rig.cli.stop = stopped
        pushes = []                                                          # every push from now on
        rig.hub.subscribe(lambda state: pushes.append([r["key"] for r in state["rows"]]))
        await rig.table.call("hide", {"session": MID}, PAGE_CALLER)
        await rig.sessions.poll_once()                                       # one more read: still nothing
        return rig.hub.state()["events"], pushes[-1]
    events, last = asyncio.run(body())
    assert events == [] and last == [TOP, LOW]


def test_a_hidden_running_background_row_stays_hidden_over_two_whole_reads_and_a_second_run(tmp_path):
    # Catches: the row back in the list at the next read since Claude Code still lists it; the hide
    # forgotten by the next start of the app.
    async def body():
        rig = await three(tmp_path)
        await rig.table.call("hide", {"session": MID}, PAGE_CALLER)
        rig.cli.entries = [entry(TOP), entry(MID, pid=None), entry(LOW)]     # listed `done`, no process
        await rig.sessions.poll_once(); await rig.sessions.poll_once()       # two whole reads
        two = Rig(tmp_path / "2", [entry(TOP), entry(MID, pid=None), entry(LOW)])  # the app started again
        two.adapters.record.record = _record(rig)                            # the same file
        await two.sessions.load_record(); await two.sessions.poll_once()
        return drawn(rig), drawn(two), two.adapters.record.record.entries[sid(MID)].state
    assert asyncio.run(body()) == ([TOP, LOW], [TOP, LOW], HIDDEN)


def test_hide_is_refused_while_the_row_s_wake_runs_and_a_pid_row_is_refused_in_words(tmp_path):
    # Catches: a row hidden while its wake resumes it (it comes back listed and hidden), or a row
    # known by its pid only taken for a conversation.
    async def body():
        rig = await restarted(tmp_path, before(), after())                   # L asleep
        rig.adapters.process_end.cli = rig.cli
        rig.join()
        gate, resume = asyncio.Event(), rig.cli.run_resume                   # the wake held at its resume

        async def held(line):
            """Held until the test lets it go."""
            await gate.wait()
            return await resume(line)
        rig.cli.run_resume = held
        await rig.table.call("select", {"session": L, "now": True}, PAGE_CALLER)  # the wake starts
        await rig.settle()
        during = await rig.table.call("hide", {"session": L}, PAGE_CALLER)
        gate.set(); await rig.settle()
        rig.cli.entries = [*after(), interactive(sessionId=None, pid=5353)]  # a row known by its pid only
        await rig.sessions.poll_once()
        pid_row = await rig.table.call("hide", {"session": "pid:5353"}, PAGE_CALLER)
        return during, pid_row
    during, pid_row = asyncio.run(body())
    assert during == {"ok": False, "error": "a bring is running: wait for its end"}
    assert pid_row == {"ok": False, "error": "hide: pid:5353 names no conversation (a row known by its process "
                                             "only): nothing was hidden"}


def test_the_selection_stays_where_the_person_moved_it_while_the_stop_ran(tmp_path):
    # Catches: a selection moved away from the row the person chose while a slow stop ran.
    async def body():
        rig = await three(tmp_path)
        stop = rig.cli.stop

        async def slow(session, cwd):
            """The person selects TOP while the stop runs."""
            await rig.table.call("select", {"session": TOP}, PAGE_CALLER)
            return await stop(session, cwd)
        rig.cli.stop = slow
        await rig.table.call("hide", {"session": MID}, PAGE_CALLER)
        return rig.hub.view.selected
    assert asyncio.run(body()) == TOP


def test_hide_from_the_control_endpoint_inside_the_quiet_period_is_refused_as_a_view_change(tmp_path):
    # Catches: an outside caller's hide moving the selection under the keys the person is typing.
    async def body():
        rig = await three(tmp_path)
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # the person pressed a key
        return await rig.table.call("hide", {"session": MID}, OUTSIDE), stops(rig)
    assert asyncio.run(body()) == ({"ok": False, "error": "the person is at the keys of HAIDES now: try again in a few seconds"}, [])
