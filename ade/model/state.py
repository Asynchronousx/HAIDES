"""The one typed tree of everything the page receives (one view state, pushed to every open page). Pure.

Three things travel to the page: the pushed `State`, the results of the read commands (a file's diff, a file's text, a
subagent's items), and the text frames of the two sockets. The shapes of the panels and of those results are in
`model/panels_state`, and importable from here; the others are below. The page draws them and decides nothing, so
every word, mark and colour choice is already made in their values. The empty tree is committed as
`tests/fixtures/state-empty.json`.

The tree belongs to no single model, so it has a home of its own.
"""
from __future__ import annotations

from typing import NotRequired, Sequence, TypedDict                          # a part added later; JSON shapes

from ade.model.driving import Driving                                        # who may act
from ade.model.first_offer import OfferState                                 # the first start's offer
from ade.model.groups import GroupState                                      # a group made by hand
from ade.model.history_state import SearchState, empty_search                # the filter's results
from ade.model.keymap import DEFAULT_KEYS, window_chords                     # the key map of a first start; its kept chords
from ade.model.palette import Palette, ansi_theme, style_vars                # the derived colours, as the page takes them
from ade.model.panels_state import (ArtifactState, CountsState, DiffPanel, FileDiffState, FilePaneState, FilesPanel,
                                    FileState, FileTextState, FolderState, FormattedState, ItemState, LineState,
                                    ListingState, NodeState, Panels, PictureState, Problem, StripState)
from ade.model.paths import folder_name                                      # a folder's name, as a row writes it
from ade.model.session import (HINT_ASLEEP_ONLY, WORDS_ASLEEP_ONLY, Row, actions_for, drawn_words,  # a session,
                               group_of, hint_of, state_words, tone_of, typed_blind, waited_words)  # what it shows,
                                                                             # how long it waited
from ade.model.session_name import given_name, shown_name                    # what a session is called
from ade.model.shell_state import ShellState, empty_shell                    # the shell's drawer
from ade.model.source import ACTS, Source                                    # the acts of a CLI; whose row it is
from ade.model.source_state import SourceState                               # the CLIs, as a page knows them
from ade.model.settings import DEFAULTS, EFFORTS, MODELS, Settings, drawn_size, told  # a first start's; the
                                                                             # zoomed size; as plain values; a start's lists
from ade.model.view import View                                              # the shared view, for a first start's
from ade.model.view_state import ViewState, view_state                       # the view as JSON (split out)

STATE_VERSION = 1                                                            # raised when a key changes its meaning
FRAME_STATE = "state"                                                        # state socket, backend → page: {type, state, n}
FRAME_RESET, FRAME_OWNER, FRAME_SIZE = "reset", "owner", "size"              # terminal socket, backend → page (text)
REPORT_RESIZE, REPORT_INPUT = "resize", "input"                              # terminal socket, page → backend (text)
REPORT_VISIBLE, REPORT_ON_SCREEN = "visible", "on_screen"                    # the two other reports, page → backend
REPORT_FRONT = "front"                                                       # page → backend: its window has the keys
REPORT_CUT = "cut"                                                           # page → backend: its grid was another one
                                                                             # for an instant and is the same again
REPORT_ACK = "ack"                                                           # page → backend: `{type: ack, n}`, the
                                                                             # widget cleared for the pty numbered n


