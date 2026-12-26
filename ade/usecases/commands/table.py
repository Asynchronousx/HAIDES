"""The command table: name → handler, kind, caller record.

Every action that changes the shared view, a setting, a file of the app or a session is a named command here.
The page and the control endpoint both end in `Table.call`, so the two cannot drift; what differs
between them is decided here, from the caller record and the command's kind.
"""
from __future__ import annotations

from dataclasses import dataclass, field                                     # the caller, the handlers' collaborators
from enum import Enum                                                        # the two ways in
from typing import Awaitable, Callable, Mapping, Protocol, Sequence          # a handler; the rows a command names

from ade.adapters.browser import Browser                                     # an artifact's or an address's window
from ade.adapters.default_app import DefaultApp                              # a file opened by the desktop
from ade.adapters.file_manager import FileManager                            # a path shown in its folder
from ade.adapters.clock import Clock                                         # the quiet period
from ade.adapters.log import Log                                             # each outside command
from ade.adapters.product_files import ProductFiles                          # `about`: the product's own files
from ade.model import why_not                                                # why an act does not apply, and what does
from ade.model.command import (Answer, ArgError, Spec, SpecInfo, check_args, ok, refused,  # the entry
                               spec_info)                                    # and the answer
from ade.model.driving import in_quiet_period, record_outside                # the quiet period; the notice
from ade.model.may import Role, refusal, takes                                 # who may call what
from ade.model.session import Row, SessionNameError, actions_for, find_row   # the row a command names
from ade.model.session_name import shown_name                                # what a session is called
from ade.model.trust import NotTrusted                                       # a refusal that carries an offer
from ade.usecases.account import Account                                     # the account's menu in the top bar
from ade.usecases.accounts import Accounts                                   # the accounts a person added
from ade.usecases.apart import Apart                                         # sessions in windows of their own
from ade.usecases.changes import Changes                                     # diff
from ade.usecases.folders import FolderPicker                                # the system's folder dialog
from ade.usecases.lead import Lead                                           # who leads the others
from ade.usecases.lifecycle import Lifecycle                                 # start, stop, restart, delete
from ade.usecases.last_starts import LastStarts                              # what New session begins with
from ade.usecases.first_offer import FirstOffer                              # the first start's
from ade.usecases.own_tree import OwnTrees                                   # a session in a worktree of its own
from ade.usecases.model_lists import ModelLists                              # what a start can be given
from ade.usecases.sessions import Sessions                                   # the rows a command names
from ade.usecases.shell import Shells                                        # the person's own shells
from ade.usecases.shell_tab import TabShells                                 # the Shell tab's shells
from ade.usecases.settings import SettingsService                            # settings and palettes
from ade.usecases.sources import Sources                                     # the CLI a session runs on
from ade.usecases.content_border import ContentBorder                        # another account's words
from ade.usecases.stopped import Stopped                                     # what a person stopped
from ade.usecases.terminal import Terminal                                   # attach
from ade.usecases.thrown_away import ThrownAway                              # what an act would lose
from ade.usecases.transcripts import Transcripts                             # artifacts, subagents
from ade.usecases.tree import Tree                                           # listings, a file's text
from ade.usecases.view import ViewHub                                        # the view, who is driving
from ade.usecases.carry import Carrying                                      # a session with another account
from ade.usecases.wake import Wake                                           # a session of another terminal, here
from ade.usecases.worktree import Worktrees                                  # the worktree switch


class Via(str, Enum):
    """The two ways in."""
    PAGE = "page"                                                            # a person in the window
    CONTROL = "control"                                                      # an outside caller, through the control endpoint


@dataclass(frozen=True)
class Caller:
    """Who calls: recorded with every outside command and shown in the window."""
    via: Via                                                                 # which way in
    session_id: str | None = None                                            # the calling session's conversation, when
    #                                                                          it is Claude Code's
    label: str = "the person"                                                # a row's name, «a session» or «a script»
    ids: Mapping[str, str] = field(default_factory=dict)                     # what its CLI, and any around it, says it
    #                                                                          is, by the variable (`adapters/callers`)
    key: str | None = None                                                   # its row, when exactly one is it
    unknown: bool = False                                                    # nobody can tell who calls: never the person

    @property
    def is_session(self) -> bool:
        """Whether a coding CLI's session calls, whichever: never a hand of the person's."""
        return bool(self.ids or self.session_id or self.key or self.unknown)


