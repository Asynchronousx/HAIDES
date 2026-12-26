"""Claude Code's program, one for every account: what it printed as its version, asked once for all of them.

The default account's check asks each time, as it always did, and what it was told is kept here. Another account runs
the same program: it takes what is kept, waits for an ask under way, and asks by itself only when nobody has asked yet.
"""
from __future__ import annotations

import asyncio                                                               # one ask at a time

from ade.adapters.claude.cli import ClaudeCli                                # who asks
from ade.model.command_line import CliError                                  # it did not answer


class Program:
    """What `claude --version` printed last, or how it failed."""

    def __init__(self):
        """Nobody has asked yet."""
        self._last: str | CliError | None = None                             # the line, or the failure
        self._asking = asyncio.Lock()                                        # who comes meanwhile waits

    async def asked(self, cli: ClaudeCli, home: str) -> str:
        """Asked now (`ClaudeCli.version`, run in `home`): the first line it printed, kept; so is a failure, raised as
        it was."""
        async with self._asking:                                             # the others read this answer
            return await self._ask(cli, home)                                # one bounded run

    async def known(self, cli: ClaudeCli, home: str) -> str:
        """What was printed last, with no run; asked now by the first who comes. A failure is raised again: a program
        that cannot start for one account starts for none."""
        async with self._asking:                                             # an ask under way ends first
            if self._last is None:                                           # nobody has asked
                return await self._ask(cli, home)                            # once
            if isinstance(self._last, CliError):                             # no line to read
                raise CliError(str(self._last), self._last.result)           # in its own words
            return self._last                                                # as printed

    async def _ask(self, cli: ClaudeCli, home: str) -> str:
        """The run itself, its answer kept whichever it is."""
        try:
            self._last = await cli.version(home)                             # the first line
        except CliError as error:                                            # absent, or it failed
            self._last = error                                               # an answer too
            raise                                                            # as it was
        return self._last                                                    # as printed
