"""What each command of the table runs in the end, frozen: the lines of `claude`, in order, each with its folder,
and the lines opened in the pane, from the same call a page or an outside caller makes. Would catch: a command that
reaches Claude Code by another line, from another folder, once more or once less, whatever the code between the two.

The list's own reads are left out (their number follows the waits, not the command). Every line is written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case a command

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page's caller, an outside one
from tests.usecases.resume_rig import NEW, folder_rig                        # a folder with a past conversation
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.wake_rig import DARK, HERE, KEY as THERE, S, bring, ready as bring_rig, until_done  # a bring

A, OWN = "0000000a", "/home/user/project-9"                                  # a listed session, its folder
IN, HOME = "/home/user/project-1", "home"                                    # where a start runs; the home, under the rig
OUTSIDE = Caller(Via.CONTROL, None, "made-up caller")                 # a script of the person\'s
PICKED = {"model": "opus", "effort": "high"}                                 # a start's two choices
CASES = [                                                                    # command, its arguments, the caller, the
    ("stop", {"session": A}, PAGE_CALLER, [(("stop", A), OWN)], []),         # lines run, the lines in the pane
    ("restart", {"session": A}, PAGE_CALLER, [(("respawn", A), OWN)], []),
    ("delete", {"session": A}, PAGE_CALLER, [(("rm", A), OWN)], []),
    ("hide", {"session": A}, PAGE_CALLER, [(("stop", A), OWN)], []),
    ("logs", {"session": A}, OUTSIDE, [(("logs", A), OWN)], []),
    ("select", {"session": A, "open": True}, PAGE_CALLER, [], [(("attach", A), OWN)]),
    ("start", {"folder": IN, "prompt": "do it", **PICKED}, OUTSIDE,
     [(("--bg", "--model", "opus", "--effort", "high", "--settings", DARK, "--", "do it"), IN)], []),
    ("start", {"folder": IN, "model": "auto", "effort": "auto"}, PAGE_CALLER, [],
     [(("--bg", "--settings", DARK), IN)]),
    ("agent-view", {"folder": IN, **PICKED}, PAGE_CALLER, [],
     [(("agents", "--settings", DARK, "--model", "opus", "--effort", "high"), IN)]),
    ("account-login", {}, PAGE_CALLER, [], [(("auth", "login"), HOME)]),
]


def run(rig) -> list:
    """The lines run without a pty, the list's reads left out: (the words after `claude`, the folder)."""
    assert all(line.argv[0] == "claude" for line in rig.cli.lines)           # one program
    return [(line.argv[1:], line.cwd) for line in rig.cli.lines if line.argv[1:2] != ("agents",)]  # in order


def opened(rig) -> list:
    """The lines opened in the pane, in order: (the words after `claude`, the folder)."""
    ptys = [pty.opened for pty in rig.ptys if pty.opened]                    # each pty that was opened
    assert all(o.argv[0] == "claude" for o in ptys)                          # one program
    return [(o.argv[1:], o.cwd) for o in ptys]                               # in order


async def ended(rig, task) -> None:
    """Run `task` to its end, or for a while: a person's start lasts as long as its launch, which never ends here."""
    for _ in range(60):                                                      # bounded
        await rig.settle()                                                   # what it started
        if task.done():                                                      # answered
            return                                                           # its lines were run
        await asyncio.sleep(0.002)                                           # a transcript is read in a worker thread
        await rig.clock.advance(0.5)                                         # time passes
    task.cancel()                                                            # a launch still in the pane


@pytest.mark.parametrize("name, args, caller, lines, pane", CASES, ids=[f"{c[0]}-{n}" for n, c in enumerate(CASES)])
def test_a_command_runs_its_frozen_lines(tmp_path, name, args, caller, lines, pane):
    """One session listed, a page open, the command sent once: every line it ran, and every one it opened."""
    async def case():
        rig = Rig(tmp_path, [entry(A, cwd=OWN)])                             # one running session
        rig.settings.load()                                                  # the dark palette
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page shows the pane
        await ended(rig, asyncio.ensure_future(rig.table.call(name, args, caller)))  # as it is sent
        return rig
    rig = asyncio.run(case())                                                # one loop
    home = [(words, str(tmp_path / HOME) if folder == HOME else folder) for words, folder in pane]  # the rig's home
    assert (run(rig), opened(rig)) == (lines, home)                          # no more, no less, in this order


@pytest.mark.parametrize("name, lines, pane", [
    ("resume", [("--resume", NEW, "--bg", "--settings", DARK)], []),         # without a pty
    ("trust", [], [("--resume", NEW, "--bg", "--settings", DARK)])])         # in the pane, where Claude Code asks
def test_a_past_conversation_continues_by_its_frozen_line(tmp_path, name, lines, pane):
    """`resume` and `trust` of the same conversation: the same line, run in one, opened in the other."""
    async def case():
        rig, folder = await folder_rig(tmp_path)                             # its transcripts
        rig.settings.load()                                                  # the dark palette
        rig.join()                                                           # a page shows the pane
        call = rig.table.call(name, {"session_id": NEW, "folder": folder}, PAGE_CALLER)  # the panel's press
        await ended(rig, asyncio.ensure_future(call))                        # sent once
        return rig, folder
    rig, folder = asyncio.run(case())                                        # one loop
    assert (run(rig), opened(rig)) == ([(w, folder) for w in lines], [(w, folder) for w in pane])  # in its folder


def test_a_bring_resumes_by_its_frozen_line(tmp_path):
    """A session open in another terminal: hung up there, then one resume here, in its folder."""
    async def case():
        rig = await bring_rig(tmp_path)                                      # selected, its card shown
        await until_done(rig, bring(rig))                                    # the card's second press
        return rig
    rig = asyncio.run(case())                                                # one loop
    assert THERE == f"sid:{S}"                                               # the key of a session with no short id
    assert run(rig) == [(("--resume", S, "--bg", "--settings", DARK), HERE)]  # one line, there
