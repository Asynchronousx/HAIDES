"""Every measure of the page takes the zoom, in whole pixels («everything scales»; no length is written
`calc(<n>px * var(--zoom))`). In the style sheets of `ade/web/` (not
`vendor/`): a raw length above 3 px stands only in the `:root` definitions of the measures (their values at 100 %, the
page before its first state; `--size`, the setting, and `--radius`, the corner, are defined there too); `var(--zoom)`
stands only in the text's size; and the defaults of `:root` equal `model/scale.MEASURES`, name for name, and the line
`model/scale` gives at 13 px and 100 %. Hairlines and the outlines (1, 2, 3 px) are not measures. A failure names the
file, the line and the length.
"""
import re                                                                    # lengths in a declaration
from pathlib import Path                                                     # the sheets

from ade.model import scale                                                  # the measures the backend sends
from ade.model.settings import Settings                                      # its defaults: 13 px, 100 %

WEB = Path(__file__).resolve().parents[2] / "ade" / "web"                    # the page's folder
LENGTH = re.compile(r"(?<![\w.-])(\d+(?:\.\d+)?)px")                         # a raw length in px
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)                                # a comment, on one line or more
ROOT = re.compile(r"(?<![\w-]):root\s*\{([^}]*)\}")                          # a `:root { … }` block, comments blanked
DEFINED = re.compile(r"(--[\w-]+)\s*:\s*([^;]+)")                            # `--name: value` in it
TEXT_SIZE = "font-size: calc(var(--size) * var(--zoom))"                     # the text's size takes the factor
LABEL_SIZE = "font-size: calc(1em + var(--zoom) * 1px)"                      # the two labels: the text's size, one pixel more
OWN = ("--size", "--radius")                                                 # the setting and the corner, not measures


def blank(text: str) -> str:
    """The sheet with its comments blanked, its lines kept."""
    return COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)   # same line numbers


def root_defaults(text: str) -> dict:
    """`--name` → value of every variable defined in a `:root` block of the sheet."""
    out = {}                                                                 # name → value as written
    for block in ROOT.finditer(blank(text)):                                 # each `:root` block
        out.update({m.group(1): m.group(2).strip() for m in DEFINED.finditer(block.group(1))})
    return out                                                               # the defaults


def raw_lengths(text: str) -> list[tuple[int, str]]:
    """(line, length) of every raw length above 3 px outside the `:root` definitions of the measures."""
    allowed = set(scale.MEASURES) | {"--line-height", *OWN}                  # names whose default is a length
    bare, out = blank(text), []                                              # comments out; what is found
    spans = [m.span(1) for m in ROOT.finditer(bare)]                         # where the `:root` blocks' bodies stand
    for m in LENGTH.finditer(bare):                                          # each raw length
        if float(m.group(1)) <= 3:                                           # a hairline, an outline
            continue
        inside = any(a <= m.start() < b for a, b in spans)                   # in a `:root` block
        start = max(bare.rfind(";", 0, m.start()), bare.rfind("{", 0, m.start())) + 1  # its declaration's start
        name = bare[start:m.start()].split(":")[0].strip()                   # its property
        if not (inside and name in allowed):                                 # a length a sheet writes by itself
            out.append((bare.count("\n", 0, m.start()) + 1, m.group(0)))     # named by its line
    return out                                                               # empty when every length is a variable


def zoom_uses(text: str) -> list[tuple[int, str]]:
    """(line, declaration) of every `var(--zoom)` outside the text's size."""
    bare, out = blank(text), []                                              # comments out; what is found
    for number, line in enumerate(bare.splitlines(), 1):                     # each line
        for declaration in line.split(";"):                                  # each declaration on it
            body = declaration.split("{")[-1].strip()                        # without a selector before it
            if "var(--zoom)" in body and body not in (TEXT_SIZE, LABEL_SIZE):  # another length times the factor
                out.append((number, body))
    return out                                                               # empty when only the text takes it


def sheets() -> list[Path]:
    """The sheets directly in `ade/web/` (not `vendor/`)."""
    found = sorted(WEB.glob("*.css"))                                        # by name
    assert "bar.css" in [p.name for p in found] and len(found) >= 10        # the sheets were found
    return found


def test_every_measure_takes_the_factor():
    # Catches: a box, a gap or a text written in px outside the measures: it keeps its 100 % size when the window
    # zooms, or, multiplied by the factor in the sheet, lands on a fractional pixel.
    found = {p.name: raw_lengths(p.read_text(encoding="utf-8")) for p in sheets()}  # sheet → lengths of its own
    assert {name: lengths for name, lengths in found.items() if lengths} == {}


def test_only_the_text_takes_the_factor():
    # Catches: a sheet that multiplies a length by the zoom (a row of 21.6 px at 90 %: long lists step by 21 and 22).
    found = {p.name: zoom_uses(p.read_text(encoding="utf-8")) for p in sheets()}  # sheet → declarations
    assert {name: uses for name, uses in found.items() if uses} == {}
    assert TEXT_SIZE in (WEB / "style.css").read_text(encoding="utf-8")      # the text's size does take it
    assert LABEL_SIZE in (WEB / "style.css").read_text(encoding="utf-8")     # and the labels, one pixel more


def test_the_defaults_are_the_measures():
    # Catches: a default of `:root` that the backend's measures contradict (the page before its first state drawn at
    # other measures than after it), or a measure the sheets name and the backend does not send.
    defaults = root_defaults((WEB / "style.css").read_text(encoding="utf-8"))  # the shared sheet's `:root`
    lengths = {k: v for k, v in defaults.items() if LENGTH.fullmatch(v) and k not in OWN}  # the measures' defaults
    assert lengths == {**{name: f"{px}px" for name, px in scale.MEASURES.items()}, "--line-height": "19.5px"}
    assert scale.measure_vars(Settings())["--line-height"] == defaults["--line-height"]  # the line at 13 px, 100 %
    others = [p.name for p in sheets() if p.name != "style.css" and root_defaults(p.read_text(encoding="utf-8"))]
    assert others == []                                                      # no other sheet defines a `:root` value


def test_the_rule_itself():
    # Catches: a guard that passes everything (a regular expression that never matches) or flags a hairline, a
    # measure's own default, or the text's size.
    text = (":root { --s4: 4px; --size: 13px; --made-up: 9px; }\na { width: 12px; border: 1px solid; gap: var(--s4); }\n"
            "/* 99px in a comment */\nb { margin: 3px 2.5px 20.5px; }\nc { font-size: calc(var(--size) * var(--zoom)); "
            "gap: calc(8px * var(--zoom)); }\n:root { --control: 24px; }\n")
    assert raw_lengths(text) == [(1, "9px"), (2, "12px"), (4, "20.5px"), (5, "8px")]
    assert zoom_uses(text) == [(5, "gap: calc(8px * var(--zoom))")]
    assert root_defaults(text) == {"--s4": "4px", "--size": "13px", "--made-up": "9px", "--control": "24px"}
