"""The start screen's picture (`js/start_scene`, `js/start_hands`): begun by the launch page, gone on with by the page, in headless
Chrome on the fake app. The harness puts the shell's `adeHost.kept` on the page with a moment the picture began.

S1. One picture: the cells that the launch page (`shell/launch.js`, under its own policy) shows at a moment are the page's, none
    of them on the name that stands there from the first frame on.
S2. It keeps running with the pointer still: 4.4 s after the words, looks keep coming in 10 s, the canvas still there. A hand wakes
    it, a press on the mark sends the boat, one on a fire lets it flare, and it goes on. No press opens, selects or takes the keys.
S3. It gives way within 150 ms of what takes its place: a line of the card, a session, a panel; and with it every timer. A
    key that brings nothing arrives and leaves it, and the mark stands there all the time. What brings it back: `test_start_stays`.
S4. The lines stand inside the gate, or there is none, at each size and zoom, with the list and without; no cell of the picture
    under a word, a sign or the list; the canvas over the whole window, the upper bar too.
S5. With less motion one still picture and no answer to a hand; out of sight no look; a lost backend's line is not behind it; a
    page loaded long after its start, or without a moment, has none.
S6. The same with sessions of other CLIs, one of them made up, selected by another hand: no key and no press on this page.
S7. The gate stands at most half a second after a card that came early, and not before; one that came late finds it standing.
S8. With the signs in thin lines (`style` `minimal`) there is no picture, and the mark keeps its size where a gate needs room.
S9. With the pointer still for 6 s, after the words' play, each picture differs from the one half a second before: the fires and
    sparks move with no hand needed (row 97 of the owner's open tasks). The first and last pictures are saved as `before.png`
    and `after.png`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_scene.py [--shots DIR]
"""
import asyncio                                                               # pauses
import base64                                                                # a picture, written
import json                                                                 # values into the page, and printed
import subprocess                                                            # the launch page, as the shell writes it
import time                                                                  # the wall clock both pages share
from pathlib import Path                                                     # the repository

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_start_mark import AWAY, CALM, SIGHT                      # less motion; out of sight
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROOT = Path(__file__).resolve().parents[2]                                   # the repository
SIZE = (1440, 900)                                                           # the drawn window's size
LOOK = {"ground": "#20282a", "accent": "#10b8b8", "dim": "#97a2a2", "text": "#d3dddd", "bar": 36}  # the default palette's
S = "startScene.seen"                                                        # what the picture holds
ON = f"(!!{S}.canvas && !{S}.away)"                                          # it is there, and not aside
MARK = "(r => [r.left, r.top, r.width])(document.querySelector('.card-first').getBoundingClientRect())"  # the card's
READY = "window.adeHost !== undefined && document.documentElement?.dataset.state === 'ready' && !!document.querySelector('.start-act')"
CELLS = """((at) => { const real = Date.now, s = startScene.seen; Date.now = () => s.began + at;
  document.dispatchEvent(new Event('visibilitychange')); Date.now = real; return [...s.cells].join(''); })(%d)"""  # that moment's
NAMED = """(() => { const s = startScene.seen, a = s.at, r = document.querySelectorAll('svg')[1].getBoundingClientRect();
  const [x, y, x2, y2] = [r.left - a.left0, r.top - a.top0, r.right - a.left0, r.bottom - a.top0].map((n) => n / a.cell); let n = 0;
  for (let j = Math.floor(y); j < y2; j++) for (let i = Math.floor(x); i < x2; i++) n += s.cells[j * a.cols + i] > 0;
  return [r.width > 100, n]; })()"""                                          # cells over the launch page's name
STANDS = """((share) => { const s = startScene.seen, a = s.at;
  return s.stones.filter(([x, y, step]) => s.cells[(y + a.oy) * a.cols + x + a.ox] === step).length / s.stones.length >= share;
  })(%s)"""                                                                   # whether so much of the gate is in its place
