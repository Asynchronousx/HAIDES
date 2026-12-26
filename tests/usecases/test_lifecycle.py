"""`usecases/lifecycle` beside the gates: stop and restart in the session's folder with the list read again, the
cap for callers only, a start's folder, a list that cannot be read before a start, a caller's launch that failed.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # raised errors

from ade.model.acted import folder_path                                      # a start's folder
from ade.model.command_line import CliError, CliResult, CommandLine          # a failing list
from ade.model.settings import Settings                                      # a cap a person set
from ade.usecases.lifecycle import CapReached                                # under test
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort


def test_stop_and_restart_run_in_the_sessions_folder_then_read_the_list(tmp_path):
    """Each is one command in the row's `cwd`, then one read of the list; the result is as written."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a", cwd="/home/user/project-9")])  # one session
        await rig.sessions.poll_once()                                       # listed
        rig.cli.outcomes["respawn"] = (0, "made-up: respawned\n", "")        # what Claude Code prints
        start = len(rig.cli.calls)                                           # what ran so far
        stopped = await rig.lifecycle.stop(rig.row("0000000a"))              # stop
        restarted = await rig.lifecycle.restart(rig.row("0000000a"))         # restart
        assert rig.cli.calls[start:] == [("stop", "/home/user/project-9"), ("list_raw", str(tmp_path / "home")),
                                         ("respawn", "/home/user/project-9"), ("list_raw", str(tmp_path / "home"))]
        assert (stopped.code, restarted.stdout) == (0, "made-up: respawned\n")  # as written
    asyncio.run(body())


def test_cap_binds_callers_only_and_counts_live_background_sessions(tmp_path):
    """No cap: never refused. A cap of 2 with two live background sessions refuses a caller's start before any
    launch runs; a session with no process and an interactive one do not count."""
    async def body():
        live = [entry("0000000a"), entry("0000000b"), entry("0000000c", pid=None)]  # two live, one not running
        rig = Rig(tmp_path, live)                                            # listed
        await rig.sessions.poll_once()                                       # read
        assert rig.lifecycle.cap_allows(rig.sessions.rows(), None) is True   # no cap by default
        assert rig.lifecycle.cap_allows(rig.sessions.rows(), 3) is True      # two below three
        assert rig.lifecycle.cap_allows(rig.sessions.rows(), 2) is False     # two reach two
        rig.settings.get = lambda: Settings(cap=2)                           # a person set the cap (the settings panel)
        with pytest.raises(CapReached, match="the cap of 2 live background sessions is reached"):
            await rig.lifecycle.start_for_caller("/home/user/project-1", None, False, "made-up caller", **CHOICE)
        assert ("run_launch", "/home/user/project-1") not in rig.cli.calls   # nothing was launched
    asyncio.run(body())


def test_a_start_needs_an_absolute_folder_and_a_readable_list(tmp_path):
    """A relative folder is refused; a list that cannot be read before the launch refuses it (the new session
    could not be told apart); a launch that failed answers its own text."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        assert folder_path("/home/user/x/../y/") == "/home/user/x/../y/"     # never collapsed lexically
        with pytest.raises(ValueError, match="the folder must be an absolute path, not '~/x'"):
            await rig.lifecycle.start_for_caller("~/x", None, False, "made-up caller")
        rig.cli.outcomes["run_launch"] = (1, "", "Workspace not trusted when dispatching a background session\n")
        started = await rig.lifecycle.start_for_caller("/home/user/project-1", None, False, "made-up caller", **CHOICE)
        assert (started.row, started.error) == (None, "Workspace not trusted when dispatching a background session")
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # it fails now
        with pytest.raises(RuntimeError, match="could not be read before the launch: made-up list failure"):
            await rig.lifecycle.start_for_caller("/home/user/project-1", None, False, "made-up caller", **CHOICE)
        assert [n for n, _cwd in rig.cli.calls].count("run_launch") == 1     # only the trusted-folder attempt ran
    asyncio.run(body())
