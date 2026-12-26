"""The logo's one place: the launch layer's mark (the launch page's picture, `launch.css`) and the start card's mark
(`centre.css`, `js/card_empty`) are ONE rectangle, within 0.5 px, both in the window's middle across and down, with the
list shown or not; so are the layer's name and the card's, under it, and the card's actions hang under both. On the fake
app (the scene `look`: nothing selected, the start card) in headless Chrome, the shell's kept look handed by a stand-in
`adeHost` as `test_launch_layer.py` hands it; the layer is read by taking `data-state` off the root for one synchronous
reading. Each window size is its own viewport call.

- One rectangle at 1440×900 and at 1280×800 with the list not shown, at 1440×900 with the list shown at its default
  width, and there at a zoom of 110 % (the kept mark 141 px, the card's mark 141 px).
- The two clamps, numerically: in a narrow window with the list shown (1000×800) the card's block lies whole inside its
  cell (the terminal's place) and over no other part, its left on the cell's left (moved right just enough); in a short
  one (1440×560) the same, its bottom on the cell's bottom (risen just enough).
- Printed, never gating: the widths (the list shown) and the heights (not shown) where the card starts to move.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_logo_place.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_launch_layer import with_kept                            # the stand-in, loaded
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FRAMES = "new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))"  # laid out and observed
MARKS = """(() => { const root = document.documentElement, state = root.dataset.state;
  const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
  delete root.dataset.state; const [layer, word] = [...document.querySelectorAll('#launch svg')].map(box);
  if (state !== undefined) root.dataset.state = state;
  return { layer, card: box(document.querySelector('#pane .card-mark-box svg.card-first')), word,
    name: box(document.querySelector('#pane .card-mark-box svg.wordmark')),
    inner: [innerWidth, innerHeight] }; })()"""                              # the two marks and names, as drawn
BLOCK = """(() => { const edges = (s) => { const e = document.querySelector(s), r = e && e.getBoundingClientRect();
    return r && r.width > 0 && r.height > 0 ? [r.left, r.top, r.right, r.bottom] : null; };
  const parts = Object.fromEntries(['#topbar', '#bar', '#tabs', '#strip', '#keymenu', '#filepane']
    .map((s) => [s, edges(s)]).filter(([, r]) => r));
  const m = document.querySelector('#pane .card-mark-box svg.card-first').getBoundingClientRect();
  return { card: edges('#pane .pane-card'), cell: edges('#term'), pane: edges('#pane'), parts,
    centre: [m.left + m.width / 2, m.top + m.height / 2], mark: m.width, inner: [innerWidth, innerHeight] };
  })()"""                                                                     # the block
CARD = "(e => !!e && e.getBoundingClientRect().width > 0)(document.querySelector('#pane .card-mark-box svg.card-first'))"
ONE = (("1440x900", 1440, 900, False, 100), ("1280x800", 1280, 800, False, 100),
       ("1440x900 list", 1440, 900, True, 100), ("1440x900 list 110", 1440, 900, True, 110))  # name, size, list, zoom
SIZE = {100: 128, 110: 141}                                                   # the card's mark at each zoom: the kept size
LOOK = {"ground": "#20282a", "accent": "#10b8b8", "dim": "#97a2a2", "text": "#d3dddd"}  # the default palette, as kept


async def arranged(page, width: int, height: int, listed: bool) -> None:
    """The window's size (its own viewport call), the list shown or not, the key menu shown; laid out."""
    await page.viewport(width, height)                                       # this size
    await command(page, "wing", {"wing": "menu", "shown": True})             # the key menu
    await command(page, "wing", {"wing": "bar", "shown": listed})            # the list, or not
    await until(page, f"document.getElementById('bar').hidden === {json.dumps(not listed)}", 10.0)  # as asked
    await until(page, CARD, 10.0); await page.eval(FRAMES)                   # the card drawn and placed


async def zoomed(page, percent: int) -> None:
    """The page's zoom, and its first mark's size once pushed."""
    await command(page, "zoom", {"percent": percent})                        # as the settings set it
    px = f"{SIZE[percent]}px"                                                # its first mark
    await until(page, f"getComputedStyle(document.documentElement).getPropertyValue('--first-mark').trim() === "
                      f"{json.dumps(px)}", 10.0)                             # pushed


async def one_place(person, seen: dict) -> None:
    """Each start: the size, the list, the zoom, the kept look loaded; the two marks read."""
    page = person.page                                                       # page 1
    for name, width, height, listed, percent in ONE:                         # each start
        await arranged(page, width, height, listed); await zoomed(page, percent)  # its window
        mark = {"x": 0, "y": 0, "size": SIZE[percent], "w": width, "h": height}  # kept at that zoom
        bar = round(36 * percent / 100)                                      # the top bar's height tells the zoom
        added = await with_kept(page, {**LOOK, "bar": bar, "mark": mark})    # the start, with the kept look
        await until(page, CARD, 10.0); await page.eval(FRAMES)               # the card drawn and placed
        seen[name] = await page.eval(MARKS)                                  # both marks
        if name == "1440x900":                                               # the launch's picture, and the card's
            await page.eval("(delete document.documentElement.dataset.state, 1)")  # the layer shown, once
            await person.shot("b_launch")
            await page.eval("(document.documentElement.dataset.state = 'ready', 1)")  # gone again
            await person.shot("b_card")
        if name == "1440x900 list":                                          # the card beside the list
            await person.shot("b_card_list")
        await page.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": added})  # one at a time
    await zoomed(page, 100)                                                  # back


