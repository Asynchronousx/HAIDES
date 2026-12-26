"""A source of sessions: one coding CLI on one account, what it can do, and the shapes its answers come in. Pure.

Everything the app asks of a CLI goes to a source (`adapters/source_port`). Which CLIs there are is not written here: a
source's names are free text, as its adapter or a file that describes the CLI gives them. What a source cannot do it
does not declare: but for how the pane opens a session, which every source says, each field of `Capabilities` is «not
offered» until it is set, and a control whose ability is missing is not drawn. An act not declared raises `NotOffered`.

Claude Code in its current folder is the default source: its id is `""`, and its rows keep the keys they always had.
Another source's rows are `<source id>/<its own key>`.
"""
from __future__ import annotations

import re                                                                    # an id's shape
from dataclasses import dataclass, replace                                   # every shape here; a row under another key
from typing import Collection, Mapping                                       # the keys of a read

from ade.model.row import EntryShapeError, Row                               # a read's rows, and what had no shape

DEFAULT = ""                                                                 # the default source's id
SEPARATOR = "/"                                                              # between a source's id and a row's own key
LINE, HELD = "line", "held"                                                  # how the pane opens: see `Capabilities`
LISTED, REPORTED = "listed", "reported"                                      # who says a session's state: the CLI's
                                                                             # list, or the program in its terminal
PANE, BACKGROUND = "pane", "background"                                      # where a start or a resume may run
STOP, RESTART, DELETE, LOGS, FORK = "stop", "restart", "delete", "logs", "fork"  # the acts on one session
ACTS = frozenset({STOP, RESTART, DELETE, LOGS, FORK})                        # every act there is a word for
UNREADABLE, UNTESTED = "unreadable", "untested"                              # what the log says of a version
LOGIN, PROGRAM = "login", "program"                                          # what a source can lack: `Verdict.lacks`
READ_EVERY_S = 30.0                                                          # at most one check of a CLI in this span;
                                                                             # one each span while a verdict stands
READ_WITHIN_S = 45.0                                                         # a longer read has failed: above a CLI's
                                                                             # own bound, whose words come first
_ID = re.compile(r"[a-z0-9@_-]*")                                            # no separator, and safe in a file's name


class NotOffered(LookupError):
    """Something asked of a source that does not declare it: the caller asks `Source.can` first."""


class SourceGone(LookupError, ValueError):
    """A key, or a name, of a source that is not there: its account was forgotten, or was never added. In words, and a
    `ValueError` too, so that whoever answers a refusal in words answers this one the same way."""


@dataclass(frozen=True)
class Capabilities:
    """What a source offers. `open` says how the pane shows a session, one of two ways, and has no default:

    - `LINE`: the pane runs the source's `open_line`, which starts when the pane opens and ends when it closes;
    - `HELD`: the source keeps one terminal open for each session, and the pane connects to it and leaves it running
      (a name for a source to come: none does it yet).

    Everything else is not offered until it is set."""
    open: str                                                                # LINE or HELD
    live: str = ""                                                           # LISTED or REPORTED; "": only «open»
    waiting: bool = False                                                    # it says why a session waits
    elsewhere: bool = False                                                  # it lists what was started outside the app
    survives_pane: bool = False                                              # a session goes on when its pane closes
    start: tuple[str, ...] = ()                                              # PANE, BACKGROUND or both
    resume: tuple[str, ...] = ()                                             # the same, for a past conversation
    acts: frozenset[str] = frozenset()                                       # of STOP, RESTART, DELETE, LOGS, FORK
    past: bool = False                                                       # its past conversations can be listed
    conversation: bool = False                                               # what was said in one can be read
    subagents: bool = False                                                  # and what its helpers said
    touched: bool = False                                                    # it names the files touched; else Git's
    pages: bool = False                                                      # it names the pages a session published
    fork_parent: bool = False                                                # it names what a fork was copied from
    agent_view: bool = False                                                 # it draws a view of all its sessions
    joins: bool = False                                                      # opening one that is open elsewhere shares
                                                                             # it live: nothing is taken over
    bring: bool = False                                                      # one open elsewhere is ended there, and
                                                                             # goes on here
    trust: bool = False                                                      # it refuses a folder nobody has trusted
    account: bool = False                                                    # it says who is signed in, and can switch
    logout: bool = False                                                     # a line of it signs the account out
    logout_asks: bool = False                                                # that line asks something: a person answers
                                                                             # it in the pane
    login_adds: bool = False                                                 # one account holds several sign-ins: its login
                                                                             # keeps those before it
    chooses: bool = False                                                    # and a line of it chooses among them, in the pane
    unsigned: bool = False                                                   # it may work with nobody signed in, by a
                                                                             # key of the person's own: theirs to say
    models: tuple[str, ...] = ()                                             # a start's models; (): no choice offered
    efforts: tuple[str, ...] = ()                                            # a start's efforts; (): no choice offered
    told: bool = False                                                       # it can be given work by the session that
    #                                                                          leads: its turns are read, and typed
    leads: bool = False                                                      # and it can lead: its commands say whose
    #                                                                          they are
    asks_nobody: bool = False                                                # no session of it ever asks for permission
    carry: bool = False                                                      # it can go on with the whole conversation of
                                                                             # another account of the same CLI
    worktree: bool = False                                                   # a session can be started in a Git worktree
                                                                             # of its own, which the CLI makes itself

    def __post_init__(self):
        """A pane opens in one of the two ways: any other word is refused. So is a `bring` with no `resume`: it would
        end a session elsewhere and then have no way to go on with it here."""
        if self.open not in (LINE, HELD):                                    # a slip, or a third way nobody built
            raise ValueError(f"a pane opens by {LINE!r} or {HELD!r}, not by {self.open!r}")  # named
        if self.bring and not self.resume:                                   # the second half of a bring is a resume
            raise ValueError("a source that brings a session here must resume it here")  # found at the build

    def offers(self, what: str) -> bool:
        """Whether `what` may be asked of the source: one of `ACTS`, or an ability by its field's name (`bring`,
        `trust`). A name that is neither is a slip (`AttributeError`), never a silent no."""
        return what in self.acts if what in ACTS else bool(getattr(self, what))  # asked before, never found out


