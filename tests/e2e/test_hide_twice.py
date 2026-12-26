"""`d` hides, pressed twice («d always hides»), in headless Chrome on
the fake app with the scene `waits`, the focus in the list: `d` once sends nothing and the row's second line reads
`d again to hide · esc cancel`; `d` again sends one `hide` and the row leaves the list; Esc after a first press sends nothing
and gives the row's words back; no `window.confirm` is asked at any moment. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_hide_twice.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, settle                                 # every command sent; a pause
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import DONE, NEW                               # two calm rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LINE = """(k => { const e = document.querySelector(`#sessions .row[data-key="${k}"] .line + .line .where`);
  return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; })(%s)"""      # a row's second line, as drawn
SENT_NOW = "window.__sent.splice(0)"                                         # the commands sent since the last read
ASKED = "(window.confirm = (m) => ((window.__asked = (window.__asked || []).concat([m])), false), 1)"  # recorded
KEYS = "window.__ade.state().rows.map((r) => r.key)"                         # the rows drawn, as pushed


async def checks(person, _app) -> dict:
    """Each case in turn, from the list, the commands sent read after each."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(ASKED); await page.eval(SENT)                            # every confirm and every command
    await person.key("ArrowDown")                                            # NEW, the first row, selected
    await until(page, f"window.__ade.state().view.selected === {json.dumps(NEW)}", 5.0)
    await settle(0.5); await page.eval(SENT_NOW)
    await person.key("d")                                                    # once
    await settle(0.5)
    seen["once"] = [await page.eval(SENT_NOW), await page.eval(LINE % json.dumps(NEW))]
    await person.shot("hide-01-pending")
    await person.key("d")                                                    # again, within five seconds
    await until(page, f"!{KEYS}.includes({json.dumps(NEW)})", 10.0)          # gone from the list
    seen["twice"] = [await page.eval(SENT_NOW), await page.eval(LINE % json.dumps(NEW))]
    await until(page, f"window.__ade.state().view.selected !== {json.dumps(NEW)}", 5.0)
    for _ in range(8):                                                       # down to DONE, the last row
        if await page.eval("window.__ade.state().view.selected") == DONE:    # there
            break
        await person.key("ArrowDown"); await settle(0.3)
    await settle(0.5); await page.eval(SENT_NOW)
    await person.key("d"); await settle(0.4)                                 # once, then Esc
    pending = await page.eval(LINE % json.dumps(DONE))
    await person.key("Escape"); await settle(0.8)
    seen["d_esc"] = [await page.eval(SENT_NOW), pending, await page.eval(LINE % json.dumps(DONE))]
    seen["asked"] = await page.eval("window.__asked || []")                  # never a confirm
    return seen                                                              # for the assertions


def test_d_hides_pressed_twice_and_no_confirm_is_ever_asked(tmp_path, request):
    """Every case read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a hide (or Claude Code's delete) sent at one press.
    assert seen["once"] == [[], "waits d again to hide · esc cancel"]
    # Catches: the second press lost or sent twice, or the row still drawn after it.
    assert seen["twice"] == [["hide"], None]
    # Catches: Esc that also sends something, or leaves the pending line drawn.
    assert seen["d_esc"] == [[], "waits d again to hide · esc cancel", "waits"]  # at rest: the folder alone
    # Catches: the browser's own dialog asked anywhere (it freezes a page).
    assert seen["asked"] == []
