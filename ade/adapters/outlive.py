"""Starts a CLI's server so that it goes on when the app is gone: the sessions live in it, not in the app.

A server puts itself in the background, but it stays in the group of processes its starter belongs to, and the system
ends such a group whole: when the person signs out of it, when memory runs short, when the app's own unit is stopped. So
on Linux the line is run in a unit of its own (`systemd-run --user --scope`), which lives as long as one process in it.
Where there is no such service to ask, as on a Mac, the line runs in a session of its own, which is as much as any
terminal does: seen there with Codex's and OpenCode's servers, both still running after the app had ended. On Windows
it is a start like any other (`adapters/windows/run`): in a group of its own, with no window, and in no job of this
app's, whose end would end it too.
The unit's program runs the line itself: what is printed, and the exit code, are the line's own.
"""
from __future__ import annotations

from typing import Mapping                                                   # an environment

from ade.adapters.cli_lines import CliLines                                  # how a line is run
from ade.model.command_line import CliResult, CommandLine                    # a line, and how it ended

UNIT = ("systemd-run", "--user", "--scope", "--quiet", "--collect")          # a scope: gone by itself when it is empty
AS_WRITTEN = "--expand-environment=no"                                       # newer versions read a `$` in the line
                                                                             # else; older ones refuse this word
TRIAL = CommandLine(("true",), "/")                                          # does nothing: whether a unit can be had
TRIAL_S = 5.0                                                                # a session bus that does not answer


class Outlive:
    """On every system."""

    def __init__(self, lines: CliLines):
        """`lines` runs what is started here."""
        self._lines = lines                                                  # bounded, and always an answer
        self._within: tuple[str, ...] | None = None                          # what stands before a line; None: untried

    async def start(self, line: CommandLine, variables: Mapping[str, str], timeout_s: float, name: str) -> CliResult:
        """Run `line`, which starts a server and comes back, with `variables` alone. `name`: what the unit is called in
        the system's own lists. Whether the server runs is not said here: it is asked of the CLI."""
        if self._within is None:                                             # the first server of this app
            self._within = await self._unit(variables)                       # tried once
        within = (*self._within, f"--description={name}", "--") if self._within else ()  # its unit, or none
        return await self._lines.run(line, variables, timeout_s, within)     # the line's own words and code

    async def _unit(self, variables: Mapping[str, str]) -> tuple[str, ...]:
        """How a unit is asked for here: with the line taken as written, else as older versions do by themselves; empty
        when none can be had (no such program, a container, no session bus)."""
        for asked in ((*UNIT, AS_WRITTEN), UNIT):                            # the newer way first
            if (await self._lines.run(TRIAL, variables, TRIAL_S, (*asked, "--"))).code == 0:  # it did nothing, well
                return asked                                                 # so for every server
        return ()                                                            # a session of its own is left