UNDER = """(() => { const s = startScene.seen, a = s.at, c = s.canvas.getContext('2d'), out = [];
  const words = [...document.querySelectorAll('.start-act > *, .wordmark, .tb-brand, .tb-right > *, #tab-row > *, #controls > *, '
    + '#keymenu .menu-keys > *, #keymenu .menu-right > *, #sessions .row')].map((e) => [e, e.getBoundingClientRect()]);
  for (const [e, r] of words) { if (!r.width || !r.height) continue;
    const x = Math.max(0, Math.ceil((r.left - a.left0) / a.cell)), y = Math.max(0, Math.ceil((r.top - a.top0) / a.cell));
    const w = Math.floor((r.right - a.left0) / a.cell) - x, h = Math.floor((r.bottom - a.top0) / a.cell) - y;
    if (w < 1 || h < 1) continue; const d = c.getImageData(x, y, w, h).data;
    let n = 0; for (let i = 3; i < d.length; i += 4) n += d[i] > 0; if (n) out.push([e.className || e.id, n]); }
  const o = s.canvas.getBoundingClientRect(), line = document.querySelector('.start-acts').getBoundingClientRect();
  const middle = a.left0 + a.ox * a.cell;
  return { out, covers: o.left <= 0 && o.top <= 0 && o.right >= innerWidth && o.bottom >= innerHeight, gate: s.plan.stands,
    inside: [line.left - (middle - s.plan.open * a.cell), middle + s.plan.open * a.cell - line.right].map(Math.round),
    foot: innerHeight - (a.top0 + (a.oy + s.plan.foot + 4) * a.cell), bar: document.getElementById('topbar').getBoundingClientRect().bottom,
    top: a.top0 + (a.oy - s.plan.lift - 6 - s.plan.gable - 4) * a.cell, list: !document.getElementById('bar').hidden }; })()"""


def launch(began: int, mark: "dict | None") -> str:
    """The launch page as `shell/launch.js` writes it."""
    look = {**LOOK, **({"mark": mark} if mark else {})}
    code = (f"const l = require('./shell/launch.js'); process.stdout.write(l.page({{ name: 'H', look: {json.dumps(look)}, "
            f"now: {began}, art: l.pictures({{ packaged: false }}), scene: {{ began: {began} }} }}))")
    return subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, cwd=ROOT).stdout


async def begun(page, age: int = 0, before: str = "", scene: bool = True, wait: str = READY, began: int = 0) -> None:
    """The page loaded as the shell's window loads it, its picture begun `age` ms ago, or at `began`."""
    for old in getattr(page, "added", []):                                   # the last start's
        await page.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": old})
    kept = {**LOOK, **({"scene": {"began": began or int(time.time() * 1000) - age}} if scene else {})}
    added = await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": f"window.adeHost = {{ kept: {json.dumps(kept)} }}; {before}"})
    page.added = [added["identifier"]]
    await page.send("Page.reload"); await asyncio.sleep(0.3)
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:
        try:
            if await page.eval(wait):
                return
        except RuntimeError:                                                 # between two documents
            pass
        await asyncio.sleep(0.05)
    raise AssertionError("the page did not come back")


async def mouse(page, x: float, y: float, *kinds: str) -> None:
    """The pointer there, then a press and its release when asked."""
    for kind in ("mouseMoved", *kinds):
        extra = {} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **extra})


async def looks(page, seconds: float) -> int:
    """How many looks in that time."""
    before = await page.eval(f"{S}.looks"); await asyncio.sleep(seconds)
    return await page.eval(f"{S}.looks") - before


