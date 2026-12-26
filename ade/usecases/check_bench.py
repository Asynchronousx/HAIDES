"""What each check of a coding CLI has at hand (`haides --check-cli`): the app's own terminals, listened to, the CLI's
short lines run as the app runs them, and the clock. `usecases/check_cli` checks a CLI whose terminals the app keeps
open, `usecases/check_listed` one that lists its sessions itself.

Nothing is logged and nothing is kept, and the app's folders are only read. Nothing is typed in a program. It is ended
as a closed window ends it.
"""
from __future__ import annotations

import asyncio                                                               # the rests
import secrets                                                               # the id of a session
from dataclasses import dataclass                                            # what is asked, and by what
from typing import Callable, Iterable                                        # a terminal's maker; the sessions kept

from ade.adapters.cli_lines import CliLines                                  # where it is; its short lines
from ade.adapters.clock import Clock                                         # how long each thing takes
from ade.adapters.env import Env                                             # the person's own variables, and home
from ade.adapters.held_store import HeldRead                                 # what was kept: nothing
from ade.adapters.outlive import Outlive                                     # its server's start
from ade.adapters.pty_bridge import Pty                                      # a terminal
from ade.model.clean_environment import cleaned                              # what it runs with
from ade.model.cli_check.findings import Opened, Printed                     # the facts
from ade.model.cli_description import Description                            # what its file says
from ade.model.cli_models import Model                                       # one of its list
from ade.model.command_line import CliResult, CommandLine                    # one of its lines, and how it ended
from ade.model.held.entry import Entry                                       # a session: never written here
from ade.model.palette import BUILTIN, from_file                             # the colours it is answered with
from ade.model.path_form import LINUX, WINDOWS, native                               # whose paths it writes
from ade.model.source import full_key                                        # a terminal's name among all sources'
from ade.usecases.held_account import LINE_S                                 # how long a short line may take
from ade.usecases.held_set import HeldSet                                    # which model is set
from ade.usecases.held_parts import Parts                                    # what its source is given
from ade.usecases.held_views import HeldViews                                # its terminals
from ade.usecases.overheard import Overheard                                 # one that is listened to
from ade.usecases.terminal_types import DEFAULT_COLS, DEFAULT_ROWS           # the size it has

SOURCE = "check"                                                             # its source's id: of no other
LOOK_S = 0.05                                                                # between two looks


@dataclass(frozen=True)
class Asked:
    """What is to be checked."""
    described: Description                                                   # its file; the least, for one without
    folder: str                                                              # where it runs
    prompt: str | None = None                                                # for its model; None: nothing is sent


@dataclass(frozen=True)
class Outside:
    """The outside world, as the app has it."""
    env: Env
    clock: Clock
    lines: CliLines
    outlive: Outlive
    new_pty: Callable[[], Pty]
    marks: tuple[tuple[str, ...], ...] = ()                                  # of every described CLI
    host: str = LINUX                                                        # how this system writes a path


class Nowhere:
    """In the place of the app's log and of its file of sessions."""

    def event(self, kind: str, **fields: object) -> None:
        """Not written."""

    async def read(self, source: str) -> HeldRead:
        """Nothing was kept."""
        return HeldRead()

    async def write(self, source: str, entries: Iterable[Entry]) -> None:
        """Nor is anything now."""


