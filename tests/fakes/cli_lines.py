"""A described CLI's short lines without a CLI: a test says what each one prints, and reads which were run. Its program
is looked for on the disk, where a test has put one, or none.
"""
from __future__ import annotations

import asyncio                                                               # a line held by a test
from typing import Mapping, Sequence                                         # an environment; a line

from ade.adapters import _process                                            # the look along a PATH, as it is
from ade.adapters.cli_lines import CliLines                                  # what is faked
from ade.model.command_line import CliResult, CommandLine                    # a line, and how it ended


class FakeCliLines:
    """`prints` maps a line's words after its program to `(code, what it prints)`, or to a list of those, one for each
    run, the last one for all that follow. A line that is not there exits with 0 and prints nothing."""
    ADAPTER = CliLines                                                       # checked against it

    def __init__(self):
        """No line has an answer yet."""
        self.prints: dict[tuple[str, ...], object] = {}                      # by the words of a line
        self.ran: list[CommandLine] = []                                     # every line, in order
        self.variables: list[dict[str, str]] = []                            # what each ran with
        self.gate: asyncio.Event | None = None                               # held by a test
        self.wholes: list[bool] = []                                         # whether what it started ends with it
        self.busy = self.most = 0                                            # lines that run now; at most at one time

    async def program(self, name: str, variables: Mapping[str, str]) -> str | None:
        """As the real one on the first host."""
        return await asyncio.to_thread(_process.installed, name, variables, False)

    async def run(self, line: CommandLine, variables: Mapping[str, str], timeout_s: float,
                  within: Sequence[str] = (), whole: bool = False) -> CliResult:
        """Recorded, then answered as the test said."""
        self.ran.append(line)
        self.variables.append(dict(variables))
        self.wholes.append(whole)
        self.busy += 1
        self.most = max(self.most, self.busy)                                # how many ran at one time
        try:
            await (self.gate.wait() if self.gate else asyncio.sleep(0))      # as a program that takes its time
        finally:
            self.busy -= 1
        said = self.prints.get(line.argv[1:], (0, ""))
        if isinstance(said, list):                                           # another answer each time
            said = said.pop(0) if len(said) > 1 else said[0]
        return CliResult(line, said[0], said[1], "")
