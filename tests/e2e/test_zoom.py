"""Zoom («everything scales»), on the fake app with the scene `whole` in headless Chrome at
1440×900: the fixed boxes are their 100 % size times the factor, a share of the window is not (the bar's 32 %), the app
fills the window under the top bar (36 px times the factor); the terminal's grid follows, and a double click selects the word under the pointer (the check that
refused the CSS `zoom` property); a width dragged at 150 % is kept in the 100 % scale. Ctrl +, =, -, 0 act once per
press wherever the focus is (the terminal, the bar, each panel) and the session receives nothing; the help panel names
the kept chords; the settings row steps; a reload keeps the zoom. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_zoom.py [--shots DIR]
"""
import asyncio                                                               # a pause for the refit

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager; a head press
from tests.e2e.sign_sizes import BAR                                         # how large a sign is, by its place
from tests.e2e.test_layout import drag                                       # real pointer events on a handle
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the guide's row
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
ZOOM = "window.__ade.state().settings.values.zoom"                          # the setting as pushed
TYPED = "window.__ade.screen().replace(/\\s+/g, '')"                         # the screen's characters (the grid reflows)
BOXES = """(() => { const r = (s) => { const b = document.querySelector(s).getBoundingClientRect(); return [b.width, b.height]; };
  const a = document.getElementById('app').getBoundingClientRect(), e = document.scrollingElement;
  const t = document.querySelector('#term').getBoundingClientRect(), x = document.querySelector('#term .xterm-screen').getBoundingClientRect();
  return {row: r('#sessions .row.selected')[1], label: r('#sessions .label')[1], ctl: r('#controls .help-ctl'), tabs: r('#tabs')[1],
          icon: r('#controls .help-ctl .icon'), bar: r('#bar')[0], fills: [a.left, a.top, a.width, a.height, e.scrollWidth, e.scrollHeight],
          grid: window.__ade.size(), inside: x.left >= t.left - 1 && x.top >= t.top - 1 && x.right <= t.right + 1 && x.bottom <= t.bottom + 1};
})()"""                                                                      # the fixed boxes, the window, the terminal
WORD = """(() => { const s = document.querySelector('#term .xterm-screen').getBoundingClientRect(), g = window.__ade.size();
  const w = s.width / g.cols, h = s.height / g.rows, lines = window.__ade.screen().split('\\n');
  const row = lines.findIndex((l) => l.includes('alpha beta gamma')), col = row < 0 ? -1 : lines[row].indexOf('gamma');
  return {row, col, box: [s.left + col * w, s.top + row * h, 5 * w], at: [s.left + (col + 2.5) * w, s.top + (row + 0.5) * h]};
})()"""                                                                      # where «gamma» is drawn
SELECTION = ("(s => { if (!s) return []; const c = s.cell, g = window.__ade.size(), out = [];"
             " for (let y = s.start.y; y <= s.end.y; y++) { const x0 = y === s.start.y ? s.start.x : 0;"
             " const x1 = y === s.end.y ? s.end.x : g.cols; if (x1 > x0) out.push([c.x + x0 * c.w, c.y + y * c.h, (x1 - x0) * c.w]); }"
             " return out; })(window.__ade.selection())")                    # the selection's boxes, one a row, from
                                                                             # the widget's own selection (the GPU
                                                                             # draws it on its canvas)


async def zoomed(page, percent: int) -> dict:
    """Zoom to `percent` and measure once the terminal refitted."""
    await page.eval(COMMAND.format("zoom", f"{{percent: {percent}}}"))      # the command a row or a key sends
    await until(page, f"{ZOOM} === {percent}")                               # pushed
    await asyncio.sleep(0.8)                                                 # the sheets apply, the widget refits
    return await page.eval(BOXES)                                            # as drawn


