"""What a first press on another account says (`js/said_under`), in headless Chrome on the fake app with three accounts of
one CLI, at 140 %, as in a large window: in the box under the person icon and in the menu under the account's name.

The sentence stands under the pressed account, in yellow, whole; the lines above it and the pressed one stay where they
are. When it is over no line moves under the pointer: the room stays while the pointer is below, and closes as it leaves.
A press on the sentence is the second press.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_said_under.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import ICON, holds, press                       # the box; a press in it
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.carrying")                              # personal, work, and client: signed out
THERE = "window.__ade.state().rows.find((r) => r.name.startsWith(%s))"       # a session by its name's beginning
NAMES = {"box": "tidy the retry test", "menu": "write the api guide"}        # it waits for an answer; it works
SAYS = {"box": "«tidy the retry test» waits for your answer: it stops here and goes on with work. Press again.",
        "menu": "«write the api guide» and 1 helper are at work: they stop here, and only the session goes on with work. "
                "Press again."}
SEES = """((box, line) => { const b = document.querySelector(box); if (!b || b.hidden) return null;
  const e = b.querySelector('.said-under'), role = document.createElement('i');
  const top = (x) => Math.round(x.getBoundingClientRect().top);
  role.style.color = 'var(--yellow)'; document.body.append(role); const yellow = getComputedStyle(role).color; role.remove();
  const r = b.getBoundingClientRect(), at = e && e.getBoundingClientRect();
  return { lines: [...b.querySelectorAll(line)].map((x) => [x.textContent.trim(), top(x)]), says: e && e.textContent,
    seen: !!e && getComputedStyle(e).visibility === 'visible', yellow: !!e && getComputedStyle(e).color === yellow,
    whole: !e || (e.scrollWidth <= e.clientWidth && at.left >= r.left && at.right <= r.right && r.bottom <= innerHeight),
    rows: e ? Math.round(at.height / parseFloat(getComputedStyle(e).lineHeight)) : 0, wide: r.width }; })(%s, %s)"""
PLACES = {"box": ("#tb-menu", "#tb-menu .tb-menu-row:not(.still)"), "menu": (".popup-menu.accounts", ".popup-line")}


async def at_place(person, name: str, opener: str) -> dict:
    """One of the two: at rest, pressed once, over with the pointer below, left, pressed on the sentence."""
    page, (box, line) = person.page, PLACES[name]
    look = SEES % (json.dumps(box), json.dumps(line))
    row = f"{box} {'.tb-menu-main' if name == 'box' else line}"
    seen = {}
    await press(person, opener); await until(page, look)
    if name == "box":
        await holds(page, "row work")
    await settle(0.5); seen["rest"] = await page.eval(look)
    await press(person, row, "work"); await settle(0.3)
    seen["first"] = await page.eval(look); await person.shot(f"under-{name}-01-first")
    x, y = await page.eval(f"""(r => [r.left + 60, r.top + 12])([...document.querySelectorAll('{row}')]
      .find((e) => e.textContent.includes('client')).getBoundingClientRect())""")
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # on the line below
    await settle(5.3); seen["over"] = await page.eval(look)
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 500, "y": 700}); await settle(0.4)
    seen["left"] = await page.eval(look)
    await press(person, row, "work"); await settle(0.3)
    there = THERE % json.dumps(NAMES[name])
    seen["on"] = await page.eval(f"{there}.source ?? ''")
    await press(person, f"{box} .said-under")                                # the sentence asks for it
    await until(page, f"{there}.source === 'claude@work'", 20)
    await settle(0.8)
    return seen


async def checks(person, _app) -> dict:
    """The box for one session, the menu for another; at 140 %."""
    page, seen = person.page, {}
    await unfolded(person)
    assert (await command(page, "zoom", {"percent": 140}))["ok"]
    for name, opener in (("box", ICON), ("menu", "#whose")):
        key = await page.eval(f"{THERE % json.dumps(NAMES[name])}.key")
        assert (await command(page, "select", {"session": key}))["ok"]; await settle(0.8)
        seen[name] = await at_place(person, name, opener)
    return seen


def test_a_first_press_speaks_under_its_account_and_nothing_jumps(tmp_path, request):
    """One run, both places."""
    seen = run_pair(tmp_path, request, SCENES, checks)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name, one in seen.items():
        rest, first, over, left = (one[k] for k in ("rest", "first", "over", "left"))
        # Catches: a session, an act or a next step not said; words cut, or in another colour.
        assert (first["says"], first["seen"], first["yellow"], first["whole"]) == (SAYS[name], True, True, True), (name, first)
        # Catches: a line above it, or the pressed one, that moves; a sentence over the next line; a box that widens.
        assert first["lines"][:2] == rest["lines"][:2] and first["lines"][2][1] > rest["lines"][2][1] + 20, (name, first)
        assert first["wide"] == rest["wide"] and 1 < first["rows"] <= 5, (name, first)
        # Catches: the line under the pointer that jumps up as the five seconds are over; a hole that stays.
        assert over["lines"] == first["lines"] and not over["seen"], (name, over)
        assert left["lines"] == rest["lines"] and left["says"] is None, (name, left)
        assert one["on"] == "", (name, one["on"])                          # Catches: a first press that moves it
