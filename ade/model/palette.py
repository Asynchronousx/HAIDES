"""Ground, text and the terminal's 16 colours → a full palette by fixed rules. Pure.

A colour is `#rrggbb`, lower case. A palette file may state any derived role outright; what it leaves out is
derived. The four built-in palettes (`BUILTIN`) are palette files written here as literals, two of the brand and two
generic: `haides` made for HAIDES («Ink and teal flame», the first start's), `haides-light` its light twin, `dark`
from the Monokai theme bundled with VS Code (MIT), `light` a generic light palette made for ade. Each entry names its
source beside it; any other palette is imported (a palette file, a terminal profile, an editor's theme).
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # the palette, derived
from typing import Mapping, Sequence                                         # a palette file; the grounds

from ade.model.ready_colour import ready_colour                              # the «ready» mark's green
from ade.model.scale import measure_vars                                     # the measures in whole pixels
from ade.model.settings import RADIUS_PX, Settings                           # font, size and corners join the colours
from ade.model.waiting_colour import waiting_colour                          # the «waiting» mark's violet

ANSI_NAMES = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white", "bright_black", "bright_red",
              "bright_green", "bright_yellow", "bright_blue", "bright_magenta", "bright_cyan", "bright_white")
REQUIRED = ("ground", "text") + ANSI_NAMES                                   # a file lacking one is refused by name
ROLES = ("ground", "raised", "line", "text", "dim", "cursor", "purple", "blue", "green", "red", "yellow", "orange",
         "accent",                                                           # the brand's flame: the mark's lit square
         "syntax_keyword", "syntax_string", "syntax_comment", "syntax_number", "syntax_name",
         "diff_added", "diff_removed")                                       # everything the window draws with
TEXT_ROLES = ("text", "dim", "purple", "blue", "green", "red", "yellow", "orange")  # used for text, outlines, labels
MIN_CONTRAST = 4.5                                                           # a text role against what it sits on
_MIN_DOT = 3.0                                                               # a resting dot, against what it sits on
_QUIETER = 1.5                                                               # a working dot's contrast over it, at least
_RESTING_FROM = 55                                                           # the least share of `dim` it is drawn with
KINDS = ("dark", "light")                                                    # decides the `-ansi` theme of launches

BUILTIN: Mapping[str, Mapping[str, object]] = {                              # palette files, in `from_file`'s format
    # `haides`: made for HAIDES, from no named theme, «Ink and teal flame»: a calm slate ground with a hint of teal,
    # #20282a, as light as Monokai's (L* 15.4; `dark`'s #272822 is 15.8), so that the text does not glare on it (the
    # person: «a gentler background color to the eye»); a cool light text #d3dddd (10.84:1); the terminal's black the
    # ground itself; and the flame, the teal #10b8b8, as the cursor, the cyan and the accent (6.13:1 on the ground,
    # 5.27:1 on `raised`). The other hues are plain ones chosen to read on it: every text role at 4.5:1 or more on the
    # ground and, as in `haides-light`, on `raised` too, the selected row's ground #2b3335 (red the lowest there, 4.74).
    # The palette states `orange` (the midpoint of its bright red and bright yellow would give #ec9368, too close to
    # the red); `accent` (the rule would give its bright cyan #4fd8d8: the flame is the cyan itself); `dim` one tone
    # lighter than the rule's #8b9595, which reads 4.20:1 on `raised` (#97a2a2: 5.73:1 on the ground, 4.92:1 on
    # raised); and `red` a lighter tone of its bright red #f2606f, which reads 4.10:1 on `raised` (#f7737f: 5.52:1 on
    # the ground, 4.74:1 on raised), kept CIE76 43.8 from the orange. The terminal's sixteen keep #f2606f.
    "haides": {
        "name": "haides", "kind": "dark", "ground": "#20282a", "text": "#d3dddd", "cursor": "#10b8b8",
        "black": "#20282a", "red": "#c95462", "green": "#6fa957", "yellow": "#c8a64b",
        "blue": "#5f8ad0", "magenta": "#957bd0", "cyan": "#10b8b8", "white": "#b9c4c4",
        "bright_black": "#5d6a6b", "bright_red": "#f2606f", "bright_green": "#8cc265", "bright_yellow": "#e6c560",
        "bright_blue": "#7ea6f0", "bright_magenta": "#b49af2", "bright_cyan": "#4fd8d8", "bright_white": "#eef4f4",
        "roles": {"orange": "#ff8f3f", "accent": "#10b8b8", "dim": "#97a2a2",  # the brand's orange; the flame; dim
                  "red": "#f7737f"},                                         # and red, to read on `raised`
    },
    # `haides-light`: made for HAIDES, from no named theme, the light twin of `haides`: its two colours swapped (the
    # ground its bright white #eef4f4, a near-white with a teal hint; the text its ink #0b0e0f) and the flame deepened
    # along its own hue to #0c8888, the lightest teal that keeps 3:1 on `raised` (3.86:1 on the ground, 3.40:1 on
    # raised), as the cursor, the cyan and the accent; the other hues are `haides`'s deepened to read on the light
    # ground. Every text role reads at 4.5:1 or more on the ground and, as in `haides`, on `raised` too, the selected
    # row's ground (orange the lowest there, 4.55). The palette states `orange`: the brand's #ff8f3f darkened along its
    # own hue only as far as it needs to read on `raised`; `accent`, as
    # `haides` does (the rule gives the same cyan); and `dim` one step of the rule darker (#0b0e0f 35% toward the
    # ground: the rule's 40% gives 4.33:1 on `raised`). Its red stays CIE76 41.8 from the orange: `red` is not stated.
    "haides-light": {
        "name": "haides-light", "kind": "light", "ground": "#eef4f4", "text": "#0b0e0f", "cursor": "#0c8888",
        "black": "#1a2021", "red": "#b3324a", "green": "#347421", "yellow": "#7c6302",
        "blue": "#2f5fb3", "magenta": "#6b4bb5", "cyan": "#0c8888", "white": "#c3cccc",
        "bright_black": "#5d6a6b", "bright_red": "#c9424f", "bright_green": "#4b9134", "bright_yellow": "#9a7a12",
        "bright_blue": "#4174cc", "bright_magenta": "#8463c9", "bright_cyan": "#109c9c", "bright_white": "#ffffff",
        "roles": {"orange": "#a24f03", "accent": "#0c8888", "dim": "#5a5f5f"},  # as above
    },
    # `dark`: VS Code's bundled Monokai theme (microsoft/vscode, extensions/theme-monokai/themes/
    # monokai-color-theme.json, MIT): `editor.background`, `editor.foreground`, `editorCursor.foreground` and the
    # sixteen `terminal.ansi*`, exactly as the file writes them. Two of its hues do not read at 4.5:1 on both the
    # ground #272822 and `raised` #34342e, the selected row's ground. So the palette states the two roles: its own
    # bright colour moved toward its own text #f8f8f2, in sRGB, by the smallest step of 5% that reads on the two.
    # `red`: #f92672 is 3.93:1 and 3.31:1, and no red of the file reaches 4.5:1 (#f44747 is the best at 4.13); 30%
    # gives #f96598 at 5.20 and 4.38, 35% gives #f9709f at 5.55 and 4.68 (CIE76 49.1 from the orange #ee8450).
    # `purple`: #ae81ff is 5.23:1 and 4.40:1; 5% gives #b287fe at 5.51 and 4.65. The terminal's sixteen keep both.
    "dark": {
        "name": "dark", "kind": "dark", "ground": "#272822", "text": "#f8f8f2", "cursor": "#f8f8f0",
        "black": "#333333", "red": "#C4265E", "green": "#86B42B", "yellow": "#B3B42B",
        "blue": "#6A7EC8", "magenta": "#8C6BC8", "cyan": "#56ADBC", "white": "#e3e3dd",
        "bright_black": "#666666", "bright_red": "#f92672", "bright_green": "#A6E22E", "bright_yellow": "#e2e22e",
        "bright_blue": "#819aff", "bright_magenta": "#AE81FF", "bright_cyan": "#66D9EF", "bright_white": "#f8f8f2",
        "roles": {"red": "#f9709f", "purple": "#b287fe"},  # to read on `raised` too
    },
    # `light`: made for ade, from no named theme: a neutral near-white ground, near-black text, plain hues dark
    # enough to read on it and on `raised` #ededed, the selected row's ground (every text role at 4.5:1 or more on the
    # two). Three roles are stated, each what the rules give moved toward the text by the smallest step of 5% that
    # reads on both: `orange` 10% (#ba5213 is 4.67:1 and 4.17:1, 5% gives 5.00 and 4.46, #ab4d14 is 5.29 and 4.72),
    # `green` 5% (#1e7d32 is 4.99 and 4.45, #1e7831 is 5.31 and 4.74) and `dim` 5% (#6c6c6c is 5.03 and 4.49, #686868
    # is 5.34 and 4.76). The red is kept clear of the orange, CIE76 36.3. The terminal's sixteen keep #1e7d32.
    "light": {
        "name": "light", "kind": "light", "ground": "#fafafa", "text": "#1f1f1f",
        "black": "#1f1f1f", "red": "#b0153a", "green": "#1e7d32", "yellow": "#7d6200",
        "blue": "#1f55c4", "magenta": "#8e2fa8", "cyan": "#0d7383", "white": "#c8c8c8",
        "bright_black": "#6e6e6e", "bright_red": "#d93025", "bright_green": "#2e9e44", "bright_yellow": "#9a7400",
        "bright_blue": "#3a72e0", "bright_magenta": "#b04ad0", "bright_cyan": "#1797a8", "bright_white": "#ffffff",
        "roles": {"orange": "#ab4d14", "green": "#1e7831", "dim": "#686868"},  # to read on `raised` too
    },
}


class PaletteError(ValueError):
    """A palette that cannot be used: the message names the missing or malformed colour."""

    def __init__(self, colour: str, reason: str):
        """`colour` is the key at fault; `reason` says what is wrong."""
        super().__init__(f"{colour}: {reason}")                              # the message
        self.colour, self.reason = colour, reason                            # kept for the panel


@dataclass(frozen=True)
class Palette:
    """One palette: what its file states, and every role once derived."""
    name: str                                                                # shown in the settings panel
    kind: str                                                                # one of KINDS
    ground: str                                                              # the window's ground
    text: str                                                                # the text colour
    cursor: str                                                              # a missing one takes the text colour
    ansi: tuple[str, ...]                                                    # the 16, in the order of ANSI_NAMES
    roles: Mapping[str, str]                                                 # role → colour; complete after `derive`
    failed: tuple[str, ...] = ()                                             # roles that took the text colour


_OWN = ("ground", "text", "cursor")                                          # the file's own fields, never a stated role
_RAISED, _LINE, _TINT = 0.06, 0.20, 0.18                                     # how far ground moves toward text, or a hue
_BAND = 0.08                                                                 # the accent in the ground, under a pointed row
_DIM_STEPS = (0.40, 0.35, 0.30, 0.25, 0.20, 0.15, 0.10, 0.05)                # dim: text toward ground, as far as reads
_HUE_STEPS = tuple(n / 20 for n in range(11))                                # a hue toward the text: 0, 5% … 50%
_MIN_ORANGE_DELTA_E = 25.0                                                   # purple, blue at least this far from orange
_FROM_ANSI = (("purple", "magenta"), ("blue", "blue"), ("green", "green"), ("red", "red"), ("yellow", "yellow"))
_SYNTAX = (("syntax_keyword", "purple"), ("syntax_string", "green"), ("syntax_comment", "dim"),
           ("syntax_name", "blue"))                                          # syntax colours that follow a role
_XTERM = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white", "brightBlack", "brightRed",
          "brightGreen", "brightYellow", "brightBlue", "brightMagenta", "brightCyan", "brightWhite")  # xterm's names
_HEX = frozenset("0123456789abcdef")                                         # the digits of a colour


def _colour(key: str, value: object) -> str:
    """`value` as `#rrggbb` in lower case; a missing or malformed colour raises `PaletteError` naming `key`."""
    if value is None:                                                        # absent, or null
        raise PaletteError(key, "missing")                                   # named
    text = value.lower() if isinstance(value, str) else ""                   # `#RRGGBB` is accepted
    if len(text) != 7 or text[0] != "#" or not set(text[1:]) <= _HEX:        # not `#` and six hex digits
        raise PaletteError(key, f"not a colour #rrggbb: {value!r}")          # named, with the value
    return text                                                              # lower case


def _rgb(colour: str) -> tuple[int, int, int]:
    """The three channels of `#rrggbb`, 0 to 255."""
    text = _colour("colour", colour)                                         # checked
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16)       # red, green, blue


def _hex(r: float, g: float, b: float) -> str:
    """`#rrggbb` from three channels, each rounded half up and kept within 0 to 255."""
    return "#" + "".join(f"{min(255, max(0, int(c + 0.5))):02x}" for c in (r, g, b))  # lower case


def _mix(a: str, b: str, t: float) -> str:
    """`a` moved toward `b` by `t` (0: `a`, 1: `b`), channel by channel in sRGB."""
    return _hex(*(x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b))))        # each channel


def _linear(channel: int) -> float:
    """An sRGB channel (0–255) as linear light (0–1), as WCAG 2 computes it."""
    c = channel / 255                                                        # 0 to 1
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4       # the sRGB curve undone


def _luminance(colour: str) -> float:
    """The relative luminance of WCAG 2 (0: black, 1: white)."""
    r, g, b = (_linear(c) for c in _rgb(colour))                             # linear light
    return 0.2126 * r + 0.7152 * g + 0.0722 * b                              # weighted by the eye


def _lab(colour: str) -> tuple[float, float, float]:
    """CIE L*a*b* (D65) of an sRGB colour."""
    r, g, b = (_linear(c) for c in _rgb(colour))                             # linear light
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047                     # X over the white point's
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883                     # Z over the white point's
    fx, fy, fz = (_lab_curve(t) for t in (x, _luminance(colour), z))         # Y's white point is 1
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)                   # L*, a*, b*


def _lab_curve(t: float) -> float:
    """CIE Lab's transfer function: a cube root, straight near black."""
    return t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29  # the two pieces


