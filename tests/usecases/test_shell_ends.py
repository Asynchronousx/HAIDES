"""What ends a shell, and what does not: its session hidden, deleted or gone
in a whole read; never a read with a problem, a row that changed its key, the last page leaving; all at once at the
app's stop; by itself (`exit`), which closes its drawer. The log holds two events and nothing typed or shown.
"""
import asyncio                                                               # one loop per test

from ade import launcher                                                     # the app's stop
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that cannot be read
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who asks
from tests.usecases.rig import entry, interactive                            # list entries
from tests.usecases.shell_rig import KEYS, ShellRig                          # the rig with its shells

OUTSIDE = Caller(Via.CONTROL, None, "made-up-caller")                 # a script of the person\'s


def test_a_read_with_a_problem_ends_no_shell_and_a_row_gone_from_a_whole_read_ends_its_own(tmp_path):
    # Catches: one list that times out under load hanging up every shell; a row gone that keeps its shell.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        await rig.shown(KEYS[0])                                             # a shell
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up timeout", CliResult(line, 1, "", ""))  # the next read fails
        await rig.sessions.poll_once()                                       # a read with a problem
        after_problem = rig.shell_ptys()[0].closed                           # still running?
        rig.cli.list_error, rig.cli.entries = None, [entry(KEYS[1]), entry(KEYS[2])]  # whole, without the first
        await rig.sessions.poll_once()                                       # a whole read
        return after_problem, rig.shell_ptys()[0].closed
    assert asyncio.run(body()) == (False, True)                              # kept, then ended


def test_a_row_that_changes_its_key_keeps_its_shell_selected_or_not(tmp_path):
    # Catches: a row woken under another key, or an interactive one moved by `/bg`, losing its shell (and
    # the job in it) with its old key; the selected one followed as the selection is.
    sid_a, sid_b = "00000000-0000-4000-8000-0000000000a1", "00000000-0000-4000-8000-0000000000b2"  # conversations
    async def body():
        rig = ShellRig(tmp_path, entries=[interactive(sessionId=sid_a, cwd="/home/user/project-1"),
                                          entry("000000b2", sessionId=sid_b), entry(KEYS[2])])  # three rows
        sink, _ = await rig.joined()                                         # a page
        await rig.shown("000000b2", sink)                                    # the background row's shell
        await rig.shown(f"sid:{sid_a}", sink)                                # the interactive row's, selected
        rig.cli.entries = [entry("000000a1", sessionId=sid_a), entry("000000c2", sessionId=sid_b), entry(KEYS[2])]
        await rig.sessions.poll_once()                                       # a whole read: both moved
        await rig.clock.advance(0)                                           # the shells' turn
        selected, part = rig.hub.view.selected, rig.hub.state()["shell"]     # followed
        await rig.selected("000000c2")                                       # the other row, under its new key
        other = rig.hub.state()["shell"]["running"]                          # its shell there
        return [p.closed for p in rig.shell_ptys()], selected, part["running"], other
    closed, selected, running, other = asyncio.run(body())                   # one run
    assert closed == [False, False] and selected == "000000a1"               # both kept; the selection followed
    assert running is True and other is True                                 # each shell under its row's new key


def test_the_last_page_leaving_ends_no_shell_and_a_new_page_gets_the_tail(tmp_path):
    # Catches: a reload or a closed window killing a running build.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        sink, page = await rig.joined()                                      # the only page
        await rig.shown(KEYS[0], sink)                                       # a shell, shown
        rig.shells.leave(page)                                               # the page goes
        shell = rig.shell_ptys()[0]                                          # its pty
        shell.emit(b"made-up line printed with no page\r\n")                 # the stand-in prints meanwhile
        again, _ = await rig.joined()                                        # a new page
        return shell.closed, again.got
    closed, got = asyncio.run(body())                                        # one run
    assert closed is False                                                   # it lives
    assert [what for what, _ in got] == ["frame", "frame", "frame", "bytes", "frame"]  # owner, size, reset, tail, end
    assert got[3][1].endswith(b"made-up line printed with no page\r\n") and got[4][1] == {"type": "tail"}


