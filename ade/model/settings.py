"""The shape and limits of every setting, and the starting values as named constants. Pure.

`adapters.settings_store` reads and writes the file; `usecases.settings` changes one setting at a time.
"""
from __future__ import annotations

import math                                                                  # finite numbers
from dataclasses import asdict, dataclass, field                             # the settings; a field by name only
from typing import Mapping                                                   # the stored file, the launch settings

from ade.model.file_views import TABLE, VIEWS, FileViews                     # the files with two views, a setting each

POLL_VISIBLE_S, POLL_HIDDEN_S = 2.0, 10.0                                    # the list's poll, window visible or hidden
COUNTS_TICK_S = 10.0                                                         # the other rows' counts
WATCH_DEBOUNCE_MS = 200                                                      # the watcher's trailing-edge debounce
WATCH_MAX_DIRS = 30_000                                                      # folders a watcher takes; over it (a home, the
                                                                             # root) the slow poll
WATCH_AGAIN_S = 60.0                                                         # a watch that is lost is tried again so often:
#                                                                              each try starts a helper that walks the
#                                                                              tree, so not at every slow tick; a place
#                                                                              is free soon after another program ends
WATCH_START_MAX_S = 5.0                                                      # a watcher not ready by then: the slow poll
REST_BEFORE_ATTACH_MS = 400                                                  # a selection rests this long before the attach
SEEN_AFTER_S = 1.0                                                           # a question's live terminal on a reported
                                                                             # screen this long: seen
RESIZE_DELAY_MS = 120                                                        # the pty is told its size after the last change
DIFF_MAX_LINES, DIFF_MAX_BYTES = 2000, 512 * 1024                            # per file's diff
DIFF_TAB_MAX_BYTES = 2 * 1024 * 1024                                         # per Diff tab
DIFF_SHOWN_LINES, DIFF_FILTER_FROM = 200, 12                                 # an unfolded file's lines shown at a time;
                                                                             # the tab's filter from that many files
FILE_MAX_BYTES = 1024 * 1024                                                 # per file shown
SUBAGENT_RUNNING_MAX_S = 900.0                                               # a subagent's file unwritten longer: ended
TRANSCRIPT_PIECE_BYTES = 8 * 1024 * 1024                                     # a conversation file's read, at most
DIR_MAX_ENTRIES = 500                                                        # per directory listed
FOLDERS_MAX_SHOWN = 50                                                       # folders the new-session panel lists
FOLDER_DIALOG_MAX_S = 300.0                                                  # the folder dialog open at most
FOLDER_DIALOG_CHECK_S = 2.0                                                  # the start's one check of it, at most
IMPORT_MAX_BYTES = 1024 * 1024                                               # a palette file read for an import
HIDDEN_FOLDERS = (".git", "node_modules", ".venv", "__pycache__", ".claude/worktrees")  # not listed, not watched
FONT_SIZE_MIN, FONT_SIZE_MAX = 9, 24                                         # the size's range
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 50, 200, 10                                  # the zoom's range and step, percent
RADIUS_PX = 6                                                                # rounded corners; reaches the page as --radius
FILE_TAKES_CENTRE_PX, BAR_HIDDEN_PX = 1100, 700                              # the page's own narrow rules
CODE_LIFETIME_S = 10.0                                                       # the one-time code of the first request
QUIET_SECONDS = 5.0                                                          # the quiet period
CORNERS = ("square", "round")                                                # a box's corners
STYLES = ("retro", "minimal")                                                # how every sign of the window is drawn: in
                                                                             # cells, or as thin lines
START = ("start_screen", "as_left", "session_alone")                         # what the window shows at start
NOTIFY = ("off", "needs", "all")                                             # desktop notifications: none, «needs you»,
                                                                             # or both kinds
EDGE_PEEK = ("on", "off")                                                    # a hidden region shown while the pointer rests
                                                                             # at its edge, or never
QUICK_COMMANDS = ("asked", "always")                                         # the line of quick commands at the foot:
                                                                             # opened by its key, or always there
UPDATES = ("on", "off")                                                      # the page asks the shell for a newer release,
                                                                             # or never
SOUND = ("on", "off")                                                        # the notice's soft tap with its line, or none
MARKDOWN = VIEWS                                                             # how the file pane shows a Markdown file
LOGO, HEADED, NUMBERED, BARE = "logo", "by_cli", "numbers", "off"            # each row with its CLI's sign; headings; each
                                                                             # row with its number; the names alone
