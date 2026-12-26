"""What the browser checks of the terminal's stream share: the fake app with the scene `terminal_stream` started under a
`TMPDIR` of the test's own (so that the recordings of its stand-ins are read where the app made its folder), Chrome on
its page, how the page draws the start-up banner (the characters of the widget's buffer and the pixels of `#term`
as the browser drew them, whichever renderer drew them), and what the pane does at a resize: counters on the widget
and the socket, the scene's records of the sizes asked and told, and every frame the browser paints meanwhile."""
from __future__ import annotations

import asyncio                                                               # the browser and the app's process
import base64                                                                # the capture, back into the page
import json                                                                  # values written into page scripts
import os                                                                    # the app's environment
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # folders

import aiohttp                                                               # a second DevTools client

from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.fakes.scenes.terminal_stream import BANNER_GROUND, BANNER_ROWS    # the banner as the buffer must hold it

REPO = Path(__file__).resolve().parents[2]                                   # the worktree's root
ORANGE = (215, 119, 87)                                                      # the banner's colour, as Claude Code writes it
# each glyph's four quarters, upper left, upper right, lower left, lower right: 1 where the glyph is drawn
QUARTERS = {" ": "0000", "▐": "0101", "▛": "1110", "█": "1111", "▜": "1101", "▝": "0100",
            "▀": "1100"}
# the four quarters' middles of a cell, as fractions of its width and height
POINTS = ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75))
SAMPLE = """(async (png, box, asks) => { const img = new Image(); img.src = 'data:image/png;base64,' + png;
  await img.decode(); const cv = new OffscreenCanvas(img.width, img.height), cx = cv.getContext('2d');
  cx.drawImage(img, 0, 0); const c = window.__ade.cell();
  const at = (x, y) => [...cx.getImageData(Math.round(x - box.x), Math.round(y - box.y), 1, 1).data].slice(0, 3);
  const ink = (col, row, ground) => { let far = 0; for (let dx = 1; dx < c.w - 1; dx += 1) for (let dy = 1; dy < c.h - 1; dy += 1) {
    const p = at(c.x + col * c.w + dx, c.y + row * c.h + dy); far = Math.max(far, Math.max(...p.map((v, i) => Math.abs(v - ground[i])))); }
    return far; };
  return { points: asks.points.map(([col, row, fx, fy]) => at(c.x + (col + fx) * c.w, c.y + (row + fy) * c.h)),
           ink: asks.ink.map(([col, row]) => ink(col, row, asks.ground)) }; })"""  # pixels of a capture, by cell
GROUND = "(h => [0, 2, 4].map((i) => parseInt(h.replace('#', '').slice(i, i + 2), 16)))(window.__ade.state().settings.ansi.background)"
RENDERER = "!!document.querySelector('#term .xterm-screen canvas:not(.xterm-link-layer)')"  # the GPU's canvas is there


async def stream_app(tmp: Path) -> "tuple[asyncio.subprocess.Process, str]":
    """Start the fake app with the scene, its temporary folders under `tmp`; the process and its address."""
    tmp.mkdir(parents=True, exist_ok=True)                                   # the app's `TMPDIR`
    env = {**os.environ, "TMPDIR": str(tmp)}                                 # its folder made there
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", "--scene", "terminal_stream",
                                               cwd=str(REPO), env=env, stdout=asyncio.subprocess.PIPE)
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


def recordings(tmp: Path) -> "dict[str, bytes]":
    """Every stand-in's recording in the app's folder under `tmp`, by file name."""
    return {p.name: p.read_bytes() for p in sorted(tmp.glob("ade-fake-app-*/*.bin"))}  # launches and attaches


