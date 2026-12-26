"""The edit mode's control on every row (the person's remark: «still missing the delete
session button»), in headless Chrome on the fake app with the scene `waits`, the focus in the list: in the
mode every row carries a trash after its dot (none outside it), its hint saying what it does; a first press on the
control of a row that is NOT selected sends nothing, selects nothing and words that row `again to hide · esc cancel`; a push
between the two presses does not cancel it; the second press sends `hide` for THAT row, which leaves the list. A
first press is cancelled by Esc (which does nothing else), by a change of the selection, by a press elsewhere. No
session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_edit_hide_control.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import BUSY, DONE, FLIP, NEW                   # rows of the scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
CONTROLS = """[...document.querySelectorAll('#sessions .row')].map((r) => (c => c && c.offsetParent ?
  [r.dataset.key, c.title, getComputedStyle(c).color] : [r.dataset.key, null, null])(r.querySelector('.row-act')))"""
LINE = """(k => { const e = document.querySelector(`#sessions .row[data-key="${k}"] .line + .line .where`);
  return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; })(%s)"""      # a row's second line, as drawn
CENTRE = """(k => { const c = document.querySelector(`#sessions .row[data-key="${k}"] .row-act`); const r =
  c.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })(%s)"""  # a row's control
SELECTED = "window.__ade.state().view.selected"                              # the selection, as pushed
KEYS = "window.__ade.state().rows.map((r) => r.key)"                         # the rows, as pushed
ROLES = """(() => { const d = document.createElement('div'); document.body.append(d); const out = {};
  for (const r of ['text', 'dim']) { d.style.color = `var(--${r})`; out[r] = getComputedStyle(d).color; } d.remove();
  return out; })()"""


async def press_control(person, key: str) -> None:
    """A real press and release on the control of row `key`."""
    x, y = await person.page.eval(CENTRE % json.dumps(key))                  # its middle
    await (await person.front()).mouse(x, y)                                 # pressed and released


async def two_presses(person) -> dict:
    """NEW selected; FLIP's control pressed once, a push, then again."""
    page, seen = person.page, {}                                             # the page; per case
    await command(page, "select", {"session": NEW}); await settle(0.5)       # NEW selected, not FLIP
    await page.eval(TAKE)                                                    # nothing so far
    await press_control(person, FLIP); await settle(0.4)                     # a first press on another row
    seen["once"] = [await page.eval(TAKE), await page.eval(LINE % json.dumps(FLIP)), await page.eval(SELECTED)]
    await person.shot("edit-hide-01-armed")
    await command(page, "collapse", {"section": "files", "collapsed": True}); await settle(0.6)  # a push between
    await page.eval(TAKE)                                                    # that command apart
    seen["after_push"] = await page.eval(LINE % json.dumps(FLIP))            # still armed
    await press_control(person, FLIP)                                        # the second
    await until(page, f"!{KEYS}.includes({json.dumps(FLIP)})", 10.0)         # gone from the list
    seen["twice"] = [[a for a in await page.eval(TAKE) if a[0] != "collapse"], await page.eval(SELECTED)]
    return seen


async def cancels(person) -> dict:
    """A first press cancelled by Esc, by a change of the selection, by a press elsewhere; nothing sent."""
    page, seen = person.page, {}                                             # the page; per case
    await page.eval(TAKE)
    await press_control(person, DONE); await settle(0.3)                     # armed
    armed = await page.eval(LINE % json.dumps(DONE))
    await person.key("Escape"); await settle(0.4)                            # cancelled, and nothing else
    seen["esc"] = [armed, await page.eval(LINE % json.dumps(DONE)), await page.eval(
        "!document.querySelector('#sessions .label-edit').hidden")]           # the mode still on
    await press_control(person, DONE); await settle(0.3)                     # armed again
    await command(page, "select", {"session": BUSY}); await settle(0.6)      # the selection changed
    seen["moved"] = await page.eval(LINE % json.dumps(DONE))
    await press_control(person, DONE); await settle(0.3)                     # armed again
    await page.eval("(() => { const r = document.querySelector('#files .section-head').getBoundingClientRect(); "
                    "window.__at = [r.left + 4, r.top + r.height / 2]; return 1; })()")
    x, y = await page.eval("window.__at")                                    # a press elsewhere
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})
    await settle(0.4)
    seen["elsewhere"] = await page.eval(LINE % json.dumps(DONE))
    seen["sent"] = [a for a in await page.eval(TAKE) if a[0] not in ("select", "collapse")]  # never a hide
    return seen


async def checks(person, _app) -> dict:
    """Outside the mode, in the mode, the two presses, the cancels."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT)                                                    # every command and its arguments
    seen["roles"] = await page.eval(ROLES)
    await command(page, "select", {"session": DONE}); await settle(0.5)      # a row selected
    seen["outside"] = await page.eval(CONTROLS)                              # no control drawn
    await person.key("m"); await settle(0.4)                                 # the mode
    seen["inside"] = await page.eval(CONTROLS)                               # one per row
    await person.shot("edit-hide-00-mode")
    seen.update(await two_presses(person))
    seen.update(await cancels(person))
    return seen


def test_every_row_has_a_hide_control_in_the_edit_mode_pressed_twice(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role = seen["roles"]                                                     # the roles' colours
    title = "Hide this session: it stops and goes to the history, where it can be restored (d, twice)"
    # Catches (the remark): no control on a row in the mode, or one drawn outside it.
    assert all(c[1] is None for c in seen["outside"]) and seen["outside"]
    assert all(c[1] == title for c in seen["inside"]) and len(seen["inside"]) == len(seen["outside"])
    selected = [c for c in seen["inside"] if c[2] == role["text"]]           # the selected row's control in `text`
    assert len(selected) == 1 and all(c[2] == role["dim"] for c in seen["inside"] if c not in selected)
    # Catches: a first press that sends, selects, or is cancelled by a push; a second matched against the
    # selection (it would arm again instead of sending).
    assert seen["once"] == [[], "waits again to hide · esc cancel", NEW] and seen["after_push"] == "waits again to hide · esc cancel"
    assert seen["twice"] == [[["hide", {"session": FLIP}]], NEW]
    # Catches: Esc that also leaves the mode, a selection change or a press elsewhere that leaves the press armed.
    assert seen["esc"] == ["waits again to hide · esc cancel", "waits", True]     # at rest: the folder alone
    assert seen["moved"] == "waits" and seen["elsewhere"] == "waits" and seen["sent"] == []
