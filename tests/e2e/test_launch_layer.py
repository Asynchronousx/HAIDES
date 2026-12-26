"""The launch layer: in the app's window the page's first paint is the launch page's picture (`#launch`, `launch.css`,
`js/first_paint.js`), drawn from the look the window was made with (`adeHost.kept`, `shell/preload.js`), and it goes
once a state is drawn. On the fake app (the scene `look`: nothing selected, the start card) in headless Chrome at
1440×900. The harness puts a stand-in `adeHost` holding only `kept` on the page before it loads
(`Page.addScriptToEvaluateOnNewDocument`, as `test_shell_bridge_page.py` does) and loads it again. The layer as the
first paint drew it is read by taking `data-state` off the root for one synchronous reading (the only difference the
first state makes to the layer), then putting it back: no wait, no timing.

- N3: the layer's mark always in the window's middle: at the kept mark's size whatever viewport it was measured in
  (this one, another one, none: an older build's), at 128 px with no kept mark; under it the name, in the middle too,
  as high and as far away as the kept bar says; the ground, the mark's two colours and the name's the kept ones; the
  breath's phase minus the clock modulo 2.4 s; with no `adeHost`, no layer at all (`data-launch` absent, `#launch` not
  displayed).
- N4: once a state is drawn the layer is not displayed, nor while the link line shows; the start card's lit square
  (still) takes the layer's opacity at that moment and rises to 1 in 240 ms (`js/launch_layer`); under reduced
  motion it is left alone. To read the value the module set, the document's timeline is held still
  (`Animation.setPlaybackRate` 0, before the load) and the clock's first reading, first_paint's, is fixed at 600 ms
  into a breath (an opacity of 0.7, never the top, where no step would start); the step is then sought, no wait.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_launch_layer.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # the stand-in's look, written in
import time                                                                  # a bounded wait

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZE = (1440, 900)                                                           # the drawn window's size
LOOK = {"ground": "#112233", "accent": "#445566", "dim": "#778899", "text": "#aabbcc", "bar": 40}  # a kept look, made up
FIRST_PAINT = """(() => { const root = document.documentElement, state = root.dataset.state;
  delete root.dataset.state;
  const layer = document.getElementById('launch'), svg = layer.querySelector('svg'), r = svg.getBoundingClientRect();
  const css = (el, p) => getComputedStyle(el)[p];
  const seen = { launch: root.hasAttribute('data-launch'), display: css(layer, 'display'), ground: css(layer, 'backgroundColor'),
    mark: [r.left, r.top, r.width, r.height], rest: css(layer.querySelector('.launch-rest'), 'fill'),
    word: (w => [w.left + w.width / 2, w.top - r.bottom, w.height])(layer.querySelector('.launch-word').getBoundingClientRect()),
    text: css(layer.querySelector('.launch-word'), 'fill'),
    lit: css(layer.querySelector('.launch-lit'), 'fill'), phase: root.style.getPropertyValue('--launch-phase'),
    delay: css(layer.querySelector('.launch-lit'), 'animationDelay'), z: css(layer, 'zIndex'),
    events: css(layer, 'pointerEvents') };
  if (state !== undefined) root.dataset.state = state;
  seen.ready = css(layer, 'display');
  return seen; })()"""                                                       # the layer as the first paint has it


async def with_kept(page, kept) -> str:
    """The stand-in holding `kept` before the page's scripts, then the page again; back once it drew a state.
    Returns the stand-in's identifier, to take it away."""
    source = f"window.adeHost = {{ kept: Object.freeze({json.dumps(kept)}) }};"  # what the preload would expose
    added = await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": source})  # every new document
    await page.send("Page.reload")                                           # the page again, at the set size
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:                                            # until it is back
        try:
            if await page.eval("window.adeHost !== undefined && document.documentElement?.dataset.state === 'ready'"):
                return added["identifier"]                                   # back, with the stand-in
        except RuntimeError:                                                 # the old document is going
            pass                                                             # asked again
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError("the page did not come back with the stand-in")     # a failure, not a hang