def run_stream(tmp_path, request, checks) -> dict:
    """Start the fake app with the scene, open Chrome on it, run `checks(person, tmp)`; what it saw. Both end after."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land
    tmp = tmp_path / "app-tmp"                                               # the app's `TMPDIR`

    async def body():
        app, url = await stream_app(tmp)                                     # the scene's fakes
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person, tmp)                                 # the checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    return asyncio.run(body())                                               # one run


async def capture(page) -> "tuple[str, dict]":
    """`#term` as the browser draws it, as a PNG in base64, and its box."""
    box = await page.eval("(r => ({x: r.left, y: r.top, width: r.width, height: r.height}))"
                          "(document.getElementById('term').getBoundingClientRect())")
    await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")  # drawn
    shot = await page.send("Page.captureScreenshot", {"format": "png", "clip": {**box, "scale": 1}}, timeout=60)
    png = shot["data"] if isinstance(shot["data"], str) else base64.b64encode(shot["data"]).decode()
    return png, box                                                          # read back in the page


def near(a, b, tolerance: int = 48) -> bool:
    """Two colours within `tolerance` on every channel."""
    return all(abs(x - y) <= tolerance for x, y in zip(a, b))                # a rasteriser rounds; a ground is close


async def banner_drawn(page, ink_cells: "list[tuple[int, int]]") -> dict:
    """The banner as drawn: for each of its cells, the quarters in the banner's colour («1») or not («0»), the
    ground of the quarters left unpainted, the GPU's canvas or not; and, for each cell of `ink_cells`, how far its
    most distant pixel is from the palette's ground (a blank cell beside a glyph: ink there is a glyph overflowing)."""
    ground = await page.eval(GROUND)                                         # the palette's ground
    cells = [(c, r) for r, row in enumerate(BANNER_ROWS) for c in range(len(row))]  # every banner cell
    asks = {"points": [[c, r, fx, fy] for c, r in cells for fx, fy in POINTS], "ink": ink_cells, "ground": ground}
    png, box = await capture(page)                                           # the browser's drawing
    seen = await page.eval(f"{SAMPLE}({json.dumps(png)}, {json.dumps(box)}, {json.dumps(asks)})")
    drawn, grounds = [], []                                                  # per row: the quarters; wrong grounds
    for i, (c, r) in enumerate(cells):                                       # each cell, four points each
        pts = seen["points"][4 * i:4 * i + 4]                                # its quarters
        if c == 0:                                                           # a new row
            drawn.append([])                                                 # its cells
        drawn[r].append("".join("1" if near(p, ORANGE) else "0" for p in pts))  # painted or not
        want = (0, 0, 0) if BANNER_GROUND[r][c] == "b" else ground           # the black, or the palette's ground
        grounds += [[c, r, p] for p in pts if not near(p, ORANGE) and not near(p, want)]  # neither colour
    return {"quarters": drawn, "grounds": grounds, "ink": seen["ink"], "gpu": await page.eval(RENDERER)}


def expected_quarters() -> "list[list[str]]":
    """The quarters each banner cell must show, written out from the glyphs' shapes."""
    return [[QUARTERS[ch] for ch in row] for row in BANNER_ROWS]             # by the table above


# counters set on the pane's widget (`window.__ade.widget()`) and the page's socket, read as `window.__counts`: the
# widget's resets, its new grids, the size reports the page sends, the renderer's clears and draws, and the frames
# that began with the renderer cleared or resized and not drawn since (the frame before them was painted blank)
COUNTERS = """(() => { const term = window.__ade.widget(), rs = term._core._renderService;
  const c = window.__counts = {resets: 0, grids: [], reports: [], clears: 0, renders: 0, blank: 0};
  let bare = false;
  const wrap = (o, name, before) => { const f = o[name].bind(o); o[name] = (...a) => { before(); return f(...a); }; };
  wrap(term, 'reset', () => { c.resets += 1; });
  wrap(rs, 'clear', () => { c.clears += 1; bare = true; });
  wrap(rs, 'handleResize', () => { bare = true; });
  wrap(rs, '_renderRows', () => { c.renders += 1; bare = false; });
  term.onResize((g) => c.grids.push([g.cols, g.rows]));
  const send = WebSocket.prototype.send;
  WebSocket.prototype.send = function (d) {
    if (typeof d === 'string' && d.includes('"resize"')) { const m = JSON.parse(d); c.reports.push([m.cols, m.rows]); }
    return send.call(this, d); };
  const tick = () => { if (bare) c.blank += 1; requestAnimationFrame(tick); };
  requestAnimationFrame(tick); return 1; })()"""
