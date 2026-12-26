"""The key map: chord → what it does. Pure. The file is a seam; its command names are checked
against the table before the page is given the map.

A chord is lower case: an optional `ctrl+`, `alt+`, `shift+` and one key (`up`, `down`, `enter`, `tab`, `esc`, or
the character). A value is a command's name, or a `page:` action that stays local to the page (which panel
is open, the cursor and focus are no commands). What differs from one system to another (the main key, the chords it
keeps for itself) is `model.keymap_hosts`; `host` names the system, the first when left out.
"""
from __future__ import annotations

from typing import Collection, Mapping                                       # the stored map, the table's names

from ade.model.keymap_hosts import MAIN_KEY, MODIFIERS, NEEDED, SYSTEM       # what each system has of its own
from ade.model.path_form import LINUX, MACOS                                 # the systems' names

RESERVED_COMMAND = "unfold"                                                  # the reserved chord's command
WINDOW_COMMANDS = frozenset({RESERVED_COMMAND, "zoom-in", "zoom-out", "zoom-reset", "shell",
                             "page:switch"})                                 # act wherever the focus is (the
                                                                             # switch: the page's box, not a command)
LOCAL_ACTIONS = frozenset({"page:up", "page:down", "page:move-up", "page:move-down",  # move, the selected row moved,
                           "page:group-fold", "page:group-unfold",           # its group folded, or open again,
                           "page:type", "page:open", "page:new", "page:settings",
                           "page:help", "page:back", "page:waiting", "page:edit", "page:filter",
                           "page:clis", "page:cli-row", "page:history", "page:switch", "page:view"})  # type,
                                                                             # open the highlighted file, the three
                                                                             # panels, back, the next session that waits,
                                                                             # the list's edit mode, the filter's line,
                                                                             # the box of the CLIs and the accounts,
                                                                             # the row of the CLIs' signs,
                                                                             # the history's panel, the box that
                                                                             # chooses a session, the open file's
                                                                             # other view
DEFAULT_KEYS: Mapping[str, str] = {                                          # focus in the bar
    "up": "page:up", "down": "page:down",                                    # move over the rows
    "alt+up": "page:move-up", "alt+down": "page:move-down",                  # the selected row itself, one place
    "left": "page:group-fold", "right": "page:group-unfold",                 # the selected session's group
    "enter": "page:type",                                                    # type in the session, or open it
    "esc": "page:back",                                                      # close a panel, or unfold
    "tab": "tab",                                                            # Session, Diff, Shell, in turn
    "o": "page:open",                                                        # open the highlighted file
    "e": "centre",                                                           # the open file alone, or not
    "f": "fold",                                                             # fold or unfold everything
    "n": "page:new", "+": "page:new",                                        # the new-session panel
    "w": "page:waiting",                                                     # the next session that needs you
    "m": "page:edit",                                                        # the list's edit mode
    "h": "page:history",                                                     # the history's panel
    "/": "page:filter",                                                      # the filter's line
    "a": "page:cli-row",                                                     # which CLIs the list shows, by their signs
    "c": "page:clis",                                                        # the CLIs and the accounts
    "s": "stop", "r": "restart", "d": "hide",                                # the selected row's actions (`d`: C)
    "p": "pin",                                                              # the selected row on top, or back
    ",": "page:settings", "?": "page:help",                                  # the two other panels
    "ctrl+q": RESERVED_COMMAND,                                              # kept from the session: the list
    "ctrl++": "zoom-in", "ctrl+=": "zoom-in",                                # kept too: zoom; `=` is `+` unshifted
    "ctrl+-": "zoom-out", "ctrl+0": "zoom-reset",                            # smaller; back to 100 %
    "ctrl+`": "shell", "ctrl+shift+s": "shell",                              # the shell's drawer: the editors'
                                                                             # chord, and one every layout types directly
    "ctrl+tab": "page:switch",                                               # kept too: the box to choose a session
    "ctrl+shift+v": "page:view",                                             # the open file formatted, or its text,
                                                                             # while it has the keys: a paste elsewhere
}