def _delta_e(a: str, b: str) -> float:
    """The CIE76 distance of two colours (2.3 is a just-noticeable difference)."""
    return sum((x - y) ** 2 for x, y in zip(_lab(a), _lab(b))) ** 0.5        # Euclidean in Lab


def from_file(data: Mapping[str, object]) -> Palette:
    """A palette from its JSON file: name, kind, ground, text, cursor, the 16, and any role stated outright. A
    missing ground, text or one of the 16 raises `PaletteError` naming it; a missing kind is read from the
    ground's lightness; `roles` holds only what the file states until `derive`.

    The file's shape: `name`, `kind`, `ground`, `text`, `cursor` and the 16 under `ANSI_NAMES` at the top level;
    roles stated outright under `roles` (`red` at the top level is the terminal's red, not the role). The first
    missing colour in `REQUIRED`'s order is the one named. A ground of lightness L* 50 or more is `light`."""
    if not isinstance(data, Mapping):                                        # the file must hold an object
        raise PaletteError("palette", f"not an object: {type(data).__name__}")  # refused as a whole
    name = data.get("name", "")                                              # shown in the settings panel
    if not isinstance(name, str):                                            # a number, a list
        raise PaletteError("name", f"not text: {name!r}")                    # named
    colours = {key: _colour(key, data.get(key)) for key in REQUIRED}         # ground, text, the 16, in order
    cursor = colours["text"] if data.get("cursor") is None else _colour("cursor", data.get("cursor"))  # or the text
    kind = data.get("kind")                                                  # `dark` or `light`
    if kind is None:                                                         # not stated
        kind = "light" if _lab(colours["ground"])[0] >= 50 else "dark"       # read from the ground's lightness
    elif kind not in KINDS:                                                  # a third kind
        raise PaletteError("kind", f"must be one of {list(KINDS)}, not {kind!r}")  # named
    stated = data.get("roles", {})                                           # roles stated outright
    if not isinstance(stated, Mapping):                                      # not an object
        raise PaletteError("roles", f"not an object: {stated!r}")            # named
    for role in stated:                                                      # each stated role
        if role not in ROLES or role in _OWN:                                # unknown, or one of the file's own fields
            raise PaletteError(str(role), "not a role a palette file may state")  # named
    roles = {role: _colour(role, value) for role, value in stated.items()}   # checked colours
    return Palette(name, kind, colours["ground"], colours["text"], cursor,   # what the file states
                   tuple(colours[n] for n in ANSI_NAMES), roles)              # the 16 in order; stated roles only


