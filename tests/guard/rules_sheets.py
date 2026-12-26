"""Rules of the guard on the look of the page's sheets: each time, curve, colour and size is written once, under a name
in `style.css`'s `:root`, and used by that name; and what stands on the words' capitals is moved by `top` alone.

A value that belongs to one drawing and to nothing else is on the short list, with its reason
(`exceptions.ALLOWED["sheet-value"]`, by the sheet, the property and the value). No time (`0s`), a hairline or an
outline (1 to 3 px) and the colours that name none (`transparent`, `currentColor`) are no values of a look.
"""
import re                                                                    # the sheets are text
from pathlib import Path                                                     # the root

from tests.guard.exceptions import excepted                                  # the short list
from tests.guard.rules_page import _styles                                   # each sheet, without its comments

TOKENS = "ade/web/style.css"                                                 # where the names are given
NAMED = re.compile(r":root\s*\{[^}]*\}")                                     # the blocks that give them
DECLARED = re.compile(r"([\w-]+)\s*:\s*([^;{}]+)(?=[;}])")                   # `property: value`, no selector
TIME = re.compile(r"(?<![\w-])(\d*\.?\d+)m?s\b")                             # 120ms, 2.4s
CURVE = re.compile(r"(?<![\w-])(ease(-in|-out|-in-out)?|linear|cubic-bezier|steps|step-start|step-end)(?![\w-])")
MOVES = ("animation", "transition")                                          # whose words are curves
COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|(?<![\w-])((rgb|hsl)a?|oklch|oklab|lab|lch|hwb)\(|"
                    r"(?<![\w-])(black|white|gr[ae]y|red|green|blue|yellow|orange|purple|teal|cyan)(?![\w-])")
SIZE = re.compile(r"(?<![\w.-])(\d*\.?\d+)(px|rem|pt)\b")                    # a length that no zoom reaches
HAIR = 3                                                                     # px: a hairline, an outline
CAPITALS = "caps-shift"                                                      # js/head_caps' figures, in half pixels


def _kinds(name: str, value: str) -> "list[str]":
    """What of a look a declaration writes by itself: `time`, `curve`, `colour`, `size`."""
    found = {"time": any(float(n) for n in TIME.findall(value)),             # not `0s`
             "curve": name.startswith(MOVES) and bool(CURVE.search(value)),  # `linear` is a word elsewhere
             "colour": bool(COLOUR.search(value)),                           # a palette's, by its number or its name
             "size": any(unit != "px" or float(n) > HAIR for n, unit in SIZE.findall(value))}  # over a hairline
    return [kind for kind, is_so in found.items() if is_so]                  # in this order


def sheet_values(root: Path) -> "list[str]":
    """No raw time, curve, colour or size in a sheet outside `style.css`'s `:root`, but for the short list."""
    out = []                                                                 # violations
    for rel, text in _styles(root):                                          # each sheet
        rest = NAMED.sub("", text) if rel == TOKENS else text                # the names themselves left out
        for name, value in DECLARED.findall(rest):                           # each declaration
            said = " ".join(value.split())                                   # on one line
            if not excepted("sheet-value", rel, f"{name}: {said}"):          # its reason is not written down
                out += [f"{rel}: {name}: {said}: a raw {kind}: a name of {TOKENS}'s `:root`, or a reason beside it"
                        for kind in _kinds(name, said)]                      # one line for each
    return out                                                               # empty when every value has a name


def sheet_capitals(root: Path) -> "list[str]":
    """What `js/head_caps` measured moves a sign by `top`: a `translate` of half a pixel draws it with soft edges."""
    return [f"{rel}: {name}: {' '.join(value.split())}: a sign on the capitals is moved by `top`, never by {name}"
            for rel, text in _styles(root) for name, value in DECLARED.findall(text)
            if name in ("translate", "transform") and CAPITALS in value]     # empty when none is
