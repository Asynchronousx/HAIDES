"""The file's handle lights as the left bar's, in headless Chrome on the fake app with the scene `files`
at 1440×900: the row `00000002` selected, `Makefile` open beside it, the quiet look, reduced motion (each read is the
drawn end, not a 120 ms change), the keys in the list. The accent counted by name (`look_a_page.ACCENT`).

E1. The pointer on the middle of `#handle-file`: the accent's names are those with the pointer away (BASE's) plus
    exactly one, `file-edge`; the file pane has one line, its LEFT border, as the left bar has one toward the centre;
    that is the accent. The line under the file's head stands as high as the one under the tabs.
E2. Pressed in the handle's middle and moved 40 px left, read while held: the same one name; released and away: gone;
    the file wider by 40.
E3. The grab zone: the pointer on the file's left border (left + 0.5) and at left + 4 is on the handle and lights the
    edge; at left + 8 it is on neither; a press at left + 2 moved 40 px left widens the file by 40. Nothing of the
    file's head or body lies under the zone.
E4. The session switcher opened over the zone is what the pointer finds there.
E5. At rest the boxes of the handle and the file are BASE's (the handle 16 px wide); with the file alone and with the
    file as a peek, nothing at the file's left edge is the handle. Alone, in the centre's place, the file has no line at
    any side, as the centre has none; as a peek it has the one toward the centre.

Every check is read in one run and judged at the end (`verdicts`): the failure names each check that does not hold,
so one run on BASE shows which are new (RED there) and which guard what BASE already did (GREEN there).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_file_edge.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import IN, TO_LIST, TO_TERM                     # where the keys are
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.peek_page import move, peeked, settled                        # the pointer; the right edge's peek
from tests.e2e.settings_page import click                                    # a real click
from tests.e2e.switcher_page import chord                                    # the switch's chord on the page
from tests.e2e.test_accent_count import MIDDLE, count, point                 # the accent counted; the pointer
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW, FILE = "00000002", "Makefile"                                           # C1's proven way to a file beside
AWAY_AT = (720, 450)                                                         # the pointer away: the terminal's middle
AWAY = ["bar-mark", "open-row-marker", "row-dot", "row-marker", "strip-mark"]  # the names with the pointer away,
                                                                             # read once on BASE (b6a30ca), sorted
BOXES = {"handle-file": [938, 40, 16, 824], "filepane": [954, 40, 462, 824]}  # [left, top, width, height] at rest,
                                                                             # read on BASE: the handle 16 px wide
HANDLE = "document.getElementById('handle-file')"                            # the file's handle
WIDTH = "Math.round(document.getElementById('filepane').getBoundingClientRect().width)"  # the file's width as drawn
RECT = "(id => (r => [r.left, r.top, r.width, r.height])(document.getElementById(id).getBoundingClientRect()))"
AT = """((x, y) => { const e = document.elementFromPoint(x, y);
  return e ? (e.id || e.tagName.toLowerCase() + '.' + [...e.classList].join('.')) : null; })"""  # what a point is on
NARROW = 1200                                                                # a window that leaves the pane less than the box
IN_SWITCHER = "((x, y) => (e => !!e && !!e.closest('.switcher'))(document.elementFromPoint(x, y)))"  # the box's
EDGE = """(() => { const probe = document.createElement('i'), s = getComputedStyle(document.getElementById('filepane'));
  const tone = (v) => { probe.style.color = `var(--${v})`; document.body.append(probe);
    const c = getComputedStyle(probe).color; probe.remove(); return c; };
  const accent = tone('accent'), line = tone('line'), name = (c) => c === accent ? 'accent' : c === line ? 'line' : c;
  return ['Top', 'Right', 'Bottom', 'Left'].map((side) => parseFloat(s[`border${side}Width`]) ? name(s[`border${side}Color`]) : 'none'); })()"""
UNDER = "['#tabs', '#filepane .file-head'].map((s) => document.querySelector(s).getBoundingClientRect().bottom)"  # the two heads' lines
CONTENT = """(() => { const p = document.getElementById('filepane').getBoundingClientRect().left;
  const head = document.querySelector('#filepane .file-head').firstElementChild.getBoundingClientRect().left;
  const line = document.querySelector('#filepane .dline'), w = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
  let t = w.nextNode(); while (t && !t.textContent.trim()) t = w.nextNode();
  const i = t.textContent.search(/\\S/), r = document.createRange(); r.setStart(t, i); r.setEnd(t, i + 1);
  return [head - p, line.getBoundingClientRect().left - p, r.getBoundingClientRect().left - p]; })()"""


async def hold(page, x: float, y: float, dx: float, read=None):
    """Press at (x, y), move by `dx` in five steps, call `read()` while the button is still held, release there:
    real pointer events (`Input.dispatchMouseEvent`). What `read` gave (None without one)."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # over it
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left",
                                                 "buttons": 1, "clickCount": 1})  # pressed
    for step in range(1, 6):                                                 # five moves
        await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + dx * step / 5, "y": y,
                                                     "button": "left", "buttons": 1})  # held
    value = await read() if read else None                                   # read before the release
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x + dx, "y": y, "button": "left",
                                                 "buttons": 0, "clickCount": 1})  # released
    return value                                                             # what was read while held