class Leading(Protocol):
    """What the table asks of who leads (`usecases/lead`)."""

    def is_lead(self, caller: Caller) -> bool:
        """Whether the caller is the session that leads the others."""

    def is_itself(self, named: str) -> bool:
        """Whether a command names the lead so."""

    @property
    def border(self) -> ContentBorder:
        """Which session is shown what stands in another one."""

    def row_of(self, name: str, args: Mapping[str, object]) -> Row | None:
        """The session that a command is about."""

    def busy_hands(self, name: str, args: Mapping[str, object], quiet: bool) -> str | None:
        """Why a session is not taken away now: the person works in it; None: they do not."""

    def not_now(self, name: str, args: Mapping[str, object]) -> str | None:
        """Why the lead's command is not done now; None: it is."""

    def tells(self, name: str, args: Mapping[str, object]) -> bool:
        """Whether the command only asks how leading is done, where any session may lead."""

    async def wanted(self, name: str, args: Mapping[str, object], caller: Caller) -> str | None:
        """A session that does not lead calls `name`: it leads from here on, where it may take it by itself; or why it does
        not, in words of its own; None: nothing of its own is said."""

    def first_page(self, caller: Caller) -> str | None:
        """What the caller reads before this answer: the lead, before its first one."""


QUIET = "the person is at the keys of HAIDES now: try again in a few seconds"                      # the person comes first
PAGE_CALLER = Caller(Via.PAGE)                                               # the caller of every command a page sends
Handler = Callable[[Mapping[str, object], Caller], Awaitable[object]]        # checked arguments, the caller → the result


@dataclass
class Deps:
    """What the families' handlers work with; built once by the launcher."""
    hub: ViewHub                                                             # the view and who is driving
    sessions: Sessions                                                       # the rows
    lifecycle: Lifecycle                                                     # acting on sessions
    terminal: Terminal                                                       # the pane
    transcripts: Transcripts                                                 # artifacts, subagents
    changes: Changes                                                         # diff
    tree: Tree                                                               # files
    settings: SettingsService                                                # settings
    sources: Sources                                                         # recent output; what each CLI offers
    browser: Browser                                                         # links
    file_manager: FileManager                                                # a link shown in its folder
    clock: Clock                                                             # instants
    log: Log                                                                 # events
    open_window: Callable[[], None]                                          # mint a one-time code and open a window (the launcher's)
    dialog: FolderPicker | None = None                                       # the folder dialog; None: none here
    carrying: Carrying | None = None                                         # its account changed; None: none here
    wake: Wake | None = None                                                 # a bring here; None: none here
    worktrees: Worktrees | None = None                                       # the worktree switch; None: none
    shells: Shells | None = None                                             # the shell's drawer; None: none
    tab_shells: TabShells | None = None                                      # the Shell tab's; None: none
    account: Account | None = None                                           # the account row; None: none
    accounts: Accounts | None = None                                         # those a person added; None: none can be
    models: ModelLists | None = None                                         # each account's models; None: none told
    last_starts: LastStarts | None = None                                    # what New session begins with; None: none
    first_offer: FirstOffer | None = None                                    # the first start's; None: none
    own_trees: OwnTrees | None = None                                        # sessions in worktrees; None: none
    apart: Apart | None = None                                               # who is in a window of its own; None: none
    product: ProductFiles = field(default_factory=ProductFiles)              # the product's files, read at each `about`
    default_app: DefaultApp | None = None                                    # a file's default program; None: none
    lead: Lead | None = None                                                 # who leads the others; None: nobody can
    stopped: Stopped = field(default_factory=Stopped)                        # what a person stopped
    thrown: ThrownAway | None = None                                         # what an act would lose; None: nobody asks


def unbuilt(family: str, name: str, stage: str) -> Handler:
    """The handler of a command not built yet: it raises `NotImplementedError` naming its build label, which
    `Table.call` answers as `not built`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Not built yet."""
        raise NotImplementedError(f"stage {stage}: usecases.commands.{family}.{name}")  # the owner says when
    return handler                                                           # registered in the table as it is


