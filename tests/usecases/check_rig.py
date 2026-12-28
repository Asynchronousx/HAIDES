"""A check of a coding CLI over the made-up one that runs, for the tests of both kinds (`usecases/check_cli`,
`usecases/check_listed`): each has a program, a server and folders of its own, and what the program wrote down of itself
is kept beside what the check found.
"""
from __future__ import annotations

import asyncio                                                               # the checks run side by side
import os                                                                    # whether a program is still there
from dataclasses import dataclass                                            # one of them, over
from pathlib import Path                                                     # the descriptions

import pytest                                                                # its waits, shorter

from ade.adapters.cli_lines import CliLines                                  # the real ones, all of them
from ade.adapters.clock import Clock
from ade.adapters.outlive import Outlive
from ade.adapters.pty_bridge import Pty
from ade.model.cli_check import rest                                         # how long each thing is watched
from ade.model.cli_check.findings import Finding                             # what is told
from ade.model.cli_description import Description, parse                     # what a file says
from ade.model.command_line import CliResult, CommandLine                    # one of its short lines, and its end
from ade.usecases import held_finder, held_server                            # the waits of the others
from ade.usecases.check_bench import Asked, Outside                          # what is checked, and by what
from ade.usecases.check_cli import CliCheck                                  # under test, both of them
from ade.usecases.check_listed import ListedCheck
from tests.usecases.held_rig import MadeUp                                   # the program
from tests.usecases.source_rig import MadeEnv                                # its folders

PROGRAMS = Path(__file__).parents[1] / "programs"                            # where the descriptions lie
LONGEST_S = 60.0                                                             # a generous bound for one check


def file(name: str, *lines: "tuple[str, str]") -> Description:
    """The description `<name>.toml` that comes with the made-up CLI, with each of these texts in it as another one."""
    text = (PROGRAMS / f"{name}.toml").read_text(encoding="utf-8")
    for old, new in lines:
        assert text.count(old) == 1, old                                     # it is there, once
        text = text.replace(old, new)
    return parse(text, name)


@dataclass(frozen=True)
class Seen:
    """One check, over."""
    found: "dict[str, Finding]"                                              # each line by what it is about
    facts: "list[dict]"                                                      # what the program wrote down of itself
    app: bool                                                                # the app's folders are there
    server: str                                                              # what its check line says afterwards
    alive: "list[int]"                                                       # its terminals' programs that still run
    program: str                                                             # where the program is
    ran: "set[str]"                                                          # what its short lines started
    check: "CliCheck | ListedCheck"


class Noted(CliLines):
    """The real ones; what each line runs is written down."""

    def __init__(self):
        """Nothing has run."""
        super().__init__()
        self.programs: "set[str]" = set()                                    # as the lines name them

    async def run(self, line: CommandLine, *rest, **more) -> CliResult:
        """As ever."""
        self.programs.add(line.argv[0])
        return await super().run(line, *rest, **more)


def quick(patch: pytest.MonkeyPatch) -> None:
    """What is waited for comes sooner than with a real CLI; what a busy PC may be late with is waited for as ever."""
    patch.setattr(rest, "READY_S", 5.0), patch.setattr(rest, "STANDS_S", 0.4)  # the end of a program that failed
    patch.setattr(held_finder, "WAITS_S", (0.0, 0.05, 0.05, 0.1, 0.2))       # between two looks at a list
    patch.setattr(held_server, "BETWEEN_S", 0.02)                            # between two questions to a server


def checked(made: MadeUp, own: Description, prompt: "str | None", lines: "CliLines | None" = None,
            **more: str) -> "CliCheck | ListedCheck":
    """A check of the made-up CLI, over the real terminals. `lines`: what runs its short lines."""
    outside = Outside(MadeEnv(made, **more), Clock(), lines or CliLines(), Outlive(CliLines()), Pty, (own.marks,))
    return (ListedCheck if own.sessions else CliCheck)(Asked(own, str(made.work), prompt), outside)


def alive(pid: int) -> bool:
    """Whether this process is there."""
    try:
        os.kill(pid, 0)                                                      # asks, and sends nothing
    except ProcessLookupError:
        return False
    return True


async def one(own: Description, prompt: "str | None", more: "dict[str, str]", what: "tuple[str, ...]") -> Seen:
    """One check from its first line to its end, of a CLI of its own. `what`: the lines it has to tell."""
    made, lines = MadeUp(), Noted()
    try:
        check = checked(made, own, prompt, lines, **more)
        found = [finding async for finding in check.findings()]
        await check.end()
        assert tuple(finding.what for finding in found) == what              # all of them, in their order
        views = [fact["pid"] for fact in made.facts() if "view" in fact]     # each names itself
        return Seen({finding.what: finding for finding in found}, made.facts(), (made.folder / "app").exists(),
                    made.server("status"), [pid for pid in views if alive(pid)], str(made.program), lines.programs,
                    check)
    finally:
        await made.end()


def every(cases: "dict[str, tuple]", what: "tuple[str, ...]") -> "dict[str, Seen]":
    """Every case, side by side: nearly all of the time each waits for a program. A case: its file, its prompt, its
    variables, and what the test makes of it. Each check has to come to its end by itself."""
    async def ends(name: str, case: tuple, turn: asyncio.Semaphore) -> Seen:
        """One of them, once it is its turn; no test's own bound holds for what a whole module waits for."""
        async with turn:
            try:
                return await asyncio.wait_for(one(*case[:3], what), LONGEST_S)
            except TimeoutError:
                raise AssertionError(f"the check of {name!r} has no end") from None

    async def run() -> "list[Seen]":
        """As many at once as there are cores. More of them only make each other's programs late: on four cores, with
        all 22 at once, a line that takes a moment took 6.7 seconds, and a check that gives it 5 said no."""
        turn = asyncio.Semaphore(os.process_cpu_count() or 1)                # those that this process may use
        return await asyncio.gather(*(ends(*case, turn) for case in cases.items()))
    with pytest.MonkeyPatch.context() as patch:
        quick(patch)
        return dict(zip(cases, asyncio.run(run())))