async def lit(page) -> list:
    """The accent's names and the file's four borders (top, right, bottom, left) by tone, now."""
    return [await count(page), await page.eval(EDGE)]                        # read together


async def edge_points(page) -> list:
    """What lies at the file's left edge + 0.5 and + 4, at its middle height."""
    left, top, _width, height = await page.eval(f"{RECT}('filepane')")      # the file as drawn now
    return [await page.eval(f"{AT}({left + dx}, {top + height / 2})") for dx in (0.5, 4)]  # each point


async def opened(person) -> None:
    """Reduced motion, the manager, the row selected, `Makefile` open beside it, the keys in the list, the pointer
    away."""
    page = person.page                                                       # page 1
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    await unfolded(person, ROW)                                              # the manager, the row clicked
    answer = await command(page, "open-file", {"path": FILE})                # the file beside the session
    assert answer["ok"], answer                                              # answered ok (C1)
    await until(page, "!document.getElementById('filepane').hidden && !document.getElementById('handle-file').hidden"
                      " && document.querySelectorAll('#filepane .dline').length > 0")  # both shown, its lines drawn
    await page.eval(TO_LIST); await until(page, f"{IN}('#sessions')")        # the keys in the list
    await move(page, *AWAY_AT); await frames(page)                           # the pointer away, drawn


async def rest_and_hover(person, seen: dict) -> None:
    """E1, E6's boxes and E3's content: at rest, then the pointer on the handle's middle."""
    page = person.page                                                       # page 1
    seen["away"], seen["edge-away"] = await lit(page)                        # at rest
    seen["boxes"] = {i: await page.eval(f"{RECT}({i!r})") for i in ("handle-file", "filepane")}  # as drawn
    seen["content"] = await page.eval(CONTENT)                               # the head's and the body's first things
    seen["under"] = await page.eval(UNDER)                                   # how high the two heads' lines stand
    await point(person, HANDLE); seen["hover"], seen["edge-hover"] = await lit(page)  # on the handle
    await person.shot("file-edge-hover")                                     # for a person to judge


async def drag_middle(person, seen: dict) -> None:
    """E2: pressed in the handle's middle, moved 40 px left, read while held; released and away."""
    page = person.page                                                       # page 1
    x, y = await page.eval(f"{MIDDLE}({HANDLE})")                            # the handle's middle
    before = await page.eval(WIDTH)                                          # the file's width
    seen["held"] = await hold(page, x, y, -40, lambda: lit(page))            # read while held
    await move(page, *AWAY_AT)                                               # away
    seen["released"] = await count(page)                                     # what is lit now
    seen["drag-wider"] = await page.eval(WIDTH) - before                     # by the move


async def zone(person, seen: dict) -> None:
    """E3: the pointer on the border, at + 4 and at + 8; a press at + 2 moved 40 px left."""
    page = person.page                                                       # page 1
    left, top, _width, height = await page.eval(f"{RECT}('filepane')")      # the file as drawn now
    y = top + height / 2                                                     # its middle height
    for dx in (0.5, 4, 8):                                                   # on the line, inside, past the zone
        await move(page, left + dx, y)                                       # the pointer there
        seen[f"at+{dx}"] = [await page.eval(f"{AT}({left + dx}, {y})"), (await lit(page))[1][3]]  # on what; left
        if dx == 0.5:                                                        # the pointer on the line itself
            await person.shot("file-edge-on-line")                           # for a person to judge
    await move(page, *AWAY_AT)                                               # away
    before = await page.eval(WIDTH)                                          # the file's width
    await hold(page, left + 2, y, -40)                                       # pressed on the zone, moved, released
    await asyncio.sleep(0.3)                                                 # drawn
    seen["zone-wider"] = await page.eval(WIDTH) - before                     # by the move
    await move(page, *AWAY_AT)                                               # away


async def switcher_over(person, seen: dict) -> None:
    """E4: the switcher opened by its chord from the terminal; what lies at the zone under its box."""
    page = person.page                                                       # page 1
    wide, high = await page.eval("[innerWidth, innerHeight]")
    await page.viewport(NARROW, high); await frames(page)                    # the pane narrower than the box
    left = (await page.eval(f"{RECT}('filepane')"))[0]                       # the file's left edge now
    await page.eval(TO_TERM); await until(page, f"{IN}('#term')")            # the keys in the terminal
    await chord(page); await until(page, f"{IN}('.switcher')")               # the box holds them
    bx, by, bw, bh = await page.eval("(r => [r.left, r.top, r.width, r.height])"
                                     "(document.querySelector('.switcher').getBoundingClientRect())")  # its box
    y = by + bh / 2                                                          # its middle height
    seen["switcher-box"] = [bx, bx + bw, left]                               # its two edges, the file's left
    seen["switcher"] = [bx < left and left + 6 < bx + bw] + [
        await page.eval(f"{IN_SWITCHER}({left + dx}, {y})") for dx in (0.5, 4)]  # over the zone; found there
    await person.key("Escape"); await until(page, f"{IN}('#term')")         # closed, the keys back
    await page.viewport(wide, high); await frames(page)                      # as it was
    await page.eval(TO_LIST); await until(page, f"{IN}('#sessions')")        # the keys in the list