SESSIONS = (LOGO, HEADED, NUMBERED, BARE)                                    # how the session list looks, one of the four
CLI_ICON = ("several", "off")                                                # an earlier name for a part of it, read from
                                                                             # `sessions`: signs in the window, or none
BY_CLI = ("on", "off")                                                       # another: headings, or the person's own order
CONTROL = ("off", "on", "any")                                               # who may lead the others: nobody, one that the
                                                                             # person picks, any session that asks for it
                                                                             # (what each means: `model/control`)
MODELS = ("haiku", "sonnet", "opus", "fable")                                # a start's model: Claude Code's four aliases
                                                                             # as the panel shows them: low to high,
                                                                             # as the efforts
EFFORTS = ("low", "medium", "high", "xhigh", "max")                          # a start's effort: its five levels, any model's
AUTO = "auto"                                                                # the page's word for no model or no effort
                                                                             # (Claude Code's own default): on the wire
                                                                             # only, never stored, never in a line
EVENTS_KEPT = 10                                                             # the last events the state carries
SHELLS_MAX = 12                                                              # live shells at most
SHELL_TAIL_BYTES = 256 * 1024                                                # a shell's output kept for a page that joins
SHELL_SCROLLBACK = 5000                                                      # lines of history the drawer's widget keeps
APP_PORT = 7841                                                              # the real app's loopback port: one address
                                                                             # from start to start
PERSON_ONLY = frozenset({"cap", "quiet_seconds", "notify",                   # a person's only: no outside
                         "quick_commands", "updates", "sound", "start",      # command changes them
                         "sessions", "cli_icon", "by_cli",                    # the last two of these by
                         "control"})                                         # their earlier names; who may give work
RETIRED = ("companion", "colours", "keys_minutes", "key_menu")               # keys of settings that left: dropped when
                                                                             # read. Every version up to 0.1.1 wrote
                                                                             # `key_menu`, so a kept one is no choice
ONCE: Mapping[str, tuple[str, ...]] = {                                      # what a kept file may hold under a name that
    "cli_icon": (*CLI_ICON, "dot", "number", "always"),                      # left for `sessions`: its values, those of the
    "by_cli": BY_CLI,                                                        # trial versions too
}
LAUNCH_SETTINGS: Mapping[str, Mapping[str, object]] = {                      # the inline `--settings` by palette kind
    "dark": {"worktree": {"bgIsolation": "none"}, "theme": "dark-ansi"},     # edits in place, the widget's 16 colours
    "light": {"worktree": {"bgIsolation": "none"}, "theme": "light-ansi"},   # the same for a light palette
}
OWN_TREE: Mapping[str, object] = {"bgIsolation": "worktree"}                 # Claude Code's own default: at its first edit
                                                                             # a session goes on in a worktree it makes


@dataclass(frozen=True)
class Settings(FileViews):
    """Every setting with its default; before them one for each kind of file with two views, by name only: they come
    from the table (`model.file_views.TABLE`), which alone names a view."""
    palette: str = "haides"                                                  # a built-in name or a file of themes/
    font: str = "Hack Nerd Font Mono"                                        # then the system monospace
    size: int = 13                                                           # px, FONT_SIZE_MIN to FONT_SIZE_MAX
    corners: str = "square"                                                  # one of CORNERS; square at a first start
    cap: int | None = None                                                   # live background sessions; None: no cap
    quiet_seconds: float = QUIET_SECONDS                                     # person only
    start: str = "start_screen"                                              # one of START; person only
    poll_visible_s: float = POLL_VISIBLE_S                                   # the poll while a window is visible
    poll_hidden_s: float = POLL_HIDDEN_S                                     # the poll while none is
    quick_commands: str = field(default="asked", kw_only=True)               # one of QUICK_COMMANDS; person only,
                                                                             # before `notify` (the last five fields stay
                                                                             # put), by name only: `Settings(...)` by
                                                                             # position keeps its meaning
    updates: str = field(default="on", kw_only=True)                         # one of UPDATES; person only.
                                                                             # Right after `quick_commands`, by name
    sound: str = field(default="on", kw_only=True)                           # one of SOUND; person only. Right after
                                                                             # `updates`, by name only, as it
    sessions: str = field(default=LOGO, kw_only=True)                        # one of SESSIONS; person only. Right after
                                                                             # `sound`, by name only, as it
    control: str = field(default="off", kw_only=True)                        # one of CONTROL; person only. After those,
                                                                             # by name only, as they
    style: str = field(default="retro", kw_only=True)                        # one of STYLES; any caller's, as `corners`.
                                                                             # Last of those, by name only
    notify: str = "all"                                                      # one of NOTIFY; person only
    edge_peek: str = "on"                                                    # one of EDGE_PEEK; any caller's
    last_model: str | None = None                                            # one of MODELS: the person's last start's;
    last_effort: str | None = None                                           # one of EFFORTS; None until then, or auto
    zoom: int = 100                                                          # percent, ZOOM_MIN to ZOOM_MAX; the last field

    @property
    def cli_icon(self) -> str:
        """Whether the window draws the CLIs' signs beside sessions, by the earlier name: one of CLI_ICON."""
        return "several" if self.sessions in (LOGO, HEADED) else "off"       # numbers and names alone have none

    @property
    def by_cli(self) -> str:
        """Whether the list stands under the CLIs' headings, by the earlier name: one of BY_CLI."""
        return "on" if self.sessions == HEADED else "off"


