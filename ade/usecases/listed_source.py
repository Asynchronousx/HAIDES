"""A described CLI that lists its sessions itself, on one account, as a source of sessions
(`adapters/source_port.SessionSource`): what it can do comes from the table `[sessions]` of its file
(`model/cli_sessions`) and no code here knows which CLI it is.

Its line is run at every read, so a session is in the list wherever it was started, with its state of that moment. The
pane runs the line that attaches to one and ends it when a person looks at another; the session goes on. Nothing of a
session is kept here but when one was first seen, for a CLI whose answer does not say when it was started.

The lines of a session (attach, stop, delete, output) run in its folder, with the id the CLI gave it. An answer that is
no list is a list that failed; an entry of it that is no session is told beside those that are.
"""
from __future__ import annotations

from collections import deque                                                # the starts built and not run yet
from dataclasses import replace                                              # a line told as it was built; more models
from typing import Callable                                                  # the listener

from ade.adapters.cli_lines import LONGEST                                   # how much of an answer is read
from ade.model.cli_description import Description, filled                    # what its file says
from ade.model.cli_sessions import sessions_in, with_words                   # an answer as rows; a line with a model
from ade.model.command_line import CliError, CliResult, CommandLine, ListShapeError  # a line, and how it ended
from ade.model.model_list import ModelList                                   # the models a start can be given
from ade.model.path_form import native                                       # a folder, as its system writes it
from ade.model.row import Row                                                # a session, as the list shows it
from ade.model.source import (BACKGROUND, DELETE, LINE, LISTED, LOGS, PANE, STOP, Capabilities, Check, NotOffered,
                              Resume, Source, SourceRead, Start)             # what is asked, and answered
from ade.usecases.held_account import HeldAccount, abilities                 # its program, and its short lines
from ade.usecases.held_models import HeldModels                              # what its account can choose from
from ade.usecases.held_parts import Parts                                    # what every described CLI is given
from ade.usecases.held_sign_ins import SignIns                               # its sign-in and its sign-out
from ade.usecases.held_source import BUILT_MAX                               # what every described CLI is given

LIST_S, RUN_S = 30.0, 120.0                                                  # a list; a start or an act: the default
                                                                             # source's own bounds