class Bench:
    """One check's own."""

    def __init__(self, asked: Asked, outside: Outside):
        """Nothing runs yet."""
        self.described, self.clock = asked.described, outside.clock          # what is checked; how long it takes
        self._out, self._folder, nowhere = outside, native(asked.folder, outside.host), Nowhere()
        self.ears: list[Overheard] = []                                      # every terminal that was opened, in order
        self.views = HeldViews(self._pty, outside.clock, nowhere, lambda: from_file(BUILTIN["haides"]),
                               lambda: (DEFAULT_COLS, DEFAULT_ROWS), outside.host == WINDOWS)
        self.parts = Parts(outside.env, outside.clock, nowhere, nowhere, outside.lines, outside.outlive, self.views,
                           outside.marks, outside.host)                      # for its source

    @property
    def running(self) -> tuple[int, ...]:
        """The programs that have not ended yet though their window is closed, by their process ids."""
        return tuple(ear.pid for ear in self.ears if ear.over is None and ear.pid is not None)

    def variables(self) -> dict[str, str]:
        """What it runs with, as in the app."""
        return cleaned(self._out.env.pty_environment(), self._out.marks)

    def home(self) -> str:
        """Where its short lines run."""
        return str(self._out.env.app_dirs().home)

    def line(self, words: tuple[str, ...]) -> tuple[str, ...]:
        """One of its lines, as a person would type it."""
        return (self.described.program, *words)

    # ---- its lines ------------------------------------------------------------------------------------------------
    async def program(self) -> str | None:
        """Where its program is, on the PATH that is seen here; None when it is not there."""
        return await self._out.lines.program(self.described.program, self.variables())

    async def run(self, words: tuple[str, ...], bound_s: float) -> CliResult:
        """One of its short lines, run as the app runs them."""
        line = CommandLine((await self.program() or self.described.program, *words), self.home())
        return await self._out.lines.run(line, self.variables(), bound_s)

    async def _ask(self, words: tuple[str, ...]) -> CliResult:
        """One that only asks for its models, as the app asks it."""
        line = CommandLine((await self.program() or self.described.program, *words), self.home())
        return await self._out.lines.run(line, {**self.variables(), **dict(self.described.models.variables)}, LINE_S,
                                         whole=True)

    async def models(self) -> tuple[Printed | None, tuple[Model, ...], Printed | None, Model | None]:
        """What the line that lists its models gave, and the models in it; how the line ended that gives a session the
        first of them before it is opened, where its file has one; and the one that is set, where that is told."""
        asks = self.described.models
        if asks is None or not asks.listed:
            return None, (), None, await self._set()
        ran = await self._ask(asks.listed)
        printed, found = Printed(self.line(asks.listed), ran.code, ran.stderr or ran.stdout), asks.read(ran.stdout)
        if not found or not asks.before:
            return printed, found, None, await self._set()
        ids = self.described.ids                                             # a session of its own, which nobody opens
        words = asks.first(found[0], ids.made(secrets.token_hex(ids.digits)[:ids.digits]), self._folder)
        ran = await self.run(words, LINE_S)
        return printed, found, Printed(self.line(words), ran.code, ran.stderr or ran.stdout), await self._set()

    async def _set(self) -> Model | None:
        """The model that is set for a start in the folder of this check; None as well where nobody can say."""
        asks, home = self.described.models, self.home()
        found = HeldSet(asks and asks.set_by, self._ask, lambda ran: "it failed",
                        lambda: self.described.account.place(self.variables(), home) or home,
                        lambda folder: folder, self.clock, lambda: None)
        return (await found.now(self._folder))[0]

    async def signed(self) -> Printed | None:
        """How the line ended that tells whether somebody is signed in. What it printed is told only when it failed."""
        status = self.described.account.status
        if status is None:
            return None
        ran = await self.run(status, LINE_S)
        return Printed(self.line(status), ran.code, ran.stderr or ran.stdout)

    # ---- its terminals --------------------------------------------------------------------------------------------
    async def shown(self, name: str, line: CommandLine, enough: Callable[[Overheard], bool]) -> Opened:
        """How a line goes in a terminal of its own, under this name, until its program has ended or there was `enough`
        of it. Its terminal stays open."""
        try:
            await self.views.hold(full_key(SOURCE, name), line, self.variables(), True, lambda view: None)
        except (OSError, ValueError) as error:                               # no such program, no such folder
            return self.seen(line.argv, str(error))
        ear = self.ears[-1]
        while ear.over is None and not enough(ear):
            await self.rest(LOOK_S)
        return self.seen(line.argv)

    async def closed(self, name: str) -> None:
        """The terminal of this name closed, as a window is: its program has two seconds to end."""
        await self.views.close(full_key(SOURCE, name))

    def _pty(self) -> Overheard:
        """The next terminal: the app's own, listened to."""
        self.ears.append(Overheard(self._out.new_pty(), self.clock, self._out.host == WINDOWS))
        return self.ears[-1]

    def seen(self, line: tuple[str, ...], why: str = "") -> Opened:
        """How the program went in the last terminal, so far; `why`: it never ran."""
        if why:
            return Opened(line, why=why)
        ear = self.ears[-1]
        lived = (self.clock.monotonic() if ear.over is None else ear.over) - ear.began
        return Opened(line, ear.heard, None if ear.drew is None else ear.drew - ear.began, lived,
                      ear.over is not None, ear.code)

    # ---- the time -------------------------------------------------------------------------------------------------
    def since(self, instant: float) -> float:
        """The seconds since then."""
        return self.clock.monotonic() - instant

    async def rest(self, seconds: float) -> None:
        """Let some time pass."""
        passed = asyncio.Event()
        self.clock.call_later(seconds, passed.set)                           # by the app's clock
        await passed.wait()
