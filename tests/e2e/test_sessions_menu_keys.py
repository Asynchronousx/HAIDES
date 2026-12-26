"""The session rows' menu from the keyboard and as a box, in headless Chrome on the fake app with the scene `waits`,
every command the page sends recorded. The Menu key over a row opens its menu at the row's left edge under it, its
first entry lit; Shift+F10 too (over the ground: `test_sessions_menu_targets.py`); ↵ on «Hide» is a press (it reads
«again to hide · esc cancel», nothing sent). Left alone past `WAIT_MS` (the real five seconds: this file's one slow check) «Hide»
reads «Hide» again and nothing is sent; its next press is a first press again. Asked at the window's lower right
corner the box stays whole inside the window, and in a peek of the left bar whole inside the bar, armed too, its size
unchanged. With rows that fill the list there is no ground: a right press at its bottom opens a row's menu.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sessions_menu_keys.py [--shots DIR]
"""
import asyncio                                                               # the five seconds, pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # the modifier bit
from tests.e2e.clip_page import right_press                                  # a right press at a point
from tests.e2e.pair_rig import unfolded                                      # the manager, the keys in the list
from tests.e2e.pane_page import command, settle                              # a command as the page sends it; a pause
from tests.e2e.peek_page import settled                                      # a peek's slide ended
from tests.e2e.sessions_menu_page import (AGAIN, BOX, MENU, choose, esc, point, press, record, row, row_menu, run,
                                          sent, to_list)                     # the shared means
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import DONE, LONG, SHORT                       # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW_MENU = row_menu("waits")                                                 # a session row's, its folder named
WAIT_S = 5.0                                                                 # `js/twice.js` `WAIT_MS`, in seconds
LIT = "[...document.querySelectorAll('.popup-menu .popup-line')].findIndex((e) => e.classList.contains('lit'))"
ROW_BOX = "(r => ({left: r.left, bottom: r.bottom}))(document.querySelector(%s).getBoundingClientRect())"  # a row
EDGE = """(p => { document.querySelector(p).dispatchEvent(new MouseEvent('contextmenu', {bubbles: true,
  cancelable: true, button: 2, clientX: innerWidth - 3, clientY: innerHeight - 3})); return 1; })"""  # at the corner
BAR = "(r => ({left: r.left, right: r.right, top: r.top, bottom: r.bottom}))(document.getElementById('bar').getBoundingClientRect())"
PEEKED = "document.getElementById('bar').classList.contains('peek')"         # the bar shown by its peek
OVERFLOW = "document.querySelector('#sessions .rows').classList.contains('list-overflow')"  # rows below the edge


async def move(person, x: float, y: float) -> None:
    """The pointer moved to (x, y), no button, resting there."""
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # moved
    await asyncio.sleep(0.2)                                                 # hovered


async def keys(person) -> dict:
    """The Menu key over DONE; ↵ on «Hide», then Esc; Shift+F10 over LONG."""
    page, seen = person.page, {}                                             # the page; per step
    await to_list(page); await move(person, *await point(person, row(DONE)))  # the keys in the list; on DONE
    await person.key("ContextMenu")                                          # the Menu key
    seen["menu_key"] = {"menu": await until(page, MENU, 5), "lit": await page.eval(LIT), "box": await page.eval(BOX),
                        "row": await page.eval(ROW_BOX % json.dumps(row(DONE)))}  # placed under the row
    await person.shot("sessions-menu-03-menu-key")
    for _ in range(4):
        await person.key("ArrowDown")                                        # past «Pin», «Rename», the copy, the groups
    await person.key("Enter")                                                # «Hide», pressed by ↵
    seen["enter"] = {"menu": await page.eval(MENU), "sent": await sent(page)}  # armed, nothing sent
    await esc(person); seen["esc"] = await sent(page)                        # nothing removed
    await to_list(page); await move(person, *await point(person, row(LONG)))  # on LONG
    await person.key("F10", SHIFT)                                           # Shift+F10
    seen["shift_f10"] = {"menu": await until(page, MENU, 5), "lit": await page.eval(LIT)}
    await esc(person)                                                        # closed
    return seen


async def slow(person) -> dict:
    """«Hide» pressed once on LONG and left alone past the five seconds; then pressed again."""
    page, seen = person.page, {}                                             # the page; per step
    await press(person, row(LONG)); await choose(person, "Hide")           # armed
    seen["armed"] = await page.eval(MENU)                                    # its words changed
    await asyncio.sleep(WAIT_S + 0.5)                                        # left alone
    seen["after"] = {"menu": await page.eval(MENU), "sent": await sent(page)}  # back, nothing sent
    await choose(person, "Hide")                                           # a first press again
    seen["again"] = {"menu": await page.eval(MENU), "sent": await sent(page)}
    await esc(person)                                                        # closed
    return seen


async def edge(person) -> dict:
    """SHORT's menu asked at the window's lower right corner; its box un-armed and armed."""
    page = person.page                                                       # page 1
    await page.eval(f"{EDGE}({json.dumps(row(SHORT))})")                     # asked at the corner
    seen = {"plain": await until(page, BOX, 5)}                              # where it stands
    await choose(person, "Hide")                                           # armed
    seen["armed"] = await page.eval(BOX)                                     # the same box
    await esc(person)                                                        # closed
    return seen


