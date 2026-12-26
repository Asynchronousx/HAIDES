"""The card's control, pressed twice, in headless Chrome on the fake app with the scene `bring`:
the card «Open in another terminal» of a row with a `sessionId` carries `bring it here` and a row keyed by its pid
has none; one press sends nothing and the control says the armed words; Esc, another key, a press of the pointer
elsewhere, a moved selection and the five seconds each bring the control's words back with nothing sent; the focus
is where it was after each press; the row's second line never changes while armed. A pending `restart`, armed by
`r` with the focus in the list, is left alone by the same press of the pointer that cancels a pending `bring` (one that
does not move the focus: on the list's own head), and another key still cancels it, as before. No key-menu entry is
pressed or named here (its words change in another task). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_bring_control.py [--shots DIR]
"""
import asyncio                                                               # the five seconds
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, command, press, release, settle       # commands; a press held apart
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.bring import BUSY, HERE, PID_ONLY                    # the rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WORDS = "bring it here"                                                      # the control
ARMED = "again to end it there and continue it here: an answer it is still writing is lost · esc cancel"
WHERE = """(() => { const a = document.activeElement; if (!a) return null; if (a.closest('#term')) return 'terminal';
  if (a.closest('#sessions')) return 'list'; if (a.closest('#panel')) return 'panel'; return a.id || a.tagName; })()"""
CONTROL = """(() => { const c = document.querySelector('.pane-card-control');
  return {shown: !!c && !c.hidden && getComputedStyle(c).display !== 'none', text: c ? c.textContent : null,
          armed: !!c && c.classList.contains('armed'), ctl: !!c && c.classList.contains('ctl')}; })()"""
CENTRE = """(sel => { const e = document.querySelector(sel); const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                # the middle of an element
LINE = """(k => { const e = document.querySelector(`#sessions .row[data-key="${k}"] .line + .line .where`);
  return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; })(%s)"""     # a row's second line, as drawn
SENT_NOW = "window.__sent.splice(0)"                                         # the commands sent since the last read
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # the list takes the keys
NEUTRAL = "#sessions .section-head .dim"                                      # the list's count: a press there keeps the focus


async def click_at(page, xy) -> None:
    """A real press and release of the main button at `xy`."""
    await press(page, *xy)                                                   # down
    await release(page, *xy)                                                 # up: a click


async def click_control(person) -> dict:
    """A real click on the card's control; the facts after it: the control, the focus, the commands sent, the line."""
    page = person.page                                                       # page 1
    await click_at(page, await page.eval(f"{CENTRE}('.pane-card-control')"))  # its middle
    await settle(0.4)                                                        # drawn
    return {"control": await page.eval(CONTROL), "focus": await page.eval(WHERE), "sent": await page.eval(SENT_NOW),
            "line": await page.eval(LINE % json.dumps(HERE))}                # as drawn now


async def after(person, what) -> dict:
    """Run `what` (a cancel), then the facts."""
    page = person.page                                                       # page 1
    await what()                                                             # the cancel under test
    await settle(0.5)                                                        # drawn
    return {"control": await page.eval(CONTROL), "focus": await page.eval(WHERE), "sent": await page.eval(SENT_NOW)}


async def selected(page, key: str) -> None:
    """Select `key` as an arrow does, and wait for its card."""
    await command(page, "select", {"session": key})                          # sent as a click sends a command
    await until(page, f"window.__ade.state().view.selected === {json.dumps(key)}", 5.0)
    await settle(0.4)                                                        # its card drawn


