"""The shell's launch page draws the page's own 36-unit mark and the product's name under it: `shell/launch.js`
carries the numbers of `ade/web/js/mark.js` (the three rest parts, the lit square, the drawing's box, the name's
outlines) and the aura the page gives the card's mark (its blur, its three-quarter fade, its filter's room), so that
neither changes when the page takes over the window. The page's launch layer (`#launch` in `ade/web/index.html`, its
sheet `launch.css`, its script `js/first_paint.js`) is the third drawing: the same numbers and aura, the mark placed
by the launch page's own rule (always the window's middle, at the kept mark's size, else at the launch page's), the
name under it as the start card has it, breathing with the launch page's values and in its phase (the wall clock
modulo the period). Every file is read as text, never run.
"""
import re                                                                    # the literals, found by their names
import xml.etree.ElementTree as ElementTree                                  # the layer's drawing, parsed
from pathlib import Path                                                     # the two trees

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
WEB = REPO / "ade" / "web"                                                   # the page's folder
MARK = (WEB / "js" / "mark.js").read_text(encoding="utf-8")                  # the page's drawing
LAUNCH = (REPO / "shell" / "launch.js").read_text(encoding="utf-8")         # the shell's copy
PAGE = (WEB / "index.html").read_text(encoding="utf-8")                      # the layer's drawing
SHEET = (WEB / "launch.css").read_text(encoding="utf-8")                     # the layer's sheet
FIRST = (WEB / "js" / "first_paint.js").read_text(encoding="utf-8")          # the layer's script
STYLE = (WEB / "style.css").read_text(encoding="utf-8")                      # the measures before any state
CARD = (WEB / "centre.css").read_text(encoding="utf-8")                      # the start card's sheet


def _plain(text: str) -> str:
    """A literal with its line comments, its spaces and its quote kind taken out: only what it holds is compared."""
    lines = [re.sub(r"\s//.*$", "", line) for line in text.splitlines()]     # no trailing comment
    return re.sub(r"\s+", "", "".join(lines)).replace('"', "'")              # no space, one quote kind


def _literal(source: str, name: str, opening: str, closing: str) -> str:
    """The text of `const <name> = <opening> … <closing>;`, from the opening to its closing at the line's end."""
    match = re.search(rf"const {name} = ({re.escape(opening)}.*?{re.escape(closing)});", source, re.S)  # the literal
    assert match, f"{name} not found"                                        # it must be there
    return _plain(match.group(1))                                            # normalised


def _number(source: str, pattern: str) -> float:
    """The number the pattern's group finds."""
    match = re.search(pattern, source)                                       # once
    assert match, pattern                                                    # it must be there
    return float(match.group(1))                                             # as a number


def test_the_rest_parts_and_the_lit_square_are_the_page_s_numbers():
    assert _literal(LAUNCH, "REST36", "[", "]") == _literal(MARK, "REST36", "[", "]")  # the stem, the bar, the pane
    assert _literal(LAUNCH, "LIT36", "{", "}") == _literal(MARK, "LIT36", "{", "}")    # the lit square


def test_the_drawing_s_box_is_the_page_s():
    page = re.search(r'mark36\(cls, blur\) \{\s*const svg = drawing\("([^"]+)"', MARK)  # the 36-unit drawing's box
    assert page, "mark36's viewBox not found"                                # it must be there
    assert re.search(r"const VIEWBOX = '([^']+)'", LAUNCH).group(1) == page.group(1)  # the same box


def test_the_aura_is_the_card_s_mark_s():
    blur = _number(MARK, r'mark36\("card-mark card-first", ([\d.]+)\)')     # the card's first mark, in colour
    assert _number(LAUNCH, r"const BLUR = ([\d.]+);") == blur                # its blur
    assert _number(LAUNCH, r"const SLOPE = ([\d.]+);") == _number(MARK, r"slope: ([\d.]+)")  # its fade
    region = re.search(r'node\("filter", \{ id, (x: "[^}]+) \}\)', MARK)     # the filter's room
    assert region, "the aura's filter not found"                             # it must be there
    assert _literal(LAUNCH, "REGION", "{", "}") == _plain("{" + region.group(1) + "}")  # the same room