async def first_paints(person, app) -> dict:
    """No host, then four kept looks: a mark of this viewport, of another one, of an older build, none."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(*SIZE)                                               # before any load: first_paint reads it
    seen["none"] = await page.eval(FIRST_PAINT)                              # a plain browser
    cases = {"here": {"x": 100, "y": 120, "size": 48, "w": SIZE[0], "h": SIZE[1]},  # measured in this viewport
             "elsewhere": {"x": 100, "y": 120, "size": 48, "w": 1000, "h": 700},  # in another one
             "older": {"x": 300, "y": 200, "size": 56},                      # an older build's, no viewport
             "nomark": None}                                                 # none kept
    for name, mark in cases.items():                                         # each kept look
        added = await with_kept(page, {**LOOK, "mark": mark} if mark else LOOK)  # loaded with it
        seen[name] = await page.eval(FIRST_PAINT)                            # its first paint's layer
        await page.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": added})  # gone for the next
    return seen


def test_the_first_paint_is_the_launch_page_s_picture(tmp_path, request):
    seen = run_pair(tmp_path, request, ("look",), first_paints)              # nothing selected: the start card
    none = seen["none"]                                                      # no host window
    assert (none["launch"], none["display"], none["ready"]) == (False, "none", "none")  # no layer at all
    for name in ("here", "elsewhere", "older", "nomark"):                    # each kept look
        layer = seen[name]                                                   # as the first paint drew it
        assert (layer["launch"], layer["display"], layer["ready"]) == (True, "block", "none"), name  # shown, then gone
        assert (layer["ground"], layer["rest"], layer["lit"]) == ("rgb(17, 34, 51)", "rgb(119, 136, 153)",
                                                                  "rgb(68, 85, 102)"), name  # the kept colours
        # Catches: a name in another colour, off the middle, or as high as at another zoom than the kept bar's (40 of 36).
        assert layer["text"] == "rgb(170, 187, 204)" and [round(n) for n in layer["word"]] == [720, 9, 24], (name, layer["word"])
        assert (layer["z"], layer["events"]) == ("2147483647", "none"), name  # over everything, never pressed
        phase = int(layer["phase"].removesuffix("ms"))                       # minus the clock modulo 2.4 s
        assert -2399 <= phase <= 0 and layer["delay"] == f"{phase / 1000:g}s", name  # applied to the square
    middle = lambda size: [SIZE[0] / 2 - size / 2, SIZE[1] / 2 - size / 2, size, size]  # the window's middle
    # Catches: a first paint at a kept place (in its viewport or always), so that the mark leaves the middle at the swap.
    assert seen["here"]["mark"] == middle(48)                                # measured in this viewport: its size only
    assert seen["elsewhere"]["mark"] == middle(48)                           # in another one: the same
    assert seen["older"]["mark"] == middle(56)                               # an older build's: the same
    assert seen["nomark"]["mark"] == middle(128)                             # none kept: the first start's size


# The clock's first reading on the page is first_paint's (the head holds no other script): 600 ms into a breath.
HELD = "const real = Date.now; Date.now = () => { Date.now = real; return 2400 * 700000000 + 600; };"
HANDED = """(async () => { await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  const root = document.documentElement, lit = document.querySelector('#pane .card-mark-box .mark-lit');
  const css = (el, p) => getComputedStyle(el)[p], layer = document.getElementById('launch');
  const step = lit.getAnimations().find((a) => a.transitionProperty === 'opacity');
  const seen = { ready: css(layer, 'display'), steps: lit.getAnimations().length, style: lit.getAttribute('style') };
  delete root.dataset.state; root.dataset.link = 'stopped';
  seen.link = css(layer, 'display'); delete root.dataset.link;
  seen.layer = Number(css(layer.querySelector('.launch-lit'), 'opacity')); root.dataset.state = 'ready';
  if (!step) return seen;
  seen.from = Number(step.effect.getKeyframes()[0].opacity); seen.ms = step.effect.getTiming().duration;
  step.currentTime = 0; seen.start = Number(css(lit, 'opacity'));
  step.currentTime = 120; seen.mid = Number(css(lit, 'opacity'));
  step.finish(); seen.end = Number(css(lit, 'opacity'));
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  seen.after = lit.getAttribute('style'); return seen; })()"""             # the handover, sought


async def handovers(person, app) -> dict:
    """The kept look with the timeline held, in full motion, then under reduced motion."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(*SIZE)                                               # the drawn window's size
    await page.send("Animation.enable")                                      # its rate kept across loads
    await page.send("Animation.setPlaybackRate", {"playbackRate": 0})        # every animation held at its start
    held = await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": HELD})  # the clock's first reading
    added = await with_kept(page, {**LOOK, "mark": {"x": 100, "y": 120, "size": 48}})  # loaded with the look
    seen["motion"] = await page.eval(HANDED)                                 # the step, sought
    await page.send("Emulation.setEmulatedMedia",                            # a person who asked for less motion
                    {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    await page.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": added})  # one stand-in at a time
    await with_kept(page, {**LOOK, "mark": {"x": 100, "y": 120, "size": 48}})  # loaded again with it
    seen["still"] = await page.eval(HANDED)                                  # nothing handed
    await page.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": held["identifier"]})  # the clock's own
    await page.send("Animation.setPlaybackRate", {"playbackRate": 1})        # time runs again
    return seen


def test_the_start_card_takes_the_layer_s_breath_then_stands_still(tmp_path, request):
    seen = run_pair(tmp_path, request, ("look",), handovers)                 # nothing selected: the start card
    motion, still = seen["motion"], seen["still"]                            # in full motion; under reduced motion
    assert (motion["ready"], motion["link"]) == ("none", "none")             # gone with a state, and with the link line
    assert abs(motion["layer"] - 0.7) < 0.01                                 # the layer 600 ms into its breath
    assert abs(motion["from"] - motion["layer"]) < 0.001 and motion["ms"] == 240  # the card starts where it stood
    assert abs(motion["start"] - motion["from"]) < 0.001                     # sought to its start: that opacity
    assert motion["from"] < motion["mid"] < 1 and motion["end"] == 1         # rising, then still at 1
    assert not motion["after"]                                               # its inline styles gone at the end
    assert (still["ready"], still["link"], still["steps"], still["style"]) == ("none", "none", 0, None)  # untouched
    assert still["layer"] == 1                                               # the layer itself still at 1