DEFAULTS = Settings()                                                        # what a first start runs with
FIRST_KEPT = frozenset({"palette", "font", "size", "corners", "cap", "quiet_seconds", "start", "poll_visible_s",  # those
                        "poll_hidden_s", "updates", "sound", "notify", "edge_peek", "last_model", "last_effort",  # that
                        "zoom"})                                             # 0.1.1 knows: any other name it refuses


def launch_settings(kind: str, worktree: bool = False) -> Mapping[str, Mapping[str, object]]:
    """The inline `--settings` of a session of Claude Code for a palette of that `kind`: its edits in place, or in a
    worktree of its own."""
    return {**LAUNCH_SETTINGS[kind], "worktree": OWN_TREE} if worktree else LAUNCH_SETTINGS[kind]  # the same order


class SettingError(ValueError):
    """A setting that is unknown or outside its limits."""

    def __init__(self, name: str, reason: str):
        """`name` is the setting; `reason` says what is wrong with its value."""
        super().__init__(f"{name}: {reason}")                                # the message
        self.name, self.reason = name, reason                                # kept for the panel


_CHOICES = {"corners": CORNERS, "start": START, "notify": NOTIFY,            # a closed list
            "edge_peek": EDGE_PEEK, "quick_commands": QUICK_COMMANDS, "updates": UPDATES,
            "sound": SOUND, "sessions": SESSIONS, "control": CONTROL, "style": STYLES,
            **dict.fromkeys(TABLE, VIEWS)}                                   # and each kind of file with two views
_CHOSEN = {"last_model": MODELS, "last_effort": EFFORTS}                     # a closed list, or None: not chosen yet
_TEXTS =("palette", "font")                                                  # settings that are a non-empty name
_POSITIVE = ("poll_visible_s", "poll_hidden_s")                              # seconds, above zero
_NAMES = tuple(Settings.__dataclass_fields__)                                # every setting, in declaration order


def _whole(name: str, value: object, low: int, high: int | None = None) -> int:
    """`value` as a whole number from `low` to `high` (no upper bound with None); `True` is not a number."""
    if not isinstance(value, int) or isinstance(value, bool):                # a string, a float, a boolean
        raise SettingError(name, f"not a whole number: {value!r}")           # refused, named
    if value < low or (high is not None and value > high):                   # outside its range
        bound = f"from {low} to {high}" if high is not None else f"at least {low}"  # the range, in words
        raise SettingError(name, f"must be {bound}, not {value}")            # refused, named
    return value                                                             # as given


def _seconds(name: str, value: object, positive: bool) -> float:
    """`value` as a finite number of seconds, above zero when `positive`, else zero or more."""
    number = isinstance(value, (int, float)) and not isinstance(value, bool)  # `True` is not a number of seconds
    if not number or not math.isfinite(value):                               # text, NaN, infinite
        raise SettingError(name, f"not a finite number of seconds: {value!r}")  # refused, named
    if value < 0 or (positive and value == 0):                               # below its floor
        raise SettingError(name, f"must be {'above' if positive else 'at least'} 0, not {value}")
    return float(value)                                                      # always a float


