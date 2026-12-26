"""The terminal drawn with the GPU (the person's choice,
on a measure: xterm's WebGL addon 0.19.0, with xterm's own renderer as the fallback), on the fake app with the
scene `whole`, the guide's row attached, in headless Chrome at 1440×900. `window.__ade.screen()` reads the buffer,
which is the same under any renderer, so these checks read the drawing: the elements each renderer makes, and pixels
of `#term` captured by the browser (`Page.captureScreenshot`: the WebGL canvas keeps no drawing buffer to read back).
1. the widget draws on its WebGL canvas (`.xterm-screen canvas:not(.xterm-link-layer)`) and `.xterm-rows` holds no
   line, xterm's scroll area at the screen's height; the capture shows the palette's ground on a blank cell and the
   text's pixels on a cell the screen fills;
2. a recolour gives the blank cell the new palette's ground; a new size refits the grid inside its box, still drawn;
3. a context lost (`WEBGL_lose_context.loseContext()` on that canvas; xterm reports it 3 s later): xterm's own
   renderer draws the screen's lines, inside `#term`, with the columns it fits there (the GPU's grid refitted);
4. a page given no WebGL2 (`getContext('webgl2')` answers null from its first script on): xterm's own renderer from
   the start, inside its box.
Checks 1 (xterm's DOM rows, no canvas) and 3 (no canvas to lose) catch a missing GPU; 2 and 4 are guards. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_gpu.py [--shots DIR]
"""
import asyncio                                                               # pauses
import base64                                                                # the capture, back into the page
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the guide's row
TYPED = "alpha beta gamma delta epsilon"                                     # echoed by the fake terminal
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
GL = "#term .xterm-screen canvas:not(.xterm-link-layer)"                     # the WebGL canvas (the link layer is 2D)
DRAWN = f"""(() => {{ const rows = document.querySelector('#term .xterm-rows'), t = document.getElementById('term');
  const s = document.querySelector('#term .xterm-screen').getBoundingClientRect(), b = t.getBoundingClientRect();
  const g = window.__ade.size(), cw = s.width / g.cols, avail = parseFloat(getComputedStyle(t).width);
  const bar = document.querySelector('#term .scrollbar.vertical'), scroll = bar ? bar.getBoundingClientRect().height : s.height;
  return {{gl: !!document.querySelector({json.dumps(GL)}), lines: rows ? rows.children.length : 0, scroll: Math.abs(scroll - s.height),
    text: rows ? rows.innerText : '', cols: g.cols, rows: g.rows, fits: Math.floor(avail / cw + 1e-6),
    inside: s.left >= b.left - 1 && s.top >= b.top - 1 && s.right <= b.right + 1 && s.bottom <= b.bottom + 1}}; }})()"""
CELLS = """(() => { const lines = window.__ade.screen().split('\\n'), c = window.__ade.cell(), g = window.__ade.size();
  const row = lines.findIndex((l) => l.trim().length > 4), col = row < 0 ? -1 : lines[row].search(/\\S/);
  const blank = row < 0 ? null : [g.cols - 2, row], bg = window.__ade.state().settings.ansi.background;
  return {text: [col, row], blank, cell: c, bg, line: row < 0 ? '' : lines[row].trim()}; })()"""  # a filled and a blank cell
PIXELS = """(async (png, box, cells) => { const img = new Image(); img.src = 'data:image/png;base64,' + png;
  await img.decode(); const cv = new OffscreenCanvas(img.width, img.height), cx = cv.getContext('2d');
  cx.drawImage(img, 0, 0); const at = (x, y) => [...cx.getImageData(Math.round(x - box.x), Math.round(y - box.y), 1, 1).data].slice(0, 3);
  const c = cells.cell, mid = ([col, row]) => [c.x + (col + 0.5) * c.w, c.y + (row + 0.5) * c.h];
  const hex = cells.bg.replace('#', ''), bg = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
  let far = 0; for (let dx = 0; dx < c.w * 4; dx += 1) for (let dy = 1; dy < c.h - 1; dy += 1) {
    const p = at(c.x + cells.text[0] * c.w + dx, c.y + cells.text[1] * c.h + dy);
    far = Math.max(far, Math.max(...p.map((v, i) => Math.abs(v - bg[i])))); }
  return {blank: at(...mid(cells.blank)), bg, far}; })"""                  # the blank cell's pixel; the text's distance


async def capture(page) -> dict:
    """`#term` as the browser draws it: the blank cell's pixel, the palette's ground, how far the text is from it."""
    cells = await page.eval(CELLS)                                           # where to look
    box = await page.eval("(r => ({x: r.left, y: r.top, width: r.width, height: r.height}))"
                          "(document.getElementById('term').getBoundingClientRect())")
    await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")  # drawn
    shot = await page.send("Page.captureScreenshot", {"format": "png", "clip": {**box, "scale": 1}}, timeout=60)
    png = shot["data"] if isinstance(shot["data"], str) else base64.b64encode(shot["data"]).decode()
    return {**await page.eval(f"{PIXELS}({json.dumps(png)}, {json.dumps(box)}, {json.dumps(cells)})"), "line": cells["line"]}


def near(a: list, b: list, tolerance: int = 8) -> bool:
    """Two colours within `tolerance` on every channel."""
    return all(abs(x - y) <= tolerance for x, y in zip(a, b))                # a canvas may round a channel