class RowState(TypedDict):
    """One row of the list, drawn as it is."""
    key: str
    number: int                                                              # the `n.` of its first line
    kind: str
    id: str | None
    session_id: str | None
    name: str                                                                # what it is called (`model/session_name`): never ""
    cwd: str
    cwd_shown: str                                                           # `cwd` as read: `~/…` under the home
    folder: str                                                              # the folder's name, for the second line
    started_at: int
    pid: int | None
    state: str | None                                                        # raw
    status: str | None                                                       # raw
    waiting_for: str | None                                                  # raw
    raw: dict[str, object]                                                   # the entry as Claude Code wrote it
    group: str                                                               # a `model.session.Group` value
    words: str                                                               # the state words; "" at rest
    orange: bool                                                             # «needs you» and nothing else
    waited: str                                                              # how long it needs you: `12m`, or ""
    tone: str                                                                # the dot's: a class of `model.session.tone_of`
    hint: str                                                                # the hover's first line, in words
    attachable: bool                                                         # False: «not running · ↵ opens it», or interactive
    counts: CountsState | None
    counts_seen: bool                                                        # `counts` seen on its Diff tab: drawn as none
    actions: list[str]                                                       # the command names that apply
    caller: str | None
    layer: dict[str, object] | None                                          # an optional layer's answer, as given
    recorded: bool                                                           # drawn from the app's record, asleep
    listed_name: str | None                                                  # Claude Code's name, `name` the label
    behind: str                                                              # `model.behind`'s words, or "": the key
                                                                             # menu's `restart to update` stands on it
    pinned: NotRequired[bool]                                                # pinned (`with_pin`): first in the list
    placed: NotRequired[bool]                                                # put there by hand (`with_place`); left out: not
    in_group: NotRequired[str]                                               # its group's id; left out: in none
    unnamed: NotRequired[bool]                                               # nobody has named it: `name` is its id's
                                                                             # first signs; left out: it has a name
    unbegun: NotRequired[bool]                                               # it has never had a turn, or its CLI's
                                                                             # own view opens for it: a text typed early
                                                                             # is not typed into it (`typed_blind`);
                                                                             # left out: it can be
    source: NotRequired[str]                                                 # whose it is (`with_source`), as
                                                                             # `SourceState.id`; the default's: absent
    resume_line: NotRequired[str]                                            # what a person types to go on with it in a
                                                                             # terminal of their own; absent: nothing


class TrustOffer(TypedDict):
    """A resume Claude Code refused for its folder (`model/trust`): what the act «trust this folder and open it» runs."""
    session_id: str                                                          # the conversation to resume
    folder: str                                                              # the folder Claude Code asks about


class AddOffer(TypedDict):
    """One coding CLI that a press adds, as `account-add` takes it."""
    name: str                                                                # what its account is called: the CLI's name
    cli: str                                                                 # which one


class ControlState(TypedDict):
    """A control under a card's lines, pressed twice (`bring it here`): the page draws it, arms it at
    the first press and sends its command at the second; the words of both moments are the backend's. With `trust`,
    one press sends `trust` with it instead (`model/trust`); with `login`, one press opens the CLI's own login in the
    pane (`account-login`), with no session selected; with `add`, one press, or ↵, adds that CLI, or opens the form
    that asks which."""
    words: str                                                               # what the control says
    armed: str                                                               # what it says once pressed, until the second
    trust: NotRequired[TrustOffer]                                           # the trust act's, on a card that offers it
    login: NotRequired[bool]                                                 # the sign-in, on a card that offers it
    add: NotRequired[AddOffer | None]                                        # another CLI, on the first screen without
                                                                             # the app's own; None: the person says which


class CardState(TypedDict):
    """What the pane says where it shows no terminal (`model/pane`): the widget is not displayed."""
    kind: str                                                                # a kind of `model.pane`
    title: str                                                               # in the strong weight
    lines: list[str]                                                         # dim, under the title
    command: NotRequired[str]                                                # what to run in a terminal, under the
                                                                             # lines: drawn whole, with its copy
    foot: NotRequired[str]                                                   # what is only missing, dim under the
                                                                             # control, before its command
    since: NotRequired[int]                                                  # ms: the page counts the seconds from it
    opens: bool                                                              # a click on it is the explicit open
    control: ControlState | None                                             # a control under the lines


class TerminalState(TypedDict):
    """What the pane's pty is; the owner of the size is told to each page on its own socket."""
    kind: str | None                                                         # `attach`, `launch`, `agents`, `login` or None
    session: str | None                                                      # the row the pty is attached to
    alive: bool
    exit_code: int | None
    cols: int
    rows: int
    note: str | None                                                         # a line beside a pty that is shown
    card: CardState | None                                                   # where no pty is shown
    note_click: str | None                                                   # what a click on the note does (`usecases/
                                                                             # terminal_types.click_of`), or None


class ApartState(TypedDict):
    """One session shown in a window of its own: the window's id, which its page is addressed by, its row's key, what
    its terminal is there, whether that window has the keyboard now."""
    id: str
    key: str
    terminal: TerminalState
    front: bool


