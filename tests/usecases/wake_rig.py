"""What the bring's use-case tests share: the rig with an interactive row of the conversation S
selected by a page, the fake hang-up wired to end its entry, the command `bring` as the card's second press sends it,
and the pane's card, the commands run and the resume lines, read back. Nothing here runs `claude`."""
from __future__ import annotations

import asyncio                                                               # the bring runs in a task

from ade.model.command_line import CliError, CliResult, CommandLine          # a list that cannot be read
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from ade.usecases.wake import Wake                                           # the use case, built over the rig's parts
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

S = "00000000-0000-4000-8000-0000000000b1"                                   # the conversation (rig.interactive's)
KEY, BG, PID, HERE = f"sid:{S}", "000000b1", 5151, "/home/user/project-2"    # its row, its row here, its pid, folder
MID = entry("00000002", cwd="/home/user/project-1", startedAt=1794508150000)  # started between
OLD = entry("00000001", cwd="/home/user/project-1")                          # the oldest
BROUGHT = entry(BG, pid=6161, cwd=HERE, sessionId=S, state="blocked", status="idle", startedAt=1794508200000)
COPY = entry("000000c1", pid=6262, cwd=HERE, state="blocked", startedAt=1794508300000)  # another conversation, here
DARK = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'             # LAUNCH_SETTINGS["dark"], compact
UNREAD = CliError("`claude agents --json --all` failed with exit code 1: made-up",
                  CliResult(CommandLine(("claude", "agents"), "/"), 1, "", "made-up"))  # a list that cannot be read


async def ready(tmp_path, entries: "list | None" = None) -> Rig:
    """The rig: the interactive row of S (and two others) listed, selected by a page; a page shows the pane; the fake
    hang-up ends its entry."""
    rig = Rig(tmp_path, entries or [interactive(pid=PID, cwd=HERE), MID, OLD])  # S between two rows
    rig.adapters.process_end.cli = rig.cli                                   # a hang-up ends its entry in the list
    rig.settings.load()                                                      # the defaults, pushed
    rig.join()                                                               # a page
    await rig.sessions.poll_once()                                           # the first read
    await rig.table.call("select", {"session": KEY}, PAGE_CALLER)            # an arrow onto it
    await rig.settle()                                                       # its card
    return rig                                                               # for the case


def wake(rig) -> Wake:
    """A use case over the rig's own parts (for a row the command could not name)."""
    return Wake(rig.sessions, rig.lifecycle, rig.terminal, rig.hub, rig.adapters.process_end, rig.clock)


def bring(rig, caller=PAGE_CALLER, key: str = KEY) -> asyncio.Task:
    """The command `bring`, as the card's second press sends it, in a task of its own."""
    return asyncio.ensure_future(rig.table.call("bring", {"session": key}, caller))


def card(rig) -> "str | None":
    """The pane's card as pushed: its kind, or None."""
    c = rig.hub.state()["terminal"]["card"]                                  # as pushed
    return c["kind"] if c else None                                          # its kind


def lines(rig) -> "list[str] | None":
    """The pane's card's lines as pushed, or None."""
    c = rig.hub.state()["terminal"]["card"]                                  # as pushed
    return c["lines"] if c else None                                         # its lines


async def until_done(rig, task, step: float = 0.5, limit: int = 80):
    """Advance the fake clock until `task` ends; its result."""
    for _ in range(limit):                                                   # bounded
        await rig.settle()                                                   # what it started
        if task.done():                                                      # answered
            return task.result()                                             # the table's answer
        await rig.clock.advance(step)                                        # time passes
    raise AssertionError("the bring never ended")                            # a failure, not a hang


def resumed(rig) -> list:
    """The resume lines run, as (argv, cwd)."""
    return [(list(line.argv), line.cwd) for line in rig.cli.lines if line.argv[1:2] == ("--resume",)]


def sent(rig) -> list[str]:
    """Every command of `claude` run but the list, by name: what reached a session."""
    return [name for name, _ in rig.cli.calls if name != "list_raw"]         # resume, stop, respawn…