def _checked(name: str, value: object) -> object:
    """One stored setting, checked against its type and limits; raises `SettingError` naming it."""
    if name in _CHOICES:                                                     # corners, colours, start, notify, …
        if value not in _CHOICES[name]:                                      # not one of the list
            raise SettingError(name, f"must be one of {list(_CHOICES[name])}, not {value!r}")
        return value                                                         # one of the list
    if name in _CHOSEN:                                                      # the last choice of a start
        if value is not None and value not in _CHOSEN[name]:                 # neither none nor one of the list
            raise SettingError(name, f"must be one of {list(_CHOSEN[name])} or null, not {value!r}")
        return value                                                         # one of the list, or not chosen
    if name in _TEXTS:                                                       # palette, font
        if not isinstance(value, str) or not value.strip():                  # empty or not text
            raise SettingError(name, f"must be a non-empty name, not {value!r}")
        return value                                                         # as written
    if name == "size":                                                       # the font size, px
        return _whole(name, value, FONT_SIZE_MIN, FONT_SIZE_MAX)             # 9 to 24
    if name == "cap":                                                        # live background sessions
        return None if value is None else _whole(name, value, 1)             # None: no cap; else 1 or more
    if name == "zoom":                                                       # every measure of the page, percent
        return _whole(name, value, ZOOM_MIN, ZOOM_MAX)                       # 50 to 200
    return _seconds(name, value, name in _POSITIVE)                          # the quiet period, the two polls


def validate(data: Mapping[str, object]) -> Settings:
    """The settings a stored mapping gives: a missing key takes its default; a key of `RETIRED` is dropped in
    silence (the next save writes the file without it); any other unknown key, a wrong type or a value outside its
    limits (`corners` square or round, the size's range, a cap below 1) raises `SettingError`.

    Also: `palette` and `font` are non-empty names; `quiet_seconds` is a finite
    number of zero or more; the two polls are finite and above zero; `cap` null means no cap."""
    if not isinstance(data, Mapping):                                        # the file must hold an object
        raise SettingError("settings", f"not an object: {type(data).__name__}")  # refused as a whole
    unknown = [name for name in data if name not in _NAMES and name not in RETIRED]  # keys this version does not know
    if unknown:                                                              # refused, the first one named
        raise SettingError(str(unknown[0]), "unknown setting")               # never silently dropped
    return Settings(**{name: _checked(name, data[name]) for name in _NAMES if name in data})  # the rest: defaults


def stored(data: Mapping[str, object]) -> Settings:
    """The settings of a kept file: as `validate`, with the two names of `ONCE` read as the one choice that took their
    place: by CLI where it was on, else without signs where they were off, else with them. A file that has `sessions`
    is read by that alone."""
    if not isinstance(data, Mapping):                                        # no object: refused in `validate`'s words
        return validate(data)                                                # never returns
    was = {name: data[name] for name in ONCE if name in data}                # what an earlier version kept
    for name, value in was.items():                                          # each checked as ever
        if not isinstance(value, str) or value not in ONCE[name]:            # no version wrote it
            raise SettingError(name, f"must be one of {list(ONCE[name])}, not {value!r}")
    now = {name: value for name, value in data.items() if name not in ONCE}  # the rest as it is
    if was:                                                                  # one choice out of two
        old = HEADED if was.get("by_cli") == "on" else BARE if was.get("cli_icon") == "off" else LOGO
        now.setdefault("sessions", old)                                      # what is said by its own name wins
    return validate(now)                                                     # checked as always


def with_by_hand(found: Mapping[str, object], before: Settings, now: Settings, new: Settings) -> Settings:
    """`new`, the settings the app is about to keep, with what a person wrote in the file meanwhile: each line of `found`
    that says something else than `before`, the file as the app read or wrote it last. What the app changes itself, from
    `now` to `new`, is the later of the two and counts. A line that cannot be used raises `SettingError`, as in `stored`."""
    theirs, old, was, to = (asdict(one) for one in (stored(found), before, now, new))
    return validate({name: theirs[name] if theirs[name] != old[name] and to[name] == was[name] else to[name]
                     for name in to})


def to_keep(settings: Settings) -> dict[str, object]:
    """What the file holds: every setting, but one that 0.1.1 does not know is left out while it stands at its default.
    So a person who changed none of those goes back to that version with every setting; it refuses a file that names one."""
    whole = asdict(settings)                                                 # by name, in their order
    return {name: value for name, value in whole.items() if name in FIRST_KEPT or value != getattr(DEFAULTS, name)}