async def peeked(person) -> dict:
    """The bar hidden, then peeked at the left edge: SHORT's menu near the bar's right edge, un-armed and armed."""
    page, seen = person.page, {}                                             # the page; per step
    await command(page, "edge-peek", {"value": "on"})                        # the setting
    await command(page, "wing", {"wing": "bar", "shown": False})             # the bar hidden
    await until(page, "document.getElementById('bar').hidden", 5)
    await move(person, 720, 450); await move(person, 0, 450)                 # at the left edge, resting
    await until(page, PEEKED, 5); await settled(page, "left")                # peeked, slid in
    bar = await page.eval(BAR)                                               # its box
    _x, y = await point(person, row(SHORT))                                  # the row
    right = await page.eval(f"document.querySelector({json.dumps(row(SHORT))}).getBoundingClientRect().right")
    x = min(right, bar["right"]) - 16                                        # near the bar's right edge, on the row
    await move(person, x, y); await right_press(person, x, y)                # inside the peek all the way
    seen["bar"], seen["plain"] = bar, await until(page, BOX, 5)              # both boxes
    seen["menu"] = await page.eval(MENU)                                     # SHORT's
    await choose(person, "Hide")                                           # armed
    seen["armed"], seen["held"] = await page.eval(BOX), await page.eval(PEEKED)  # the same box; the peek kept
    await person.shot("sessions-menu-04-peek-armed")
    await esc(person)                                                        # closed
    await command(page, "wing", {"wing": "bar", "shown": True})              # back
    await until(page, "!document.getElementById('bar').hidden", 5)
    return seen


async def full(person) -> dict:
    """A short window, the rows filling the list: a right press at the list's bottom is a row's."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 300); await settle(0.6)                        # the list too short for its rows
    bottom = await page.eval("(r => [r.left + 30, r.bottom - 3])(document.querySelector('#sessions .rows')"
                             ".getBoundingClientRect())")                    # its last pixels
    seen = {"overflow": await page.eval(OVERFLOW)}                           # rows below its edge
    await right_press(person, *bottom); await asyncio.sleep(0.2)             # pressed there
    seen["menu"] = await page.eval(MENU)                                     # a row's
    await esc(person); await page.viewport(1440, 900)                        # back
    return seen


async def checks(person, _app) -> dict:
    """Every value read once, then judged."""
    await unfolded(person)                                                   # the manager, the keys in the list
    await record(person.page)                                                # every command from here
    return {"keys": await keys(person), "slow": await slow(person), "edge": await edge(person),
            "peek": await peeked(person), "full": await full(person), "sent": await sent(person.page)}


def test_the_keys_the_wait_and_the_box(tmp_path, request):
    """Every value read once, then judged."""
    seen = run(tmp_path, request, ("waits",), checks)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    k, w, e, p, f = (seen[n] for n in ("keys", "slow", "edge", "peek", "full"))
    armed = ["Pin", "Rename", *ROW_MENU[2:4], AGAIN, "|", "New session in waits", "History"]  # a row's menu after one press
    # Catches: the Menu key ignored, the first entry not lit, the box not under the row's left edge.
    m = k["menu_key"]                                                        # the Menu key's opening
    assert m["menu"] == ROW_MENU and m["lit"] == 0, k
    assert abs(m["box"]["left"] - m["row"]["left"]) <= 1 and abs(m["box"]["top"] - m["row"]["bottom"]) <= 1, k
    # Catches: ↵ on «Hide» closing the menu or sending; Esc then removing.
    assert k["enter"] == {"menu": armed, "sent": []} and k["esc"] == [], k
    # Catches: Shift+F10 ignored over a row.
    assert k["shift_f10"] == {"menu": ROW_MENU, "lit": 0}, k
    # Catches: a pending press that never times out, sends at its time, or survives as armed after it.
    assert w["armed"] == armed and w["after"] == {"menu": ROW_MENU, "sent": []}, w
    assert w["again"] == {"menu": armed, "sent": []}, w
    # Catches: a box cut by the window's edges, or one that grows or moves when the entry's words change.
    box = e["plain"]                                                         # asked at the corner
    assert box["right"] <= box["w"] - 5 and box["bottom"] <= box["h"] - 5 and box["left"] > 0 and box["top"] > 0, e
    assert e["armed"] == box, e
    # Catches: a box leaving the peeked bar (the peek closing under it), armed or not.
    bar, pbox = p["bar"], p["plain"]                                         # the two boxes
    assert pbox["left"] >= bar["left"] and pbox["right"] <= bar["right"] and pbox["bottom"] <= bar["bottom"], p
    assert p["menu"] == ROW_MENU and p["armed"] == pbox and p["held"] is True, p
    # Catches: a ground menu where the rows fill the list.
    assert f == {"overflow": True, "menu": ROW_MENU}, f
    assert [c for c in seen["sent"] if c[0] in ("hide", "rename")] == [], seen["sent"]  # nothing removed anywhere
