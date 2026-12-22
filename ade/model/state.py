"""The one typed tree of everything the page receives (one view state, pushed to every open page). Pure.

Three things travel to the page, and their shapes are all here: the pushed `State`, the results of the read
commands (a file's diff, a file's text, a subagent's items), and the text frames of the two sockets. The page draws
them and decides nothing, so every word, mark and colour choice is already made in the values below. The empty
tree is committed as `tests/fixtures/state-empty.json`.

The tree belongs to no single model, so it has a home of its own.
"""
from __future__ import annotations

from dataclasses import asdict                                               # the settings as plain values
from typing import NotRequired, Sequence, TypedDict                          # a part added later; JSON shapes

from ade.model.driving import Driving, keys_on                               # who may act; is the switch on now
from ade.model.history_state import SearchState, empty_search                # the filter's results
from ade.model.keymap import DEFAULT_KEYS, window_chords                     # the key map of a first start; its kept chords
from ade.model.palette import Palette, ansi_theme, style_vars                # the derived colours, as the page takes them
from ade.model.paths import folder_name                                      # a folder's name, as a row writes it
from ade.model.session import (WORDS_YOUR_TURN, Row, actions_for, group_of, hint_of, state_words,  # a session,
                               tone_of, waited_words)                        # what it shows, how long it waited
from ade.model.shell_state import ShellState, empty_shell              # the shell's drawer
from ade.model.settings import DEFAULTS, EFFORTS, MODELS, Settings, drawn_size  # a first start's; zoomed size; a
                                                                             # start's two lists
from ade.model.view import View                                              # the shared view, for a first start's
from ade.model.view_state import ViewState, view_state                       # the view as JSON (split out)
from ade.model.worktree_state import WorktreesState                          # the worktree switch's list

STATE_VERSION = 1                                                            # raised when a key changes its meaning
FRAME_STATE = "state"                                                        # state socket, backend → page: {type, state}
FRAME_RESET, FRAME_OWNER, FRAME_SIZE = "reset", "owner", "size"              # terminal socket, backend → page (text)
REPORT_RESIZE, REPORT_INPUT = "resize", "input"                              # terminal socket, page → backend (text)
REPORT_VISIBLE, REPORT_ON_SCREEN = "visible", "on_screen"                    # the two other reports, page → backend
REPORT_ACK = "ack"                                                           # page → backend: `{type: ack, n}`, the
                                                                             # widget cleared for the pty numbered n


class Problem(TypedDict):
    """Something that could not be read or parsed, shown as written: never a silent empty state."""
    kind: str                                                                # `list`, `shape`, `transcript`, `git`, `watch`, `layer`, `claude`
    message: str                                                             # the error's text
    raw: str | None                                                          # the raw output or entry, when there is one


class CountsState(TypedDict):
    """Added and removed lines."""
    added: int
    removed: int


class RowState(TypedDict):
    """One row of the list, drawn as it is."""
    key: str
    number: int                                                              # the `n.` of its first line
    kind: str
    id: str | None
    session_id: str | None
    name: str | None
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
    tone: str                                                                # the dot's: `orange`, `alive`, `ready` or `dim`
    hint: str                                                                # the hover's first line, in words
    attachable: bool                                                        # False: «not running · ↵ opens it», or interactive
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


class TrustOffer(TypedDict):
    """A resume Claude Code refused for its folder (`model/trust`): what the act «trust this folder and open it» runs."""
    session_id: str                                                          # the conversation to resume
    folder: str                                                              # the folder Claude Code asks about


class ControlState(TypedDict):
    """A control under a card's lines, pressed twice (`bring it here`): the page draws it, arms it at
    the first press and sends its command at the second; the words of both moments are the backend's. With `trust`,
    one press sends `trust` with it instead (`model/trust`)."""
    words: str                                                               # what the control says
    armed: str                                                               # what it says once pressed, until the second
    trust: NotRequired[TrustOffer]                                           # the trust act's, on a card that offers it


class CardState(TypedDict):
    """What the pane says where it shows no terminal (`model/pane`): the widget is not displayed."""
    kind: str                                                                # a kind of `model.pane`
    title: str                                                               # in the strong weight
    lines: list[str]                                                         # dim, under the title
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
    note_click: str | None                                                   # what a click on the note does: `open`, or None


class OutsideState(TypedDict):
    """The notice of the last outside command."""
    command: str
    caller: str
    at: float                                                                # wall-clock seconds


class DrivingState(TypedDict):
    """Who is driving."""
    keys_on: bool
    keys_until: float | None                                                 # wall-clock seconds, for the mark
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


