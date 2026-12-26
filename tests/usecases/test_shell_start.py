"""The shell's start: the person's own program as a login shell, once a session, in the folder Files
shows, with the pty's environment; started by the person only; refused in words. On the fakes: the
program is the fake environment's made-up path and is never run.
"""
import asyncio                                                               # one loop per test

import pytest                                                                # a refusal raised

from ade import launcher                                                     # the app's start and stop
from ade.model.view import pick_worktree                                     # a worktree picked in Files
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who asks
from tests.fakes.env import SHELL_PROGRAM                                    # the fake environment's program
from tests.fakes.pty_bridge import FakePty                                   # a pty that cannot start
from tests.usecases.rig import entry                                         # a row in a folder never made
from tests.usecases.shell_rig import KEYS, ShellRig                          # the rig with its shells

OUTSIDE = Caller(Via.CONTROL, None, "made-up-caller")                 # a script of the person\'s


def test_a_shell_is_the_persons_program_as_a_login_shell_in_the_sessions_folder(tmp_path):
    # Catches: a shell run as something else than `<program> -l`, in another folder, with another environment; a
    # second shell started for a session that has one.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows in project-1
        await rig.shown(KEYS[0])                                             # the person shows the drawer
        await rig.shells.show(False)                                         # hidden
        await rig.shells.show(True)                                          # shown again: the same shell
        await rig.shells.show(None)                                          # toggled: hidden
        await rig.shells.show(None)                                          # toggled: shown
        return rig.shell_ptys(), rig.adapters.env.pty_environment(), rig.hub.view.shell
    ptys, environment, shown = asyncio.run(body())                           # one run
    assert len(ptys) == 1                                                    # once per session
    assert ptys[0].opened.argv == (SHELL_PROGRAM, "-l")                      # the program, as a login shell
    assert ptys[0].opened.cwd == "/home/user/project-1"                      # the folder Files shows
    assert ptys[0].opened.env == environment                                 # every pty's environment
    assert shown is True                                                     # the drawer as left


def test_a_picked_worktree_is_where_it_starts_and_a_later_pick_moves_nothing(tmp_path):
    # Catches: a shell started in the session's folder while Files shows another worktree; a shell restarted or moved
    # by a pick made after it started.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        rig.fs.add_dir("/home/user/project-1-wt")                            # a second worktree on the fake disk
        await rig.sessions.poll_once()                                       # listed
        rig.hub.apply(lambda view: pick_worktree(view, KEYS[0], "/home/user/project-1-wt"))  # Files shows it
        await rig.shown(KEYS[0])                                             # started there
        rig.hub.apply(lambda view: pick_worktree(view, KEYS[0], None))       # the session's own picked back
        await rig.clock.advance(0)                                           # the shells' turn
        await rig.shells.show(True)                                          # shown again
        return [(p.opened.cwd, p.closed) for p in rig.shell_ptys()]          # where each runs
    assert asyncio.run(body()) == [("/home/user/project-1-wt", False)]       # one, where it started, still running


def test_a_selection_an_outside_caller_or_a_start_starts_no_shell(tmp_path):
    # Catches: arrows passing over rows with the drawer shown, an outside `select` or `start --select`, the
    # app started with the drawer kept shown, or a `show` with no page open, starting the person's login shell.
    async def body():
        rig = ShellRig(tmp_path, rows=7)                                     # seven rows
        await rig.shown(KEYS[0])                                             # one shell, the drawer shown
        for key in KEYS[1:6]:                                                # five rows passed over by the arrows
            assert (await rig.table.call("select", {"session": key}, PAGE_CALLER))["ok"]  # as `↓` sends it
            await rig.clock.advance(0)                                       # the shells' turn
        assert (await rig.table.call("select", {"session": KEYS[6]}, OUTSIDE))["ok"]  # an outside caller
        await rig.clock.advance(0)                                           # the shells' turn
        start = asyncio.create_task(rig.table.call("start", {"folder": "/home/user/project-2", "select": True,
                                                              "model": "haiku", "effort": "low"}, OUTSIDE))  # selected
        await rig.settle()                                                   # its launch runs
        rig.pty.end(0)                                                       # and ends
        rig.cli.entries = rig.cli.entries + [entry("0000000f", cwd="/home/user/project-2")]  # its session is listed
        await rig.clock.advance(1.0)                                         # the start reads it; the shells' turn
        started = await start                                                # selected by the outside caller
        await rig.clock.advance(0)                                           # the shells' turn
        return len(rig.shell_ptys()), rig.hub.view.shell, (started["ok"], rig.hub.view.selected)
    count, shown, started = asyncio.run(body())                              # one run
    assert started == (True, "0000000f")                                     # started and selected from outside
    assert count == 1 and shown is False                                     # the person's one; a new session's: closed