def _parts(literal: str) -> "list[tuple[str, dict]]":
    """A normalised `REST36` literal as (name, attributes), every value as text with no space."""
    joined = literal.replace("'+'", "")                                      # a string written over two lines, whole
    out = []                                                                 # the parts in their order
    for name, body in re.findall(r"\['(\w+)',\{(.*?)\}\]", joined):          # each `['rect', {…}]`
        pairs = (item.split(":", 1) for item in body.split(","))             # `key:value` (no comma in a path)
        out.append((name, {k.strip("'"): v.strip("'") for k, v in pairs}))   # quotes off
    return out


def _layer() -> ElementTree.Element:
    """The layer's `<svg>`, parsed from `index.html`."""
    match = re.search(r'<div id="launch" aria-hidden="true">(<svg.*?</svg>)', PAGE, re.S)  # the body's first, the mark
    assert match, "the launch layer's drawing not found in index.html"       # it must be there
    return ElementTree.fromstring(match.group(1))                            # plain XML: no namespace needed


def _attrs(el: ElementTree.Element, *left_out: str) -> dict:
    """An element's attributes, values with no space, `left_out` dropped."""
    return {k: re.sub(r"\s+", "", v) for k, v in el.attrib.items() if k not in left_out}  # as compared


def test_the_layer_draws_the_page_s_numbers_and_aura():
    # Catches: a first paint whose mark differs from the launch page's or the card's (a part moved, the square
    # resized, another box, another glow), so that the mark changes shape at the swap.
    svg = _layer()                                                           # the layer's drawing
    page_box = re.search(r'mark36\(cls, blur\) \{\s*const svg = drawing\("([^"]+)"', MARK).group(1)  # mark36's box
    assert svg.get("viewBox") == page_box                                    # the same box
    rest = svg.find("g[@class='launch-rest']")                               # the stem, the bar, the pane
    assert [(el.tag, _attrs(el)) for el in rest] == _parts(_literal(MARK, "REST36", "[", "]"))  # the page's numbers
    lit = svg.find("rect[@class='launch-lit']")                              # the lit square
    lit36 = dict(item.split(":", 1) for item in _literal(MARK, "LIT36", "{", "}").strip("{}").split(","))
    assert _attrs(lit, "class", "filter") == lit36                           # its numbers
    aura = svg.find("defs/filter")                                           # its glow
    assert lit.get("filter") == f"url(#{aura.get('id')})"                    # on the lit square
    region = re.search(r'node\("filter", \{ id, (x: "[^}]+) \}\)', MARK).group(1)  # the page's filter's room
    assert _plain("{" + ",".join(f"{k}: '{aura.get(k)}'" for k in ("x", "y", "width", "height")) + "}") == _plain(
        "{" + region + "}")                                                  # the same room
    blur = _number(MARK, r'mark36\("card-mark card-first", ([\d.]+)\)')     # the card's mark's blur
    assert float(aura.find("feGaussianBlur").get("stdDeviation")) == blur     # the same blur
    slope = _number(MARK, r"slope: ([\d.]+)")                                # its fade
    assert float(aura.find("feComponentTransfer/feFuncA").get("slope")) == slope  # the same fade


def _outlines(source: str) -> str:
    """The name's outlines as a script holds them: `const WORDMARK = [ … ]`, its strings one after the other."""
    match = re.search(r"const WORDMARK = \[(.*?)\]", source, re.S)           # no bracket in a path
    assert match, "WORDMARK not found"                                       # it must be there
    return " ".join("".join(pair) for pair in re.findall(r"'([^']+)'|\"([^\"]+)\"", match.group(1)))  # one path