@dataclass(frozen=True)
class Source:
    """One CLI on one account. `cli` and the names are free text: the code keeps no list of CLIs."""
    id: str                                                                  # `DEFAULT`, or of `a-z 0-9 @ - _`
    cli: str                                                                 # the CLI's own name
    label: str                                                               # the name a person reads
    home: str | None                                                         # its account's own folder; None: the CLI's
                                                                             # default, with nothing set
    can: Capabilities                                                        # what it offers
    sign: str | None = None                                                  # the drawing of its CLI, in cells
                                                                             # (`model/cli_cells`); None: it has none
    account: str = ""                                                        # the name a person gave its account; "":
                                                                             # none, as the default one's
    cli_label: str = ""                                                      # what a person calls the CLI alone; "": as
                                                                             # `label`, which then names no account
    runs: str = ""                                                           # what starts a session of it, as a person
                                                                             # would type it; "": `cli` alone
    variable: str = ""                                                       # what the commands of a session have its id
                                                                             # in; "": nothing says whose they are
    number: int = 1                                                          # which of its CLI's accounts it is: said
                                                                             # of one that nobody named, from 2 on
    line: str | None = None                                                  # the same drawing as the line it was
                                                                             # counted from (`model/cli_sign`)

    def __post_init__(self):
        """An id that could be read as part of another source's key is refused."""
        if not is_id(self.id):                                               # a separator, a capital, a space
            raise ValueError(f"not a source id: {self.id!r}")                # named

    def must_offer(self, what: str) -> None:
        """Nothing when the source offers `what` (`Capabilities.offers`); else a `ValueError` for whoever asked, which
        names the CLI: said before anything is run, where `NotOffered` is a caller that did not ask."""
        if not self.can.offers(what):                                        # not declared
            raise ValueError(f"{self.label} does not offer this: {what.replace('_', ' ')}")  # in words

    def logged(self) -> dict[str, str]:
        """What a line of the log adds to say whose it is: another source's label; nothing for the default one, whose
        lines stay as they were."""
        return {} if self.id == DEFAULT else {"name": self.label}            # the log's own field


def own_name(one: Source) -> str:
    """The name its person gave the account; "" for none, or for one that is called as its CLI is."""
    return "" if one.account.casefold() == (one.cli_label or one.label).casefold() else one.account


def renamed(one: Source, name: str) -> Source:
    """`one` as it is called once its person named its account `name`; with "", or with the CLI's own, by its CLI and its
    number."""
    plain = one.cli_label or one.label                                       # what a person calls the CLI
    name = "" if name.casefold() == plain.casefold() else name               # it would say nothing more
    return replace(one, account=name, cli_label=plain, label=f"{plain} ({name})" if name else unnamed(plain, one.number))


def unnamed(cli: str, number: int) -> str:
    """What an account that nobody named is called: `cli`, its CLI's name, with its number after it; the first one of a
    CLI by that name alone."""
    return f"{cli} {number}" if number > 1 else cli                          # `Claude Code 2`


def is_id(text: str) -> bool:
    """Whether `text` may name a source: it then holds no separator, and is safe in a file's name."""
    return _ID.fullmatch(text) is not None                                   # the default's "" is one