class ListedSource(SignIns):
    """One CLI on one account."""

    def __init__(self, described: Description, parts: Parts, id: str | None = None, home: str | None = None):
        """`described` has a table `[sessions]`; `id` and `home` are a second account's, as `HeldSource`'s are. Nothing
        is run."""
        by = described.sessions                                              # its lines, and the keys of its answer
        self._acts = {verb: line for verb, line in ((STOP, by.stop), (DELETE, by.delete), (LOGS, by.output))
                      if line is not None}                                   # what can be done to one
        can = Capabilities(open=LINE, live=LISTED, waiting=described.waits, elsewhere=True, survives_pane=True,
                           start=() if by.start is None and by.prompt is None else (PANE, BACKGROUND),
                           acts=frozenset(self._acts), agent_view=described.overview is not None,
                           **abilities(described.account))
        self.source = Source(id or described.name, described.program, described.label, home, can, described.drawing,
                             line=described.sign)                            # its sign both ways
        self.conversations = None                                            # what was said is read in its terminal
        self.turns = None                                                    # it cannot be given work: what a person
                                                                             # has not sent there is not known
        self.on_change: Callable[[], None] | None = None                     # who reads the rows
        self._described, self._by, self._parts = described, by, parts        # its file; the outside world
        self._account = HeldAccount(described, parts.env, parts.lines, parts.marks,
                                    None if home is None else native(home, parts.host))  # as its system writes it
        self._models = HeldModels(described, self._account.ran, self._account.kept,
                                  lambda folder: native(folder, parts.host), parts.clock, self._chosen)
        self._first: dict[str, int] = {}                                     # its id → milliseconds: first listed here
        self._built: deque[CommandLine] = deque(maxlen=BUILT_MAX)            # for `run`

    # ---- the port -------------------------------------------------------------------------------------------------
    async def read_rows(self) -> SourceRead:
        """What its line lists now, asked in the person's home. A line that fails, that prints no list or more than
        can be read raises, with what it printed."""
        line = CommandLine((self._described.program, *self._by.listed), self._account.folder)
        ran = await self._ran(line, LIST_S)
        shown, now = f"`{' '.join(line.argv)}`", int(self._parts.clock.now() * 1000)  # for the messages; this read
        if ran.code is None:                                                 # ended by the bound
            raise CliError(f"{shown} did not answer within {LIST_S:g} s", ran)
        if ran.code != 0:                                                    # with the first of its own words
            said = (ran.stderr.strip() or ran.stdout.strip()).splitlines()[:1]
            raise CliError(f"{shown} failed with exit code {ran.code}" + (f": {said[0]}" if said else ""), ran)
        if len(ran.stdout.encode("utf-8", "replace")) >= LONGEST:            # what came after is not here
            raise ListShapeError(f"{shown} printed more than {LONGEST // 1024} KB: a list is read up to there", ran)
        try:
            rows, bad = sessions_in(ran.stdout, self._by, self._parts.host, lambda id: self._first.setdefault(id, now))
        except ValueError as error:                                          # no JSON, or no list in it
            raise ListShapeError(f"{shown} {error}", ran) from error
        self._first = {row.key: self._first[row.key] for row in rows if row.key in self._first}  # of those still there
        return SourceRead(rows, bad)

    async def check(self) -> Check:
        """Whether its program is there and somebody is signed in, as far as its file says how to ask."""
        return await self._account.judged(self.source, self._parts.host)     # by its account's name

    def environment(self) -> dict[str, str]:
        """What its lines run with, in the pane as here."""
        return self._account.environment()                                   # read at each call

    def open_environment(self, row: Row) -> dict[str, str]:
        """`environment`, for every session."""
        return self.environment()                                            # nothing more to draw one

    def models(self, ask: bool = True, fresh: bool = False, folder: str | None = None) -> ModelList:
        """What a start can be given as its model, as far as that is known now; its CLI is asked in the background, and
        `on_change` says when there is more. None where its file lists none."""
        return self._models.known(ask, fresh, folder)

    def open_line(self, row: Row) -> CommandLine:
        """What shows this session in a terminal."""
        return self._of(row, self._by.attach)

    def start_line(self, start: Start) -> CommandLine:
        """What starts a session, in the pane or by `run`: with its prompt on the line, or waiting for one."""
        given = self._models.words(start.model, start.effort)                # which model
        words = self._by.prompt if start.prompt else self._by.start
        if words is None:                                                    # its file has no such line
            raise ValueError(f"{self.source.label} takes no first prompt: start it without one" if start.prompt else
                             f"{self.source.label} is started with a first prompt: give it one")
        words = (self._described.program, *with_words(words, given))
        line = CommandLine(filled(words, start.prompt or ""), start.folder,
                           tuple(n for n, one in enumerate(words) if "{prompt}" in one))  # which is in no log
        self._built.append(line)                                             # `run` takes no other
        return line

    def resume_line(self, resume: Resume) -> CommandLine:
        """None: a session that its list still has is attached to, and of the others nothing is known."""
        raise NotOffered(f"{self.source.label} takes up only what it lists")

    async def carries(self, row: Row) -> str | None:
        """None: nobody knows where its CLI keeps what was said."""
        return None                                                          # it has no `[carry]`

    async def carry_line(self, resume: Resume, file: str) -> CommandLine:
        """None: its CLI is asked for no session of another account."""
        raise NotOffered(f"{self.source.label} goes on with no conversation of another account")

    def typed(self, row: Row) -> str | None:
        """Its own `attach` line, as long as its list has the session: nothing here takes up one that left it."""
        return None if row.recorded else self._account.as_typed(self._of(row, self._by.attach).argv[1:], row.cwd, self._parts.host)

    async def run(self, line: CommandLine) -> CliResult:
        """A line of `start_line`, until it ends: the session goes on without it, and the list has it."""
        if line not in self._built:                                          # never a line of somebody else's
            raise ValueError(f"not a line of {self.source.label} built here: {line.argv[0]}")
        self._built.remove(line)                                             # each is run once
        return await self._ran(line, RUN_S)

    async def act(self, verb: str, row: Row) -> CliResult:
        """Stop a session, delete it, or print what it showed last, by the CLI's own line; its words as written."""
        if verb not in self._acts:                                           # not declared
            raise NotOffered(f"{self.source.label} offers no {verb!r} from here")
        return await self._ran(self._of(row, self._acts[verb]), RUN_S)

    def untrusted(self, result: CliResult) -> bool:
        """Never told apart: a refusal is shown as the CLI wrote it."""
        return False

    def agent_view_line(self, start: Start) -> CommandLine:
        """Its own view of its sessions, in the folder. Its file has no place for a model there: the CLI's own."""
        if self._described.overview is None:                                 # it has none
            raise NotOffered(f"{self.source.label} has no view of its sessions")
        return CommandLine((self._described.program, *self._described.overview), start.folder)

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _of(self, row: Row, words: tuple[str, ...]) -> CommandLine:
        """A line on one session, by the id its list gave it, in its folder."""
        return CommandLine((self._described.program, *filled(words, id=row.id)), row.cwd)

    async def _ran(self, line: CommandLine, bound_s: float) -> CliResult:
        """A line run without a terminal, its program looked up now; told as it was built, whatever became of it."""
        program = await self._account.program()
        if program is None:                                                  # as a shell says it
            return CliResult(line, 127, "", f"{self._described.program} is not on the PATH this app sees")
        ran = await self._parts.lines.run(replace(line, argv=(program, *line.argv[1:])), self.environment(), bound_s)
        return replace(ran, line=line)

    def _chosen(self) -> None:
        """Its models are known, or others: from now on a start may name one of them."""
        models = self._models.known(ask=False).known
        efforts = tuple(dict.fromkeys(effort for one in models for effort in one.efforts))  # each once, in order
        can = replace(self.source.can, models=tuple(one.id for one in models), efforts=efforts)
        self.source = replace(self.source, can=can)                          # whatever else was said of it stays
        if self.on_change is not None:                                       # who reads the rows looks again
            self.on_change()