async def one_picture(page) -> list:
    """S1: three moments, on the launch page and on the page, both with the mark in the window's middle."""
    http, seen, now = await page.eval("location.href"), {}, int(time.time() * 1000)
    for name, address in (("launch", launch(now, None)), ("page", None)):
        if address:
            await page.send("Page.navigate", {"url": address}); await asyncio.sleep(0.5)
        else:
            await page.send("Page.navigate", {"url": http}); await asyncio.sleep(0.5)
            await begun(page, began=now, wait="typeof startScene !== 'undefined' && !!startScene.seen.canvas && !startScene.seen.words", before=
                        "window.EventSource = class { addEventListener() {} close() {} }; window.WebSocket = class { addEventListener() {} close() {} };")
        seen[name] = [await page.eval(CELLS % at) for at in (300, 900, 2700)]
        seen["name"] = await page.eval(NAMED) if address else seen["name"]   # at the last of them
    over = await page.eval("['.start-scene', '#launch'].map((one) => Number(getComputedStyle(document.querySelector(one)).zIndex))")
    await page.send("Page.navigate", {"url": http}); await asyncio.sleep(0.5)
    return [over[0] > over[1], seen["name"]] + [[a == b, sum(c != "0" for c in a)] for a, b in zip(seen["launch"], seen["page"])]


async def rest(person) -> dict:
    """S2."""
    page, seen = person.page, {}
    await begun(page); await asyncio.sleep(4.6)
    seen["rest"] = [await looks(page, 10.0), await page.eval(ON)]
    held = await page.eval("[document.activeElement.id, window.__ade.state().view.selected]")
    left, top, size = await page.eval(MARK); x, y = left + size / 2, top + size / 2
    of, cell = await page.eval(f"{S}.plan"), await page.eval(f"{S}.at.cell")
    await mouse(page, x + 300, y - 150); seen["hand"] = await looks(page, 0.6)
    await mouse(page, x, y, "mousePressed", "mouseReleased"); await asyncio.sleep(1.5)
    seen["boat"] = await page.eval(f"Date.now() - {S}.boat < 3000"); await person.shot("start-scene-boat")
    await mouse(page, x + of["fire"] * cell, y + (of["rim"] - 6) * cell, "mousePressed", "mouseReleased")
    seen["flare"] = await page.eval(f"{S}.flare.map((when) => Date.now() - when < 1500)")
    await asyncio.sleep(10.0); seen["again"] = [await looks(page, 3.0), await page.eval(ON)]
    seen["held"] = held == await page.eval("[document.activeElement.id, window.__ade.state().view.selected]")
    return seen


GOING = """(() => { window.__keys = []; window.__went = {}; const seen = startScene.seen, first = (e) => { window.__went.at ??= performance.now(); };
  for (const name of ['keydown', 'pointerdown', 'ade:panel-shown']) window.addEventListener(name, first, true);
  document.addEventListener('keydown', (e) => window.__keys.push(e.key));
  new MutationObserver(() => { window.__went.gone ??= performance.now(); })
    .observe(document.querySelector('.start-scene'), { attributes: true, attributeFilter: ['hidden'] });
  new MutationObserver(() => { window.__went.turned = true; }).observe(document.querySelector('.start-stage canvas'), { attributes: true, attributeFilter: ['hidden'] });
  return 1; })()"""  # when it went, measured in the page


async def gives_way(person) -> dict:
    """S3: each kind of work on a page of its own."""
    page, seen = person.page, {}

    async def line() -> None:
        await page.eval("document.querySelector('.start-act').scrollIntoView()")
        x, y = await page.eval("(r => [r.left + 60, r.top + r.height / 2])(document.querySelector('.start-act').getBoundingClientRect())")
        await mouse(page, x, y, "mousePressed", "mouseReleased")

    await begun(page); await asyncio.sleep(0.8); await page.eval(GOING); await person.key("x"); await asyncio.sleep(0.4)
    seen["key"] = {"on": await page.eval(ON), "keys": await page.eval("window.__keys"), "after": await looks(page, 1.0),
                   "mark": await page.eval("[!!window.__went.turned, getComputedStyle(document.querySelector('.card-first')).visibility]")}
    ways = {"line": line, "panel": lambda: page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"),
            "session": lambda: click_row(person, "0000000d")}               # the last: nothing gives the card back
    for name, act in ways.items():
        await begun(page)
        await command(page, "wing", {"wing": "bar", "shown": True}) if name == "session" else None
        await asyncio.sleep(0.8); await page.eval(GOING); await act()
        await until(page, f"!({ON})", 5.0); await asyncio.sleep(0.1); went = await page.eval("window.__went")
        seen[name] = {"ms": round(went["gone"] - went["at"]), "after": await looks(page, 1.0),
                      "scene": await page.eval("'scene' in document.documentElement.dataset")}
    return seen


