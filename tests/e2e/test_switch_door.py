"""What opens over the start screen's gate stands in its door (`js/start_scene`'s `door`, switcher.css, closing.css), in headless Chrome
on the fake app; the gate's own cells say where its columns, its beam and its steps are.

D1. The box to choose a session, at three windows and zooms and with the list shown: from column to column, in the middle between
    beam and steps, over neither. With thirty sessions too: whole rows alone, then `… n more`.
D2. A door lower than four sessions: from column to column still, and as high as the window allows. Without a gate (the list in a
    narrow window, a panel over it, the signs in thin lines) the box stands in the window's middle.
D3. The gate goes for the session that is chosen: what fades of the box stays where it stood.
D4. The question of a closing window stands in the door as the box does.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_switch_door.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # values into the page, and printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.switcher_page import SHUT, chord, opened                      # the box
from tests.e2e.test_closing_page import ASK, GONE, LOSE, TWO                 # the closing question
from tests.e2e.test_closing_page import BOX as QUESTION
from tests.e2e.test_start_scene import begun                                 # the page as the shell's window loads it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = ((1920, 1150, 140), (1440, 900, 100), (1366, 741, 140))              # window, zoom
LOW = (1500, 640, 200)                                                       # a large zoom: a gate whose door has room for two
HOST = """window.adeHost.onClosing = (ask) => { window.__ask = ask; }; window.adeHost.closing = () => Promise.resolve(true);
  window.__rows = 0; const parse = JSON.parse; JSON.parse = (...given) => { const v = parse(...given), n = window.__rows;
    if (n && v && v.type === 'state') { const r = v.state.rows, had = r.length;
      while (r.length < n) r.push({ ...r[r.length % had], key: `made-${r.length}`, name: `one more ${r.length}` });
      v.state.rows = r.slice(0, n); } return v; };"""                        # the window that asks; so many sessions
STANDS = """((name) => { const of = (e) => (r => [r.left, r.top, r.right, r.bottom])(e.getBoundingClientRect());
  const box = document.querySelector(`#app > .${name}`), body = box.querySelector('.list-body'), s = startScene.seen, out = { box: of(box),
    window: [innerWidth, innerHeight], gate: null, drawn: document.documentElement.style.getPropertyValue('--door') !== '' };
  if (body) { const [, top,, end] = of(body), rows = [...body.children].filter((e) => e.getClientRects().length).map(of);
    out.whole = rows.filter((r) => r[1] >= top - 0.5 && r[3] <= end + 0.5).length;
    out.cut = rows.filter((r) => r[1] < end - 0.5 && r[3] > end + 0.5).length; }
  if (s.canvas && !s.away && !s.gone && s.plan.stands) { const { cell, left0, top0, ox, oy } = s.at, of = s.plan;
    const x = (n) => left0 + (ox + n) * cell, y = (n) => top0 + (oy + n) * cell, all = s.stones;
    const shaft = all.filter(([, j]) => j > 3 - of.lift && j < of.foot - 3).map(([i]) => i), beam = all.filter(([i, j]) => !i && j < 0);
    out.gate = [x(Math.max(...shaft.filter((i) => i < 0)) + 1), y(Math.max(...beam.map(([, j]) => j)) + 1),
      x(Math.min(...shaft.filter((i) => i > 0))), y(of.foot)]; }
  return out; })('%s')"""                                                    # the box; between columns, beam and steps
FADES = """(async () => { const box = document.querySelector('#app > .switcher'), at = [], of = () => { const r = box.getBoundingClientRect();
    return [r.left, r.top, r.width, r.height].map(Math.round).join(); };
  const before = of(); document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', bubbles: true, cancelable: true }));
  startScene.aside(); const told = document.documentElement.style.getPropertyValue('--door');
  while (getComputedStyle(box).display !== 'none' && at.length < 60) { at.push(of()); await new Promise(requestAnimationFrame); }
  return { before, told, frames: at.length, places: [...new Set(at)] }; })()"""  # chosen, and the gate goes at once


async def bar(page, shown: bool) -> None:
    """The list shown or not; the gate built again."""
    if await page.eval("!document.getElementById('bar').hidden") != shown:
        await command(page, "wing", {"wing": "bar", "shown": shown})
    await until(page, f"document.getElementById('bar').hidden === {'false' if shown else 'true'}"); await asyncio.sleep(0.5)


async def box(person, name: str) -> dict:
    """The box opened by its chord, where it stands, then closed."""
    await chord(person.page); await opened(person.page); await asyncio.sleep(0.25)
    seen = await person.page.eval(STANDS % "switcher")
    await person.shot(f"door-{name}")
    await person.key("Escape"); await until(person.page, SHUT); await asyncio.sleep(0.15)
    return seen


async def size(page, width: int, height: int, zoom: int) -> None:
    """A window, and a zoom."""
    await page.viewport(width, height); await command(page, "zoom", {"percent": zoom}); await asyncio.sleep(0.6)


async def every_door(person, _app) -> dict:
    """D1, D2."""
    page, seen = person.page, {}
    await begun(page, before=HOST); await asyncio.sleep(0.5)
    for width, height, zoom in (*SIZES, LOW):
        await size(page, width, height, zoom); name = f"{width}x{height}@{zoom}"
        for rows in {SIZES[0]: (2, 7, 30), LOW: (7,)}.get((width, height, zoom), (30,)):
            await page.eval(f"(window.__rows = {rows}, 1)"); await bar(page, True); await bar(page, False)
            seen[f"{name} {rows}"] = await box(person, f"{name}-{rows}")
    await size(page, *SIZES[0]); await bar(page, True); seen["list beside the gate"] = await box(person, "list")
    await size(page, *SIZES[2]); seen["none: the list in a narrow window"] = await box(person, "narrow")
    await bar(page, False); assert (await command(page, "style", {"value": "minimal"}))["ok"]; await asyncio.sleep(0.5)
    seen["none: thin signs"] = await box(person, "thin")
    return seen


async def leaving(person, _app) -> dict:
    """D3, D4."""
    page = person.page
    await begun(page, before=HOST); await size(page, *SIZES[0]); await bar(page, False)
    await page.eval(f"{LOSE}({json.dumps(TWO)})"); await page.eval(ASK); await until(page, QUESTION); await asyncio.sleep(0.3)
    asked = await page.eval(STANDS % "closing"); await person.shot("door-closing")
    await person.key("Escape"); await until(page, GONE)
    await person.key("?"); await until(page, "startScene.seen.away"); panel = await box(person, "panel")
    await person.key("Escape"); await until(page, "!startScene.seen.away"); await asyncio.sleep(0.6)
    await chord(page); await opened(page); await asyncio.sleep(0.25)
    return {"asked": asked, "panel": panel, "fades": await page.eval(FADES)}


def faults(one: dict) -> list:
    """What is not where it belongs, in words."""
    (left, top, right, end), window, gate, wrong = one["box"], one["window"], one["gate"], []
    if one["drawn"] != (gate is not None):
        wrong.append(f"a door is told: {one['drawn']}, a gate stands: {gate is not None}")
    if one.get("cut"):
        wrong.append(f"{one['cut']} rows cut in two")
    if gate is None:
        middle = [(left + right - window[0]) / 2, (top + end - window[1]) / 2]
        return wrong + ([f"off the window's middle by {middle}"] if max(map(abs, middle)) > 1 else [])
    if max(abs(left - gate[0]), abs(right - gate[2])) > 0.5:
        wrong.append(f"from {left} to {right}, the columns stand at {gate[0]} and {gate[2]}")
    if gate[3] - gate[1] >= 280 * one["zoom"]:                               # a door with room for four
        if top < gate[1] or end > gate[3] or abs(top - gate[1] - gate[3] + end) > 1:
            wrong.append(f"{top - gate[1]} under the beam and {gate[3] - end} over the steps")
    return wrong


def test_the_box_stands_in_the_door_of_the_gate(tmp_path, request):
    """D1, D2."""
    seen = run_pair(tmp_path, request, ("whole",), every_door)
    for name, one in seen.items():
        one["zoom"] = int(name.split("@")[1].split()[0]) / 100 if "@" in name else 1.4
    print(json.dumps({name: [one["box"], one["gate"], one["whole"]] for name, one in seen.items()}))
    # Catches: the box beside the gate or over a column, over the beam or the steps, a row cut in two, a door told without a gate.
    assert {name: faults(one) for name, one in seen.items() if faults(one)} == {}
    gates = {name for name, one in seen.items() if one["gate"]}
    assert {name for name in seen if name.startswith("none")} == set(seen) - gates, gates  # each case is the one it names
    # Catches: a list shown short where there is room, and in a door too low for it a list of two.
    assert [seen[f"1920x1150@140 {n}"]["whole"] for n in (2, 7, 30)] == [2, 7, 7]
    low = f"{LOW[0]}x{LOW[1]}@{LOW[2]}"
    assert seen[f"{low} 7"]["gate"] and seen[f"{low} 7"]["whole"] == 4, seen[f"{low} 7"]


def test_the_box_fades_where_it_stood_and_the_closing_question_has_its_place(tmp_path, request):
    """D3, D4."""
    seen = run_pair(tmp_path, request, ("whole",), leaving)
    print(json.dumps(seen))
    assert seen["asked"]["gate"] and seen["panel"]["gate"] is None           # over the gate; over a panel
    assert faults({**seen["asked"], "zoom": 1.4}) == [] and faults({**seen["panel"], "zoom": 1.4}) == []
    fades = seen["fades"]
    assert fades["told"] == "" and fades["frames"] > 2                       # the gate went while it was still seen
    # Catches: the box that jumps to the window's middle while it fades.
    assert fades["places"] == [fades["before"]], fades