async def gpu_checks(person) -> dict:
    """1 and 2: drawn by the GPU, its pixels; a recolour; a new size."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the guide attached
    await person.front()                                                     # in front: frames run
    await click(person, "#term")                                             # the focus in the terminal
    await person.type(TYPED)                                                 # text on its screen
    await until(page, f"window.__ade.screen().includes({json.dumps(TYPED)})", 15)
    seen["drawn"] = await page.eval(DRAWN)                                   # the renderer's elements
    seen["pixels"] = await capture(page)                                     # its drawing
    await person.shot("gpu-01-drawn")
    ground = (await page.eval("window.__ade.state().settings.ansi.background"))  # the palette's ground now
    await page.eval(COMMAND.format("palette", '{name: "dark"}'))             # another palette
    await until(page, f"window.__ade.state().settings.ansi.background !== {json.dumps(ground)}")
    await asyncio.sleep(0.5)                                                 # recoloured, drawn
    seen["recoloured"] = await capture(page)                                 # the new ground
    await page.eval(COMMAND.format("size", "{px: 16}"))                      # a bigger font
    await until(page, "window.__ade.state().settings.values.size === 16")
    await asyncio.sleep(0.8)                                                 # refitted, drawn
    seen["sized"] = await page.eval(DRAWN)                                   # the grid in its box
    seen["sized_pixels"] = await capture(page)                               # still drawn
    await page.eval(COMMAND.format("size", "{px: 13}")); await asyncio.sleep(0.8)  # back
    return seen                                                              # for the assertions


async def lost_checks(person) -> dict:
    """3: the context lost; then 4: a page with no WebGL2."""
    page, seen = person.page, {}                                             # the page; what was found
    seen["before"] = await page.eval(DRAWN)                                  # on the GPU
    seen["lost"] = await page.eval(f"(c => {{ if (!c) return false; c.getContext('webgl2').getExtension("
                                   f"'WEBGL_lose_context').loseContext(); return true; }})(document.querySelector({json.dumps(GL)}))")
    if seen["lost"]:                                                         # xterm reports it 3 s later
        await until(page, f"(d => !d.gl && d.lines > 0)({DRAWN})", 10.0)      # its own renderer back
        await asyncio.sleep(0.5)                                             # refitted
    seen["after"] = await page.eval(DRAWN)                                   # the DOM renderer's grid
    seen["screen"] = await page.eval("window.__ade.screen().split('\\n').filter((l) => l.trim()).slice(0, 3)")
    await person.shot("gpu-02-lost")
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": (
        "(() => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = "
        "function (type, ...rest) { return type === 'webgl2' ? null : g.call(this, type, ...rest); }; })()")})
    await page.send("Page.reload")                                           # a page with no WebGL2
    await until(page, "document.documentElement?.dataset.state === 'ready'", 30)
    await until(page, "window.__ade.size().cols > 0 && !!document.querySelector('#term .xterm-screen')", 15)
    await asyncio.sleep(0.8)                                                 # fitted
    seen["none"] = await page.eval(DRAWN)                                    # xterm's own renderer from the start
    return seen                                                              # for the assertions


def test_the_terminal_draws_with_the_gpu_and_falls_back(tmp_path, request):
    """WebGL draws the screen; recolour and size follow; a lost context or no WebGL2: xterm's own renderer, refitted."""
    async def checks(person, _app):
        seen = await gpu_checks(person)                                      # 1 and 2
        seen.update(await lost_checks(person))                               # 3 and 4
        return seen
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    d, p = seen["drawn"], seen["pixels"]                                     # the GPU's drawing
    # Catches: a widget still drawn by xterm's DOM rows; a GPU canvas left blank.
    assert d["gl"] is True and d["lines"] == 0 and d["inside"] is True, d
    # Catches: xterm's scroll area left at the size of before (the GPU renderer resized once the pane was shown): a
    # slider drawn over the right columns on hover, where the terminal has nothing to scroll (seen 1 load in 6).
    assert d["scroll"] <= 1, d
    assert near(p["blank"], p["bg"]) and p["far"] >= 60, p                  # the ground, and text on it
    # Guards: a recolour reaches the canvas; a new size refits the grid inside its box and still draws.
    r = seen["recoloured"]                                                   # after the palette
    assert r["bg"] != p["bg"] and near(r["blank"], r["bg"]), (p, r)
    s = seen["sized"]                                                        # at 16 px
    assert s["gl"] is True and s["inside"] is True and s["cols"] < d["cols"] and s["cols"] == s["fits"], s
    assert s["scroll"] <= 1, s                                               # the scroll area at the new size
    assert seen["sized_pixels"]["far"] >= 60, seen["sized_pixels"]
    # Catches: no fallback after a lost context, or the GPU's grid kept in wider cells.
    a = seen["after"]                                                        # xterm's own renderer
    assert seen["lost"] is True and a["gl"] is False and a["lines"] == a["rows"] and a["inside"] is True, a
    assert a["cols"] == a["fits"] and all(line in a["text"] for line in seen["screen"]), (a, seen["screen"])
    # Guard: with no WebGL2 at all, xterm's own renderer from the start, fitted to its box.
    n = seen["none"]                                                         # the page with no WebGL2
    assert n["gl"] is False and n["lines"] == n["rows"] and n["inside"] is True and n["cols"] == n["fits"], n