def told(settings: Settings) -> dict[str, object]:
    """Every setting as a page is told it, the two earlier names of `sessions` among them."""
    return {**asdict(settings), "cli_icon": settings.cli_icon, "by_cli": settings.by_cli}  # read from the one


def named_now(name: str, value: object, settings: Settings, flat: str) -> tuple[str, object]:
    """A change asked for by an earlier name of `sessions`, as a change of that; any other as it is given. `flat`: how
    the list last looked without headings, which «one list» brings back."""
    if name not in ONCE:                                                     # a name of today
        return name, value
    offered = CLI_ICON if name == "cli_icon" else BY_CLI                     # what it takes still
    if value not in offered:                                                 # refused by the name that was given
        raise SettingError(name, f"must be one of {list(offered)}, not {value!r}")
    if name == "by_cli":                                                     # headings, or none
        return "sessions", HEADED if value == "on" else flat if settings.sessions == HEADED else settings.sessions
    drawn = settings.sessions if settings.cli_icon == "several" else LOGO    # signs already, or from now on
    return "sessions", BARE if value == "off" else drawn


def start_choice(model: str | None, effort: str | None, settings: Settings, models: tuple[str, ...],
                 efforts: tuple[str, ...]) -> tuple[str | None, str | None]:
    """The model and the effort a start runs with, each on its own: a named value is used; `AUTO` is no value (None:
    the CLI's own default, no flag on the line); a value left out (None) is the person's last choice of it
    (`settings.last_model`, `last_effort`), and with none kept, no value. Here, and only here, the word becomes None:
    nothing after this holds it. Nothing is refused for a missing choice; a value that is neither `AUTO` nor of its
    list raises `ValueError` naming which, the list and the value. `models` and `efforts` are those of the source the
    session starts on (`Capabilities`): a last choice that is not one of them was made for another CLI, and is none."""
    return (_one("model", model, settings.last_model, models),               # the model
            _one("effort", effort, settings.last_effort, efforts))           # the effort


def _one(name: str, given: str | None, kept: str | None, values: tuple[str, ...]) -> str | None:
    """One value of `start_choice`: `given` named, `AUTO` (None), or left out (`kept`, which may be None)."""
    if given is None:                                                        # left out
        return kept if kept in values else None                              # the person's last here, or none
    if given == AUTO:                                                        # the page's «auto»
        return None                                                          # no value: no flag
    if given not in values:                                                  # a made-up or misspelt value
        raise ValueError(f"the {name} must be one of {list(values)}, not {given!r}")  # named
    return given                                                             # as given


def zoom_step(zoom: int, direction: int) -> int:
    """The next multiple of `ZOOM_STEP` above `zoom` (`direction` positive) or below it (negative), held within
    `ZOOM_MIN`..`ZOOM_MAX`: from 115, 120 up and 110 down; at either end it stays."""
    if direction > 0:                                                        # up
        stepped = (zoom // ZOOM_STEP + 1) * ZOOM_STEP                        # the next multiple above
    else:                                                                    # down
        stepped = (zoom - 1) // ZOOM_STEP * ZOOM_STEP                        # the next multiple below
    return max(ZOOM_MIN, min(ZOOM_MAX, stepped))                             # held in the range


def drawn_size(settings: Settings) -> float:
    """The terminal's font size as drawn: the size setting times the zoom, in px to two decimals (the page's text
    takes the same factor through `--zoom`)."""
    return round(settings.size * settings.zoom / 100, 2)                     # e.g. 13 px at 150 % → 19.5


def poll_interval(values: Mapping[str, object], visible: bool) -> float:
    """The list's poll interval in seconds: the
    setting `poll_visible_s` while a window is visible, or while the setting `notify` is not `off` (a notification then
    comes within one visible interval); `poll_hidden_s` only while no window is visible and `notify` is `off`. `values`
    are the settings as pushed; one not pushed yet takes its default."""
    fast = visible or values.get("notify", DEFAULTS.notify) != "off"         # seen now, or someone may be told
    name = "poll_visible_s" if fast else "poll_hidden_s"                     # which interval
    return float(values.get(name, getattr(DEFAULTS, name)))                  # seconds, above zero (validated)
