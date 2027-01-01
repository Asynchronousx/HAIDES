"""The port every coding CLI is reached through: what the app may ask of a source, whichever CLI is behind it.

`SessionSource` is every source's: read its sessions, check it, build a line, run one, act on a session.
`ConversationSource` is there only where a CLI's history can be read, `AgentViewSource` only where the CLI draws a view
of its own (`Capabilities.conversation`, `.agent_view`). What a source does not declare raises `NotOffered`. The answers
are the model's shapes (`model/source`, `model/conversation`): nothing a CLI printed leaves a source but a command's own
words, shown as written. `AccountMaker` makes one more source, for an account that a person adds: of the CLI the app
runs on, or of another.

A line (`CommandLine`) is what runs and where, never with which variables: those are the source's (`environment`).

A path in an answer (a row's folder, a file edited, a folder a conversation ran in) is in the inner form of the system's
paths (`model/path_form.inner`), whichever way the CLI wrote it: the source turns it, once, and nobody after it does.
"""
from __future__ import annotations

from typing import Callable, Protocol                                        # a listener; the ports

from ade.model.account import AccountView                                    # who is signed in
from ade.model.command_line import CliResult, CommandLine                    # a line, and how it ended
from ade.model.conversation import Past, PastList, Said, Subagent            # what a history says
from ade.model.fork import JobFile                                           # a fork's parent
from ade.model.model_list import ModelList                                   # what a start can be given
from ade.model.resumable import Opening                                      # how a past conversation began
from ade.model.row import Row                                                # a session
from ade.model.same_conversation import Stood                                # what an account takes one up with
from ade.model.source import Check, Resume, Source, SourceRead, Start        # what is asked, and answered
from ade.model.source_list import AddedSource                                # an account a person adds
from ade.model.subagent import Item                                          # a subagent's readable pieces
from ade.model.turns import Record                                           # what a CLI's record says of a session's turns

BEGINNING = object()                                                         # the mark of a session with nothing before it


class SessionSource(Protocol):
    """A CLI on one account. The rows it lists carry its own keys, and so does every row it is given back.

    `on_change` is optional on both sides. Whoever reads the sessions may set it, and a source that learns of a change
    by itself may call it: on the loop, with nothing to say, so that the rows are read now and not at the next poll.
    With None, or for a source that never calls it, the rows are read at each poll.

    `same`, a `SameConversation`, is there only on a source that can go on with another account's very conversation:
    `same_of` asks for it."""
    source: Source                                                           # who it is, and what it can do
    conversations: ConversationSource | None                                 # its history; None: it cannot be read
    turns: TurnSource | None                                                 # what its CLI's record says; None: not read
    on_change: Callable[[], None] | None                                     # «my sessions changed»; None: nobody asked

    async def read_rows(self) -> SourceRead:
        """Every session now, under the source's own keys. Raises `CliError` when the list fails and `ListShapeError`
        when it is no list: never an empty answer."""

    async def check(self) -> Check:
        """Whether the CLI is there, recent enough and signed in. A CLI that fails is an answer, never an error."""

    def environment(self) -> dict[str, str]:
        """What every line of this source runs with, in the pane as by `run`. Two accounts of one CLI may differ by a
        variable alone, so no caller gives one environment to every source."""

    def open_environment(self, row: Row) -> dict[str, str]:
        """What `open_line(row)` runs with: `environment`, and what the CLI needs to draw that session in a terminal.
        `row` says whether it runs, so it is the row as listed last."""

    def models(self, ask: bool = True, fresh: bool = False, folder: str | None = None) -> ModelList:
        """The models a start can be given, as far as they are known now: nobody waits for them. A CLI that has to be
        asked is asked in the background, at the first call and again once that is long ago, or with `fresh`, for a
        person who looks at them now, a minute ago; never with `ask` False. `folder`: where the start would be, for the
        model that is set there."""

    def open_line(self, row: Row) -> CommandLine:
        """What the pane runs to show a session. A source whose `Capabilities.open` is `HELD` has none: `NotOffered`."""

    def start_line(self, start: Start) -> CommandLine:
        """What starts a session, in the pane or by `run`. A model or an effort it does not have: `ValueError`."""

    def resume_line(self, resume: Resume) -> CommandLine:
        """What takes a past conversation up again, in the pane or by `run`."""

    async def carries(self, row: Row) -> str | None:
        """Where the CLI keeps the whole conversation of this session, for another account of the same CLI to go on with
        (`Capabilities.carry`): the file's path, as this system writes it. None: nothing of it is written yet, or nobody
        knows where. The file is looked for and never read."""

    async def carry_line(self, resume: Resume, file: str) -> CommandLine:
        """What starts a session of this account that goes on with the whole conversation in `file`, one of another
        account of the same CLI, and leaves that file as it is. `resume` says where, in which colours and under which
        name; its conversation is the one left. What the person allowed it there it is allowed here, and never more: a
        CLI that takes that on its line has it read from the file."""

    def typed(self, row: Row) -> str | None:
        """What a person types to go on with this session in a terminal of their own, whole; None: there is no way, or
        it is not known yet."""

    async def run(self, line: CommandLine) -> CliResult:
        """A line of `start_line`, `resume_line` or `carry_line`, run without a pane; any other is refused
        (`ValueError`)."""

    async def act(self, verb: str, row: Row) -> CliResult:
        """One of `Capabilities.acts` on a session, else `NotOffered`. A refusal of the CLI is a result, as written."""

    def untrusted(self, result: CliResult) -> bool:
        """Whether a line was refused because nobody has trusted its folder yet (`Capabilities.trust`): the CLI's own
        words, known to its source alone. A person then answers the same line in the pane."""

    async def account(self) -> AccountView:
        """Which account is signed in, or that it is not known."""

    def login_line(self) -> CommandLine:
        """What the pane runs for a person to sign in."""

    def choose_line(self) -> CommandLine:
        """What the pane runs for a person to choose among the sign-ins of this one account (`Capabilities.chooses`)."""

    def signs_changed(self) -> None:
        """Somebody signed in or out, or chose another sign-in, or may have: what the source keeps of the account and
        hangs on that is asked anew, in the background."""

    def logout_line(self) -> CommandLine:
        """What signs the account out, for the pane where it asks something (`Capabilities.logout_asks`)."""

    async def logout(self) -> CliResult:
        """`logout_line` run here, bounded, where it asks nothing. How it ended says nothing of the account: `account`
        does. What it printed may name a person, so nobody shows it."""