class FileState(TypedDict):
    """One changed file in the Diff tab's index."""
    path: str
    status: str                                                              # a `model.changes.Status` value
    counts: CountsState | None
    old_path: str | None
    drawable: bool
    file_kind: str                                                           # `model.filekind`: one of its nine kinds


class DiffPanel(TypedDict):
    """The Diff tab of the selected session."""
    label: str                                                               # «uncommitted, against HEAD on <branch>»
    raw: NotRequired[str]                                                    # git is not run there: a setting, on hover
    first: list[FileState]                                                   # this session's files
    listed: list[str]                                                        # touched, not reported by git
    second: list[FileState]                                                  # other changes in this folder
    counts: CountsState                                                      # the first group's sums
    notes: list[Problem]                                                     # not a repository, no commit, no transcript, slow poll
    shown: dict[str, int]                                                    # {lines, filter_from}: 200, 12
    version: int                                                             # moves whenever a listed file's content may have


class NodeState(TypedDict):
    """One line of the tree."""
    name: str
    path: str                                                                # relative to the session's folder: `ls`
    kind: str
    mark: str | None
    outside: bool
    checkout_path: str                                                       # relative to the checkout: `open-file`
    file_kind: str                                                           # `model.filekind`: one of its nine kinds


class ListingState(TypedDict):
    """One listed directory."""
    nodes: list[NodeState]
    more: int


class FilesPanel(TypedDict):
    """The Files section of the selected session."""
    root: str                                                                # the session's `cwd`: the tree's top
    branch: str | None
    ahead: int | None
    listings: dict[str, ListingState]                                        # directory (relative to `root`, `""` it) → its listing
    notes: list[Problem]
    worktrees: WorktreesState | None                                         # more than one worktree: the list, the head


class ArtifactState(TypedDict):
    """One published page."""
    title: str
    url: str


class StripState(TypedDict):
    """One subagent of the strip."""
    agent: str
    type: str
    description: str
    mark: str
    elsewhere: bool


class FolderState(TypedDict):
    """One line of the new-session panel's table: `path` is sent in `start`, `shown` is drawn (`~/…`)."""
    path: str
    sessions: int
    shown: str                                                               # `path` as read (`model.session.shown_path`)


class FilePaneState(TypedDict):
    """What the file pane shows for the open file; its content is fetched by `file-diff` or `file`."""
    path: str
    mode: str                                                                # `diff` or `text`
    note: Problem | None
    file_kind: str                                                           # `model.filekind`: the head's glyph and colour


class Panels(TypedDict):
    """Each panel's payload for the selected session."""
    diff: DiffPanel | None
    files: FilesPanel | None
    artifacts: list[ArtifactState]
    strip: list[StripState]
    folders: list[FolderState]
    file: FilePaneState | None
    cover: list[str]                                                         # a sleeping session's last lines
    pending: list[str]                                                       # first reads under way (`model.pending`)


class EventState(TypedDict):
    """A desktop notification a hidden page shows once (`model/notify`)."""
    number: str                                                              # `<first call, ms>-<count>`: its tag, never reused
    kind: str                                                                # `needs` or `finished`
    key: str                                                                 # the row a click selects
    title: str                                                               # the notification's title
    body: str                                                                # and its body, in the page's voice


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


class LineState(TypedDict):
    """One line of a file's diff (`model.difftext.Line`)."""
    kind: str
    old: int | None
    new: int | None
    text: str
    pieces: list[list[str]]                                                  # `[class, text]`: one of five classes, or `""`


class FileDiffState(TypedDict):
    """The answer of `file-diff`."""
    path: str
    lines: list[LineState]
    cut: bool
    more: int | None                                                         # lines left out by the cap; None: not known
    note: str | None
    raw: NotRequired[str]                                                    # what the note is about, on hover


class FileTextState(TypedDict):
    """The answer of `file`: each line as (class, text) pairs, the class one of the highlighter's five or `""`."""
    path: str
    lines: list[list[list[str]]]
    cut: bool
    note: str | None


class ItemState(TypedDict):
    """One item of the answer of `subagent-items` (`model.subagent.Item`)."""
    kind: str
    text: str
    name: str | None


