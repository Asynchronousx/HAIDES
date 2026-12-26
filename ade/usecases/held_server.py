"""The server of a described CLI on one account, where its sessions live: made to run before one of them is opened, and
asked whether it does. A CLI whose server does not run opens its session all the same and does not say that it will end
with its terminal; so the app says it, and only the CLI's own check line is believed.

A program that hangs is not waited for: `late` says so after `SAID_S`, for the window, and after `GIVE_UP_S` whoever
asked for a session is told in words.

On Windows only a server that its CLI cannot do without (`needed`) is started. A CLI that opens its sessions without
one, as Codex, was tried there without: its session ends with the window, and its row says so.
"""
from __future__ import annotations

import asyncio                                                               # one start at a time
from typing import Callable, Mapping                                         # who is told; an environment

from ade.adapters.cli_lines import CliLines                                  # the check
from ade.adapters.clock import Clock                                         # how old an answer is; the rests
from ade.adapters.log import Log                                             # events, never what a CLI printed
from ade.adapters.outlive import Outlive                                     # the start
from ade.model.cli_description import Description                            # the lines
from ade.model.command_line import CommandLine                               # what is run, and where
from ade.model.held.words import no_answer, no_server, not_started_here, slow  # what is said of one that hangs
from ade.model.path_form import LINUX, WINDOWS                               # the systems' names
from ade.model.terminal.safe_text import one_line                            # a CLI's own words, made safe
from ade.usecases.held_parts import CannotOpen                               # no terminal, in words

SAID_S, GIVE_UP_S = 10.0, 60.0                                               # said so late; given up then, whatever
                                                                             # goes on: a start is never waited for longer
CHECK_S = 10.0                                                               # a line that prints one word
ASKS, BETWEEN_S = 4, 0.5                                                     # once started: how often, how far apart
FRESH_S = 5.0                                                                # «it runs» stands so long: several
                                                                             # views are opened one after another


class HeldServer:
    """One CLI's, on one account."""

    def __init__(self, described: Description, lines: CliLines, outlive: Outlive, clock: Clock, log: Log,
                 heard: Callable[[], None] = lambda: None, host: str = LINUX):
        """Nothing is asked or started. `heard`: told when `late` is another; `host`: the system this is."""
        self._here = host != WINDOWS or described.server is None or described.server.needed  # it is started here
        self._described, self._lines, self._outlive = described, lines, outlive  # what to run, and how
        self._clock, self._log, self._heard = clock, log, heard              # the outside world; who shows it
        self._ran: float | None = None                                       # when it was last seen to run
        self._gave_up: float | None = None                                   # when it was last given up
        self._lock = asyncio.Lock()                                          # two sessions opened at once start one
        self.late: str | None = None                                         # what the window says while it is waited for

    async def up(self, program: str, variables: Mapping[str, str], home: str) -> str:
        """Make it run. Empty when it does; else why not, in words a person can read: what is opened now ends with its
        terminal. `CannotOpen`, in words too, when `GIVE_UP_S` passed and the program answered nothing at all: its
        terminal would stay empty."""
        if self._described.server is None:                                   # this CLI has none
            return f"{self._described.label} keeps a session only while its terminal is open"
        async with self._lock:                                               # the second one finds it running
            if self._since(self._ran) < FRESH_S:                             # asked just now
                return ""
            if self._since(self._gave_up) < FRESH_S:                         # nor is it waited for twice
                raise self._no_answer()
            slow = self._clock.call_later(SAID_S, self._slow)                # said while it goes on
            try:
                return await self._made_to_run(program, variables, home)
            finally:                                                         # it runs, or who asked is told
                slow.cancel()
                self._say(None)

    async def _made_to_run(self, program: str, variables: Mapping[str, str], home: str) -> str:
        """`up` once it is known that somebody has to ask, all of it within `GIVE_UP_S`."""
        server, until = self._described.server, self._clock.monotonic() + GIVE_UP_S  # its lines; the end
        check = CommandLine((program, *server.check), home)                  # what it prints is known by one word
        first = await self._runs(check, variables, until)
        if first:                                                            # since before, or started by a person
            return ""
        line = CommandLine((program, *server.start), home)                   # comes back once it runs
        if not self._here:
            return not_started_here(self._described, line.argv)
        try:                                                                 # time is kept to ask once more
            ran = await self._outlive.start(line, variables, self._left(until) - CHECK_S,
                                            f"{self._described.label} server")
        except OSError as error:                                             # not by this app, on this system
            return f"{error}; start it yourself with `{' '.join(line.argv)}`"  # what a person can do instead
        answered = first is not None or ran.code is not None                 # any word of it, so far
        for _ in range(ASKS):                                                # it may say so before it is ready
            if self._left(until) <= 0:                                       # given up
                break
            runs = await self._runs(check, variables, until)
            if runs:
                self._log.event("held.server", name=self._described.name, outcome="started")
                return ""
            answered = answered or runs is not None
            await self._rest(BETWEEN_S)
        self._log.event("held.server", name=self._described.name, outcome="refused", code=ran.code)  # never its words
        if not answered:                                                     # it hangs, whatever it is asked
            self._gave_up = self._clock.monotonic()
            raise self._no_answer()
        said = one_line(f"{ran.stderr}\n{ran.stdout}")                       # its own words
        return said or (no_server(self._described, GIVE_UP_S) if ran.code is None else
                        f"{self._described.label} did not start its server")

    def _no_answer(self) -> CannotOpen:
        """What who asked for a terminal is told of a program that hangs."""
        return CannotOpen(no_answer(self._described, self._described.server.check, GIVE_UP_S))

    def _slow(self) -> None:
        """`SAID_S` passed and it is still waited for."""
        self._say(slow(self._described.label, SAID_S, GIVE_UP_S))

    def _say(self, words: str | None) -> None:
        """What the window says of it from now on; nobody is told of the same twice."""
        if words != self.late:
            self.late = words
            self._heard()

    def _since(self, at: float | None) -> float:
        """How long ago that was; for ever when it never was."""
        return float("inf") if at is None else self._clock.monotonic() - at

    def _left(self, until: float) -> float:
        """The seconds that are left before it is given up."""
        return until - self._clock.monotonic()

    async def _runs(self, check: CommandLine, variables: Mapping[str, str], until: float) -> bool | None:
        """What the check line says; None when it did not end. Its exit code is no answer: most exit with 0 when none
        runs."""
        ran = await self._lines.run(check, variables, min(CHECK_S, self._left(until)))  # never an exception
        runs = self._described.server.running in f"{ran.stdout}\n{ran.stderr}"
        self._ran = self._clock.monotonic() if runs else None                # one that is gone is started again
        return True if runs else None if ran.code is None else False

    async def _rest(self, seconds: float) -> None:
        """Let some time pass."""
        passed = asyncio.Event()
        self._clock.call_later(seconds, passed.set)                          # by the app's clock
        await passed.wait()