def test_the_name_is_the_page_s_in_all_three():
    # Catches: a name that changes its shape, its size or its place when the page takes over the window, or when the
    # card is drawn: the launch page's, the launch layer's and the card's are one drawing at one place.
    layer = re.search(r'<svg class="launch-word" viewBox="([^"]+)"><path d="([^"]+)"/></svg></div>', PAGE)
    assert layer, "the launch layer's name not found in index.html"          # it must be there
    assert " ".join(layer.group(2).split()) == _outlines(LAUNCH) == _outlines(MARK)  # the same outlines
    box = re.search(r'viewBox: "([^"]+)", class: "wordmark"', MARK).group(1)  # the page's own box
    assert layer.group(1) == re.search(r"const WORDBOX = '([^']+)'", LAUNCH).group(1) == box  # the same in all three
    high, gap = (_number(LAUNCH, rf"const NAME = {{.*?{key}: (\d+)") for key in ("high", "gap"))  # at zoom 100
    bar = _number(LAUNCH, r"const BAR = (\d+);")                             # by which the zoom is told
    names = ("first-wordmark", "s8", "topbar")                              # in the page's own sheet
    assert (high, gap, bar) == tuple(_number(STYLE, rf"--{name}: (\d+)px;") for name in names)
    assert f'"--launch-word", zoomed({high:.0f})' in FIRST and f'"--launch-gap", zoomed({gap:.0f})' in FIRST
    assert f"(kept.bar || {bar:.0f}) / {bar:.0f}" in FIRST                   # the layer's rule for a zoom
    assert "/ 2 + var(--launch-gap, var(--s8)));" in SHEET                   # under the mark's box
    assert "height: var(--launch-word, var(--first-wordmark));" in SHEET     # as high as the card's
    assert re.search(r"\.card-mark-box {[^}]*align-items: center; gap: var\(--s8\);", CARD)  # the card's own distance


def test_the_layer_places_the_mark_by_the_launch_page_s_rule():
    # Catches: a first paint that draws the mark anywhere but the window's middle (a kept place, a viewport's rule), or
    # at another size than the launch page's, so that the mark jumps at the swap.
    middle = "calc(50% - var(--launch-size, var(--first-mark)) / 2)"         # the middle, at the kept size or the first
    assert f"left: {middle}; top: {middle};" in SHEET                        # both axes, as the launch page's
    assert "width: var(--launch-size, var(--first-mark)); height: var(--launch-size, var(--first-mark));" in SHEET
    assert "left:calc(50% - ${half}px);top:calc(50% - ${half}px);width:${size}px;height:${size}px" in LAUNCH  # the page's
    assert re.search(r"const size = kept \? mark\.size : CENTRED;", LAUNCH)  # the kept size, else the first start's
    assert re.search(r'set\("--launch-size", `\$\{mark\.size\}px`\)', FIRST)  # the layer's: the kept size only
    centred = _number(LAUNCH, r"const CENTRED = (\d+);")                     # the launch page's middle size
    assert _number(STYLE, r"--first-mark: (\d+)px;") == centred              # the layer's default, before any state
    # Second line (not the gate): no place of its own and no viewport's rule left in the layer or the launch page.
    assert not re.search(r"--launch-[xy]|matchMedia\(", FIRST + SHEET) and "@media (min-width" not in LAUNCH


def test_the_layer_breathes_as_the_launch_page_in_its_phase():
    # Catches: a square that jumps in brightness at the swap (another range, another period, another phase).
    assert re.search(r"const BREATH = 'breath 2\.4s ease-in-out infinite';", LAUNCH)  # the launch page's breath
    assert "animation: launch-breath var(--breathes);" in SHEET              # the layer's: the page's one breath,
    look = (Path(__file__).resolve().parents[2] / "ade/web/style.css").read_text(encoding="utf-8")  # whose name is here
    assert "--breath: 2.4s;" in look and "--breathes: var(--breath) ease-in-out infinite;" in look  # same period, ease
    low = _number(LAUNCH, r"const LOW = ([\d.]+);")                          # its lowest opacity
    assert re.search(rf"0%, 100% {{ opacity: {low}; }}\s*50% {{ opacity: 1; }}", SHEET)  # the same range
    assert _number(LAUNCH, r"const PERIOD_MS = (\d+);") == 2400               # the phase's modulo there
    assert "`-${Date.now() % 2400}ms`" in FIRST                              # and here: minus the clock modulo 2.4 s
    assert "animation-delay: var(--launch-phase, 0ms);" in SHEET             # applied to the square
