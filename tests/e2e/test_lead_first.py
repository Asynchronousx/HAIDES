"""Cerberus before anybody may lead, in headless Chrome on the fake app with sessions of five CLIs. He stands over every
session whose CLI can lead, grey, from the first start. A press opens his menu: one sentence, and one line that is pressed
twice; the second press turns the setting on and lets the session lead. A closed menu, five seconds, or another session
in front forget the first press; nothing is sent by it. By the keys the same.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_lead_first.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.lead_page import LEAD, MENU, ROLE, ROWS, SCENES, SIGN, in_front, line, menu, press_sign
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import sent, watch                              # every command sent
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OFFER, AGAIN = "Let this session lead the others", "again: this session leads the others"
MEANS = ("The session that leads does here what you do: it starts other sessions, gives them work and reads their answers, "
         "stops and moves them; it deletes nothing.")
SET = "window.__ade.state().settings.values.control"
TONE = "getComputedStyle(document.querySelector('.popup-line')).color"       # of the line that is pressed
WHOLE = """(() => { const b = document.querySelector('.popup-menu'), r = b.getBoundingClientRect(), p = b.firstChild;
  return [p.scrollWidth <= p.clientWidth, r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight, r.width, r.height]; })()"""


async def forgotten(person, one: dict, seen: dict) -> None:
    """A first press, and each way it is over."""
    page = person.page
    seen["menu"], seen["room"] = await menu(page), await page.eval(WHOLE)
    await person.shot("first-01-means")
    await line(page, 0); await settle(0.2)                                   # the sentence: nothing to press
    seen["words"] = await page.eval(MENU)
    await line(page, 2); await settle(0.3)
    seen["first"], seen["tone"] = [await page.eval(MENU), await page.eval(SET)], await page.eval(TONE)
    seen["room then"] = await page.eval(WHOLE)
    await person.shot("first-02-again")
    await settle(5.2); seen["late"] = await page.eval(MENU)                  # left alone
    await line(page, 2); await person.key("Escape"); await settle(0.2)       # closed
    seen["closed"] = [await page.eval(MENU), await menu(page)]
    await line(page, 2); await in_front(page, one["next"]); await settle(0.3)  # another session in front
    seen["another"] = [await page.eval(MENU), (await page.eval(SIGN))["title"], await page.eval(SET)]


async def checks(person, _app) -> dict:
    """The sign at rest, the first press, the second, then as with the setting on."""
    page, seen = person.page, {}
    await unfolded(person)
    one = seen["one"] = await page.eval(ROWS)
    seen["roles"] = {name: await page.eval(f"{ROLE}({json.dumps(name)})") for name in ("dim", "yellow")}
    await in_front(page, one["lead"]); await watch(page)
    seen["rest"] = [await until(page, SIGN), await page.eval(SET)]
    await forgotten(person, one, seen)
    seen["sent before"] = [c["name"] for c in await sent(page) if c["name"] in ("setting", "lead-on")]
    await in_front(page, one["lead"])
    for zoom in (140, 100):                                                  # the large one too
        assert (await command(page, "zoom", {"percent": zoom}))["ok"]; await settle(0.6)
        await menu(page); seen[f"room {zoom}"] = await page.eval(WHOLE); await person.shot(f"first-03-{zoom}")
        await person.key("Escape")
    await menu(page); await line(page, 2); await line(page, 2)
    await until(page, f"({LEAD} || {{}}).session === {json.dumps(one['lead'])}"); await settle(0.3)
    seen["leads"] = [await page.eval(SET), await page.eval(MENU), (await page.eval(SIGN))["title"]]
    seen["sent"] = [(c["name"], c["args"]) for c in await sent(page) if c["name"] in ("setting", "lead-on")]
    await command(page, "setting", {"name": "control", "value": "off"}); await until(page, f"{LEAD} === null")
    await page.eval("(document.getElementById('sessions').focus(), 1)")
    await press_sign(page); await until(page, MENU)
    for key in ("ArrowDown", "Enter", "Enter"):                              # by the keys: the one line there is
        await person.key(key); await settle(0.1)
    await until(page, f"({LEAD} || {{}}).session === {json.dumps(one['lead'])}")
    return seen


def test_cerberus_is_there_from_the_start_and_two_presses_let_a_session_lead(tmp_path, request):
    """One run."""
    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp_path)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    rest, asks = [f"({MEANS})", "|", OFFER], [f"({MEANS})", "|", AGAIN]
    # Catches: no sign until Settings is found; one that is lit, or that a reader is not told opens a menu.
    sign, setting = seen["rest"]
    assert (sign["title"], sign["colour"], sign["eyes"], sign["menu"], setting) == (OFFER, seen["roles"]["dim"], "none", "false", "off")
    # Catches: a press that lets it lead at once; words cut, or a menu out of the window or that grows under the pointer.
    assert seen["menu"] == seen["words"] == rest and seen["first"] == [asks, "off"] and seen["tone"] == seen["roles"]["yellow"]
    for room in ("room", "room then", "room 140", "room 100"):
        assert seen[room][:2] == [True, True], room
    assert seen["room"][2:] == seen["room then"][2:]
    # Catches: a first press still good after five seconds, a closed menu, or for another session.
    assert seen["late"] == rest and seen["closed"] == [None, rest] and seen["another"] == [None, OFFER, "off"]
    assert seen["sent before"] == []
    # Catches: a second press that only turns the setting on, or one that lets another session lead.
    assert seen["leads"] == ["on", None, "leads · nobody at work"]
    assert seen["sent"] == [("setting", {"name": "control", "value": "on"}), ("lead-on", {"session": seen["one"]["lead"]})]
