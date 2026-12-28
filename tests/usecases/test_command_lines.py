"""Start, stop, restart and attach issue exactly their command lines, each in its working
directory. The fake CLI and the fake pty record the line and its folder; the expected lines are
written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # a session that runs, and one that does not

from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

FOLDER = "/home/user/project-1"                                              # where the new session runs
INLINE = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'           # the launch settings, dark palette
LAUNCH = ("claude", "--bg", "--model", "haiku", "--effort", "low", "--settings", INLINE, "--",  # no --session-id
          "made-up first prompt")                                            # the prompt last; CHOICE's two values


def test_start_for_person_and_for_caller(tmp_path):
    # Catches: a launch line with a session id, without the model and the effort it was given, settings
    # written to a file, the prompt before `--`, another theme; a start run in the backend's folder instead of the one
    # chosen; the two ways in differing.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a", cwd="/home/user/project-9")])  # a session elsewhere
        await rig.sessions.poll_once()                                       # listed
        rig.terminal.join(Sink())                                            # a page shows the pane
        start = asyncio.create_task(rig.lifecycle.start_for_person(FOLDER + "/", "made-up first prompt", **CHOICE))
        await rig.settle()                                                   # the launch runs in the pane's pty
        launch = rig.pty                                                     # what it was opened on
        assert (launch.opened.argv, launch.opened.cwd) == (LAUNCH, FOLDER)   # the line, in the chosen folder
        assert launch.opened.env == {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path / "home"),
                                     "TERM": "xterm-256color", "COLORTERM": "truecolor"}  # the pty's environment
        rig.cli.entries = rig.cli.entries + [entry("0000000c")]              # the new session is listed
        launch.end(0)                                                        # the launch ends
        assert (await start).row.key == "0000000c"                           # found by difference
        assert ("run_launch", FOLDER) not in rig.cli.calls                   # a person's launch never runs without a pty
        rig.cli.outcomes["run_launch"] = (1, "", "made-up launch failure\n")  # the caller's launch fails
        started = await rig.lifecycle.start_for_caller(FOLDER, "made-up first prompt", False, "made-up caller", **CHOICE)
        caller_line = rig.cli.lines[[n for n, _c in rig.cli.calls].index("run_launch")]  # the caller's launch
        assert (caller_line.argv, caller_line.cwd) == (LAUNCH, FOLDER)       # the very same line and folder
        assert (started.row, started.error) == (None, "made-up launch failure")  # its text, as written
    asyncio.run(body())


def test_stop_restart_attach(tmp_path):
    # Catches: a stop, restart or attach run from another folder (a session restarted elsewhere answers «not
    # trusted»), against another id, or with another subcommand.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a", cwd="/home/user/project-9")])  # one session, in its own folder
        await rig.sessions.poll_once()                                       # listed
        row = rig.row("0000000a")                                            # as the page names it
        await rig.lifecycle.stop(row)                                        # stop
        await rig.lifecycle.restart(row)                                     # restart
        run = [line for line in rig.cli.lines if line.argv[1] in ("stop", "respawn")]  # the two commands
        assert [(line.argv, line.cwd) for line in run] == [(("claude", "stop", "0000000a"), "/home/user/project-9"),
                                                           (("claude", "respawn", "0000000a"), "/home/user/project-9")]
        rig.terminal.join(Sink())                                            # a page shows the pane
        await rig.terminal.attach(row, explicit=True)                        # attach
        assert (rig.pty.opened.argv, rig.pty.opened.cwd) == (("claude", "attach", "0000000a"), "/home/user/project-9")
    asyncio.run(body())


@pytest.mark.parametrize("pid, given", [(4242, "1"), (None, None)], ids=["runs", "does not run"])
def test_only_the_attach_to_a_running_session_is_told_how_to_show_a_link(tmp_path, pid, given):
    # Catches: the variable on an attach that wakes the session, which may start Claude Code's service with it; or an
    # attach decided from a row that lost its process.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a", pid=pid)])                    # one session
        await rig.sessions.poll_once()                                       # listed
        rig.terminal.join(Sink())                                            # a page shows the pane
        await rig.terminal.attach(rig.row("0000000a"), explicit=True)        # a person opens it
        assert rig.pty.opened.argv == ("claude", "attach", "0000000a")
        assert rig.pty.opened.env.get("FORCE_HYPERLINK") == given
    asyncio.run(body())