def test_an_outside_hide_and_a_delete_end_the_shell_of_their_session(tmp_path):
    # Catches (an accepted consequence): an accepted `hide` or `delete` leaving the
    # shell of a session the person no longer sees.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        sink, _ = await rig.joined()                                         # a page
        await rig.shown(KEYS[0], sink)                                       # row 1's shell
        await rig.shown(KEYS[1], sink)                                       # row 2's shell
        assert (await rig.table.call("hide", {"session": KEYS[0]}, OUTSIDE))["ok"]  # an outside caller hides row 1
        await rig.sessions.poll_once()                                       # a whole read
        assert (await rig.table.call("delete", {"session": KEYS[1]}, PAGE_CALLER))["ok"] is not None  # row 2 deleted
        rig.cli.entries = [entry(KEYS[0]), entry(KEYS[2])]                   # gone from the list
        await rig.sessions.poll_once()                                       # a whole read
        return [p.closed for p in rig.shell_ptys()]
    assert asyncio.run(body()) == [True, True]                               # both ended


def test_the_apps_stop_ends_every_shell_at_once(tmp_path):
    # Catches: twelve shells hung up one after the other, a minute of grace periods at the end.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        sink, _ = await rig.joined()                                         # a page
        for key in KEYS[:3]:                                                 # three shells
            await rig.shown(key, sink)                                       # started by the person
        gate = asyncio.Event()                                               # every close waits here
        for pty in rig.shell_ptys():                                         # each shell's pty
            pty.close_gate = gate                                            # a slow end
        stopping = asyncio.ensure_future(launcher.stop(rig.backend))         # the app ends
        await asyncio.sleep(0.05)                                            # every close has begun, none ended
        waiting = sum(1 for p in rig.shell_ptys() if not p.closed)           # all three still closing
        gate.set()                                                           # they end together
        await stopping                                                       # stopped
        return waiting, [p.closed for p in rig.shell_ptys()]
    assert asyncio.run(body()) == (3, [True, True, True])                    # at once, all ended


def test_a_shell_that_exits_closes_its_drawer_and_the_next_opening_starts_anew(tmp_path):
    # Catches: a drawer left on a dead shell, or an ended shell shown again.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        sink, _ = await rig.joined()                                         # a page
        await rig.shown(KEYS[0], sink)                                       # a shell, shown
        await rig.clock.advance(5)                                           # it ran a while
        rig.shell_ptys()[0].end(0)                                           # `exit`
        await rig.clock.advance(0)                                           # the pages follow
        closed = rig.hub.view.shell                                          # the drawer
        await rig.shells.show(True)                                          # the next opening
        return closed, len(rig.shell_ptys()), rig.hub.state()["shell"]["note"]
    assert asyncio.run(body()) == (False, 2, None)                           # closed, a new shell, nothing said


def test_the_log_holds_the_two_events_and_nothing_typed_or_shown(tmp_path):
    # Catches: a byte of a shell (a typed password, a printed secret) or its folder written to the log.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        sink, page = await rig.joined()                                      # a page
        await rig.shown(KEYS[0], sink)                                       # a shell
        rig.shells.report(page, "input", True)                               # the owner
        rig.shells.acknowledge(page, sink.frames("reset")[-1]["n"])          # the tail written
        rig.shells.type_in(page, b"made-up-secret-typed\r")                  # typed
        rig.shell_ptys()[0].emit(b"made-up-secret-shown\r\n")                # shown
        await rig.clock.advance(5)                                           # a while
        rig.shell_ptys()[0].end(0)                                           # `exit`
        return [e for e in rig.log.events if e[0].startswith("shell.")], repr(rig.log.events)
    events, everything = asyncio.run(body())                                 # one run
    assert events == [("shell.started", {"session": KEYS[0], "name": "made-up-shell"}),
                      ("shell.ended", {"session": KEYS[0], "code": 0})]      # the two, with their fields
    assert "made-up-secret" not in everything and "project-1" not in everything.split("shell.started")[-1]
