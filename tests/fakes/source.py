"""A source of sessions with no CLI behind it: a test says what it can do, what it lists and how each act ends.

Nothing is run or read. It keeps the port's promises: what it does not declare raises `NotOffered`, a line it did not
build is refused, and it can fail (`error`), hang (`held`) or tell a change by itself (`push`), as a broken CLI, a slow
one and one that knows its sessions at once would.
"""
from __future__ import annotations

import asyncio                                                               # a read held by a test
from pathlib import PurePosixPath                                            # where a past conversation is kept
from typing import Callable, Sequence                                        # the listener; rows

from ade.adapters.source_port import ConversationSource, SessionSource       # what is faked
from ade.model.account import UNKNOWN, AccountView                           # who is signed in
from ade.model.command_line import CliError, CliResult, CommandLine          # a line, and how it ended
from ade.model.conversation import Past, PastList, Said, Subagent            # what a history says
from ade.model.fork import JobFile                                           # a fork's parent
from ade.model.model_list import ModelList                                   # what a start can be given
from ade.model.resumable import Opening                                      # how a conversation began
from ade.model.row import Row                                                # a session
from ade.model.source import (LINE, Capabilities, Check, NotOffered, Resume, Source, SourceRead,  # asked, answered
                              Start)
from ade.model.subagent import Item                                          # a subagent's pieces

CLI, HOME = "made-up", "/made-up-home"                                       # its program; where its login runs
UNTRUSTED = "nobody trusts this folder yet\n"                                # how it refuses one


class FakeConversations:
    """`said` maps a conversation, or `(conversation, a subagent's id)`, to its facts; the other maps are by
    conversation."""
    ADAPTER = ConversationSource                                             # checked against it

    def __init__(self, folder: str = HOME):
        """No conversation yet. `folder` is the account's own."""
        self._folder = folder                                                # where it would be
        self.said: dict[object, Said] = {}                                   # what each one says
        self.helpers: dict[str, tuple[Subagent, ...]] = {}                   # its subagents
        self.pieces: dict[tuple[str, str], tuple[Item, ...]] = {}            # a subagent's own words
        self.covers: dict[str, list[str]] = {}                               # its last lines
        self.openings: dict[str, Opening] = {}                               # how it began, the newest first
        self.parents: dict[str, JobFile] = {}                                # a session's own key → its file
        self.error: Exception | None = None                                  # raised by every read when set

    def folder(self) -> str:
        """As given."""
        return self._folder                                                  # one account's

    def own_folders(self) -> tuple[str, ...]:
        """`history`, in the account's folder."""
        return (f"{self._folder}/history",)                                  # one

    async def read(self, conversation: str, since: Said | None = None, agent: Subagent | None = None) -> Said | None:
        """The facts a test wrote, whole whatever `since` is; None when it wrote none."""
        key = conversation if agent is None else (conversation, agent.agent)   # its own, or a helper's
        return self._answers(self.said).get(key)                             # as written

    async def subagents(self, conversation: str) -> tuple[Subagent, ...]:
        """Those a test wrote, or none."""
        return self._answers(self.helpers).get(conversation, ())             # by id

    async def items(self, conversation: str, agent: Subagent) -> tuple[Item, ...]:
        """Those a test wrote, or none."""
        return self._answers(self.pieces).get((conversation, agent.agent), ())  # in order

    async def cover(self, conversation: str) -> list[str]:
        """Those a test wrote, as a copy, or none."""
        return list(self._answers(self.covers).get(conversation, []))        # its last lines

    async def exists(self, conversation: str) -> bool:
        """Whether a test wrote its facts."""
        return conversation in self._answers(self.said)                      # written, or not

    async def first_prompt(self, conversation: str) -> str | None:
        """Its opening's prompt, or None."""
        found = self._answers(self.openings).get(conversation)               # how it began
        return None if found is None else found.prompt                       # its first words

    async def past(self, limit: int) -> PastList:
        """The conversations whose opening a test wrote, in its order."""
        found = [Past(o.session_id, o.written_at, str(PurePosixPath("/past") / o.session_id))
                 for o in self._answers(self.openings).values()]             # each with its place
        return PastList(tuple(found[:limit]), max(0, len(found) - limit), 0)   # and what the bound left out

    async def opening(self, past: Past) -> Opening:
        """The one a test wrote; with none, an opening that says nothing."""
        return self._answers(self.openings).get(past.conversation, Opening(past.conversation, None, None, None))

    async def fork_parent(self, row: Row) -> JobFile | None:
        """The one a test wrote, or None."""
        return self._answers(self.parents).get(row.key)                      # as written

    def _answers(self, written: dict) -> dict:
        """What a test wrote, unless the history cannot be read (`error`)."""
        if self.error is not None:                                           # broken
            raise self.error                                                 # as the port says
        return written                                                       # each read looks its own up