class OutsideState(TypedDict):
    """The notice of the last outside command."""
    command: str
    caller: str
    at: float                                                                # wall-clock seconds


class DrivingState(TypedDict):
    """Who is driving."""
    outside: OutsideState | None


class SettingsState(TypedDict):
    """The settings, and what they become on the page."""
    values: dict[str, object]                                                # `model.settings.Settings`, as JSON
    vars: dict[str, str]                                                     # style variables: `--<role>`, `--font`, `--size`, `--radius`
    ansi: dict[str, str] | None                                              # the terminal widget's theme
    kind: str | None                                                         # the palette's kind
    failed_roles: list[str]                                                  # roles that took the text colour
    problems: list[Problem]                                                  # a file `load` could not use, while it lasts
    drawn_px: float                                                          # the terminal's font: size × zoom
    folder_dialog: bool                                                      # the system's folder dialog, found at start
    models: list[str]                                                        # a start's models, in order
    efforts: list[str]                                                       # a start's efforts, in order


class ExtensionState(TypedDict):
    """A page module the launcher asks the page to load."""
    name: str
    module: str                                                              # relative to `js/`, e.g. `./<name>.js`


class EventState(TypedDict):
    """A desktop notification a hidden page shows once (`model/notify`)."""
    number: str                                                              # `<first call, ms>-<count>`: its tag, never reused
    kind: str                                                                # `needs` or `finished`
    key: str                                                                 # the row a click selects
    name: str                                                                # whom it is about, as a notice says it
    title: str                                                               # the notification's title
    body: str                                                                # and its body, in the page's voice


class LostState(TypedDict):
    """A session that ends with the app and loses something by it (`model/held/closing`)."""
    name: str                                                                # as the list shows it
    words: str                                                               # what is under way in it, or waits
    orange: bool                                                             # it waits for the person
    leads: NotRequired[bool]                                                 # it stops leading, and may go on itself


class GivenState(TypedDict):
    """The last order that a session was given by the one that leads (`model/lead_state`)."""
    session: str                                                             # its row's key
    order: int                                                               # the order's number
    state: str                                                               # `typed`, `waits`, `working`, `answered`,
    #                                                                          `read`, `not_taken`, `ended`, `asks_you`
    why: str                                                                 # what it waits for, or why it was not given,
    #                                                                          in one word (`usecases/lead_waits`); "": it
    #                                                                          does not wait


class NeedState(TypedDict):
    """What the person is asked before the session that leads goes on (`model/lead_need`)."""
    kind: str                                                                # `account`, `no_prompts`, `stopped`
    session: str                                                             # the key of the session it is about


class SignInState(TypedDict):
    """The last sign-in, sign-out or choice of a sign-in that ended by itself; its screen is gone."""
    number: int                                                              # the how many-th of this run: said once
    words: str                                                               # whose it was, and what came of it
    tone: NotRequired[str]                                                   # `done`: it worked; `news`: nobody can say;
#                                                                              absent: it failed, or left things as they were


class LeadState(TypedDict):
    """The session that leads the others."""
    session: str                                                             # its row's key
    since: float                                                             # wall-clock seconds
    orders: int                                                              # how many it has given
    given: list[GivenState]                                                  # of each session that had one
    needs: NeedState | None
    stopped: bool                                                            # the last end of the app ended it: said once
    held: str                                                                # why nothing can be typed into it now, as
    #                                                                          `GivenState.why`: it hears of no answer
    unheard: str                                                             # what was told to it twice and never stood
    #                                                                          in its record: `order 3 is answered`; ""