async def clamps(person, seen: dict) -> None:
    """A narrow window with the list shown; a short one without it; one lower than the card, then a high one."""
    page = person.page                                                       # page 1
    await arranged(page, 1000, 800, True)                                    # narrow, the list at its default width
    seen["narrow"] = await page.eval(BLOCK)                                  # the block, its cell, the other parts
    await arranged(page, 1440, 560, False)                                   # short
    seen["short"] = await page.eval(BLOCK)
    await person.shot("b_short")
    await arranged(page, 1000, 440, False)                                   # shorter than the card
    seen["low"] = await page.eval(BLOCK)
    await person.shot("b_low")
    await arranged(page, 1440, 900, False)                                   # high again
    seen["high"] = await page.eval(BLOCK)


async def sweep(page, sizes, listed: bool, axis: int) -> "int | None":
    """The first size (going down) where the mark's centre leaves the window's middle on `axis`; None if none."""
    for width, height in sizes:                                              # each window: its own viewport call
        await arranged(page, width, height, listed)                          # laid out
        block = await page.eval(BLOCK)                                       # read
        if abs(block["centre"][axis] - block["inner"][axis] / 2) > 0.5:      # moved by a clamp
            return (width, height)[axis]                                     # where it begins
    return None                                                              # never in that range


async def checks(person, _app) -> dict:
    """One place, the clamps, then where they begin."""
    page, seen = person.page, {}                                             # the page; what was found
    await one_place(person, seen)                                            # ONE
    await clamps(person, seen)                                               # the two clamps
    seen["moves_below_width"] = await sweep(page, [(w, 900) for w in range(1440, 900, -4)], True, 0)  # the list shown
    seen["rises_below_height"] = await sweep(page, [(1440, h) for h in range(900, 480, -4)], False, 1)  # not shown
    return seen                                                              # for the assertions


def inside(inner: list, outer: list) -> bool:
    """`inner`'s edges within `outer`'s, 0.5 px each side."""
    return (inner[0] >= outer[0] - 0.5 and inner[1] >= outer[1] - 0.5 and inner[2] <= outer[2] + 0.5
            and inner[3] <= outer[3] + 0.5)                                  # whole inside


def over(a: list, b: list) -> bool:
    """Whether two boxes overlap by more than half a pixel."""
    return min(a[2], b[2]) - max(a[0], b[0]) > 0.5 and min(a[3], b[3]) - max(a[1], b[1]) > 0.5  # a shared area


def test_the_launch_and_the_start_card_draw_the_mark_in_one_place_and_the_card_stays_whole(tmp_path, request):
    """Every start read once, then judged."""
    seen = run_pair(tmp_path, request, ("look",), checks)                    # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    for name, width, height, _listed, percent in ONE:                        # each start
        layer, card = seen[name]["layer"], seen[name]["card"]                # the two marks
        middle = [width / 2 - SIZE[percent] / 2, height / 2 - SIZE[percent] / 2, SIZE[percent], SIZE[percent]]
        # Catches: a card's mark elsewhere than the launch's (a jump at the swap), or either off the window's middle.
        assert all(abs(a - b) <= 0.5 for a, b in zip(layer, card)), (name, layer, card)
        assert all(abs(a - b) <= 0.5 for a, b in zip(card, middle)), (name, card, middle)
        # Catches: a name that jumps, or changes its size, when the card takes the layer's place.
        assert all(abs(a - b) <= 0.6 for a, b in zip(seen[name]["word"], seen[name]["name"])), (name, seen[name])
    for name, edge in (("narrow", 0), ("short", 3), ("low", 3)):             # moved right; risen; with a smaller mark
        block = seen[name]                                                   # as read
        # Catches: a card cut by its pane's edge or drawn over the list, the line, the strip or the key menu.
        assert inside(block["card"], block["cell"]) and inside(block["cell"], block["pane"]), (name, block)
        assert not [part for part, box in block["parts"].items() if over(block["card"], box)], (name, block)
        # Catches: a card moved further than needed (its edge not on the cell's).
        assert abs(block["card"][edge] - block["cell"][edge]) <= 0.5, (name, block)
    assert seen["narrow"]["centre"][0] > seen["narrow"]["inner"][0] / 2 + 0.5  # moved right, off the middle
    assert seen["short"]["centre"][1] < seen["short"]["inner"][1] / 2 - 0.5    # risen, off the middle
    # Catches: a card cut in a low window; a mark made smaller where the card has its room, or left small afterwards.
    assert 56 <= seen["low"]["mark"] < 128 and [seen[name]["mark"] for name in ("narrow", "short", "high")] == [128] * 3