async def places(page) -> dict:
    """S4."""
    seen = {}
    for width, height, zoom, listed in ((1440, 900, 100, False), (1440, 900, 100, True), (1280, 800, 100, True), (900, 600, 100, False),
                                        (900, 600, 140, False), (1440, 900, 140, True), (1920, 1080, 110, True), (700, 480, 100, False),
                                        (700, 420, 100, False)):
        await page.viewport(width, height); await command(page, "zoom", {"percent": zoom})
        await command(page, "wing", {"wing": "bar", "shown": listed}); await asyncio.sleep(0.4)
        await begun(page); await asyncio.sleep(1.6); seen[f"{width}x{height} {zoom} {listed}"] = await page.eval(UNDER)
    await page.viewport(*SIZE); await command(page, "zoom", {"percent": 100}); await command(page, "wing", {"wing": "bar", "shown": False})
    return seen


async def hurries(page) -> dict:
    """S7: a card that came early, and one that came after the gate stood: when all of it is there, against the words."""
    await begun(page); early = await page.eval(f"[{S}.words - {S}.began, startScene.when() - {S}.words]")
    await asyncio.sleep(0.7)
    half, whole = [await page.eval(f"({CELLS % round(early[0] + early[1] * part)}, {STANDS % 0.97})") for part in (0.5, 1.0)]
    await begun(page, age=6000)
    return {"early": early, "stands": [half, whole], "late": await page.eval(f"startScene.when() <= {S}.words && {STANDS % 0.97}")}


async def plain(page) -> dict:
    """S8: a window in which a gate needs room of the mark: with it, then with the signs in thin lines."""
    seen = {}
    await page.viewport(1280, 700); await command(page, "zoom", {"percent": 140})
    for style in ("retro", "minimal"):
        await command(page, "style", {"value": style}); await asyncio.sleep(0.4); await begun(page); await asyncio.sleep(0.6)
        seen[style] = [await page.eval(ON), round((await page.eval(MARK))[2])]
    await command(page, "style", {"value": "retro"}); await page.viewport(*SIZE); await command(page, "zoom", {"percent": 100})
    return seen


async def quiet(person) -> dict:
    """S5."""
    page, seen = person.page, {}
    await begun(page, before=CALM); await asyncio.sleep(0.8)
    await mouse(page, 300, 300, "mousePressed", "mouseReleased"); seen["calm"] = [await looks(page, 2.0), await page.eval(f"{S}.cells.some((v) => v)")]
    seen["calm words"] = (await page.eval(UNDER))["out"]
    await begun(page, before=SIGHT); await asyncio.sleep(0.5); await page.eval(AWAY % "true")
    seen["away"] = await looks(page, 1.5); await page.eval(AWAY % "false"); seen["back"] = await looks(page, 1.0)
    await page.eval("(document.documentElement.dataset.link = 'lost', 1)")
    seen["lost"] = await page.eval("[getComputedStyle(document.querySelector('.start-scene')).display, getComputedStyle(document.querySelector('.card-first')).visibility]")
    await begun(page, age=130000); seen["old"] = await page.eval(ON)
    await begun(page, scene=False); seen["none"] = await page.eval(ON)
    return seen