class SameConversation(Protocol):
    """How an account goes on with the very conversation of another account of its CLI: one id and one text for both, so
    that it goes there and back with nothing copied. An account without it takes a copy along (`carry_line`)."""

    async def file(self, conversation: str) -> str | None:
        """Where this account has the conversation; None: it has nothing of it."""

    async def shares(self, file: str) -> bool:
        """Whether this account has that very conversation too: one text, or one that holds the other. Two that go on
        apart under one id are two conversations. An account that cannot be used is a `ValueError`."""

    async def holds(self, file: str) -> bool:
        """Whether every line of the conversation in `file`, another account's, stands in this account's text of it.
        `OSError` or `ValueError` when that cannot be told."""

    async def fits(self, file: str) -> None:
        """Whether the conversation in `file`, another account's, can go on here. Nothing is written. `ValueError`: this
        account has another version of it."""

    async def take(self, file: str, folder: str) -> None:
        """From here on both accounts have the one text, this one for a session in `folder`. `ValueError` and nothing
        done when neither text holds the other; `OSError` when it cannot be written."""

    async def whole(self, conversation: str) -> bool:
        """Whether it is still one text for both, and nothing of it was put aside, since `take`."""

    async def helped(self, conversation: str) -> int:
        """What its helpers wrote, for both accounts too; how many files."""

    async def drop_aside(self, conversation: str) -> int:
        """What the app set aside of the conversation in its own folder is deleted; how many files."""

    async def stood(self, row: Row, file: str | None = None) -> Stood:
        """What this account takes its `row` up with; with `file`, the text, as the conversation stood when it ended."""

    def first_line(self, resume: Resume, stood: Stood) -> CommandLine:
        """What goes on with it where this account has no session of it: as it `stood`."""

    def copy_line(self, resume: Resume, file: str, stood: Stood) -> CommandLine:
        """What goes on with a copy of the conversation in `file`, under a new id, as it `stood`."""

    def unlike(self, now: Stood, kept: Stood) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Of a session that stands as `now` where a row is woken as `kept`: the options, in words, by which it could do
        more there than now, and those by which only less. One whose effect is not known is among the first."""

    def wake_line(self, row: Row) -> CommandLine:
        """What goes on with it in the `row` that rests here, with what the CLI kept for it."""


def same_of(source: SessionSource) -> SameConversation | None:
    """How the account goes on with another one's very conversation; None: only with a copy of it, or not at all."""
    return getattr(source, "same", None)


