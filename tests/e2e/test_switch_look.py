"""The session switcher's box as it looks, in headless Chrome on the fake app, in two palettes at zoom 100 and 140, with
the list shown and not.

L1. The box stands in the middle of the window, across and down, whatever stands beside the session, and whole in it. (Over
    the start screen's gate: `test_switch_door`.)
L2. The marked entry's ground lies inside the box's border and begins and ends at one distance from its two sides; no
    cell of its loose end lies behind the entry's dot.
L3. A step from one session to the next is handled and laid out in 10 ms, the middle one of two hundred.
L4. Less motion asked for: the same cells, none of them moved.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_switch_look.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.lead_page import ROWS, SCENES, in_front                       # thirty sessions; one in front
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.switcher_page import SHUT, chord, opened                      # the box
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DRAWN = """(() => { const of = (e) => (r => [r.left, r.top, r.right, r.bottom])(e.getBoundingClientRect());
  const box = document.querySelector('#app > .switcher'), on = box.querySelector('.marked'), end = on.querySelector('.switch-end');
  const unit = end.getBoundingClientRect().width / end.viewBox.baseVal.width, [x0, y0] = of(end), foot = of(on)[3];
  const cells = [...end.querySelectorAll('path')].flatMap((p) => [...p.getAttribute('d').matchAll(/M(\\d+) (\\d+)/g)]
    .map(([, x, y]) => [x0 + x * unit, y0 + y * unit, x0 + (+x + 1) * unit, y0 + (+y + 1) * unit])).filter((c) => c[1] < foot);
  return { box: of(box), window: [innerWidth, innerHeight], row: of(on), cells,
    unit: unit * devicePixelRatio, dot: of(on.querySelector('.dot')), moves: [end, box].flatMap((e) =>
      e.getAnimations({subtree: e === end})).map((a) => a.animationName || a.transitionProperty), one: document.querySelectorAll('.switch-end').length }; })()"""
STEPS = """(() => { const took = []; for (let i = 0; i < 200; i++) { const t = performance.now();
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {key: 'Tab', code: 'Tab', ctrlKey: true, bubbles: true,
    cancelable: true})); document.querySelector('.switcher .marked').getBoundingClientRect(); took.push(performance.now() - t); }
  return [took.sort((a, b) => a - b)[100], took[198]]; })()"""                            # one after the other, each laid out
MOTION = [{"name": "prefers-reduced-motion", "value": "reduce"}]             # what the person asks of the system


async def looks(person, name: str) -> dict:
    """The box opened by its chord two steps down, as drawn once it is still, then closed."""
    page = person.page
    await chord(page); await opened(page); await chord(page); await settle(0.4)
    drawn = await page.eval(DRAWN)
    await person.shot(f"switch-look-{name}")
    await person.key("Escape"); await until(page, SHUT)
    return drawn


async def every_look(person, _app) -> dict:
    """L1, L2 in each palette, zoom and place; L3; L4."""
    page, seen = person.page, {}
    await page.viewport(1440, 900)
    await unfolded(person); await in_front(page, (await page.eval(ROWS))["lead"])
    for place in ("list", "alone"):
        if place == "alone":
            await command(page, "fold"); await until(page, "document.getElementById('app').hasAttribute('data-alone')")
        for palette in ("haides", "haides-light"):
            await command(page, "palette", {"name": palette})
            for zoom in (100, 140):
                await command(page, "zoom", {"percent": zoom}); await settle(0.6)
                seen[f"{place} {palette} {zoom}"] = await looks(person, f"{place}-{palette}-{zoom}")
    await chord(page); await opened(page)
    steps = await page.eval(STEPS); await person.key("Escape"); await until(page, SHUT)
    await page.send("Emulation.setEmulatedMedia", {"features": MOTION})
    await chord(page); await opened(page); await chord(page)                 # looked at at once
    calm = await page.eval(DRAWN)
    await page.send("Emulation.setEmulatedMedia", {"features": []})
    return {"looks": seen, "steps": steps, "calm": calm}


def faults(one: dict) -> list:
    """What is not where it belongs, in words."""
    box, row, dot, wrong = one["box"], one["row"], one["dot"], []
    middle = [(box[n] + box[n + 2] - one["window"][n]) / 2 for n in (0, 1)]
    if max(map(abs, middle)) > 1:
        wrong.append(f"off the middle by {middle}")
    if box[0] < 0 or box[1] < 0 or box[2] > one["window"][0] or box[3] > one["window"][1]:
        wrong.append("out of the window")
    left, right = row[0] - box[0], box[2] - max(cell[2] for cell in one["cells"])
    if abs(left - right) > 0.1 or left < 5:
        wrong.append(f"the ground {left} from the left and {right} from the right")
    if any(c[0] < dot[2] and c[2] > dot[0] and c[1] < dot[3] and c[3] > dot[1] for c in one["cells"]):
        wrong.append("a cell behind the dot")
    if abs(one["unit"] - round(one["unit"])) > 0.01 or one["one"] != 1:
        wrong.append(f"cells of {one['unit']} pixels, {one['one']} times")
    return wrong


def test_the_box_stands_in_the_middle_and_its_ground_keeps_one_distance(tmp_path, request):
    """L1-L4."""
    seen = run_pair(tmp_path, request, SCENES, every_look)
    print(json.dumps({"steps": seen["steps"], **{k: v["box"] for k, v in seen["looks"].items()}}))
    # Catches: the box beside the window's middle with the list shown, a ground that stops short of the right side.
    assert {name: faults(one) for name, one in seen["looks"].items() if faults(one)} == {}
    assert seen["steps"][0] <= 10                                            # Catches: a drawing made anew at each step
    # Catches: motion kept for a person who asked for less, or the ground drawn without its end.
    assert seen["calm"]["moves"] == [] and len(seen["calm"]["cells"]) == len(seen["looks"]["alone haides-light 140"]["cells"])