def test_the_start_screen_s_picture(tmp_path, request):
    """S1, S2 and S4, one run, every value printed before any is judged."""
    async def checks(person, _app) -> dict:
        page = person.page; await page.viewport(*SIZE)
        return {"one": await one_picture(page), "rest": await rest(person), "places": await places(page)}
    seen = run_pair(tmp_path, request, ("look",), checks)
    print("MEASURED", json.dumps(seen))
    # Catches: a jump when the page takes the launch page's place; an empty launch page (its policy refused the script).
    over, name, *moments = seen["one"]                                       # and one that the layer of the first paint hides
    assert over and all(same and many > 500 for same, many in moments), seen["one"]
    assert name == [True, 0], name                                           # and a name that lies in the mist
    # Catches: a picture that stops while the pointer rests (row 97), a hand or a press that nothing answers, a press that moves the keys.
    rested = seen["rest"]
    assert rested["rest"][0] >= 60 and rested["rest"][1] and rested["again"][0] >= 15 and rested["again"][1], rested
    assert rested["hand"] >= 3, rested
    assert rested["boat"] and rested["flare"] == [False, True] and rested["held"], rested
    # Catches: a column across a line, a gate cut by an edge or the upper bar, mist under a word or on the list, a cut edge of the canvas.
    for size, one in seen["places"].items():
        assert one["covers"] and one["out"] == [], (size, one)
        assert not one["gate"] or (min(one["inside"]) >= 0 and one["foot"] >= 0 and one["top"] >= 0), (size, one)
    gates = {size: one["gate"] for size, one in seen["places"].items()}
    # Catches: a mark that takes the rows the gate needs in a low window at a large zoom.
    assert [size for size, there in gates.items() if not there] == ["1440x900 140 True", "700x420 100 False"], gates


def test_the_start_screen_s_picture_takes_no_time_and_no_place_of_the_person_s(tmp_path, request):
    """S3, S5, S7 and S8, one run, every value printed before any is judged."""
    async def checks(person, _app) -> dict:
        page = person.page; await page.viewport(*SIZE)
        return {"hurries": await hurries(page), "plain": await plain(page), "quiet": await quiet(person), "ways": await gives_way(person)}
    seen = run_pair(tmp_path, request, ("look",), checks)
    print("MEASURED", json.dumps(seen))
    # Catches: a gate that takes its usual time under a card that is there, is there at once, or is built again for one that came late.
    haste = seen["hurries"]
    assert 0 < haste["early"][1] <= 500 and haste["stands"] == [False, True] and haste["late"], haste
    # Catches: a picture in pixels behind thin lines, or a mark made smaller for a gate that is never drawn.
    assert seen["plain"]["retro"][0] and not seen["plain"]["minimal"][0], seen["plain"]
    assert seen["plain"]["retro"][1] < seen["plain"]["minimal"][1] == 179, seen["plain"]
    # Catches: a picture that stays in the way of what takes its place; a timer left running.
    for name in ("line", "session", "panel"):
        one = seen["ways"][name]
        assert one["after"] == 0 and not one["scene"] and one["ms"] <= 250, (name, one)
    assert sorted(seen["ways"][name]["ms"] for name in ("line", "session", "panel"))[1] <= 150, seen["ways"]  # a slow frame aside
    # Catches: a picture that ends at a key which brings nothing, or takes it; a mark that turns at it.
    key = seen["ways"]["key"]
    assert key["on"] and key["after"] >= 8 and key["keys"] == ["x"] and key["mark"] == [False, "visible"], key
    # Catches: motion for a person who asked for none or in a hidden window; a picture over a message or in a page loaded later.
    quietly = seen["quiet"]
    assert quietly["calm"] == [0, True] and quietly["calm words"] == [], quietly  # nor mist under a word in the still picture
    assert quietly["away"] == 0 and quietly["back"] > 0, quietly
    assert quietly["lost"] == ["none", "visible"] and not quietly["old"] and not quietly["none"], quietly


@pytest.mark.parametrize("kind", ["codex/", "your-cli/"])
def test_it_gives_way_to_sessions_of_other_clis_too(tmp_path, request, kind):
    """S6: Codex's session and the made-up CLI's, each selected by a command, with no press here."""
    async def checks(person, _app) -> dict:
        page = person.page; await page.viewport(*SIZE)
        rows = [row["key"] for row in await page.eval("window.__ade.state().rows")]
        await command(page, "wing", {"wing": "bar", "shown": True})
        await begun(page); await asyncio.sleep(0.8); there = await page.eval(ON)
        await command(page, "select", {"session": next(one for one in rows if one.startswith(kind))})
        await until(page, f"!({ON})", 5.0)
        return [there, await looks(page, 1.0)]
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.five_accounts"), checks)
    print("MEASURED", json.dumps(seen))
    # Catches: a picture that goes for a press alone, and stands behind a session that was selected otherwise.
    assert seen == [True, 0], seen                                           # there, then gone with nothing running