COUNTS = "JSON.parse(JSON.stringify(window.__counts))"                       # read, as plain values
ZERO = ("(c => { c.resets = 0; c.grids = []; c.reports = []; c.clears = 0; c.renders = 0; c.blank = 0; return 1; })"
        "(window.__counts)")                                                 # counted again from here
# how much of `#term` a browser frame shows drawn: sampled pixels far from the frame's own ground (the frame scaled
# evenly from the page: one painted before the window's height changed is read at the scale of its width)
INK = """(async (b64) => { const img = new Image(); img.src = 'data:image/jpeg;base64,' + b64; await img.decode();
  const cv = new OffscreenCanvas(img.width, img.height), cx = cv.getContext('2d'); cx.drawImage(img, 0, 0);
  const r = document.getElementById('term').getBoundingClientRect(), sx = img.width / innerWidth, sy = sx;
  const d = cx.getImageData(Math.round(r.left * sx), Math.round(r.top * sy), Math.round(r.width * sx), Math.round(r.height * sy)).data;
  let ink = 0; for (let i = 0; i < d.length; i += 28) {
    if (Math.max(Math.abs(d[i] - d[0]), Math.abs(d[i + 1] - d[1]), Math.abs(d[i + 2] - d[2])) > 60) ink += 1; }
  return ink; })"""


def told(tmp: Path) -> "dict[str, list[str]]":
    """The scene's records of sizes: every resize asked of a pty (`resize-<n>.txt`), every size a program was told
    (`winch-<n>.txt`), by file name, one size a line."""
    return {p.name: [line for line in p.read_text().split("\n") if line]      # one size a line
            for p in sorted(tmp.glob("ade-fake-app-*/*.txt"))}                # in order of the ptys


async def frames_while(page, action, seconds: float) -> "list[int]":
    """Run `action` while the browser sends every frame it paints (a screencast on a DevTools connection of its own),
    for `seconds`; how much of `#term` each frame shows drawn, in order (the frame before `action` first)."""
    shots, before = [], []                                                   # JPEG in base64; how many came before `action`

    async def act():                                                         # the action, marked in the film
        before.append(len(shots))
        await action()

    async with aiohttp.ClientSession() as http:                              # a second client of the same page
        ws = await http.ws_connect(page.ws_url, max_msg_size=64 << 20)      # its own socket
        ids = iter(range(1, 1 << 30))                                        # its own message ids
        await ws.send_str(json.dumps({"id": next(ids), "method": "Page.startScreencast",
                                      "params": {"format": "jpeg", "quality": 60, "everyNthFrame": 1}}))
        task = asyncio.get_running_loop().create_task(_after(0.5, act))   # the action, once frames come
        end = asyncio.get_running_loop().time() + seconds                    # bounded
        while (left := end - asyncio.get_running_loop().time()) > 0:         # until the deadline
            try:
                msg = await asyncio.wait_for(ws.receive(), timeout=left)     # a frame, or a result
            except asyncio.TimeoutError:                                     # nothing more painted
                break                                                        # done
            data = json.loads(msg.data) if msg.type == aiohttp.WSMsgType.TEXT else {}  # JSON only
            if data.get("method") == "Page.screencastFrame":                 # a painted frame
                shots.append(data["params"]["data"])                         # kept
                await ws.send_str(json.dumps({"id": next(ids), "method": "Page.screencastFrameAck",
                                              "params": {"sessionId": data["params"]["sessionId"]}}))  # the next one
        await task                                                           # the action ran
        await ws.send_str(json.dumps({"id": next(ids), "method": "Page.stopScreencast"}))  # no more frames
        await ws.close()                                                     # that client ends
    kept = shots[max(before[0] - 1, 0):]                                     # a screencast's own first frame can be empty
    return [await page.eval(f"{INK}({json.dumps(b)})") for b in kept]        # each frame read in the page


