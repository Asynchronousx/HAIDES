"""The accent in one sheet: every rule that paints `var(--accent)` lives in `ade/web/accent.css`, the last sheet the
page links, save the brand and the marker themselves (the lit square of the mark, `.mark-lit` in `control.css`; the
selection's marker, `--marker` in `style.css`); the marker itself is read only there too. And the accent reads as a
line or a glyph (3:1 or more) on the ground and on the raised ground of each built-in palette. Expected places are
written out here.
"""
import re                                                                    # rules and their declarations
from pathlib import Path                                                     # the sheets

from ade.model.palette import BUILTIN, apply_limits, contrast, from_file     # the four palettes, as pushed

WEB = Path(__file__).resolve().parents[2] / "ade" / "web"                    # the page's folder
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)                                # a comment, on one line or more
RULE = re.compile(r"([^{};]*)\{([^{}]*)\}")                                  # a selector and its declarations
LINK = re.compile(r'<link rel="stylesheet" href="([\w.-]+\.css)">')          # a sheet the page links
OWN = "accent.css"                                                           # the accent's one sheet
KEPT = {("style.css", ":root", "--marker"), ("control.css", ".mark-lit", "fill")}  # the brand, the marker


def reads(name: str, value: str) -> set[tuple[str, str, str]]:
    """(sheet, selector, property) of every declaration of the sheet `name` whose value holds `value`."""
    text = COMMENT.sub(" ", (WEB / name).read_text(encoding="utf-8"))        # comments out
    text = re.sub(r"@media[^{]*\{", "", text)                                # a media block's rules as rules
    out = set()                                                              # what was found
    for selector, body in RULE.findall(text):                                # each plain rule
        for declaration in body.split(";"):                                  # each declaration
            prop, _, val = declaration.partition(":")                        # name, value
            if value in val:                                                 # it reads the value
                out.add((name, " ".join(selector.split()), prop.strip()))    # one entry
    return out


def test_the_accent_is_read_in_its_own_sheet_only():
    # Catches: a rule that paints the accent written in a region's sheet, outside the one list of where it shows
    # (a fifth case slipped in unseen), or the brand's square and the marker moved away from their own definitions.
    found = {r for p in sorted(WEB.glob("*.css")) for r in reads(p.name, "var(--accent)")}  # every reader
    outside = {r for r in found if r[0] != OWN}                              # what is not in the accent's sheet
    assert outside == KEPT and any(r[0] == OWN for r in found)               # the two kept; the sheet holds the rest


def test_the_marker_is_read_in_the_accent_sheet_only():
    # Catches: the selection's marker painted from a region's sheet (the «open» case kept outside the list).
    found = {r[0] for p in sorted(WEB.glob("*.css")) for r in reads(p.name, "var(--marker)")}  # its readers' sheets
    assert found == {OWN}                                                    # one sheet


def test_the_accent_sheet_is_linked_last():
    # Catches: a sheet linked after it, whose rule of equal weight would win over the accent's.
    sheets = LINK.findall((WEB / "index.html").read_text(encoding="utf-8"))  # in the page's order
    assert sheets[-1] == OWN and sheets.count(OWN) == 1                      # last, once


def test_the_accent_reads_as_a_line_on_the_ground_and_the_raised_ground_of_each_palette():
    # Catches: a palette whose accent a hairline or a glyph cannot be seen on (below 3:1), on either ground.
    ratios = {}                                                              # palette → its two ratios
    for name in ("haides", "haides-light", "dark", "light"):                 # the built-in four
        roles = apply_limits(from_file(BUILTIN[name])).roles                 # as the backend pushes them
        ratios[name] = (contrast(roles["accent"], roles["ground"]), contrast(roles["accent"], roles["raised"]))
    assert {n: r for n, r in ratios.items() if min(r) < 3.0} == {}, ratios   # every one 3:1 or more


def test_no_gold_and_no_crown_are_left():
    """The sign of the session that leads is Cerberus, in the accent: one more colour would say one more thing."""
    # Catches: the colour or the drawing that said who leads before him, left in a sheet, a palette or a word.
    said = re.compile(r"\bcrown|\bgold\b|--gold", re.IGNORECASE)            # and not «golden»
    files = [p for kind in ("*.css", "*.js", "*.py", "*.html", "*.toml") for p in WEB.parent.rglob(kind)]
    files += (WEB.parents[1] / "docs").glob("*.md")
    assert len(files) > 300                                                  # the code was read
    assert [p.name for p in files if said.search(p.read_text(encoding="utf-8"))] == []