async def double_click(page, x: float, y: float) -> None:
    """A double click at (x, y), as the DevTools protocol sends one."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # the pointer there
    for count in (1, 2):                                                     # two clicks, counted
        for kind in ("mousePressed", "mouseReleased"):                       # each a press and a release
            await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left",
                                                         "clickCount": count})
    await asyncio.sleep(0.5)                                                 # the selection is drawn


async def sizes_checks(person, app) -> dict:
    """100 %, 150 % and 80 %: the boxes, the bar, the file pane, the window, the grid; the pointer; a drag."""
    seen, page = {}, person.page                                             # what was found; the page
    await unfolded(person, GUIDE)                                            # the wings, the guide attached
    seen["100"] = await zoomed(page, 100)                                    # the reference
    await page.eval(COMMAND.format("open-file", '{path: "guide/build.py"}'))  # a file beside the centre
    seen["file-100"] = await until(page, "(e => e.offsetWidth > 0 && e.getBoundingClientRect().width)(document.getElementById('filepane'))")
    await zoomed(page, 80)                                                   # smaller
    seen["file-80"] = await page.eval("document.getElementById('filepane').getBoundingClientRect().width")
    await page.eval(COMMAND.format("close-file", "{}"))                      # the centre alone again
    await until(page, "document.getElementById('filepane').hidden")          # closed
    seen["80"] = await zoomed(page, 80)                                      # measured as 100 % was: no file
    seen["150"] = await zoomed(page, 150)                                    # larger
    await person.shot("zoom-150")
    await click(person, "#term")                                             # the focus in the terminal
    await person.type("alpha beta gamma")                                    # echoed by the fake terminal
    word = await until(page, f"(w => w.row >= 0 && w)({WORD})")              # where the word is drawn
    await double_click(page, *word["at"])                                    # a double click on «gamma»
    seen["word"], seen["selection"] = word["box"], await page.eval(SELECTION)  # the word; what the widget selected
    await drag(page, "handle-bar", -60)                                      # the bar dragged left at 150 %
    kept = await until(page, "window.__ade.state().view.widths.bar")        # the width kept
    await zoomed(page, 100)                                                  # back to 100 %
    seen["dragged"] = [kept, await page.eval("Math.round(document.getElementById('bar').getBoundingClientRect().width)")]
    return seen                                                              # for the assertions


def close(a: float, b: float) -> bool:
    """Within one pixel."""
    return abs(a - b) <= 1                                                   # rounding of the layout


def test_everything_scales_and_the_pointer_is_right(tmp_path, request):
    """The fixed boxes, the bar's share, the file pane, the window, the grid, the pointer, a width kept."""
    seen = run_pair(tmp_path, request, ("whole",), sizes_checks)             # one run
    base = seen["100"]                                                       # at 100 %
    assert base["row"] == 55 and base["ctl"] == [24, 24] and base["tabs"] == 40 and base["icon"] == [BAR, BAR]
    for factor, key in ((1.5, "150"), (0.8, "80")):                          # each zoom
        z = seen[key]                                                        # as drawn
        # Catches: a box that keeps its 100 % size (it would overlap or be cut when the text grows).
        for name in ("row", "label", "tabs"):                                # heights
            assert close(z[name], base[name] * factor), (key, name, z[name])
        for name in ("ctl", "icon"):                                         # squares
            assert all(close(a, b * factor) for a, b in zip(z[name], base[name])), (key, name, z[name])
        under = 36 * factor                                                  # the top bar at this zoom
        assert all(close(a, b) for a, b in zip(z["fills"], [0, under, 1440, 900 - under, 1440, 900])), (key, z["fills"])
                                                                             # the window under the bar, no scroll
        assert z["inside"] is True, key                                      # the terminal's screen inside its box
    assert round(seen["150"]["bar"]) == 461 and round(seen["80"]["bar"]) == 288  # clamp(360, 460.8, 540); (192, 460.8, 288)
    assert close(seen["file-80"], seen["file-100"] * 0.8), (seen["file-100"], seen["file-80"])  # 462 → 369.6
    grid = [seen[k]["grid"]["cols"] for k in ("80", "100", "150")]           # the grid follows the font
    assert grid[0] > grid[1] > grid[2], grid
    # Catches the CSS `zoom` property's defect: a double click selects the rest of the line, not the word.
    left, top, width = seen["word"]                                          # where «gamma» is drawn
    assert len(seen["selection"]) == 1 and all(close(a, b) for a, b in zip(seen["selection"][0], [left, top, width]))
    assert seen["dragged"] == [267, 267]                                     # 461 − 60 = 401 drawn at 150 % → 267