class State(TypedDict):
    """Everything a page draws."""
    version: int
    rows: list[RowState]
    rows_problem: Problem | None                                             # the list could not be read, or changed shape
    need_you: int                                                            # «n need you»
    waited: str                                                              # the oldest wait: `12m`, or ""
    events: list[EventState]                                                 # the last notifications' events
    view: ViewState
    terminal: TerminalState
    driving: DrivingState
    settings: SettingsState
    keys: dict[str, str]                                                     # the checked key map
    window_keys: list[str]                                                   # its chords that act wherever the focus is
    extensions: list[ExtensionState]
    panels: Panels
    search: SearchState                                                      # the filter's results
    shell: ShellState                                                        # the shell's drawer
    shell_tab: NotRequired[ShellState]                                       # the Shell tab's; absent until pushed
    closing: NotRequired[list[LostState]]                                    # what closing the app would end; absent
                                                                             # until there is something
    apart: NotRequired[list[ApartState]]                                     # those in windows of their own
    first_offer: NotRequired[OfferState | None]                              # the first start's; absent until there is one
    groups: NotRequired[list[GroupState]]                                    # drawn order; absent until the first one
    lead: NotRequired[LeadState | None]                                      # who leads the others; None: nobody
    sign_in: NotRequired[SignInState]                                        # one that ended; absent until there is one
    host: NotRequired[str]                                                   # whose paths and keys; absent on the first
    paste_keys: NotRequired[list[str]]                                       # what pastes in a session's terminal there
                                                                             # (`keymap_hosts.PASTES`); absent: nothing
    sources: NotRequired[list[SourceState]]                                  # the CLIs, the default one first; absent
                                                                             # until the first one is there


def row_state(row: Row, number: int, cwd_shown: str | None = None, now: float | None = None) -> RowState:
    """A row as JSON, with everything the page would otherwise have to decide: `model.session.group_of`,
    `state_words`, `tone_of` (the dot) and `hint_of` (the hover's first line), `actions_for`, the
    folder's name, whether the terminal may attach by passing over it.
    `cwd_shown` is the folder as the person reads it (`usecases.sessions` gives it); None writes `cwd` as it is.
    `now` is the wall clock: `waited` says how long the row has waited, by `waited_words`; None, or a
    row with no wait, says nothing. The model reads no clock.

    `attachable` is True only for a background row whose process lives (`pid` present): passing over any other row
    never attaches, because attaching to a session whose process is not running restarts it.

    A row at rest says no words (`model.session.drawn_words`): `words` is "" where the model says «your turn» (its
    hover `hint` says «your turn: …»); the model's words stay for every rule that reads them (`model/notify`,
    `model/search`)."""
    orange, drawn = state_words(row).orange, drawn_words(row)                # who it asks; the second line's words
    waited = "" if now is None or row.waiting_since is None else waited_words(now - row.waiting_since)  # its age
    counts = None if row.counts is None else CountsState(added=row.counts.added, removed=row.counts.removed)
    layer = None if row.layer is None else dict(row.layer)                   # a layer's answer, as given
    return RowState(key=row.key, number=number, kind=row.kind, id=row.id, session_id=row.session_id,  # who it is
                    name=shown_name(row), listed_name=row.name, cwd=row.cwd,  # its names; where
                    cwd_shown=row.cwd if cwd_shown is None else cwd_shown,   # as read
                    folder=folder_name(row.cwd), started_at=row.started_at,  # its folder's name; since when
                    pid=row.pid, state=row.state, status=row.status, waiting_for=row.waiting_for,  # raw
                    raw=dict(row.raw), group=group_of(row).value, words=drawn, orange=orange,  # as drawn
                    waited=waited, tone=tone_of(row), hint=hint_of(row),     # its wait; the dot, its hover in words
                    attachable=row.kind == "background" and row.pid is not None and not row.moving,  # a live one
                    counts=counts, counts_seen=row.counts_seen,              # its sums; seen on its Diff tab or not
                    actions=list(actions_for(row)), caller=row.caller, layer=layer,
                    recorded=row.recorded, behind=row.behind,                # asleep, from the record; older or not
                    **({"unnamed": True} if given_name(row) is None else {}),  # said only when it is so
                    **({"unbegun": True} if typed_blind(row) else {}))       # as well


def with_pin(row: RowState, pinned: bool) -> RowState:
    """A pushed row with whether the person pinned it (`model.pin`): every row `usecases.sessions` pushes says it; the
    page draws the pin under the row's number from it, and «Pin» or «Unpin»."""
    return RowState(**{**row, "pinned": pinned})                             # the row as built, and its pin