async def _after(delay: float, action) -> None:
    """Wait `delay` seconds, then run `action`."""
    await asyncio.sleep(delay)                                               # frames come in first
    await action()                                                           # then the change


# the strip's room as the page lays it out: its box and the terminal's bottom edge; whether a press at its left, its
# middle and its right would land on the strip; how many of its elements (itself included) take the focus when asked
# (the focus put back where it was after); its entries; the session alone or not
ROOM = """(() => { const strip = document.getElementById('strip'), r = strip.getBoundingClientRect(), y = r.top + r.height / 2;
  const hits = [r.left + 20, r.left + r.width / 2, r.right - 20].map((x) => strip.contains(document.elementFromPoint(x, y)));
  const was = document.activeElement;
  const focused = [strip, ...strip.querySelectorAll('*')].filter((el) => { el.focus(); return strip.contains(document.activeElement); });
  if (was && was !== document.activeElement) was.focus();
  return {box: [r.left, r.top, r.width, r.height], term: document.getElementById('term').getBoundingClientRect().bottom,
          hits, focused: focused.length, entries: strip.querySelectorAll('.entry').length, hidden: strip.hidden,
          shown: getComputedStyle(strip).display !== 'none', alone: document.getElementById('app').hasAttribute('data-alone')}; })()"""
# the pixels of a capture that differ from its first one (top left), in any channel by more than a rounding
ODD = """(async (png) => { const img = new Image(); img.src = 'data:image/png;base64,' + png; await img.decode();
  const cv = new OffscreenCanvas(img.width, img.height), cx = cv.getContext('2d'); cx.drawImage(img, 0, 0);
  const d = cx.getImageData(0, 0, img.width, img.height).data; let odd = 0;
  for (let i = 4; i < d.length; i += 4) if (Math.max(Math.abs(d[i] - d[0]), Math.abs(d[i + 1] - d[1]), Math.abs(d[i + 2] - d[2])) > 4) odd += 1;
  return odd; })"""
# the strip's box rounded inward to whole pixels, so that a capture of it holds nothing of what is around it
INWARD = ("(r => ({x: Math.ceil(r.left), y: Math.ceil(r.top), width: Math.floor(r.right) - Math.ceil(r.left), "
          "height: Math.floor(r.bottom) - Math.ceil(r.top)}))(document.getElementById('strip').getBoundingClientRect())")


async def room(page) -> dict:
    """The strip's room (`ROOM`), how many of its pixels differ from its top left one (nothing drawn: 0; its line
    above, or an entry: more), and whether the accessibility tree leaves the strip out (nothing read)."""
    seen = await page.eval(ROOM)                                             # its box, presses, focus
    box = await page.eval(INWARD)                                            # whole pixels, inside it
    await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")  # drawn
    if box["width"] > 0 and box["height"] > 0:                               # a room to look at
        shot = await page.send("Page.captureScreenshot", {"format": "png", "clip": {**box, "scale": 1}}, timeout=60)
        png = shot["data"] if isinstance(shot["data"], str) else base64.b64encode(shot["data"]).decode()
        seen["odd"] = await page.eval(f"{ODD}({json.dumps(png)})")           # read back in the page
    root = (await page.send("DOM.getDocument", {"depth": 0}))["root"]["nodeId"]  # the document, for DevTools
    node = (await page.send("DOM.querySelector", {"nodeId": root, "selector": "#strip"}))["nodeId"]
    tree = await page.send("Accessibility.getPartialAXTree", {"nodeId": node, "fetchRelatives": False})
    seen["read"] = not tree["nodes"][0].get("ignored", False)                # a screen reader would read it
    return seen                                                              # plain values
