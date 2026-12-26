"""The dot at the right of a session's line, in headless Chrome at 1440×900 on the fake app. No session is started.

- The session's dot (scene `dots`: a dot of every kind; the person: «the dots of the session should be slightly bigger
  to match all the "column" elements»): drawn at 1.25 times its line's font in the four places a session's dot is
  drawn (the list's rows, the switcher's entries, the notice's line, the help panel's legend), and none of them taller
  than before: a row 55 px, an entry 55 px, the notice's line 28 px, a legend's line 24 px.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_list_column.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.switcher_page import BOX, SHUT, blurred, chord, opened        # the session switcher, opened
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DOTS = """((sel) => [...document.querySelectorAll(sel)].map((d) => {
  const line = d.closest('.row, .notice-line, .help-row'); return [Math.round(parseFloat(getComputedStyle(d).fontSize) / parseFloat(getComputedStyle(d.parentElement).fontSize)
    * 1000) / 1000, Math.round(line.getBoundingClientRect().height * 100) / 100, d.textContent]; }))"""  # ratio, height
NOTICE = """(async () => { const notice = await import(new URL('js/notice.js', document.baseURI).href);
  const s = window.__ade.state(); const row = s.rows.find((r) => r.key !== s.view.selected);
  notice.render(s, [{key: row.key, kind: 'needs', number: 1}]); return row.key; })()"""  # one line, by the page's code


async def dots(person, _app) -> dict:
    """The dot in the list, the switcher's box, the notice's line and the help panel's legend."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager, nothing selected
    await until(page, "document.querySelectorAll('#sessions .row .dot').length === 6", 15.0)  # every kind drawn
    await settle(0.5)                                                        # drawn
    seen["list"] = await page.eval(f"{DOTS}('#sessions .row .dot')")         # the list's rows
    await blurred(page); await chord(page); await opened(page)               # the switcher's box
    seen["switcher"] = await page.eval(f"{DOTS}('.switcher .switch-entry .dot')")  # its entries
    seen["box"] = bool(await page.eval(BOX))                                 # it was open
    await person.key("Escape"); await until(page, SHUT)                      # closed
    seen["notice_row"] = await page.eval(NOTICE)                             # one line drawn
    seen["notice"] = await until(page, f"(l => l.length && l)({DOTS}('#notice .notice-line .dot'))", 5.0)
    await person.shot("column-02-notice")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # `?`'s action
    await until(page, "document.querySelectorAll('.panel-help .help-legend .help-row').length === 9", 10.0)
    seen["legend"] = await page.eval(f"{DOTS}('.panel-help .help-legend .help-row .dot')")  # its six dots
    return seen                                                              # for the assertions


def test_the_session_s_dot_is_a_quarter_larger_wherever_it_is_drawn_and_no_line_grows(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("dots",), dots)                      # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the dot at the line's font (the remark: undersized), or at another size in one of the four places.
    for place, height in (("list", 55), ("switcher", 55), ("notice", 28), ("legend", 24)):  # each place
        assert seen[place] and all(d[0] == 1.25 for d in seen[place]), (place, seen[place])
        # Catches: a line made taller by the larger glyph (the rows below would move).
        assert all(d[1] == height for d in seen[place]), (place, seen[place])
    assert len(seen["list"]) == 6 and len(seen["legend"]) == 6 and seen["box"]  # every kind; the box was open