def test_a_start_of_the_app_with_the_drawer_kept_starts_no_shell(tmp_path):
    # Catches: `View.shell` kept true in the layout starting a shell at the app's start, before any page.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        rig.store.layout = {"selected": KEYS[0], "shell": True}              # left with the drawer shown
        rig.store.settings = {"start": "as_left"}                            # «Open on»: as left, the start under test
        await launcher.start(rig.backend)                                    # the app's start
        await rig.clock.advance(1)                                           # the shells' turn, a poll
        shown, part = rig.hub.view.shell, rig.hub.state()["shell"]           # restored; what the drawer says
        await launcher.stop(rig.backend)                                     # ended
        return len(rig.shell_ptys()), shown, part
    count, shown, part = asyncio.run(body())                                 # one run
    assert count == 0 and shown is True                                      # none started; the drawer kept
    assert part["running"] is False and part["words"] == "no shell here: ↵ or a click starts one"  # said


def test_with_no_page_open_no_shell_starts(tmp_path):
    # Catches: a shell started with no window to show it (a command replayed, a caller of the use case).
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        await rig.selected(KEYS[0])                                          # selected, no page joined
        with pytest.raises(RuntimeError) as refused:                         # said in words
            await rig.shells.show(True)                                      # the person's command
        return str(refused.value), len(rig.shell_ptys())
    assert asyncio.run(body()) == ("shell: no page is open: a shell starts from a window", 0)


def test_refused_with_nothing_selected_and_at_the_bound(tmp_path):
    # Catches: a shell started for no session, or past `SHELLS_MAX`, or a refusal not said in the drawer too.
    async def body():
        rig = ShellRig(tmp_path, rows=13)                                    # thirteen rows
        sink, _ = await rig.joined()                                         # a page
        await rig.sessions.poll_once()                                       # listed, nothing selected
        with pytest.raises(RuntimeError) as none:                            # nothing selected
            await rig.shells.show(True)                                      # the person's command
        for key in KEYS[:12]:                                                # twelve shells
            await rig.shown(key, sink)                                       # each started by the person
        with pytest.raises(RuntimeError) as bound:                           # the thirteenth
            await rig.shown(KEYS[12], sink)                                  # refused
        await rig.clock.advance(0)                                           # pushed
        return str(none.value), str(bound.value), rig.hub.state()["shell"]["note"], len(rig.shell_ptys())
    none, bound, note, count = asyncio.run(body())                           # one run
    assert none == "shell: no session is selected"                           # said
    assert bound == note == "shell: 12 shells run already: `exit` in one, or hide its session, to free one"
    assert count == 12                                                       # the bound


def test_a_folder_gone_is_refused_in_words(tmp_path):
    # Catches: a shell started in a folder that is gone (the system would refuse later, unsaid).
    async def body():
        rig = ShellRig(tmp_path, entries=[entry(KEYS[0], cwd="/home/user/made-up-gone")])  # its folder is gone
        with pytest.raises(RuntimeError) as refused:                         # said
            await rig.shown(KEYS[0])                                         # the person's command
        return str(refused.value), len(rig.shell_ptys())
    assert asyncio.run(body()) == ("shell: the folder /home/user/made-up-gone is gone: no shell started", 0)


class _Refused(FakePty):
    """A pty whose program is not there: the system's refusal at open."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Refused as the system refuses a missing program."""
        raise FileNotFoundError(2, "No such file or directory", argv[0])     # the program's path


def test_a_program_that_cannot_start_or_ends_at_once_is_said_in_words(tmp_path):
    # Catches: a program that cannot start, or a `nologin` shell that ends at once, closing the drawer
    # unsaid, or another program tried down the chain.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        rig.next_pty = _Refused                                              # this start's pty cannot start
        with pytest.raises(RuntimeError) as refused:                         # said
            await rig.shown(KEYS[0])                                         # the person's command
        await rig.shells.show(True)                                          # started
        rig.shell_ptys()[-1].end(1)                                          # and ends at once, code 1
        await rig.clock.advance(0)                                           # the pages follow
        opened = [p for p in rig.ptys if isinstance(p, _Refused)]            # the one that could not start
        return str(refused.value), rig.hub.state()["shell"]["note"], rig.hub.view.shell, len(rig.shell_ptys()), opened
    refused, note, shown, count, opened = asyncio.run(body())                # one run
    assert refused.startswith(f"shell: {SHELL_PROGRAM} could not start in ") and "it was not found. " in refused
    assert len(opened) == 1                                                  # no other program tried down the chain
    assert note == "shell: made-up-shell ended at once (exit code 1)" and shown is False and count == 1