async def press(person, chords: "list[tuple[str, int]]") -> list:
    """Press each chord (key, the zoom it must reach) and read the zoom once it moved and settled."""
    page, out = person.page, []                                              # the page; what was read
    for key, want in chords:                                                 # one press each
        await person.key(key, CTRL)                                          # Ctrl and the key
        await until(page, f"{ZOOM} === {want}")                              # one step
        await asyncio.sleep(0.3)                                             # a second send would land by now
        out.append(await page.eval(ZOOM))                                    # still one step
    return out                                                               # the values read


async def keys_checks(person, app) -> dict:
    """The four chords in the terminal, the bar and each panel; the help's sentence; the row; a reload."""
    seen, page = {}, person.page                                             # what was found; the page
    steps = [("+", 110), ("=", 120), ("-", 110), ("0", 100)]                 # 100 → 110 → 120 → 110, then 100
    await unfolded(person, GUIDE)                                            # the wings, the guide attached
    await click(person, "#term")                                             # the focus in the terminal
    before = await page.eval(TYPED)                                          # the fake terminal echoes
    seen["terminal"] = await press(person, steps)                            # in the terminal
    await asyncio.sleep(0.5)                                                 # an echo would be drawn
    seen["echo"] = [before, await page.eval(TYPED)]                          # the session received nothing
    await page.eval("document.getElementById('sessions').focus()")           # the bar
    seen["bar"] = await press(person, steps)                                 # in the bar
    for name, opener in (("new", lambda: press_head(person, ".plus")),     # two panels by a click: the head's `+`,
                         ("settings", lambda: click(person, ".tb-settings"))):  # then the settings control
        await opener()                                                       # opened, its box focused
        await until(page, "!document.getElementById('panel').hidden")
        seen[name] = await press(person, steps)                              # in the panel
        await person.key("Escape")                                           # closed
        await until(page, "document.getElementById('panel').hidden")
    await page.eval("document.getElementById('sessions').focus()")           # the bar
    await person.type("?")                                                   # the help panel
    await until(page, "!document.getElementById('panel').hidden")
    seen["help"] = await press(person, steps)                                # in the help panel
    seen["sentence"] = await until(page, "document.querySelector('.help-terminal').innerText")
    await person.key("Escape")                                               # closed
    await click(person, ".tb-settings")                                    # the settings panel: the row
    await until(page, "document.querySelectorAll('.settings-themes .settings-row').length === 4 && "
                      "document.querySelectorAll('.settings-fonts .settings-row').length > 0")  # filled: the row stays
    for want in (110, 120, 130):                                             # `+` three times
        await click(person, ".settings-line .settings-step[aria-label='Zoom in']")
        await until(page, f"{ZOOM} === {want}")                              # drawn before the next click
        await asyncio.sleep(0.4)                                             # the row moved with the scale
    seen["row"] = await until(page, f"{ZOOM} === 130 && document.querySelector('.settings-zoom').innerText")
    again = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a reload
    assert await person.wait_ready(page=again)                               # booted
    seen["reload"] = await until(again, "getComputedStyle(document.documentElement).getPropertyValue('--zoom').trim()")
    await person.chrome.close_page(again)                                    # gone
    await click(person, ".settings-line .settings-step[aria-label='Zoom out']")  # `−` once
    seen["minus"] = await until(page, f"{ZOOM} === 120 && {ZOOM}")
    return seen                                                              # for the assertions


def test_the_zoom_keys_act_wherever_the_focus_is(tmp_path, request):
    """Ctrl +, =, -, 0 in the terminal, the bar and the three panels; the help's sentence; the row; a reload."""
    seen = run_pair(tmp_path, request, ("whole",), keys_checks)              # one run
    # Catches: a chord taken by the terminal or a panel (no zoom there), a command sent twice, or bytes sent.
    for place in ("terminal", "bar", "new", "settings", "help"):             # wherever the focus is
        assert seen[place] == [110, 120, 110, 100], (place, seen[place])     # one step per press, exactly
    assert seen["echo"][0] == seen["echo"][1]                                # nothing reached the session (a guard)
    for chord in ("ctrl++", "ctrl+=", "ctrl+-", "ctrl+0", "ctrl+q"):         # the chords the page keeps
        assert chord in seen["sentence"], (chord, seen["sentence"])
    assert seen["row"] == "130 %" and seen["reload"] == "1.3" and seen["minus"] == 120  # the row; kept; −