def full_key(source: str, native: str) -> str:
    """A row's key once the rows of several sources stand together: the default's as it is, another's behind its id."""
    return native if source == DEFAULT else f"{source}{SEPARATOR}{native}"   # no key of today changes


def split_key(key: str) -> tuple[str, str]:
    """The source's id and the row's own key: `full_key` undone."""
    source, found, native = key.partition(SEPARATOR)                         # at the first separator: an id holds none
    return (source, native) if found else (DEFAULT, key)                     # none: the default's


def file_of(source: str, name: str) -> str:
    """The name of a file the app keeps for each source apart: `record.json` is the default one's, as it always was, and
    `record-<source id>.json` another's, so that one that is damaged costs its own source alone."""
    stem, dot, ending = name.rpartition(".")                                 # an id is safe in a file's name
    return name if source == DEFAULT else f"{stem}-{source}{dot}{ending}"    # beside each other in one folder


def source_of(key: str | None) -> str:
    """The id of the source of the row `key`; the default's with no row."""
    return split_key(key or DEFAULT)[0]                                      # what stands before the separator, if any


def conversation_of(row: Row) -> str | None:
    """A row's conversation once those of several sources stand together, or None: two accounts may each hold one of the
    same id (a person copied a config folder), and what is done to one is never done to the other."""
    return None if row.session_id is None else full_key(source_of(row.key), row.session_id)  # as a key


def stays(key: str, listed: Mapping[str, Collection[str]]) -> bool:
    """Whether what the app keeps under a row's key stays. `listed` holds the keys of each source's last whole read, by
    the source's id: such a read drops what its own source no longer lists, and says nothing of another's rows, nor of
    those of a source that was not read whole yet."""
    mine = listed.get(source_of(key))                                        # its source's last whole read, if any
    return mine is None or key in mine                                       # not known, or listed


def full_row(source: str, row: Row) -> Row:
    """A row its source listed, as the app holds it: under its `full_key`."""
    return row if source == DEFAULT else replace(row, key=full_key(source, row.key))  # the default's as it is


def own_row(row: Row) -> Row:
    """`full_row` undone: a row as its source listed it, under the source's own key; what a source is given."""
    source, native = split_key(row.key)                                      # whose, and its own key
    return row if source == DEFAULT else replace(row, key=native)            # the default's as it is


@dataclass(frozen=True)
class SourceRead:
    """One read of a source's sessions."""
    rows: tuple[Row, ...]                                                    # of the known shape, in the source's order
    bad: tuple[EntryShapeError, ...] = ()                                    # the others: shown, never dropped unsaid
    installed: str | None = None                                             # the program a start would run now
    missing: str | None = None                                               # why others may be there that are not in it,
                                                                             # in words; None: these are all
    late: str | None = None                                                  # what is waited for of its CLI, in words


@dataclass(frozen=True)
class Start:
    """What a new session is started with."""
    folder: str                                                              # where it works
    palette: str                                                             # the terminal's colours: `dark` or `light`
    prompt: str | None = None                                                # its first prompt; None: it waits for one
    model: str | None = None                                                 # of `Capabilities.models`; None: the CLI's
    effort: str | None = None                                                # of `Capabilities.efforts`; None: as well
    worktree: bool = False                                                   # in a worktree of its own; else its edits
                                                                             # are in place


@dataclass(frozen=True)
class Resume:
    """What a past conversation is taken up again with."""
    conversation: str                                                        # its id
    folder: str                                                              # where it goes on
    palette: str                                                             # as a start's
    label: str | None = None                                                 # the app's name for it; None: none given
    worktree: bool = False                                                   # it was started to have a worktree of its
                                                                             # own, and may have none yet


@dataclass(frozen=True)
class Verdict:
    """What the window says of a CLI that cannot serve the app: `kind` (which case), `line` (one line, for the bar),
    `title` and `lines` (the pane's card while no session is shown; the last line is the command), `sign_in` (the CLI's
    own login mends it: the card offers to open it in the pane), `lacks` (in one word, wherever an account is named)."""
    kind: str                                                                # the case, as the source names it
    line: str                                                                # the bar's line, the command included
    title: str                                                               # the card's title
    lines: tuple[str, ...]                                                   # the card's lines, the command last
    sign_in: bool = False                                                    # its own login, opened from the card
    lacks: str | None = None                                                 # LOGIN: nobody is signed in to it; PROGRAM:
                                                                             # it is not found; None: something else


@dataclass(frozen=True)
class Check:
    """Whether the CLI can serve the app: a verdict, or None when nothing is wrong or nothing is known."""
    verdict: Verdict | None = None                                           # what to say, and the one thing to do
    version: str | None = None                                               # as the CLI writes it; None: not read
    note: str | None = None                                                  # UNREADABLE or UNTESTED, for the log alone