def row_state(row: Row, number: int, cwd_shown: str | None = None, now: float | None = None) -> RowState:
    """A row as JSON, with everything the page would otherwise have to decide: `model.session.group_of`,
    `state_words`, `tone_of` (the dot) and `hint_of` (the hover's first line), `actions_for`, the
    folder's name, whether the terminal may attach by passing over it.
    `cwd_shown` is the folder as the person reads it (`usecases.sessions` gives it); None writes `cwd` as it is.
    `now` is the wall clock: `waited` says how long the row has waited, by `waited_words`; None, or a
    row with no wait, says nothing. The model reads no clock.

    `attachable` is True only for a background row whose process lives (`pid` present): passing over any other row
    never attaches, because attaching to a session whose process is not running restarts it.

    A row at rest says no words: `words` is "" where the model says «your turn» (its dim dot says it does nothing,
    its hover `hint` says «your turn: …»); the model's words stay for every rule that reads them (`model/notify`,
    `model/search`)."""
    words = state_words(row)                                                 # the second line's words, and orange
    drawn = "" if words.text == WORDS_YOUR_TURN else words.text              # at rest: no words drawn
    waited = "" if now is None or row.waiting_since is None else waited_words(now - row.waiting_since)  # its age
    counts = None if row.counts is None else CountsState(added=row.counts.added, removed=row.counts.removed)
    layer = None if row.layer is None else dict(row.layer)                   # a layer's answer, as given
    return RowState(key=row.key, number=number, kind=row.kind, id=row.id, session_id=row.session_id,  # who it is
                    name=row.label or row.name, listed_name=row.name, cwd=row.cwd,  # its names; where
                    cwd_shown=row.cwd if cwd_shown is None else cwd_shown,  # as read
                    folder=folder_name(row.cwd), started_at=row.started_at,  # its folder's name; since when
                    pid=row.pid, state=row.state, status=row.status, waiting_for=row.waiting_for,  # raw
                    raw=dict(row.raw), group=group_of(row).value, words=drawn, orange=words.orange,  # as drawn
                    waited=waited, tone=tone_of(row), hint=hint_of(row),     # its wait; the dot, its hover in words
                    attachable=row.kind == "background" and row.pid is not None,  # only a live background session
                    counts=counts, counts_seen=row.counts_seen,          # its sums; seen on its Diff tab or not
                    actions=list(actions_for(row)), caller=row.caller, layer=layer,
                    recorded=row.recorded, behind=row.behind)                # asleep, from the record; older or not


def with_pin(row: RowState, pinned: bool) -> RowState:
    """A pushed row with whether the person pinned it (`model.pin`): every row `usecases.sessions` pushes says it; the
    page draws the pin under the row's number from it, and «Pin» or «Unpin»."""
    return RowState(**{**row, "pinned": pinned})                             # the row as built, and its pin


def driving_state(driving: Driving, now: float) -> DrivingState:
    """Who is driving, as JSON: `model.driving.keys_on` at `now`, the switch's end on the wall clock, the notice.

    A switch whose time is up reads off, with no end shown, even before the timer that ends it has run."""
    on = keys_on(driving, now)                                               # strictly before its end
    outside = None if driving.outside is None else OutsideState(             # the last outside command
        command=driving.outside.command, caller=driving.outside.caller, at=driving.outside.at)
    return DrivingState(keys_on=on, keys_until=driving.keys_until_wall if on else None, outside=outside)


def settings_state(settings: Settings, palette: Palette | None, problems: Sequence[Problem] = (),
                   folder_dialog: bool = False) -> SettingsState:
    """The settings as JSON and, once a palette is derived, its `model.palette.style_vars`, `ansi_theme`, kind
    and failed roles; with None the page keeps the defaults of its style sheet. `problems`: what the start could
    not use (a damaged or refused file), said on the page while it lasts. `folder_dialog`:
    the system's folder dialog was found at start (the page draws its control only then). `models`,
    `efforts`: a start's two closed lists, always (the new-session panel draws them; the last choice is
    in `values`)."""
    said, drawn = list(problems), drawn_size(settings)                       # as the page takes them; the widget's font
    lists = {"models": list(MODELS), "efforts": list(EFFORTS)}               # a start's choices
    if palette is None:                                                      # nothing derived yet
        return SettingsState(values=asdict(settings), vars={}, ansi=None, kind=None, failed_roles=[], problems=said,
                             drawn_px=drawn, folder_dialog=folder_dialog, **lists)  # the page's factor is 1 without vars
    return SettingsState(values=asdict(settings), vars=style_vars(palette, settings),  # every variable the page sets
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
        driving=DrivingState(keys_on=False, keys_until=None, outside=None),  # the switch is off at every start
        settings=settings_state(DEFAULTS, None),                             # no variables yet: the factor is 1
        keys=dict(DEFAULT_KEYS), window_keys=window_chords(DEFAULT_KEYS), extensions=[],  # the default map; none
        panels=Panels(diff=None, files=None, artifacts=[], strip=[], folders=[], file=None, cover=[],  # nothing
                      pending=[]))                                           # selected, nothing read