async def control_checks(person, seen) -> None:
    """The control on `HERE` and on `PID_ONLY`; one press; each way it is cancelled."""
    page = person.page                                                       # page 1
    await selected(page, PID_ONLY)                                           # a row keyed by its pid
    seen["pid_only"] = await page.eval(CONTROL)                              # no control
    await selected(page, HERE)                                               # a row with a sessionId
    await page.eval(TO_LIST)                                                 # the focus in the list
    await page.eval(SENT)                                                    # every command from now on
    seen["here"] = [await page.eval(CONTROL), await page.eval(WHERE), await page.eval(LINE % json.dumps(HERE))]
    await person.shot("bring-control-01-words")
    seen["once"] = await click_control(person)                               # one press
    await person.shot("bring-control-02-armed")
    seen["esc"] = await after(person, lambda: person.key("Escape"))          # Esc
    await click_control(person)                                              # armed again
    seen["key"] = await after(person, lambda: person.key("j"))               # another key
    await click_control(person)                                              # armed again
    neutral = await page.eval(f"{CENTRE}({json.dumps(NEUTRAL)})")            # a press elsewhere that keeps the focus
    seen["pointer"] = await after(person, lambda: click_at(page, neutral))
    await click_control(person)                                              # armed again
    seen["selection"] = await after(person, lambda: command(page, "select", {"session": BUSY}))  # moved away …
    await selected(page, HERE)                                               # … and back
    await page.eval(TO_LIST)                                                 # the focus in the list again
    seen["back"] = [await page.eval(CONTROL), await page.eval(SENT_NOW)]     # not armed any more
    await click_control(person)                                              # armed again
    await asyncio.sleep(5.3)                                                 # past the five seconds
    seen["time"] = {"control": await page.eval(CONTROL), "sent": await page.eval(SENT_NOW)}


async def restart_checks(person, seen) -> None:
    """A pending `restart` on `BUSY`, the same press of the pointer elsewhere, then another key."""
    page = person.page                                                       # page 1
    await selected(page, BUSY)                                               # a background row
    await page.eval(TO_LIST)                                                 # the focus in the list
    await page.eval(SENT_NOW)                                                # the record emptied
    await person.key("r")                                                    # a first press of restart
    await settle(0.4)
    seen["restart_once"] = await page.eval(LINE % json.dumps(BUSY))          # its pending words
    await click_at(page, await page.eval(f"{CENTRE}({json.dumps(NEUTRAL)})"))  # the press that cancels a bring
    await settle(0.5)
    seen["restart_pointer"] = [await page.eval(LINE % json.dumps(BUSY)), await page.eval(WHERE)]  # still pending
    await person.key("j")                                                    # another key
    await settle(0.5)
    seen["restart_key"] = [await page.eval(LINE % json.dumps(BUSY)), await page.eval(SENT_NOW)]  # cancelled, nothing sent


async def checks(person, _app) -> dict:
    """The control's checks, then the pending `restart`'s."""
    seen = {}                                                                # what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    assert (await command(person.page, "widths", {"bar": 330}))["ok"]        # the count has its room (`NEUTRAL`)
    await control_checks(person, seen)                                       # the card's control
    await restart_checks(person, seen)                                       # the key map's own press, as before
    return seen                                                              # for the assertions


def test_the_cards_control_arms_and_cancels_and_sends_nothing(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("bring",), checks)                   # the scene
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    words = {"shown": True, "text": WORDS, "armed": False, "ctl": True}      # the control at rest
    armed = {"shown": True, "text": ARMED, "armed": True, "ctl": True}       # pressed once
    # Catches: a control on a row that cannot be resumed by its id, or none where a bring can work.
    assert seen["pid_only"]["shown"] is False and seen["here"][0] == words
    # Catches: a bring sent at one press, the focus taken by the control, or the row's line rewritten.
    assert seen["once"] == {"control": armed, "focus": "list", "sent": [], "line": seen["here"][2]}
    # Catches: a pending bring that Esc, another key, a press elsewhere, a moved selection or the time leaves armed,
    # or any of them sending a command of its own.
    for case in ("esc", "key", "pointer"):                                   # each cancel
        assert seen[case] == {"control": words, "focus": "list", "sent": []}, case
    assert seen["selection"]["sent"] == ["select"] and seen["back"] == [words, ["select"]]  # cancelled by the move
    assert seen["time"] == {"control": words, "sent": []}                    # the five seconds
    # Catches: the pointer rule cancelling a pending restart (it cancels a pending bring only), or another key that
    # does not cancel it.
    assert seen["restart_once"].endswith("r again to restart · esc cancel")
    assert seen["restart_pointer"] == [seen["restart_once"], "list"]
    assert not seen["restart_key"][0].endswith("again to restart · esc cancel") and seen["restart_key"][1] == []
