"""One account of a described CLI: the variables its programs run with, where its program is now, and what its short
lines say. Asked at each call: a program can be installed, and a person can sign in, while the app is open.
"""
from __future__ import annotations

import shlex                                                                 # a line as a person types it
from typing import Mapping                                                   # variables beside the person's own

from ade.adapters.cli_lines import CliLines                                  # where it is; its short lines
from ade.adapters.env import Env                                             # the home, and the variables of a run
from ade.adapters.found_file import found_file                               # where it keeps one of its sessions
from ade.adapters.last_lines import last_lines                               # the end of a file it writes
from ade.model.clean_environment import cleaned                              # without what a session set
from ade.model.account import IN, OUT, UNKNOWN, AccountView                  # who is signed in
from ade.model.cli_description import Account, Description                   # what its file says
from ade.model.command_line import CliResult, CommandLine                    # what is run, and where; how it ended
from ade.model.held.words import absent, broken, signed_out                  # what the window says of it
from ade.model.source import (BACKGROUND, DELETE, HELD, REPORTED, STOP, Capabilities, Check, NotOffered,
                              Source)                                        # what is asked, and answered
from ade.model.typed_line import in_folder, with_folder                      # a line as a person types it

LINE_S = 20.0                                                                # its list, its sign-out
STATUS_S = 10.0                                                              # who is signed in: one short word
SIGNED = {0: True, 1: False}                                                 # what the code of that line says


def abilities(account: Account) -> dict[str, bool]:
    """What a source offers of its account (`model.source.Capabilities`), as its file describes it."""
    return {"account": account.login is not None, "logout": account.logout is not None,
            "logout_asks": account.logout_asks, "unsigned": account.status is not None,
            "login_adds": account.login_adds and account.login is not None, "chooses": account.choose is not None}


def offered(described: Description) -> Capabilities:
    """What a CLI whose terminals the app keeps offers, as its file describes it (`usecases/held_source`). It leads when
    its commands also say whose they are."""
    return Capabilities(open=HELD, live=REPORTED, waiting=described.waits, survives_pane=True, start=(BACKGROUND,),
                        resume=(BACKGROUND,) if described.resume else (), acts=frozenset({STOP, DELETE}),
                        agent_view=described.overview is not None, worktree=bool(described.worktree),
                        told=described.answer is not None, leads=described.answer is not None and bool(described.marks),
                        asks_nobody=described.answer is not None and not described.answer.approvals,
                        carry=described.carry is not None, **abilities(described.account))


class HeldAccount:
    """What the source of one CLI on one account asks of the system for it."""

    def __init__(self, described: Description, env: Env, lines: CliLines, marks: tuple[tuple[str, ...], ...],
                 home: str | None):
        """Nothing is asked. `marks`: what each described CLI sets for the commands of a session; `home`: the folder a
        second account's variable names, as this system writes it."""
        self._described, self._env, self._lines = described, env, lines      # its file; the outside world
        self._marks, self._home = marks, home                                # taken out; put in

    @property
    def folder(self) -> str:
        """The person's home, where its short lines run."""
        return str(self._env.app_dirs().home)

    def environment(self) -> dict[str, str]:
        """The person's own variables, without what only this app put there, and with its account's folder."""
        variables = cleaned(self._env.pty_environment(), self._marks)        # read at each call
        if self._home is not None and self._described.account.variable:      # a second account
            variables[self._described.account.variable] = self._home
        return variables

    def as_typed(self, words: tuple[str, ...], folder: str, host: str) -> str:
        """Its program with these arguments, as a person types it for this account, to run in `folder`."""
        line, variable = shlex.join((self._described.program, *words)), self._described.account.variable
        if self._home is not None and variable:                              # a second account: its folder set first
            line = with_folder(variable, self._home, line, host)
        return in_folder(folder, line, host)

    async def program(self) -> str | None:
        """Where its program is now; None when it is not on the PATH."""
        return await self._lines.program(self._described.program, self.environment())  # the disk is asked

    async def signed_in(self) -> bool | None:
        """What its own status line says; None when there is none, or it says neither."""
        program = await self.program()
        ran = None if program is None else await self._status(program)
        return None if ran is None else SIGNED.get(ran.code)

    async def _status(self, program: str) -> CliResult | None:
        """How its status line ended; None when its file has none."""
        status = self._described.account.status
        if status is None:
            return None
        return await self._lines.run(CommandLine((program, *status), self.folder), self.environment(), STATUS_S)

    async def view(self) -> AccountView:
        """Signed in, signed out or not known, and no more: nothing it prints is read."""
        return AccountView({True: IN, False: OUT}.get(await self.signed_in(), UNKNOWN), None, None, None)

    async def judged(self, source: Source, host: str) -> Check:
        """Whether its program is there, answers, and somebody is signed in to `source`, as far as its file says how to
        ask."""
        program = await self.program()
        if program is None:                                                  # first of all
            return Check(absent(self._described, source.label))
        ran = await self._status(program)
        if ran is None:                                                      # nothing to ask it
            return Check()
        if SIGNED.get(ran.code) is False:
            return Check(signed_out(self._described, source.label, source.home, host))  # what signs in there
        return Check(broken(self._described, source.label, self._described.account.status, ran, STATUS_S))  # or fine

    def signs(self, words: tuple[str, ...] | None, what: str) -> CommandLine:
        """The line of its file that signs a person in, or out; `what` names it when there is none."""
        if words is None:                                                    # its file has none
            raise NotOffered(f"{self._described.label} has no {what} line")
        return CommandLine((self._described.program, *words), self.folder)

    async def logout(self) -> CliResult:
        """Its sign-out, run here: nobody types into it."""
        line = self.signs(self._described.account.logout, "sign-out")
        program = await self.program()                                       # where a run finds it now
        if program is None:
            return CliResult(line, 127, "", "")
        return await self._lines.run(CommandLine((program, *line.argv[1:]), line.cwd), self.environment(), LINE_S)

    async def ran(self, words: tuple[str, ...], beside: Mapping[str, str] | None = None) -> CliResult | None:
        """How one of its short lines ended; None where its program is not there. `beside`, for a line that only asks:
        the variables it runs with as well; when such a line has to be ended, what it started ends with it."""
        program = await self.program()
        if program is None:
            return None
        variables = {**self.environment(), **(beside or {})}
        return await self._lines.run(CommandLine((program, *words), self.folder), variables, LINE_S,
                                     whole=beside is not None)

    async def printed(self, words: tuple[str, ...]) -> str | None:
        """What one of its lists prints; None when it fails."""
        ran = await self.ran(words)
        return None if ran is None or ran.code != 0 else ran.stdout

    def kept(self) -> str:
        """Where the CLI keeps this account's files; the home where nobody can say."""
        return self._described.account.place(self.environment(), self.folder) or self.folder

    async def last_lines(self, path: str) -> str | None:
        """The end of a file that the CLI keeps in the account's own folder; None where nobody can say what is there."""
        folder = self._described.account.place(self.environment(), self.folder)
        return None if folder is None else await last_lines(folder, path)

    async def file_of(self, id: str | None) -> str | None:
        """Where the CLI keeps what was said in its session `id` (`Description.carry`), by the file's name alone; None:
        nowhere yet, or its file does not say where."""
        folder = self._described.account.place(self.environment(), self.folder)  # this account's
        if folder is None or self._described.carry is None or id is None:    # nothing to look for
            return None
        return await found_file(folder, self._described.carry.file, id)      # looked for now