def _stronger(a: str, b: str, ground: str) -> str:
    """Of a normal and a bright terminal colour, the one that stands out more on the ground (the normal on a tie)."""
    return b if contrast(b, ground) > contrast(a, ground) else a             # dark grounds take bright ones


def _dim(text: str, ground: str) -> str:
    """The text moved toward the ground as far as `_DIM_STEPS` allows while it still reads (`MIN_CONTRAST`);
    the text itself when no step does."""
    for step in _DIM_STEPS:                                                  # the dimmest first
        candidate = _mix(text, ground, step)                                 # text toward the ground
        if contrast(candidate, ground) >= MIN_CONTRAST:                      # still reads
            return candidate                                                 # this one
    return text                                                              # no step reads: the text itself


def _legible(colour: str, text: str, grounds: Sequence[str], least: float = MIN_CONTRAST) -> str | None:
    """`colour` moved toward `text` by the smallest of `_HUE_STEPS` that reads (at `least`) on every one of
    `grounds`; None when none does: past half the way a colour is more the text's than its own."""
    for step in _HUE_STEPS:                                                  # the colour as it is first
        candidate = _mix(colour, text, step)                                 # toward the text
        if all(contrast(candidate, ground) >= least for ground in grounds):  # reads on each
            return candidate                                                 # this one
    return None                                                              # no step reads