class Table:
    """Name → (spec, handler). A name is entered once and never changed."""

    def __init__(self, hub: ViewHub, settings: SettingsService, clock: Clock, log: Log):
        """An empty table; the families register themselves (`usecases.commands.register_all`)."""
        self._hub, self._settings, self._clock, self._log = hub, settings, clock, log  # for the checks by kind
        self._entries: dict[str, tuple[Spec, Handler]] = {}                  # the table itself
        self._leading: Leading | None = None                                 # who leads; None: nobody can

    def use_leading(self, leading: Leading) -> None:
        """Ask `leading` from now on which caller leads the others (the launcher's, once)."""
        self._leading = leading

    def register(self, spec: Spec, handler: Handler) -> None:
        """Enter one command. A name entered twice is a mistake of the build, not of a caller."""
        if spec.name in self._entries:                                       # names are unique
            raise ValueError(f"command {spec.name!r} is registered twice")   # found at start, not at a call
        self._entries[spec.name] = (spec, handler)                           # entered

    def names(self) -> frozenset[str]:
        """Every command's name: what the key map is checked against (`model.keymap.validate`)."""
        return frozenset(self._entries)                                      # the names alone

    def listing(self) -> list[SpecInfo]:
        """Every command as JSON, by name: what `ade` prints and a managing session reads to learn the table."""
        return [spec_info(spec) for _name, (spec, _handler) in sorted(self._entries.items())]  # sorted by name

    async def call(self, name: str, args: Mapping[str, object], caller: Caller) -> Answer:
        """Run one command for one caller and answer `{ok, result}` or `{ok: false, error}`.

        The name is looked up and its handler run; before the handler, in this order: `model.command.check_args`;
        `model.may.refusal`, by who calls; for `Via.CONTROL`, a command that changes the view (`spec.changes_view`, or
        its `view_if` argument true) refused while `model.driving.in_quiet_period`; and after it, for `Via.CONTROL`,
        `hub.drive(model.driving.record_outside)` and one log line (name, caller, kind, outcome). An exception of a
        handler becomes `{ok: false, error}` with its own text."""
        entry = self._entries.get(name)                                      # the command, if it exists
        if entry is None:                                                    # no such name
            if caller.via is Via.CONTROL:                                    # an outside call is logged all the same
                self._log.event("command", command=name[:64], caller=caller.label, command_kind="unknown",
                                outcome="refused")                           # the name, bounded; never the arguments
            return refused(f"unknown command: {name}")                       # said, with the name
        spec, handler = entry                                                # the command
        refusal = await self._refusal(spec, args, caller)                    # the checks, in their order
        if isinstance(refusal, str):                                         # refused before the handler
            return self._after(spec, caller, refused(refusal), ran=False)    # nothing ran
        try:
            answer = ok(self._shown(name, await handler(refusal, caller), caller))  # the checked arguments → the result
        except NotImplementedError as error:                                 # a use case not built yet
            answer = refused(f"not built: {name} ({str(error).split(':')[0]})")  # `not built: <name> (<label>)`
        except Exception as error:                                           # noqa: BLE001 — every failure is an answer
            answer = refused(str(error) or type(error).__name__)             # its own text
            if isinstance(error, NotTrusted):                                # a resume refused for its folder
                answer["trust"] = error.offer                                # the offer, apart from the words
            if not _domain(error):                                           # a bug, not a refusal
                self._log.event("command.error", command=name, caller=caller.label,
                                error=f"{type(error).__name__}: {error}")    # a trace, never the arguments
        return self._after(spec, caller, answer, ran=True)                   # recorded for an outside caller

    async def _refusal(self, spec: Spec, args: Mapping[str, object], caller: Caller) -> dict[str, object] | str:
        """The checked arguments, or the reason the call is refused before its handler, in the order of
        the checks: the arguments; whether a session takes the lead with it, or reads why it does not (`wanted`); what this
        caller may not call (`model.may`); for an outside caller, a view-changing
        command inside the quiet period."""
        try:
            checked = check_args(spec, args)                                 # names, types, choices
        except ArgError as error:                                            # missing, unknown, of the wrong type
            return str(error)                                                # named
        role = self._role(caller)                                            # the window, a terminal, a session
        told = False                                                         # it asks how leading is done
        if role is Role.SESSION and self._leading is not None:
            if (why := await self._leading.wanted(spec.name, checked, caller)) is not None:
                return why
            role, told = self._role(caller), self._leading.tells(spec.name, checked)  # it may lead from here on
        named, leads = str(checked.get("session") or ""), role is Role.LEAD  # which one a command of the lead's names
        itself = leads and self._leading.is_itself(named)
        if (why := refusal(role, spec, itself, told)) is not None:           # not this caller's
            return why
        outside = role is not Role.WINDOW                                    # the control endpoint
        changes_view = spec.changes_view or (spec.view_if is not None and checked.get(spec.view_if) is True)
        if outside and changes_view:                                         # could move what the person types into
            if self._quiet():                                                # the person pressed something
                return QUIET                                                 # the person comes first
        if outside and self._leading is not None and takes(spec.name):
            if (why := self._leading.busy_hands(spec.name, checked, self._quiet())) is not None:  # under their hands
                return why
        if role is Role.SESSION and self._leading is not None:               # of its own account alone
            row = self._leading.row_of(spec.name, checked)
            if (why := self._leading.border.refusal(spec.name, checked, caller, row)) is not None:
                return why
        if leads and (why := self._leading.not_now(spec.name, checked)) is not None:  # the person typed there, or is asked
            return why
        return checked                                                       # the handler may run

    def _quiet(self) -> bool:
        """Whether the person pressed something in the window a moment ago; how long that is, is their setting."""
        return in_quiet_period(self._hub.driving, self._clock.monotonic(), self._settings.get().quiet_seconds)

    def _shown(self, name: str, result: object, caller: Caller) -> object:
        """What the caller is given of an answer: a session, nothing of what stands in those of other accounts."""
        role = self._role(caller)
        if role not in (Role.LEAD, Role.SESSION) or self._leading is None:
            return result
        return self._leading.border.shown(name, result, caller, role is Role.LEAD)

    def _role(self, caller: Caller) -> Role:
        """Who calls: the window; else a session when any CLI's variable says so, and the lead when it is that one;
        else a terminal of the person's own."""
        if caller.via is Via.PAGE:                                           # behind the page's own secret
            return Role.WINDOW
        if not caller.is_session:                                            # no CLI around it
            return Role.TERMINAL
        leads = self._leading is not None and self._leading.is_lead(caller)
        return Role.LEAD if leads else Role.SESSION

    def _after(self, spec: Spec, caller: Caller, answer: Answer, ran: bool) -> Answer:
        """For an outside caller: the window's notice of a command that ran (`record_outside`), and one log line
        of every call with its name, caller, kind and outcome, never its arguments. The answer, unchanged but
        for the page before the lead's first one."""
        if caller.via is not Via.CONTROL:                                    # the page's own commands
            return answer                                                    # nothing recorded
        if ran:                                                              # it reached its handler
            label, wall = caller.label, self._clock.now()                    # who, and when (shown)
            self._hub.drive(lambda d: record_outside(d, spec.name, label, wall))  # until the person's next press
        self._log.event("command", command=spec.name, caller=caller.label, command_kind=spec.kind.value,
                        outcome="ok" if answer.get("ok") else "refused")     # never the arguments
        page = None if self._leading is None else self._leading.first_page(caller)  # its first one, whatever it was
        return answer if page is None else {**answer, "before": page}