class FakeSource:
    """`rows` is what the next read gives; `lines` and `acts` record what was run; `outcomes[verb]` scripts an act, and
    `outcomes["run"]` a line: a (code, stdout, stderr) answer or a `CliError`; unscripted, each ends well."""
    ADAPTER = SessionSource                                                  # checked against it

    def __init__(self, id: str = "made-up", can: Capabilities = Capabilities(LINE),
                 conversations: ConversationSource | None = None, env: dict[str, str] | None = None):
        """One account of a made-up CLI; with no `can` its pane opens by a line and it offers nothing else. `env` is
        what its lines run with; None: nothing."""
        self.source = Source(id, CLI, "Made-up CLI", HOME, can)              # who it is
        self.conversations = conversations                                   # None: no history
        self.turns = None  # a test gives one
        self.on_change: Callable[[], None] | None = None  # who asked to be told, if anyone
        self.rows: tuple[Row, ...] = ()                                      # the sessions it lists
        self.checked, self.signed_in = Check(), AccountView(UNKNOWN, None, None, None)  # nothing wrong; not known
        self.error: CliError | None = None                                   # raised by a read of the sessions when set
        self.held: asyncio.Event | None = None                               # set by a test: a read waits for it
        self.files: dict[str, str] = {}                                      # a conversation → the file it stands in
        self.listed, self.wanted = ModelList(), 0                            # its models; how often it was to be asked
        self.turned = 0                                                      # how often it was told of another sign-in
        self.outcomes: dict[str, object] = {}                                # a verb, or `run` → its answer
        self.lines: list[CommandLine] = []                                   # every line run
        self.acts: list[tuple[str, str]] = []                                # every act: the verb, the row's key
        self._env = dict(env or {})                                          # its own variables

    def push(self, rows: Sequence[Row]) -> None:
        """The sessions changed, and the source knows it at once: whoever set `on_change` is told, if anyone did."""
        self.rows = tuple(rows)                                              # what the next read gives
        if self.on_change is not None:                                       # someone asked
            self.on_change()                                                 # told, with nothing to say

    async def read_rows(self) -> SourceRead:
        """The rows, after `held` and unless `error`."""
        if self.held is not None:                                            # a CLI that does not answer
            await self.held.wait()                                           # until a test lets go
        if self.error is not None:                                           # a list that failed
            raise self.error                                                 # as the port says
        return SourceRead(tuple(self.rows))                                  # all of the known shape

    async def check(self) -> Check:
        """`checked`."""
        return self.checked                                                  # as a test set it

    def environment(self) -> dict[str, str]:
        """Its own variables, as a copy."""
        return dict(self._env)                                               # never another source's

    def open_environment(self, row: Row) -> dict[str, str]:
        """`environment`, for every session."""
        return self.environment()                                            # nothing more to draw one

    def models(self, ask: bool = True, fresh: bool = False, folder: str | None = None) -> ModelList:
        """`listed`; each call that may ask for them is counted."""
        self.wanted += ask                                                   # one more, or none
        return self.listed                                                   # as a test set it

    def open_line(self, row: Row) -> CommandLine:
        """`made-up open <key>`; none when it keeps the sessions' terminals itself."""
        if self.source.can.open != LINE:                                     # the pane connects: nothing to run
            raise NotOffered("this source opens its sessions itself")        # as the port says
        return self._line(row.cwd, "open", row.key)                          # in its folder

    def start_line(self, start: Start) -> CommandLine:
        """`made-up start [-- <prompt>]`."""
        return self._line(start.folder, "start", *(("--", start.prompt) if start.prompt else ()))  # the prompt last

    def resume_line(self, resume: Resume) -> CommandLine:
        """`made-up resume <id> [--name <label>]`."""
        named = ("--name", resume.label) if resume.label else ()             # the person's own name for it
        return self._line(resume.folder, "resume", resume.conversation, *named)  # in the folder given

    async def carries(self, row: Row) -> str | None:
        """The file a test wrote for its conversation, or None."""
        return self.files.get(row.session_id)

    async def carry_line(self, resume: Resume, file: str) -> CommandLine:
        """`made-up carry <file> [--name <label>]`; refused by a source that does not declare it."""
        if not self.source.can.carry:
            raise NotOffered("this source goes on with nobody else's conversation")
        return self._line(resume.folder, "carry", file, *(("--name", resume.label) if resume.label else ()))

    def typed(self, row: Row) -> str | None:
        """`made-up resume <id>`; none before it has a conversation."""
        return f"{CLI} resume {row.session_id}" if row.session_id else None  # as its own CLI would be typed

    async def run(self, line: CommandLine) -> CliResult:
        """A start's or a resume's line, recorded; any other is refused."""
        if line.argv[:2] not in ((CLI, "start"), (CLI, "resume"), (CLI, "carry")):  # none of them
            raise ValueError(f"not a line to run: {line.redacted()}")        # the prompt stays out of it
        self.lines.append(line)                                              # as built
        return self._answer("run", line)                                     # scripted

    async def act(self, verb: str, row: Row) -> CliResult:
        """A declared act, recorded; another raises `NotOffered`."""
        if verb not in self.source.can.acts:                                 # not declared
            raise NotOffered(f"no {verb!r} here")                            # as the port says
        self.acts.append((verb, row.key))                                    # what was asked, of which
        return self._answer(verb, self._line(row.cwd, verb, row.key))        # scripted

    def untrusted(self, result: CliResult) -> bool:
        """A failure whose words are `UNTRUSTED`, for a source that refuses a folder at all."""
        return self.source.can.trust and result.code != 0 and result.stderr == UNTRUSTED  # its own words

    async def account(self) -> AccountView:
        """`signed_in`."""
        return self.signed_in                                                # as a test set it

    def login_line(self) -> CommandLine:
        """`made-up login`."""
        return self._line(HOME, "login")                                     # at home

    def choose_line(self) -> CommandLine:
        """`made-up logins`."""
        return self._line(HOME, "logins")                                    # at home

    def signs_changed(self) -> None:
        """Counted."""
        self.turned += 1                                                     # once more

    def logout_line(self) -> CommandLine:
        """`made-up logout`."""
        return self._line(HOME, "logout")                                    # at home

    async def logout(self) -> CliResult:
        """Its scripted end; nobody is signed in after a plain success."""
        ran = self._answer("logout", self.logout_line())                     # as a test wrote it
        self.lines.append(ran.line)                                          # recorded
        if ran.code == 0:                                                    # done
            self.signed_in = AccountView("out", None, None, None)            # as `account` says from now on
        return ran

    def _line(self, folder: str, *words: str) -> CommandLine:
        """A line of the made-up CLI."""
        return CommandLine((CLI, *words), folder)                            # the program first

    def _answer(self, name: str, line: CommandLine) -> CliResult:
        """The scripted end of a run; a plain success unscripted."""
        outcome = self.outcomes.get(name, (0, "", ""))                       # as a test wrote it
        if isinstance(outcome, CliError):                                    # it could not start
            raise outcome                                                    # as the port says
        return CliResult(line, *outcome)                                     # with the line it answers
