"""The Sessions head stands still under a press, in headless Chrome at 1440×900 on the fake app. No session is started.

1. (E-a) Scene `hidden` (rows, and sessions the person hid), a fresh start: the bar is hidden. The push that shows it
   (ctrl+q) lays out every control of the head (`+`, the pencil, the history, the lens) where it stands three seconds
   later, read in the layout the first frame is drawn from (right after that push, before any frame); and no frame
   draws a part of the head anywhere else (Chrome's own layout-shift entries, whose sources name what moved between
   two frames). The same after the bar is hidden and shown again by its wing's command.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_head_still.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PLACES = """(() => Object.fromEntries([...document.querySelectorAll('#sessions .section-head .head-tools > .ctl')]
  .filter((c) => c.getClientRects().length).map((c) => [c.classList[1],
  Math.round(c.getBoundingClientRect().left * 100) / 100])))"""            # each drawn control's left, by its name
NOW = f"{PLACES}()"                                                          # read now
WATCH = """(() => { const bar = document.getElementById('bar'), places = %s;
  window.__still = {first: null, shifts: []};
  if (!window.__shifts) { window.__shifts = true; new PerformanceObserver((list) => { for (const e of list.getEntries())
    for (const s of e.sources || []) { const n = s.node && (s.node.nodeType === 1 ? s.node : s.node.parentElement);
      if (n && n.closest('#sessions .section-head')) window.__still.shifts.push([n.className, s.previousRect.x,
        s.currentRect.x]); } }).observe({type: 'layout-shift'}); }
  new MutationObserver((records, watch) => { if (bar.hidden) return; watch.disconnect(); window.__still.first = places(); })
    .observe(bar, {attributes: true, attributeFilter: ['hidden']});
  return 1; })()""" % PLACES                                                 # read in the push's own task


async def shown_once(person, show) -> dict:
    """The bar shown by `show()`: the controls' places at the push that shows it, three seconds later, and every
    shift of a head part in between."""
    page = person.page                                                       # page 1
    await page.eval(WATCH)                                                   # armed before the show
    await show()                                                             # the bar shown
    first = await until(page, "window.__still.first")                        # read right after the push
    await settle(3.0)                                                        # three seconds later
    return {"first": first, "later": await page.eval(NOW), "shifts": await page.eval("window.__still.shifts")}


async def still_head(person, _app) -> dict:
    """A fresh start with the bar hidden; shown, hidden, shown again."""
    page, seen = person.page, {}                                             # the page; per case
    await page.viewport(1440, 900)                                           # the drawn window's size
    seen["hidden_at_start"] = await page.eval("document.getElementById('bar').hidden")  # the start hides it
    seen["start"] = await shown_once(person, lambda: person.key("q", CTRL))  # the first show: the reserved chord
    await command(page, "wing", {"wing": "bar", "shown": False})             # hidden again
    await until(page, "document.getElementById('bar').hidden")               # gone
    seen["again"] = await shown_once(person, lambda: command(page, "wing", {"wing": "bar", "shown": True}))  # back
    return seen


def test_the_head_stands_where_it_will_stay_from_the_push_that_shows_it(tmp_path, request):
    seen = run_pair(tmp_path, request, ("hidden",), still_head)              # one run
    print(json.dumps(seen, ensure_ascii=False, indent=1))                    # the evidence
    assert seen["hidden_at_start"] is True                                   # the start this check is about
    for case in ("start", "again"):                                          # each show
        s = seen[case]                                                       # its reading
        # Catches: a head fitted while not drawn (the label's tracking and the head's sides given away), shown for a
        # frame at the old place, so a press read there lands on the control beside.
        assert list(s["first"]) == ["plus", "pencil", "history-ctl", "filter-ctl", "robot-ctl"], case  # in order
        assert s["first"] == s["later"], case                                # where they stay, from the push
        assert s["shifts"] == [], case                                       # no frame draws them elsewhere
