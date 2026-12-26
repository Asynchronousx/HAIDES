"""Where the program of a described CLI is, and its short lines, run without a terminal: its server's start and its
check, its list, who is signed in. Both in the host's own way (`adapters.hosted`).

A line is bounded in time and in bytes, and always an answer: a program that is not there, that fails or that hangs is
a `CliResult` with what it said, never an exception. A program is named by the path where it is found, a link as it is:
a version manager's program knows what to run by the name it was called with.
"""
from __future__ import annotations

import asyncio                                                               # the disk, off the loop
from typing import Callable, Mapping, Sequence                               # an environment; a line as it is run

from ade.adapters import _process                                            # the first host's way to run a program
from ade.model.command_line import CliResult, CommandLine                    # a line, and how it ended
from ade.model.unstarted import unstarted                                    # why nothing ran, and what to do

LONGEST = 1024 * 1024                                                        # bytes: a list of some thousand sessions


class CliLines:
    """Finds a program, runs a line and reads what it printed."""

    def __init__(self, run: Callable | None = None, installed: Callable | None = None):
        """`run` and `installed`: the host's own (`adapters.hosted`); None: `_process`'s, read at each call."""
        self._run, self._installed = run, installed

    async def program(self, name: str, variables: Mapping[str, str]) -> str | None:
        """Where the program `name` is now, on the PATH of `variables`: what a run would start; None when it is not
        there. The disk is asked, and nothing is run."""
        return await asyncio.to_thread(self._installed or _process.installed, name, variables, False)  # links stay

    async def run(self, line: CommandLine, variables: Mapping[str, str], timeout_s: float,
                  within: Sequence[str] = (), whole: bool = False) -> CliResult:
        """`line` with `variables` alone; `within`: what stands before it, for a program that starts another
        (`adapters/outlive`), told in no result. A code of None: it was ended after `timeout_s`, and for a line that only
        asks (`whole`) all that it had started as well."""
        try:
            ran = await (self._run or _process.run)([*within, *line.argv], line.cwd, variables, timeout_s, LONGEST,
                                                    whole)
        except OSError as error:                                             # not there, no rights, no such folder
            code = 126 if isinstance(error, PermissionError) else 127        # as a shell reports it
            return CliResult(line, code, "", unstarted(line.argv[0], line.cwd, error))
        except ValueError as error:                                          # an argument no program can be given
            return CliResult(line, 126, "", f"{line.argv[0]} could not start: {error}")
        return CliResult(line, ran.code, ran.stdout.decode("utf-8", "replace"), ran.stderr.decode("utf-8", "replace"))
