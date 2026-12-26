"""Settings, «Remote typing and control»: who may lead the others, in headless Chrome on the fake app. Nobody at first.
To allow more is asked twice, in words of each value, and only the second press on the same value sends it; five seconds,
another value or the panel's end forget the first. To allow less is one press and ends at once what a session was given.
The sentence says what the right is and how a session gets it, in words that fit on their line at every size.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_settings_control.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.lead_page import LEAD, MENU, ROWS, SCENES, SIGN, SETTING, in_front, line, menu, press_sign
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a pause for what is on its way
from tests.e2e.row_drag_page import sent, watch                              # every command sent
from tests.e2e.settings_page import click, into_view                         # real presses; a row in view
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: '%s'})), 1)"  # as its key opens it
BOX, BUTTONS = ".settings-box-control", f"{SETTING} .settings-btn"
SEES = f"""(() => {{ const b = document.querySelector('{BOX}'), t = (s) => b.querySelector(s).textContent;
  return [t('.settings-btn.chosen'), t('.settings-means'), t('.settings-asked')]; }})()"""  # value, what it means, asked
FITS = f"""(() => {{ const b = document.querySelector('{BOX}'), r = (e) => e.getBoundingClientRect(),
  all = [...b.querySelectorAll('.settings-btn')], w = b.querySelector('.settings-word'), sign = b.querySelector('.settings-sign svg');
  return {{ line: new Set(all.map((e) => r(e).top)).size, word: w.scrollWidth <= w.clientWidth && r(w).height < 2 * parseFloat(getComputedStyle(w).lineHeight),
    inside: r(all.at(-1)).right <= r(b).right, sign: sign && [r(sign).width, r(sign).height], head: b.previousElementSibling.textContent }}; }})()"""
HELP = "(e => !!e && e.getClientRects().length > 0)(document.querySelector('.help-lead'))"
MARKS = "[...document.querySelectorAll('.lead-mark')].filter((e) => e.getClientRects().length).length"  # in the list
SAID = "document.querySelector('.said').textContent"
VALUE = "window.__ade.state().settings.values.control"
RIGHT = ("The session that leads types into the others: it starts them, gives them work, reads their answers, stops and "
         "moves them. It deletes nothing.")
MEANS = {"nobody": RIGHT, "one you pick": f"{RIGHT} You pick it with  over the session.",  # he is drawn between the two blanks
         "any, one at a time": f"{RIGHT} Say it to any session: run haides lead, then what you want done."}
ONE = ("Press again: the session you pick then does here what you do: it starts other sessions, gives them work, "
       "stops and moves them. It deletes nothing")
ANY = ("Press again: any session can then lead the others, one at a time, also one that a page it has read talked into "
       "it.")
REST = "Let this session lead the others"                                   # the sign, as at the start


async def press(person, value: str) -> list:
    """A press on that value, and what the box says then."""
    await click(person, BUTTONS, value)
    await settle(0.3)
    return await person.page.eval(SEES)


async def panel(person, name: str) -> None:
    """That panel, open."""
    await person.page.eval(OPEN % name)
    await until(person.page, "!document.getElementById('panel').hidden")


async def forgotten(person, seen: dict) -> None:
    """A first press, and each way it is over."""
    page = person.page
    seen["rest"], seen["first"] = await page.eval(SEES), await press(person, "one")
    await person.shot("control-01-asked")
    seen["another value"], seen["lower"] = await press(person, "any"), await press(person, "nobody")
    await press(person, "any"); await person.key("Escape"); await panel(person, "settings")  # closed meanwhile
    await into_view(page, BUTTONS, "any")
    seen["after closing"], seen["third"] = await page.eval(SEES), await press(person, "any")
    await person.shot("control-02-any-asked"); await settle(5.2)
    seen["late"], seen["none yet"] = await page.eval(SEES), await page.eval(VALUE)


async def checks(person, _app) -> dict:
    """Asked and forgotten in each way, each value, a session given control, lowered."""
    page, seen = person.page, {}
    await unfolded(person)
    one = await page.eval(ROWS)
    await in_front(page, one["lead"])
    await panel(person, "help"); seen["help off"] = await page.eval(HELP); await person.key("Escape")
    await panel(person, "settings"); await watch(page); await into_view(page, BUTTONS, "any")
    await forgotten(person, seen)
    await press(person, "one"); seen["on"] = await press(person, "one")
    await press(person, "any"); seen["any"] = await press(person, "any")
    seen["sent"] = [c["args"]["value"] for c in await sent(page) if c["name"] == "setting"]
    for zoom in (140, 100):
        assert (await command(page, "zoom", {"percent": zoom}))["ok"]; await settle(0.6)
        for value in ("any", "one"):
            await press(person, value), await press(person, value)
            await into_view(page, BUTTONS, "any")
            seen[f"fits {zoom} {value}"] = await page.eval(FITS); await person.shot(f"control-{zoom}-{value}")
    await person.key("Escape"); await panel(person, "help"); seen["help on"] = await page.eval(HELP); await person.key("Escape")
    await press_sign(page); await until(page, f"({LEAD} || {{}}).session === {json.dumps(one['lead'])}")
    await panel(person, "settings"); await into_view(page, BUTTONS, "nobody")
    seen["off"] = await press(person, "nobody"); seen["said"] = await page.eval(SAID)
    await person.key("Escape")
    seen["ended"] = [await page.eval(LEAD), (await page.eval(SIGN) or {}).get("title"), await page.eval(MARKS)]
    await command(page, "setting", {"name": "control", "value": "any"})      # as one that any session may take
    await until(page, f"{VALUE} === 'any'"); await settle(0.5)
    await press_sign(page); await until(page, f"({LEAD} || {{}}).session === {json.dumps(one['lead'])}"); await settle(0.5)
    lines = await menu(page); await line(page, lines.index("Stop leading"))
    await until(page, f"{LEAD} === null && {VALUE} === 'on'"); await settle(0.3)
    seen["stopped"] = [await page.eval(SAID), await page.eval(MENU)]
    await person.shot("control-03-stopped")
    return seen


def test_more_is_asked_twice_and_less_ends_it_at_once(tmp_path, request):
    """One run."""
    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp_path)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    as_ = lambda value, asked="": [value, MEANS[value], asked]
    nobody, one, anyone = as_("nobody"), as_("one you pick"), as_("any, one at a time")
    # Catches: one press that allows more; a first press that is good for another value, or after the panel or later on.
    assert (seen["rest"], seen["first"], seen["another value"], seen["lower"]) == (nobody, as_("nobody", ONE), as_("nobody", ANY), nobody)
    assert (seen["after closing"], seen["third"], seen["late"], seen["none yet"]) == (nobody, as_("nobody", ANY), nobody, "off")
    assert (seen["on"], seen["any"]) == (one, anyone)
    assert seen["sent"] == ["off", "on", "any"]
    # Catches: a choice on two lines, a word cut, no Cerberus in the sentence, at the owner's zoom or at the usual one.
    for zoom in (140, 100):
        for value in ("any", "one"):
            fits = seen[f"fits {zoom} {value}"]
            assert (fits["line"], fits["word"], fits["inside"], bool(fits["sign"]), fits["head"]) == (
                1, True, True, value == "one", "Remote typing and control"), (zoom, value)
    # Catches: a control that outlives the setting; no way back to it while it is off; an end that says nothing.
    assert seen["off"] == nobody and seen["ended"] == [None, REST, 0] and (seen["help off"], seen["help on"]) == (True, True)
    assert seen["said"] == "it leads no more"
    assert seen["stopped"] == ["it leads no more · from now on one that you pick", None]