def derive(palette: Palette) -> Palette:
    """Fill every role of `ROLES` the file did not state: raised ground, line and dim text from ground and text;
    purple, blue, green, red, yellow from the 16; orange as the midpoint, channel by channel in sRGB, of the
    bright red and the bright yellow; the five syntax colours; the two diff grounds as the ground tinted.

    Fixed rules: raised = ground 6% toward text; line = 20%; dim = text toward ground by the largest of 40%, 35%,
    … 5% that keeps 4.5:1. Each hue: the normal or bright terminal colour that stands out more on the ground
    (magenta for purple). Syntax: keyword purple, string green, comment dim, number cyan (as a hue), name blue.
    Diff grounds: ground 18% toward green, toward red. The accent (the mark's lit square; never words at rest, and
    `_word_accent` under the pointer): the normal or bright cyan that stands out more on the ground. A stated role is
    kept, and roles derived from it follow."""
    ansi, g, t = dict(zip(ANSI_NAMES, palette.ansi)), palette.ground, palette.text  # the file's colours
    roles = {"ground": g, "text": t, "cursor": palette.cursor, **palette.roles}  # its own fields, then stated roles
    base = {"raised": lambda: _mix(g, t, _RAISED), "line": lambda: _mix(g, t, _LINE), "dim": lambda: _dim(t, g),
            "orange": lambda: _mix(ansi["bright_red"], ansi["bright_yellow"], 0.5),  # the midpoint
            "accent": lambda: _stronger(ansi["cyan"], ansi["bright_cyan"], g),  # the flame: the cyan that stands out
            "syntax_number": lambda: _stronger(ansi["cyan"], ansi["bright_cyan"], g)}  # each, when not stated
    for role, ansi_name in _FROM_ANSI:                                       # the five hues
        base[role] = lambda n=ansi_name: _stronger(ansi[n], ansi["bright_" + n], g)  # bound now, called below
    for role, make in base.items():                                          # what the 16 and the two give
        roles.setdefault(role, make())                                       # stated roles win
    for role, source in _SYNTAX:                                             # syntax follows the roles
        roles.setdefault(role, roles[source])                                # a stated purple colours keywords
    roles.setdefault("diff_added", _mix(g, roles["green"], _TINT))           # the ground tinted green
    roles.setdefault("diff_removed", _mix(g, roles["red"], _TINT))           # the ground tinted red
    return replace(palette, roles={role: roles[role] for role in ROLES})     # complete, in ROLES's order