def with_place(row: RowState, placed: bool) -> RowState:
    """A pushed row that stands where a hand put it (`model.order.by_hand`) says so, for the page's «newest first»;
    every other row as it is: a list nobody put in order is pushed as it always was."""
    return RowState(**{**row, "placed": True}) if placed else row            # said only when true


def with_source(row: RowState, source: Source, typed: str | None = None) -> RowState:
    """A pushed row as the CLI it runs on has it: of the acts that apply to it, those that CLI offers
    (`Capabilities.acts`); asleep, with no word of a click where that CLI takes up only what it lists
    (`Capabilities.resume`; its card: `model.pane.asleep`); whose row it is, unless it is the default source's; and
    what a person types to go on with it elsewhere, where there is such a line (`typed`)."""
    acts = [act for act in row["actions"] if act not in ACTS or source.can.offers(act)]  # the app's own, and the CLI's
    own = {"source": source.id} if source.id else {}                         # the default's says nothing
    own |= {"resume_line": typed} if typed else {}                           # said only where there is one
    if row["recorded"] and not source.can.resume:                            # a click opens nothing
        own |= {"words": WORDS_ASLEEP_ONLY, "hint": HINT_ASLEEP_ONLY.format(label=source.label)}
    return RowState(**{**row, "actions": acts, **own})                       # the row as built, with all of it


def driving_state(driving: Driving) -> DrivingState:
    """The notice of the last outside command, as JSON."""
    outside = None if driving.outside is None else OutsideState(             # the last outside command
        command=driving.outside.command, caller=driving.outside.caller, at=driving.outside.at)
    return DrivingState(outside=outside)


def settings_state(settings: Settings, palette: Palette | None, problems: Sequence[Problem] = (),
                   folder_dialog: bool = False, models: Sequence[str] = MODELS,
                   efforts: Sequence[str] = EFFORTS) -> SettingsState:
    """The settings as JSON and, once a palette is derived, its `model.palette.style_vars`, `ansi_theme`, kind
    and failed roles; with None the page keeps the defaults of its style sheet. `problems`: what the start could
    not use (a damaged or refused file), said on the page while it lasts. `folder_dialog`:
    the system's folder dialog was found at start (the page draws its control only then). `models`,
    `efforts`: a start's two closed lists, always (the new-session panel draws them; the last choice is
    in `values`): the default source's own (`Capabilities`), Claude Code's until one is given."""
    said, drawn = list(problems), drawn_size(settings)                       # as the page takes them; the widget's font
    lists = {"models": list(models), "efforts": list(efforts)}               # a start's choices
    if palette is None:                                                      # nothing derived yet
        return SettingsState(values=told(settings), vars={}, ansi=None, kind=None, failed_roles=[], problems=said,
                             drawn_px=drawn, folder_dialog=folder_dialog, **lists)  # the page's factor is 1 without vars
    return SettingsState(values=told(settings), vars=style_vars(palette, settings),  # every variable the page sets
                         ansi=ansi_theme(palette), kind=palette.kind,        # the widget's theme, the palette's kind
                         failed_roles=list(palette.failed), problems=said, drawn_px=drawn,  # roles that failed
                         folder_dialog=folder_dialog, **lists)               # a dialog found at start; the two lists


def empty_state() -> State:
    """The tree of a backend that has read nothing yet: no row, the home view, the default settings and keys."""
    return State(
        version=STATE_VERSION, rows=[], rows_problem=None, need_you=0, waited="", events=[], search=empty_search(), shell=empty_shell(),
        view=view_state(View()),                                             # the session alone
        terminal=TerminalState(kind=None, session=None, alive=False, exit_code=None, cols=0, rows=0, note=None,
                               card=None, note_click=None),                  # nothing read yet: no card either
        driving=DrivingState(outside=None),                                  # nothing came from outside
        settings=settings_state(DEFAULTS, None),                             # no variables yet: the factor is 1
        keys=dict(DEFAULT_KEYS), window_keys=window_chords(DEFAULT_KEYS), extensions=[],  # the default map; none
        panels=Panels(diff=None, files=None, artifacts=[], strip=[], folders=[], file=None, cover=[],  # nothing
                      pending=[]))                                           # selected, nothing read
