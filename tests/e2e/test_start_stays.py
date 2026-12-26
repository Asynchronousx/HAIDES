"""The start screen's picture belongs to the start screen (`js/start_scene`, `js/start_hands`): a person's own presses round it, in
headless Chrome on the fake app. How it begins, what it draws and what it costs is `test_start_scene`'s.

B1. The control that brings the list, pressed: the canvas goes on, no cell on the list or on a word. A gate that has no room beside
    the list comes apart in a quarter of a second and the mist stays; pressed again, it builds itself once more, whole in half a
    second. With room for both the gate stands all the time.
B2. Help opened: aside, with nothing running. Closed: back as at a start whose card comes at once, no cell on a word from its first
    moment on, the gate whole in half a second.
B3. The same after a session, once nothing is selected again (its account was removed, the last one was hidden).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_stays.py
"""
import asyncio                                                               # pauses
import json                                                                  # values into the page, and printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_start_scene import ON, SIZE, UNDER, S, begun, looks, mouse  # the picture, begun as the shell begins it
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
NONE = """(async () => { const { getState, setState } = await import('./js/store.js'), s = getState();
  setState({...s, view: {...s.view, selected: null}, terminal: {...s.terminal, card: window.__none}}); return 1; })()"""  # as pushed then
AT = """((from, ms) => { const real = Date.now, s = startScene.seen, then = from ? s[from] + ms : real(); Date.now = () => then;
  document.dispatchEvent(new Event('visibilitychange')); const a = s.at, of = s.plan.stands ? s.stones : (s.slide || [0, 0, []])[2];
  const left = of.filter(([x, y, step]) => s.cells[(y + a.oy) * a.cols + x + a.ox] === step).length / (of.length || 1);
  const under = %s; Date.now = real; return { gate: s.plan.stands, left: Math.round(left * 100), out: under.out, list: under.list,
    mist: s.cells.some((one) => one > 0) }; })""" % UNDER                    # that moment's picture: how much of the gate is in it


async def press(page, selector: str) -> None:
    """A real press in the middle of the one of that name that is drawn (help stands in two places, one at a time)."""
    x, y = await page.eval(f"(r => [r.left + r.width / 2, r.top + r.height / 2])([...document.querySelectorAll({json.dumps(selector)})]"
                           ".find((one) => one.getClientRects().length).getBoundingClientRect())")
    await mouse(page, x, y, "mousePressed", "mouseReleased")


async def at(page, since: "str | None" = None, ms: int = 0) -> dict:
    """The picture `ms` after one of its own moments, or as it is now."""
    return await page.eval(f"{AT}({json.dumps(since)}, {ms})")


async def the_list(page, zoom: int, room: bool) -> dict:
    """B1: the control pressed twice, at that zoom; `room`: for the gate too, beside the list."""
    await command(page, "zoom", {"percent": zoom}); await command(page, "wing", {"wing": "bar", "shown": True})
    await asyncio.sleep(0.3); await press(page, ".fold-ctl"); await asyncio.sleep(0.3)  # the list hidden
    await begun(page); await asyncio.sleep(1.2); seen = {"alone": await at(page, "rise", 6000)}
    await page.eval("(window.__one = startScene.seen.canvas, 1)")
    await press(page, ".fold-ctl"); await until(page, "!document.getElementById('bar').hidden", 5.0)
    seen["comes"] = await at(page) if room else await at(page, "slid", 60)   # from the moment the list came
    seen["there"] = await at(page) if room else await at(page, "slid", 300)
    seen["runs"] = [await looks(page, 1.0), await page.eval(f"{ON} && window.__one === {S}.canvas && {S}.canvas.isConnected")]
    await press(page, ".fold-ctl"); await until(page, "document.getElementById('bar').hidden", 5.0)
    seen["half"] = await at(page) if room else await at(page, "rise", 240)   # and from the moment it went
    seen["back"] = await at(page) if room else await at(page, "rise", 520)
    return seen


async def aside(person) -> dict:
    """B2 and B3."""
    page, seen = person.page, {}
    await press(page, ".help-ctl"); await until(page, f"!{ON}", 5.0)
    seen["help"] = [await page.eval("!!document.querySelector('#panel').getClientRects().length"), await looks(page, 0.6)]
    await person.key("Escape"); await until(page, ON, 5.0)
    seen["closed"] = [await at(page, "rise", ms) for ms in (0, 240, 520)]; seen["closed runs"] = await looks(page, 1.0)
    await page.eval("(window.__none = window.__ade.state().terminal.card, 1)")
    await command(page, "wing", {"wing": "bar", "shown": True}); await click_row(person, "0000000d"); await until(page, f"!{ON}", 5.0)
    seen["session"] = await looks(page, 0.6)
    await page.eval(NONE); await until(page, ON, 5.0)
    seen["left"] = [await at(page, "rise", ms) for ms in (0, 520)]; seen["left runs"] = await looks(page, 0.5)
    return seen


def test_the_start_screen_s_picture_belongs_to_the_start_screen(tmp_path, request):
    """B1 to B3, one run, every value printed before any is judged."""
    async def checks(person, _app) -> dict:
        await person.page.viewport(*SIZE)
        return {"small": await the_list(person.page, 140, False), "wide": await the_list(person.page, 100, True), **await aside(person)}
    seen = run_pair(tmp_path, request, ("look",), checks)
    print("MEASURED", json.dumps(seen))
    small, wide = seen["small"], seen["wide"]
    # Catches: a cell on a word or on the list, at any of these moments; a window without its mist.
    for one in [each for of in (small, wide) for each in of.values() if isinstance(each, dict)] + seen["closed"] + seen["left"]:
        assert one["out"] == [] and one["mist"], one
    # Catches: a picture that ends at a press on a control of the window, or is taken away and begun again there.
    for of in (small, wide):
        assert of["alone"]["gate"] and of["alone"]["left"] >= 97 and not of["alone"]["list"] and of["there"]["list"], of
        assert of["runs"][0] >= 8 and of["runs"][1] and of["back"]["gate"] and of["back"]["left"] >= 97, of
    # Catches: a gate that vanishes at once where the list takes its room, one left standing there, one that is there at once again.
    assert not small["comes"]["gate"] and 10 <= small["comes"]["left"] <= 90 and small["there"]["left"] <= 20, small
    assert small["half"]["left"] <= 90, small
    assert wide["comes"]["gate"] and min(wide[one]["left"] for one in ("comes", "there", "half")) >= 97, wide  # it only stands on
    # Catches: a picture behind a panel or a session, one that never comes back, or one that stands still once it is.
    assert seen["help"] == [True, 0] and seen["session"] == 0, seen
    assert seen["closed"][1]["left"] < 97 <= seen["closed"][2]["left"] and seen["closed runs"] >= 8, seen
    assert seen["left runs"] >= 4, seen