def contrast(a: str, b: str) -> float:
    """The WCAG contrast ratio of two colours, 1.0 to 21.0."""
    la, lb = _luminance(a), _luminance(b)                                    # relative luminances
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)                       # lighter over darker


def apply_limits(palette: Palette) -> Palette:
    """The two limits on a derived palette, applied once to a palette read from its file.

    The first: a role of `TEXT_ROLES` reads (`MIN_CONTRAST`) on the ground and on `raised`, the selected row's ground.
    One that does not keeps its hue, moved toward the text by the smallest step that reads on both, half the way at
    most; when no step reads on both, by the smallest that reads on the ground; when none does, it takes the text
    colour. The second: a purple or blue too close to the orange (a CIE76 distance below 25 from the orange as it
    stands after the first limit) takes the text colour.

    `failed` names the roles that took the text colour and no other: a role that only moved is still its own. A role
    failing both is named once; `failed` is in `ROLES`'s order and keeps what an earlier call named. `text` itself
    below the limit is named and stays as it is: nothing can replace it."""
    palette = derive(palette)                                                # complete, whatever was given
    roles, failed = dict(palette.roles), set(palette.failed)                 # to change, and what already failed
    both = (palette.ground, roles["raised"])                                 # a row at rest; the selected row
    for role in TEXT_ROLES:                                                  # limit 1: reads where it is drawn
        moved = _legible(roles[role], palette.text, both) or _legible(roles[role], palette.text, both[:1])
        roles[role] = moved or palette.text                                  # its hue as far as it reads, or the text
        failed = failed if moved else failed | {role}                        # the text colour, named
    for role in ("purple", "blue"):                                          # limit 2: never mistaken for «needs you»
        if role not in failed and _delta_e(roles[role], roles["orange"]) < _MIN_ORANGE_DELTA_E:  # too close
            roles[role], failed = palette.text, failed | {role}              # the text colour, named
    return replace(palette, roles=roles, failed=tuple(r for r in ROLES if r in failed))  # named in order