HASH = """(() => { const c = startScene.seen.canvas; if (!c) return 0;       // the picture's pixels, in one number
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let h = 2166136261;
  for (let i = 0; i < d.length; i += 4) h = Math.imul(h ^ (d[i] | d[i + 1] << 8 | d[i + 2] << 16 | d[i + 3] << 24), 16777619);
  return h >>> 0; })()"""
DIFF = """(() => { const s = startScene.seen, a = s.cells, b = window.__first; let n = 0, box = [Infinity, Infinity, -1, -1];
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) { const x = i % s.at.cols, y = (i - x) / s.at.cols; n += 1;
    box = [Math.min(box[0], x), Math.min(box[1], y), Math.max(box[2], x), Math.max(box[3], y)]; }
  return [n, n ? box : null]; })()"""                                          # the cells that differ from the first picture, and their box
REST = "(c => !!c && c.hidden)(document.querySelector('.start-stage canvas'))"  # the mark is at rest: no dog in the picture


async def save(page, path: Path) -> None:
    """The window as it is now, as a PNG at `path`."""
    shot = await page.send("Page.captureScreenshot", {"format": "png"})         # the page's own picture
    path.write_bytes(base64.b64decode(shot["data"]))


async def task_seconds(page) -> float:
    """The page's main-thread task time so far, in seconds: Chrome's own counter."""
    metrics = (await page.send("Performance.getMetrics"))["metrics"]            # every counter
    return next(one["value"] for one in metrics if one["name"] == "TaskDuration")


async def keeps_running(person, out: Path) -> dict:
    """S9: a hand, then the pointer still for six seconds: each picture's pixels, the looks, the task time, two pictures."""
    page, seen = person.page, {}
    await page.viewport(*SIZE)
    await page.send("Performance.enable")                                    # the counter below
    await begun(page)
    left, top, size = await page.eval(MARK); x, y = left + size / 2, top + size / 2
    for dx in (300, 320, 340):                                               # a hand over the empty ground, and then it rests
        await mouse(page, x + dx, y - 150); await asyncio.sleep(0.1)
    # past the words' play, with the mark at rest, so that the dog does not come into the six seconds
    await until(page, f"{REST} && {S}.words && Date.now() - {S}.words > 5000", 20.0)
    await page.eval("(window.__first = startScene.seen.cells.slice(), 1)")   # the first picture's cells
    await save(page, out / "before.png")                                     # the first picture
    looks, busy_at, frames = await page.eval(f"{S}.looks"), await task_seconds(page), []
    for n in range(13):                                                      # six seconds, a picture each half second
        frames.append(await page.eval(HASH))
        if n == 12:
            await save(page, out / "after.png")                              # six seconds on
        else:
            await asyncio.sleep(0.5)
    seen.update(frames=frames, looks=await page.eval(f"{S}.looks") - looks,
                task_ms=round((await task_seconds(page) - busy_at) * 1000), diff=await page.eval(DIFF),
                rest_at_end=await page.eval(REST))
    return seen


def test_the_picture_keeps_running_while_the_pointer_rests(tmp_path, request):
    """S9, one run: every value printed before any is judged."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    out = Path(shots).resolve() if shots else tmp_path                       # where the two pictures go
    out.mkdir(parents=True, exist_ok=True)

    async def checks(person, _app) -> dict:
        return await keeps_running(person, out)
    seen = run_pair(tmp_path, request, ("look",), checks)
    print("MEASURED", json.dumps(seen))                                      # every value, before any is judged
    frames = seen["frames"]
    changes = sum(one != two for one, two in zip(frames, frames[1:]))        # each picture against the next, half a second on
    # Catches: a picture that stops while the pointer rests (row 97): the same frame for seconds on end, after its words' play.
    assert changes >= 10, seen
    # Catches: a loop that does not run while the pointer is still, or one at a rate nobody sees (ten looks a second).
    assert seen["looks"] >= 40, seen