class ConversationSource(Protocol):
    """A CLI's history. A read that cannot be made raises `OSError` or `ValueError`: never an empty answer."""

    def folder(self) -> str:
        """The account's own folder, which this history is read from, as it is set now. What is missing in one folder
        says nothing of a conversation kept under another."""

    def own_folders(self) -> tuple[str, ...]:
        """The folders where the CLI keeps files of its own (this history among them): a session that writes there is
        not at work on them."""

    async def read(self, conversation: str, since: Said | None = None, agent: Subagent | None = None) -> Said | None:
        """What a conversation said, or one of its subagents (`agent`, as `subagents` gave it); an earlier answer given
        back as `since` is gone on from. None when nothing is written yet."""

    async def subagents(self, conversation: str) -> tuple[Subagent, ...]:
        """Its subagents, by id."""

    async def items(self, conversation: str, agent: Subagent) -> tuple[Item, ...]:
        """One subagent's prompts, words and calls, in order; `agent` as `subagents` gave it."""

    async def cover(self, conversation: str) -> list[str]:
        """Its last lines, for a session that is not running."""

    async def exists(self, conversation: str) -> bool:
        """Whether anything of it is written."""

    async def first_prompt(self, conversation: str) -> str | None:
        """The opening words of its first prompt, or None."""

    async def past(self, limit: int) -> PastList:
        """The newest conversations, `limit` at most."""

    async def opening(self, past: Past) -> Opening:
        """How one of them began: its folder and its first prompt."""

    async def fork_parent(self, row: Row) -> JobFile | None:
        """What a session's own file says of the conversation it was copied from; None when no file was read."""


class TurnSource(Protocol):
    """What a CLI's own record says of a session's turns (`model/turns`), for the session that leads the others."""

    async def read(self, row: Row, mark: object = None) -> Record | None:
        """The last turns of a session, with a mark of where its record ends. Given back, a mark is where the prompts
        that are new begin, in the record it is of; `BEGINNING`: all are. None: there is no record, or none can be
        read. It never raises."""

    async def closed(self, row: Row) -> bool | None:
        """Whether the last turn of a session that its list says is at work is over: by itself, or (False) by its
        person's hand. None: one is under way, it is not known, or this CLI's list needs no such answer. Asked at every
        read of the list, so by a small read; it never raises."""

    async def untold(self, row: Row) -> bool:
        """Whether something of the person's own is loaded there that may ask and not say so."""

    def asks_plainly(self) -> bool:
        """Whether a session of which there is no record yet is known to end its turns with nothing asked."""

    def unsent(self, screen: bytes) -> bool | None:
        """Whether words stand unsent on the first screen that `open_line` draws; None: it does not show."""


class AgentViewSource(Protocol):
    """A CLI that draws a view of all its sessions."""

    def agent_view_line(self, start: Start) -> CommandLine:
        """What the pane runs to show it. The model and the effort are those of the sessions it starts; no prompt."""


class AccountMaker(Protocol):
    """The accounts a person can have of one CLI: its usual one, which it has with no folder named, and others, each in
    a folder of its own. Nothing is run by it, and only `missing` looks at the disk."""
    cli: str                                                                 # the CLI's own name, as it is kept
    label: str                                                               # and the one a person reads

    def folder(self) -> str | None:
        """The folder of its usual account, which no other may have, in the inner form of its path. None: only the CLI
        knows it."""

    def place(self) -> str | None:
        """Where the CLI keeps its usual account on a computer that says nothing else, in the inner form of its path:
        one more goes beside it, when nobody says where. None: it takes no folder."""

    def left_out(self) -> tuple[str, ...]:
        """The credentials the app was started with that an added account does not run with, by name: never a value."""

    def refuses(self, home: str | None) -> str | None:
        """Why no account of it can be added in the folder `home`, or as its usual one with None: in words, told by what
        the CLI can do and never by a look at the folder. None: it can."""

    async def missing(self) -> str | None:
        """That its program is not found, in words, before an account of it is added; None when it is there, or when the
        app says so of another account already."""

    def source(self, added: AddedSource, beside: SessionSource) -> SessionSource:
        """The account `added` as a source; `beside` is the app's default one. Nothing of it is to be used before the
        CLI has said that it reads that folder."""