def _word_accent(roles: Mapping[str, str]) -> str:
    """The accent as a word takes it while the pointer is on it: the accent itself where it reads (`MIN_CONTRAST`) on
    every ground a pressed word stands on, the page's, the band of the row under the pointer and the raised one of a
    menu's line, else moved toward the text by the smallest step that does; the text's colour when none does. A drawing
    and a line keep the accent: they need less than a word."""
    band = _mix(roles["ground"], roles["accent"], _BAND)                     # accent.css's `--row-hover`
    grounds = (roles["ground"], band, roles["raised"])                       # at rest, in a list, in a menu
    return (_legible(roles["accent"], roles["text"], grounds)                # by measure, for any palette
            or _legible(roles["accent"], roles["text"], grounds[:1]) or roles["text"])  # or on the page's ground alone


def _resting(roles: Mapping[str, str]) -> int:
    """The share of `dim`, in percent, that a resting dot is drawn with: the smallest from `_RESTING_FROM` up that reads
    at `_MIN_DOT` on the ground and on `raised`, but never so much that a working dot (the accent, whole) has less than
    `_QUIETER` times its contrast on either. Where the two cannot both hold the dot stays quiet: a resting dot as
    strong as a working one hides which sessions work."""
    grounds = (roles["ground"], roles["raised"])                             # a row at rest; the selected row
    working = [contrast(roles["accent"], ground) for ground in grounds]      # the dot it must stay quieter than

    def at(share: int) -> list[float]:
        """The contrast of `dim` at `share` percent over each ground."""
        return [contrast(_mix(ground, roles["dim"], share / 100), ground) for ground in grounds]  # as it is drawn

    for share in range(_RESTING_FROM, 100):                                  # a hundredth at a time
        if min(at(share)) >= _MIN_DOT or any(w < _QUIETER * r for w, r in zip(working, at(share + 1))):
            return share                                                     # it reads, or any more is too strong
    return 100                                                               # `dim` whole