def default_keys(host: str = LINUX) -> dict[str, str]:
    """The key map of a first start on `host`: `DEFAULT_KEYS`, with the second system's main key where it takes Ctrl's
    place (`MAIN_KEY`)."""
    there = MAIN_KEY if host == MACOS else {}                                # the third's main key is Ctrl too
    return {there.get(chord, chord): value for chord, value in DEFAULT_KEYS.items()}  # in the map's own order


class KeymapError(ValueError):
    """A key map that names an unknown command or action, or lacks the reserved chord; the message names it."""


_NAMED_KEYS = frozenset({"up", "down", "left", "right", "enter", "tab", "esc"})  # the keys a chord names by a word


def _split(chord: str, host: str) -> tuple[tuple[str, ...], str]:
    """(modifiers, key) of a chord: the prefixes `host`'s chords have, taken in their order, then what is left."""
    mods, rest = [], chord                                                   # nothing taken yet
    for prefix in MODIFIERS[host]:                                           # ctrl, then alt, then shift
        if rest.startswith(prefix) and len(rest) > len(prefix):              # `ctrl++` keeps its `+` as the key
            mods.append(prefix[:-1])                                         # the modifier's name
            rest = rest[len(prefix):]                                        # the rest of the chord
    return tuple(mods), rest                                                 # the key is what remains


def _well_formed(chord: object, host: str) -> bool:
    """True for a lower-case chord: optional `ctrl+`, `alt+`, `shift+` in that order (`meta+` before them where it is
    the main key), then a named key or one printable character that is not a space."""
    if not isinstance(chord, str) or chord != chord.lower():                 # text, lower case
        return False                                                         # `Ctrl+Q` is refused, not guessed
    _mods, key = _split(chord, host)                                         # the key after the modifiers
    return key in _NAMED_KEYS or (len(key) == 1 and key.isprintable() and not key.isspace())  # a word or a character


def _bound_to_reserved(keys: Mapping[str, object]) -> list[str]:
    """The chords bound to `RESERVED_COMMAND`."""
    return [chord for chord, value in keys.items() if value == RESERVED_COMMAND]  # in the map's order


def validate(keys: Mapping[str, object], command_names: Collection[str], host: str = LINUX) -> dict[str, str]:
    """The key map a stored mapping gives: every value is a name of `command_names` or one of `LOCAL_ACTIONS`,
    every chord is well formed, and exactly one chord is bound to `RESERVED_COMMAND`. Raises `KeymapError`.

    The reserved chord also carries `ctrl+` or `alt+`, and so does every chord of the other `WINDOW_COMMANDS`
    (zoom): the page keeps them from the terminal, so a bare character or a named key there would be lost to the
    session. On `host` no chord is one the system answers itself (it would be dead), and none of these is one a
    terminal or a text field needs (`model.keymap_hosts`)."""
    if not isinstance(keys, Mapping):                                        # the file must hold an object
        raise KeymapError(f"the key map is not an object: {type(keys).__name__}")  # refused as a whole
    for chord, value in keys.items():                                        # each binding
        _line(chord, value, command_names, host)                             # or named, and refused
    bound = _bound_to_reserved(keys)                                         # the chords that unfold
    if len(bound) != 1:                                                      # none, or several
        raise KeymapError(f"exactly one chord must be bound to {RESERVED_COMMAND!r}, found {bound}")
    for chord in window_chords(keys):                                        # the zoom chords too
        _anywhere(chord, keys[chord], host)                                  # or named, and refused
    return {str(chord): str(value) for chord, value in keys.items()}         # checked, as plain strings


