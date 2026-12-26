"""Restart is pressed twice («Restart asks, stop does not»), in headless Chrome on
the fake app with the scene `waits`, the calm row `NEW` selected and the focus in the list: `r` once sends nothing and
the row's second line reads `r again to restart · esc cancel` in place of its words; `r` again within five seconds sends one
`restart`; any other key only cancels (`s` stops nothing; Esc sends nothing, not even `unfold`); five seconds cancel
it; another page on the same backend shows the row's own words throughout. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_restart_twice.py [--shots DIR]
"""
import asyncio                                                               # the five seconds
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, settle                                 # every command sent; a pause
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import NEW                                     # the calm row on top

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LINE = """(k => { const e = document.querySelector(`#sessions .row[data-key="${k}"] .line + .line .where`);
  return e.innerText.replace(/\\s+/g, ' ').trim(); })(%s)""" % json.dumps(NEW)  # NEW's second line, as drawn
SENT_NOW = "window.__sent.splice(0)"                                         # the commands sent since the last read
VIEW = "JSON.stringify(window.__ade.state().view)"                           # the view as pushed


async def checks(person, _app) -> dict:
    """Each case in turn, from the list, the commands sent read after each."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await person.key("ArrowDown")                                            # NEW, the first row, selected
    await until(page, f"window.__ade.state().view.selected === {json.dumps(NEW)}", 5.0)
    href = await page.eval("location.href")                                  # under the secret
    two = await person.chrome.new_page(href)                                 # another page on the backend
    assert await person.wait_ready(page=two)
    await page.eval(SENT)                                                    # every command from now on
    await settle(0.5); await page.eval(SENT_NOW)
    await person.key("r")                                                    # once
    await settle(0.5)
    seen["once"] = [await page.eval(SENT_NOW), await page.eval(LINE), await two.eval(LINE)]
    await person.shot("restart-twice-01-pending")
    await person.key("r")                                                    # again, within five seconds
    await settle(0.8)
    seen["twice"] = [await page.eval(SENT_NOW), await page.eval(LINE)]
    await person.key("r"); await person.key("s")                             # once, then another key
    await settle(0.8)
    seen["r_s"] = [await page.eval(SENT_NOW), await page.eval(LINE)]
    view = await page.eval(VIEW)                                             # before Esc
    await person.key("r"); await person.key("Escape")                        # once, then Esc
    await settle(0.8)
    seen["r_esc"] = [await page.eval(SENT_NOW), await page.eval(LINE), await page.eval(VIEW) == view]
    await person.key("r")                                                    # once, then five seconds
    seen["pending"] = await page.eval(LINE)
    await asyncio.sleep(5.3)
    seen["expired"] = await page.eval(LINE)                                  # cancelled by the time
    await person.key("r")                                                    # a first press again
    await settle(0.5)
    seen["again"] = [await page.eval(SENT_NOW), await page.eval(LINE), await two.eval(LINE)]
    await person.key("Escape"); await settle(0.3)
    return seen                                                              # for the assertions


def test_restart_asks_for_a_second_press(tmp_path, request):
    """Every case, read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    pending, words = "waits r again to restart · esc cancel", "waits"        # beside the folder; at rest: that alone
    # Catches: a restart sent at one press, or the pending line drawn on another page.
    assert seen["once"] == [[], pending, words]
    # Catches: the second press lost, or sent twice.
    assert seen["twice"] == [["restart"], words]
    # Catches: another key that cancels and also acts (`s` would stop the row).
    assert seen["r_s"] == [[], words]
    # Catches: Esc that also unfolds or changes the view.
    assert seen["r_esc"] == [[], words, True]
    # Catches: a pending press that never expires, or one that expires at once.
    assert seen["pending"] == pending and seen["expired"] == words and seen["again"] == [[], pending, words]