def _waiting(roles: Mapping[str, str]) -> str:
    """The «waiting» violet (`model.waiting_colour`): on a dark ground it reads at `_MIN_DOT` wherever its row stands, at
    rest, selected or under the pointer."""
    ground = roles["ground"]
    grounds = (ground, roles["raised"], _mix(ground, roles["accent"], _BAND))  # accent.css's `--row-hover`, the last
    return waiting_colour(roles["purple"], contrast(ground, "#ffffff") > contrast(ground, "#000000"),
                          lambda colour: min(contrast(colour, one) for one in grounds) >= _MIN_DOT)


def ansi_theme(palette: Palette) -> dict[str, str]:
    """The terminal widget's theme: `background`, `foreground`, `cursor` and the 16 under xterm's own names
    (`black` … `brightWhite`), from the palette."""
    theme = {"background": palette.ground, "foreground": palette.text, "cursor": palette.cursor}  # the three
    theme.update(zip(_XTERM, palette.ansi))                                  # the 16, in order
    return theme                                                             # xterm's `ITheme`


def _css_family(family: str) -> str:
    """A font family as a CSS value: quoted, a quote or backslash escaped, control characters dropped, then the
    system monospace as the fallback."""
    clean = "".join(c for c in family if c.isprintable())                    # no line ends or controls
    return '"' + clean.replace("\\", "\\\\").replace('"', '\\"') + '", monospace'  # one quoted family, a fallback


def style_vars(palette: Palette, settings: Settings) -> dict[str, str]:
    """Every style variable the page takes: one `--<role>` per role (a `_` written `-`), `--ready` (the «ready» mark's
    green, `model.ready_colour`, from the roles `green` and `accent`: a value, not a role), `--waiting` (the
    «waiting» mark's violet, `model.waiting_colour`: a value too), `--resting` (a resting
    dot's share of `dim`, in percent: a value too, from `dim`, the accent and the two grounds), `--accent-word` (the
    accent as a word under the pointer takes it: a value, from the accent, the text and the ground), `--font`, `--size`,
    `--radius` (`0px` for square corners, `model.settings.RADIUS_PX` for round), `--zoom`, the zoom's factor as a
    plain number (`1.5`: the text's size takes it, and `js/layout` the kept widths), and every measure of `model.scale.measure_vars` in whole
    pixels with the line's height (no sheet multiplies a length by the zoom). The page sets them and
    decides nothing.

    `--font` is a CSS font list (`"<family>", monospace`); `--size` is in px. An underived palette is derived
    first; limits are not applied here."""
    roles = derive(palette).roles                                            # every role
    out = {f"--{role.replace('_', '-')}": roles[role] for role in ROLES}     # `--syntax-keyword`, `--diff-added`
    out["--ready"] = ready_colour(roles["green"], roles["accent"])           # the «ready» mark's green, computed here
    out["--waiting"] = _waiting(roles)                                       # the «waiting» mark's violet, the same
    out["--resting"] = f"{_resting(roles)}%"                                 # a resting dot's share of `dim`, the same
    out["--accent-word"] = _word_accent(roles)                               # a word under the pointer, the same
    out["--font"] = _css_family(settings.font)                               # the family, then monospace
    out["--size"] = f"{settings.size}px"                                     # the font size
    out["--radius"] = f"{RADIUS_PX}px" if settings.corners == "round" else "0px"  # one radius for every box
    out["--zoom"] = f"{settings.zoom / 100:g}"                               # the factor: `1`, `1.5`, `0.8`
    out.update(measure_vars(settings))                                       # `--s8: 7px`, `--line-height: 16px`
    return out                                                               # the page sets them as they are
