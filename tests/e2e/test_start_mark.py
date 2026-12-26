"""The start card's mark awake (`js/start_mark`), in headless Chrome on the fake app (the scene `look`: nothing selected),
the page's drawings on that canvas counted from before its own scripts.

M1. By itself: three seconds after the card is drawn, for five; then the mark's own drawing, and not one more drawing
    until the next time, which comes after 12 to 32 s, by chance (the page's chance is ours, and its long waits are
    noted and cut short). A panel opened and closed, and the page loaded again, wake nothing: the long wait begins.
M2. Under the pointer it wakes, looks left and right after it, and goes back 2.2 s after the pointer has left. Its
    first drawing covers the mark's own, edge for edge, at a zoom of 100, 110 and 140 %, and its middle is the window's.
    The eyes that are orange: as many as sessions need you.
M3. A press opens nothing, selects nothing and leaves the keys where they were.
M4. The page out of sight: nothing is drawn; in sight again, it stays at rest.
    On a light palette its light parts (muzzles, paws, eyes) are lighter than its body, at the contrast they have on
    `haides`; the figure is the same.
M5. With less motion asked for, a page out of sight from its start, or the signs in thin lines (`style` `minimal`),
    nothing is drawn, whatever the pointer does; back at `retro` the pointer wakes it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_mark.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from ade.model.palette import contrast                                       # the ratio the palettes are held to
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_start_size import ordered_page, scene_app                # a page with a script before its own
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SPY = """(() => {
  const seen = window.__mark = {draws: 0, turns: [], first: null, waits: [], chance: 0.05, short: false};
  const timer = window.setTimeout; Math.random = () => seen.chance;
  window.setTimeout = (act, ms, ...a) => { if (act.name === 'byItself') seen.waits.push(Math.round(ms));
    return timer.call(window, act, act.name === 'byItself' && seen.short ? 1200 : ms, ...a); };
  const clear = CanvasRenderingContext2D.prototype.clearRect;
  const ours = (e) => e instanceof HTMLCanvasElement && !!e.closest('.start-stage');
  CanvasRenderingContext2D.prototype.clearRect = function (...a) {
    if (ours(this.canvas)) seen.draws += 1; return clear.apply(this, a); };
  const solid = (c) => { const {data, width, height} = c.getContext('2d').getImageData(0, 0, c.width, c.height);
    let [l, t, r, b] = [width, height, 0, 0];
    for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) if (data[(y * width + x) * 4 + 3] === 255) {
      l = Math.min(l, x); r = Math.max(r, x + 1); t = Math.min(t, y); b = Math.max(b, y + 1); }
    const o = c.getBoundingClientRect(), d = devicePixelRatio;
    return [o.left + l / d, o.top + t / d, o.left + r / d, o.top + b / d]; };
  new MutationObserver((all) => { for (const {target} of all) if (ours(target)) {
    seen.turns.push([target.hidden ? 'rest' : 'wake', Math.round(performance.now())]);
    if (!target.hidden) seen.first = solid(target); } })
    .observe(document, {subtree: true, attributes: true, attributeFilter: ['hidden']});
  new MutationObserver((_, o) => { if (document.querySelector('.start-act')) { seen.card = Math.round(performance.now());
    o.disconnect(); } }).observe(document, {subtree: true, childList: true});
})();"""                                                                    # each drawing, turn and wait, the first drawing's box
CALM = "window.matchMedia = ((real) => (q) => q.includes('reduced-motion') ? {matches: true, addEventListener() {}} " \
       ": real.call(window, q))(window.matchMedia);"                          # a person who asks for less motion
SIGHT = "Object.defineProperty(document, 'hidden', {configurable: true, get: () => window.__away});"  # as told
AWAY = "(window.__away = %s, document.dispatchEvent(new Event('visibilitychange')), 1)"  # out of sight, or back
MARK = "document.querySelector('.card-mark-box svg.card-first')"             # the mark's own drawing
SEEN = "window.__mark"                                                       # what the spy holds
AWAKE = "!document.querySelector('.start-stage canvas').hidden"              # the canvas in its place
BOXES = f"""(() => {{ const r = {MARK}.getBoundingClientRect(), c = document.querySelector('.start-stage canvas');
  const o = c.getBoundingClientRect(), u = r.width / 48;
  return {{ size: r.width, mark: [r.left + 6 * u, r.top + 6 * u, r.left + 42 * u, r.top + 42 * u], inner: [innerWidth, innerHeight],
    rest: [r.left + r.width / 2, r.top + r.height / 2], awake: [o.left + o.width / 2, o.top + o.height / 2] }}; }})()"""
TONE = """((x, y) => { const c = document.querySelector('.start-stage canvas'), size = %s.getBoundingClientRect().width;
  const n = Math.round(size / 32 * devicePixelRatio), at = [c.width / 2 + (x - 18 + 0.5) * n, c.height / 2 + (y - 13 + 0.5) * n];
  const d = c.getContext('2d').getImageData(...at.map(Math.floor), 1, 1).data;
  return d[3] === 255 ? '#' + [...d].slice(0, 3).map((v) => v.toString(16).padStart(2, '0')).join('') : ''; })""" % MARK
ROOT = "getComputedStyle(document.documentElement).getPropertyValue('--{}').trim()"  # a colour of the palette
EYES = ((4, 8), (15, 5), (30, 8))                                            # each head's eye, its left column
HELD = "(() => { const e = document.activeElement; return [e.tagName, e.id, e.className]; })()"  # who has the keys
OPEN = "(() => [window.__ade.state().view.selected, document.getElementById('panel').hidden, " \
       "window.__ade.state().terminal.kind])()"                              # what a press could have changed


async def point(page, x: float, y: float, kind: str = "mouseMoved") -> None:
    """The pointer at a cell of the stage; `kind` a press or a release there."""
    left, top, wide = await page.eval("(r => [r.left, r.top, r.width])(document.querySelector('.start-stage')"
                                      ".getBoundingClientRect())")          # the stage
    extra = {} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}
    await page.send("Input.dispatchMouseEvent", {"type": kind, "x": left + x * wide / 36, "y": top + y * wide / 36, **extra})


async def away(page) -> None:
    """The pointer far from the stage."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 3, "y": 3})