async def no_handle(person, seen: dict) -> None:
    """E6: the file alone, then the file a fold put away peeked at the right edge: what lies at its left edge."""
    page = person.page                                                       # page 1
    await click(person, "#filepane .file-alone")                             # the file alone
    await until(page, "getComputedStyle(document.getElementById('pane')).display === 'none'")  # in the centre's place
    seen["alone"] = await edge_points(page)                                  # at its left edge
    seen["edge-alone"] = await page.eval(EDGE)                               # its lines there
    await click(person, "#filepane .file-alone")                             # the session back
    await until(page, "getComputedStyle(document.getElementById('pane')).display !== 'none' && "
                      "!document.getElementById('handle-file').hidden")      # beside it again
    await command(page, "fold")                                              # the file put away
    await until(page, "window.__ade.state().view.file === null && document.getElementById('filepane').hidden")
    await move(page, *AWAY_AT); await move(page, 1439, 450)                  # rest at the right edge
    await peeked(page, "right"); await settled(page, "right")                # shown, its slide ended
    seen["peek"] = await edge_points(page)                                   # at its left edge
    seen["edge-peek"] = await page.eval(EDGE)                                # its lines there
    await person.shot("file-edge-peek")                                      # for a person to judge


async def checks(person, _app) -> dict:
    """E1-E6, on one page, in the order a person meets them."""
    seen = {}                                                                # what was found
    await opened(person)                                                     # the file beside the session
    await rest_and_hover(person, seen)                                       # E1, the boxes, the content
    await drag_middle(person, seen)                                          # E2
    await zone(person, seen)                                                 # E3
    await switcher_over(person, seen)                                        # E4
    await no_handle(person, seen)                                            # E5
    return seen                                                              # for the verdicts


def verdicts(seen: dict) -> dict:
    """Each check by name: True when it holds."""
    lit_names = sorted([*AWAY, "file-edge"])                                 # away, plus the file's edge
    left_only, at_rest = ["none"] * 3 + ["accent"], ["none"] * 3 + ["line"]  # top, right, bottom, left
    return {
        # Catches: the file's handle lighting nothing under the pointer, or lighting more than the file's edge.
        "lit-on-handle": seen["hover"] == lit_names,
        # Catches: a box all round the file, or a side other than the left lit.
        "left-border-only": seen["edge-hover"] == left_only,
        # Catches: the edge going out while the handle is dragged.
        "lit-while-dragged": seen["held"] == [lit_names, left_only],
        # Catches: a pointer resting on the lit line itself being off the handle (the line would go out under it).
        "zone-on-line": seen["at+0.5"] == ["handle-file", "accent"],
        "zone-inside": seen["at+4"] == ["handle-file", "accent"],
        # Catches: a press on the line or just inside it doing nothing.
        "zone-press-drags": seen["zone-wider"] == 40,
        # Catches: something new lit at rest, or BASE's names changed.
        "away-as-base": seen["away"] == AWAY and seen["edge-away"] == at_rest,
        # Catches: the two lines under the heads a pixel apart, as with a line over the file's head.
        "heads-in-line": seen["under"][0] == seen["under"][1],
        # Catches: the edge staying lit after the drag, or a drag that no longer widens the file.
        "released-gone": seen["released"] == AWAY and seen["drag-wider"] == 40,
        # Catches: the zone reaching over the file's content (a press meant for the file grabs the handle).
        "zone-past": seen["at+8"][0] != "handle-file" and seen["at+8"][1] == "line",
        "content-clear": min(seen["content"]) >= 6,
        # Catches: the zone covering the switcher (a stacking above the menus' layer).
        "switcher-above": seen["switcher"] == [True, True, True],
        # Catches: the handle's own box grown by the zone, or the file moved.
        "boxes-as-base": seen["boxes"] == BOXES,
        # Catches: a zone drawn without its handle (the file alone, a peek).
        "no-handle-alone": "handle-file" not in seen["alone"],
        "no-handle-peek": "handle-file" not in seen["peek"],
        # Catches: a second line beside the bar's own with the file in the centre's place; a peek with no edge.
        "no-line-alone": seen["edge-alone"] == ["none"] * 4, "line-peek": seen["edge-peek"] == at_rest,
    }


def test_the_file_handle_lights_the_file_edge_as_the_bar_handle_its_line(tmp_path, request):
    """E1-E6."""
    seen = run_pair(tmp_path, request, ("files",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    judged = verdicts(seen)                                                  # each check
    print(f"verdicts: {json.dumps(judged)}")                                 # every verdict
    wrong = [name for name, ok in judged.items() if not ok]                  # the checks that do not hold
    assert wrong == [], f"do not hold: {wrong}"                              # each by name
