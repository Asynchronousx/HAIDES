"""The start of a CLI's server without a server: a test says how it ends, and reads what was started."""
from __future__ import annotations

import asyncio                                                               # a start takes its time
from typing import Callable, Mapping                                         # what a start does; an environment

from ade.adapters.outlive import Outlive                                     # what is faked
from ade.model.command_line import CliResult, CommandLine                    # a line, and how it ended


class FakeOutlive:
    """`code` and `says` are how a start ends; `does` is what it brings about."""
    ADAPTER = Outlive                                                        # checked against it

    def __init__(self, does: Callable[[], None] = lambda: None):
        """Every start succeeds and prints nothing."""
        self.started: list[CommandLine] = []                                 # every line, in order
        self.variables: list[dict[str, str]] = []                            # what each ran with
        self.code, self.says, self._does = 0, "", does                       # how it ends; what it does
        self.error: OSError | None = None                                    # raised when set: another system

    async def start(self, line: CommandLine, variables: Mapping[str, str], timeout_s: float, name: str) -> CliResult:
        """Recorded; then as the test said."""
        self.started.append(line)
        self.variables.append(dict(variables))
        await asyncio.sleep(0)                                               # others go on meanwhile
        if self.error is not None:                                           # nobody has built it here
            raise self.error
        if self.code == 0:                                                   # it runs now
            self._does()
        return CliResult(line, self.code, "", self.says)