async def still(page, seconds: float = 2.0) -> "list[int]":
    """The drawings counted now, and after `seconds`."""
    before = await page.eval(f"{SEEN}.draws")
    await asyncio.sleep(seconds)
    return [before, await page.eval(f"{SEEN}.draws")]


async def looks(page, side: int) -> list:
    """Each head's eye once it looks to `side` (0 left, 1 right): the empty half there, the other half's colour."""
    ends = [[f"{TONE}({x + side}, {y})", f"{TONE}({x + 1 - side}, {y})"] for x, y in EYES]  # dark, open
    read = "[" + ",".join(f"[{dark}, {light}]" for dark, light in ends) + "]"
    return await until(page, f"(a => a.every(([dark, open]) => !dark && open) && a)({read})", 10.0)  # no eye shut


async def by_itself(person) -> dict:
    """M1."""
    page, seen = person.page, {}
    await until(page, f"{SEEN}.turns.length === 2", 15.0)                    # awake, then at rest
    seen["once"] = await page.eval(SEEN)
    seen["still"] = await still(page)
    await page.eval(f"({SEEN}.short = true, {SEEN}.chance = 0.5, 1)")       # the next waits are noted, not waited for
    await away(page); await point(page, 3, 20); await until(page, AWAKE)     # the pointer; then all by itself
    await away(page); await until(page, f"{SEEN}.turns.length === 6", 25.0)
    seen["more"] = await page.eval(SEEN)
    await page.eval(f"({SEEN}.short = false, 1)")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # a panel over it
    await until(page, "!document.getElementById('panel').hidden")
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    seen["panel"] = await still(page)
    await page.send("Page.reload"); await asyncio.sleep(1.0)                 # the same start, its page again
    await until(page, f"window.__ade && {SEEN}.card > 0", 15.0)
    seen["again"] = [await still(page, 4.0), await page.eval(f"{SEEN}.turns"), await page.eval(f"{SEEN}.waits")]
    return seen


