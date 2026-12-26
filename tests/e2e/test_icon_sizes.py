"""H3 (C4 of the look's second round): bigger icons (a designer, 9 December: «[the icons] can't be distinguished because they're too
small: so we need to increase their size»), in headless Chrome on the fake app with the scene `kinds` at 1920×1154:
the guide attached, five folders open, the Diff tab, a file open beside, then the session alone, at rest. No session
is started.

- Every shown `.icon` is 16 px (`--icon`) in the lists and the panels, and 12 (`--bar-sign`) in the bars: the left bar's
  heads, the line over the session, the window's top bar, the file pane's head, where the words are 13 (the labels 14): no sign is
  larger than its word. In the key menu, whose words are 13, it is 12. The mark is not an `.icon`.
- The line over the session and the top bar's group while the session is alone keep their order (the lead, help, the fold or
  the way back) and 8 px (±1) between the controls' 24 px boxes (L-4: the boxes, not the drawings).
- Each row that holds an icon keeps its height (written out here, measured on BASE) and holds its icons inside it.
- Each is made of cells, one unit of its grid a pixel of the screen.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_icon_sizes.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import guide_in_list                              # the manager, the guide attached
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.sign_sizes import BAR, LEAD_BOX, PLACE, WIDE, box            # how large a sign is, by its place; the lead's box
from tests.e2e.test_icons import OPEN_DIRS, OPENED                           # the five folders the frame opens
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ALONE = "document.getElementById('app').hasAttribute('data-alone')"           # the session alone
ICONS = """(() => [...document.querySelectorAll('svg.icon')].filter((s) => s.getClientRects().length).map((s) => {
  const c = getComputedStyle(s);                                             // the drawing's own box (no padding)
  return [s.dataset.icon, %s(s), parseFloat(c.width),
    parseFloat(c.height), c.stroke, s.getAttribute('viewBox')]; }))()""" % PLACE  # each shown icon
ROW = """((sel) => [...document.querySelector(sel).querySelectorAll(':scope > .ctl:not([hidden])')].map((c) => {
  const b = c.getBoundingClientRect(), s = c.querySelector('svg').getBoundingClientRect();
  return [c.getAttribute('aria-label'), b.left, b.right, b.width, b.height, s.width, s.height]; }))"""  # a row's controls
ROWS = """((sels) => Object.fromEntries(sels.map((sel) => { const shown = [...document.querySelectorAll(sel)]
  .filter((e) => e.getClientRects().length && e.querySelector('svg.icon')); const heights = new Set(), out = [];
  for (const e of shown) { const r = e.getBoundingClientRect(); heights.add(Math.round(r.height * 100) / 100);
    for (const s of e.querySelectorAll('svg.icon')) { const b = s.getBoundingClientRect();
      if (b.width && (b.top < r.top - 0.5 || b.bottom > r.bottom + 0.5)) out.push(s.dataset.icon); } }
  return [sel, {heights: [...heights].sort((a, b) => a - b), out}]; })))"""   # each row kind: its heights, icons out
HEIGHTS = {                                                                  # a row holding icons → its height (BASE)
    "#sessions .section-head": [40], "#files .section-head": [28], "#files .tree-line": [24],
    ".diff-entry": [24], ".diff-head": [28], "#filepane .file-head": [40], "#tabs": [40], "#keymenu": [36]}  # as the top bar
LEAD = "Let this session lead the others"                                    # Cerberus: three heads
HEADS = ".label-sessions, .label-files, #tabs .tab, #whose, .file-head > .path"  # the words of the bars
LINE = [LEAD, "Help: what each part does", "Session alone"]                  # the lead, help, the fold
ALONE_ROW = ["Help: what each part does", "Back", "Settings", "CLIs and accounts (c)"]                 # the top bar, the session alone; the account last


async def sizes(person, _app) -> dict:
    """The manager with every kind of row shown, then the session alone at rest."""
    page, seen = person.page, {}                                             # page 1; what was found
    await guide_in_list(person)                                              # the guide attached
    await page.viewport(1920, 1154)                                          # the person's window
    await until(page, "window.__ade.state().panels.files && window.__ade.state().panels.files.listings['']", 20)
    for _ in range(2):                                                       # each open folder lists once
        await page.eval(f"{OPEN_DIRS}({json.dumps(list(OPENED))})"); await asyncio.sleep(1.2)
    await command(page, "tab", {"tab": "diff"}); await until(page, "document.querySelectorAll('.diff-file').length > 3", 15)
    path = await until(page, "(d => d && d.first.length && d.first[0].path)(window.__ade.state().panels.diff)")
    await command(page, "open-file", {"path": path}); await until(page, "!document.getElementById('filepane').hidden")
    await asyncio.sleep(0.8)                                                 # drawn
    seen["icons"], seen["line"] = await page.eval(ICONS), await page.eval(f"{ROW}('#controls')")  # every icon; the row
    seen["rows"] = await page.eval(f"{ROWS}({json.dumps(list(HEIGHTS))})")   # each row kind
    seen["words"] = await page.eval(f"[...document.querySelectorAll({json.dumps(HEADS)})].filter((e) => e.getClientRects()"
                                    ".length).map((e) => Math.round(parseFloat(getComputedStyle(e).fontSize) * 100) / 100)")
    await person.shot("icon-sizes-manager")
    await command(page, "close-file"); await command(page, "fold"); await until(page, ALONE)  # the session alone
    await asyncio.sleep(0.4)                                                 # drawn; no pointer move: at rest
    seen["alone"], seen["alone-icons"] = await page.eval(f"{ROW}('#topbar .tb-right')"), await page.eval(ICONS)
    await person.shot("icon-sizes-alone")
    return seen                                                              # for the assertions


def judge_row(row: list, names: list, where: str) -> None:
    """Order, box gaps, sizes of one top-right row."""
    # Catches: the order changed by the bigger icons.
    assert [c[0] for c in row] == names, (where, row)
    gaps = [round(b[1] - a[2], 2) for a, b in zip(row, row[1:])]             # between the 24 px boxes
    # Catches: the boxes grown with their icons (the gaps or the row's width moved), or uneven gaps.
    assert all(abs(g - 8) <= 1 for g in gaps) and all(c[3:5] == [LEAD_BOX if c[0] == LEAD else 24, 24] for c in row), (where, gaps, row)
    # Catches: help, the fold or the account drawn larger than every other control's.
    assert [c[5:] for c in row] == [[WIDE if name == LEAD else BAR, BAR] for name in names], (where, row)


def test_icons_are_bigger_and_rows_hold_them(tmp_path, request):
    """H3: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("kinds",), sizes)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name, place, w, h, stroke, grid in seen["icons"] + seen["alone-icons"]:  # each shown icon
        # Catches: an icon left at 14 px, one at 20 (a size set twice: one rule winning in one place), or a stroke
        # changed.
        wide, side = box(name, place)                                        # as the sheets give it
        assert [w, h, stroke, grid] == [wide, side, "none", f"0 0 {wide} {side}"], (name, place, w, h, stroke)
    # Catches: a word of a bar larger than the text beside it, or smaller than its signs: the two labels alone stand a
    # pixel over the rest (decided 26 December).
    assert len(seen["words"]) > 5 and sorted(set(seen["words"])) == [13, 14] and seen["words"].count(14) == 2, seen["words"]
    judge_row(seen["line"], LINE, "line")                                    # over the session
    judge_row(seen["alone"], ALONE_ROW, "alone")                             # the top bar, the session alone
    for sel, got in seen["rows"].items():                                    # each row kind
        # Catches: a row grown by the bigger icon where it fits (the lists would hold fewer lines), or an icon
        # that overflows its row.
        assert got == {"heights": HEIGHTS[sel], "out": []}, (sel, got)