def _domain(error: Exception) -> bool:
    """True for the errors a use case raises to refuse (a value, a refusal, a failed command, a missing file, a name
    that names nothing); anything else (`AttributeError`, `TypeError`, `KeyError`…) is a bug and is logged."""
    return isinstance(error, (ValueError, RuntimeError, OSError)) or type(error) is LookupError  # refusals


def named_row(rows: Sequence[Row], name: str) -> Row:
    """The row a command names (`model.session.find_row`), or a `LookupError` that lists the candidates."""
    try:
        return find_row(rows, name)                                          # id, unique prefix, exact name or key
    except SessionNameError as error:                                        # none, or several
        listed = f": candidates {', '.join(error.candidates)}" if error.candidates else ""  # an ambiguous name
        raise LookupError(f"{error}{listed}") from error                     # the message names them


def actionable(row: Row, action: str, sources: Sources) -> Row:
    """`row`, when `action` applies to it (`model.session.actions_for`) and its CLI offers it (`offered`); else a
    `ValueError` that says why, and what does (`model.why_not`)."""
    if action in actions_for(row):                                           # the actions that apply
        return offered(row, action, sources)                                 # go on, unless its CLI has no such act
    raise ValueError(why_not.now(row, action, sources.of(row.key).source))   # asleep, or open in another terminal


def offered(row: Row, what: str, sources: Sources) -> Row:
    """`row`, when the source it runs on offers `what` (`Capabilities.offers`); else a `ValueError` that names the
    CLI and what does it instead: what a CLI cannot do is refused before anything is asked of it."""
    source = sources.of(row.key).source                                      # who it is, and what it can do
    if source.can.offers(what):                                              # declared
        return row                                                           # go on
    raise ValueError(why_not.never(row, what, source))