async def under(person) -> dict:
    """M2 and M3, on the page loaded again: it wakes for the pointer alone."""
    page, seen = person.page, {"zooms": {}}
    await page.viewport(1440, 1100)                                          # room for the whole card at each zoom
    for percent in (110, 140, 100):                                          # each zoom: the first drawing, the middle
        await command(page, "zoom", {"percent": percent})
        await until(page, f"Math.abs({MARK}.getBoundingClientRect().width - {1.28 * percent}) <= 0.5")
        await asyncio.sleep(0.3)                                             # laid out and placed
        await point(page, 3, 20); await until(page, AWAKE)
        seen["zooms"][percent] = {**await page.eval(BOXES), "first": await page.eval(f"{SEEN}.first")}
        await away(page); await until(page, f"!({AWAKE})", 10.0)             # and back
    await point(page, 3, 20); seen["left"] = await looks(page, 0)            # it looks to the left
    await person.shot("start-mark-left")
    seen["need"] = [await page.eval("window.__ade.state().need_you"), await page.eval(ROOT.format("orange")),
                    await page.eval(ROOT.format("text"))]
    await point(page, 34, 20); seen["right"] = await looks(page, 1)          # and to the right
    await page.eval("(document.body.append(Object.assign(document.createElement('input'), {id: 'keys-here'})), "
                    "document.getElementById('keys-here').focus(), 1)")      # the keys somewhere a press could take them from
    held, was = await page.eval(HELD), await page.eval(OPEN)
    await point(page, 34, 20, "mousePressed"); await point(page, 34, 20, "mouseReleased"); await asyncio.sleep(0.4)
    seen["press"] = [held, held == await page.eval(HELD), was, await page.eval(OPEN), await page.eval("getSelection().toString()")]
    await away(page); left = await page.eval("performance.now()")            # the pointer leaves
    await until(page, f"!({AWAKE})", 10.0)
    seen["back"] = (await page.eval(f"{SEEN}.turns.at(-1)[1]")) - left       # how long it stayed
    seen["still"] = await still(page)
    return seen


async def hidden(person) -> dict:
    """M4."""
    page, seen = person.page, {}
    await point(page, 3, 20); await until(page, AWAKE); await asyncio.sleep(1.0)  # awake and looking
    before = await page.eval(f"{SEEN}.draws")
    await page.eval(AWAY % "true"); seen["out"] = [await page.eval(AWAKE), *await still(page)]
    await page.eval(AWAY % "false"); seen["in"] = [await page.eval(AWAKE), *await still(page)]
    seen["drew"] = before                                                    # it was awake
    return seen


async def nothing(person) -> list:
    """M5: the time it would open by itself, then the pointer over it, then a press."""
    page = person.page
    await until(page, f"{SEEN}.card > 0", 15.0); await asyncio.sleep(3.6)
    await point(page, 3, 20); await point(page, 9, 20)
    await point(page, 9, 20, "mousePressed"); await point(page, 9, 20, "mouseReleased")
    await asyncio.sleep(0.5)
    return [await page.eval(f"{SEEN}.draws"), await page.eval(f"{SEEN}.turns"), await page.eval(
        f"getComputedStyle({MARK}).visibility")]