def kept(keys: Mapping[str, object], command_names: Collection[str], host: str = LINUX) -> tuple[dict[str, str],
                                                                                                dict[str, str]]:
    """The key map of a stored file, and what was left out of it: each chord with the reason. A line that names an action
    this version does not have, or a chord that cannot be, is left out alone, and every other key stays as the person set
    it. When that line was the reserved chord's, it is put back on its own key of the default map, if that is free.
    Raises `KeymapError` for what cannot be mended that way: no object, no reserved chord in it, or several."""
    if not isinstance(keys, Mapping):                                        # the file must hold an object
        raise KeymapError(f"the key map is not an object: {type(keys).__name__}")  # refused as a whole
    good, out = {}, {}                                                       # in the file's own order
    for chord, value in keys.items():                                        # each line judged by itself
        try:
            _line(chord, value, command_names, host)
            if value in WINDOW_COMMANDS:                                     # acts wherever the focus is
                _anywhere(chord, value, host)
        except KeymapError as error:                                         # named, and left out
            out[str(chord)] = str(error)
            continue
        good[chord] = value
    if RESERVED_COMMAND in map(keys.get, out):                               # the way back to the list was among them
        chord = reserved_chord(default_keys(host))                           # its usual key
        if chord not in good and not _bound_to_reserved(good):               # the person's own keys go first
            good[chord] = RESERVED_COMMAND
    return validate(good, command_names, host), out                          # one rule for what is used


def _line(chord: object, value: object, command_names: Collection[str], host: str) -> None:
    """One line of a key map: a chord that can be pressed and arrives, and an action that is there. Else `KeymapError`,
    naming it."""
    if not _well_formed(chord, host):                                        # a chord that cannot be pressed
        raise KeymapError(f"chord {chord!r} is not well formed")             # named
    if chord in SYSTEM[host]:                                                # one that never arrives
        raise KeymapError(f"chord {chord!r} is the system's own: it never reaches the app")  # named
    if not isinstance(value, str) or (value not in command_names and value not in LOCAL_ACTIONS):
        raise KeymapError(f"chord {chord!r}: {value!r} is neither a command nor a page action")  # named


def _anywhere(chord: str, value: str, host: str) -> None:
    """The chord of an action of `WINDOW_COMMANDS`: one that nobody types, and that no terminal needs. Else
    `KeymapError`, naming it."""
    what = f"the reserved chord {chord!r}" if value == RESERVED_COMMAND else f"the chord {chord!r} of {value!r}"
    if not _held(chord, host):                                               # it would be lost to the session
        raise KeymapError(f"{what} must carry {' or '.join(MODIFIERS[host][:-1])}")  # what a typed character never has
    if value != RESERVED_COMMAND and chord in NEEDED[host]:                  # kept from the session, which needs it
        raise KeymapError(f"{what} is one a terminal or a text field needs")


def _held(chord: str, host: str) -> bool:
    """True when a chord carries `ctrl+` or `alt+`, or `meta+` where it is the main key."""
    mods, _key = _split(chord, host)                                         # its modifiers
    return any(mod != "shift" for mod in mods)                               # one a typed character never carries


def window_chords(keys: Mapping[str, object]) -> list[str]:
    """The chords bound to one of `WINDOW_COMMANDS`, sorted: the keys the page keeps from the session and acts on
    wherever the focus is (pushed as `window_keys`, beside the map)."""
    return sorted(chord for chord, value in keys.items() if value in WINDOW_COMMANDS)  # e.g. `ctrl++`, `ctrl+q`


def reserved_chord(keys: Mapping[str, str]) -> str:
    """The chord bound to `RESERVED_COMMAND`: the one key the terminal widget does not send to the session.
    Raises `KeymapError` when none or several are."""
    bound = _bound_to_reserved(keys)                                         # the chords that unfold
    if len(bound) != 1:                                                      # a map that was not validated
        raise KeymapError(f"exactly one chord must be bound to {RESERVED_COMMAND!r}, found {bound}")
    return bound[0]                                                          # the one chord