def run_from_the_start(tmp_path, request, source: str, checks, scenes: tuple = ("look",)) -> dict:
    """The fake app, and a page on it whose `source` runs before its own scripts; what `checks(person)` saw."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's

    async def body():
        app, url, _ = await scene_app(scenes)
        person = AutoPerson(url, Path(shots).resolve() if shots else tmp_path / "evidence", tmp_path / "chrome-profile")
        try:
            person.dir.mkdir(parents=True, exist_ok=True)
            await person.chrome.start()
            person.page = await ordered_page(person.chrome, url, source)
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person)
        finally:
            await person.stop()
            app.send_signal(signal.SIGTERM)
            assert await asyncio.wait_for(app.wait(), 10) == 0               # ended cleanly
    return asyncio.run(body())


def test_the_mark_wakes_once_by_itself_then_under_the_pointer_alone(tmp_path, request):
    """M1 to M4, one run."""
    async def checks(person) -> dict:
        return {"self": await by_itself(person), "under": await under(person), "hidden": await hidden(person)}
    seen = run_from_the_start(tmp_path, request, SPY + SIGHT, checks)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    alone, once = seen["self"], seen["self"]["once"]                         # M1
    (wake, came), (rest, went) = once["turns"]
    # Catches: a mark that never opens by itself, opens before the card is seen, or does not go back after five seconds.
    assert (wake, rest) == ("wake", "rest") and 2900 <= came - once["card"] <= 4500 and 5400 <= went - came <= 6800, once
    # Catches: a frame or a look left running while it waits for the next time.
    assert alone["still"][0] == alone["still"][1] and alone["panel"][0] == alone["panel"][1], alone
    # Catches: a mark that opens once and never again; always after the same time; a first time counted twice.
    more = alone["more"]
    assert once["waits"] == [3000, 13000] and more["waits"][2:] == [22000, 22000], more["waits"]
    assert [what for what, _ in more["turns"]] == ["wake", "rest"] * 3 and more["turns"][5][1] - more["turns"][4][1] >= 5400, more
    # Catches: a second «first time», after a panel or with the page loaded again.
    assert alone["again"] == [[0, 0], [], [13000]], alone["again"]
    for percent, one in seen["under"]["zooms"].items():                      # M2
        # Catches: a jump when the canvas takes the mark's place: another size, another place, at a zoom of its own.
        assert all(abs(a - b) <= 1 for a, b in zip(one["first"], one["mark"])), (percent, one)
        assert all(abs(at - size / 2) <= 0.5 for place in ("rest", "awake") for at, size in zip(one[place], one["inner"])), one
    need, orange, text = seen["under"]["need"]
    lit = [need > 1, need > 0, need > 2]                                     # the left, the middle, the right head
    # Catches: heads that look away from the pointer; eyes that tell another number than the title, or no colour.
    for side in ("left", "right"):
        assert need and [eye[1] for eye in seen["under"][side]] == [orange if one else text for one in lit], seen["under"]
    # Catches (M3): a press that takes the keys, opens a panel, selects a session or some text.
    held, same, was, now, selected = seen["under"]["press"]
    assert same and held[1] == "keys-here" and was == now == [None, True, None] and selected == "", seen["under"]["press"]
    # Catches: a dog that leaves with the pointer, or stays.
    assert 2600 <= seen["under"]["back"] <= 3900 and len(set(seen["under"]["still"])) == 1, seen["under"]
    # Catches (M4): drawings for nobody; a dog that comes back by itself with the page.
    assert seen["hidden"]["drew"] > 0 and seen["hidden"]["out"][0] is seen["hidden"]["in"][0] is False, seen["hidden"]
    assert len({*seen["hidden"]["out"][1:], *seen["hidden"]["in"][1:]}) == 1, seen["hidden"]


@pytest.mark.parametrize("source", [CALM, SIGHT + "window.__away = true;"], ids=["less motion", "out of sight"])
def test_the_mark_stays_still_for_who_asks_and_out_of_sight(tmp_path, request, source):
    """M5."""
    seen = run_from_the_start(tmp_path, request, SPY + source, nothing)
    # Catches: a mark that moves for a person who asked for less motion, or behind another window.
    assert seen == [0, [], "visible"], seen


def test_the_mark_stays_still_for_who_chose_thin_lines(tmp_path, request):
    """M5, by the setting: chosen while the mark waits for its first time, then given back."""
    async def checks(person) -> list:
        page = person.page
        assert (await command(page, "style", {"value": "minimal"}))["ok"]
        await until(page, "document.documentElement.dataset.style === 'minimal'")
        await page.eval(f"({SEEN}.draws = 0, {SEEN}.turns = [], 1)")         # from here on
        still_ = await nothing(person); await away(page)
        assert (await command(page, "style", {"value": "retro"}))["ok"]
        await until(page, "document.documentElement.dataset.style === undefined")
        await point(page, 3, 20); await until(page, AWAKE)
        return still_
    # Catches: a mark in pixels that turns into the hound over thin lines, or one that stays still after that.
    assert run_from_the_start(tmp_path, request, SPY, checks) == [0, [], "visible"]


PARTS = f"[{TONE}(17, 7), {TONE}(18, 7), {TONE}(9 + 4, 12 + 13), {TONE}(9 + 4, 12 + 3), {TONE}(17, 12 + 12)]"
                                                                             # the muzzle, twice; a paw; the body; no cell


async def awake_in(person) -> dict:
    """The dog's tones in the palette it was drawn for, and in its light twin."""
    page, seen = person.page, {}
    for name in ("haides", "haides-light"):
        assert (await command(page, "palette", {"name": name}))["ok"]; await asyncio.sleep(0.6)
        await point(page, 18, 26); await until(page, AWAKE); await asyncio.sleep(1.5)  # it stands
        seen[name] = await until(page, f"(a => a[0] && a[0] === a[1] && a)({PARTS})", 10.0)  # no head lifted, or as well
        await person.shot(f"start-mark-{name}")
        await away(page); await until(page, f"!({AWAKE})", 10.0)
    return seen


def test_the_dogs_light_parts_are_light_on_a_light_palette_too(tmp_path, request):
    """M2, its colours."""
    seen = run_from_the_start(tmp_path, request, SPY, awake_in)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    ratio = {name: contrast(muzzle, body) for name, (muzzle, _, _, body, _) in seen.items()}
    # Catches: muzzles and paws in the text's colour on a light ground, the darkest tone there; two tones for the parts.
    assert all(paw == muzzle for muzzle, _, paw, _, _ in seen.values()), seen
    assert contrast(seen["haides-light"][0], "#ffffff") < contrast(seen["haides-light"][3], "#ffffff"), seen
    assert abs(ratio["haides"] - ratio["haides-light"]) < 0.1, ratio
    # Catches: a cell drawn where the figure has none.
    assert seen["haides"][4] == seen["haides-light"][4] == "", seen
