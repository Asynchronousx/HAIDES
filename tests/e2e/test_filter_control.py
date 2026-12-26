"""The list's filter made recognisable (the person met a «search bar» after a key he did not know and could not tell
what it was), in headless Chrome at 1440×900 on the fake app with the scene `waits` (six rows). Every press is a real
one; no session is started.

1. With the line closed nothing of it is drawn but the control in the Sessions head, a drawn lens, unlit.
2. A press on the control opens the line with the focus in its field and lights the control; the field says
   «Filter by name, folder or state», a `✕` stands at its right end (no `esc` word).
3. A second press on the control, Esc, and the `✕` each close it, and the whole list is back.
4. `/` in the list still opens it.
5. Opened by the control while the keys were in the pane's terminal, closed by Esc: the keys go back to the terminal.

The control was a typed `/` titled «Filter the sessions (/)»; the person asked for a lens, so that it reads as a search:
it is now a drawn icon titled «Search the sessions (/)» (the key stays `/`), and the head's four icon controls stand in
one group, so the head's controls are read inside it (`:scope .ctl`) rather than as its children.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_control.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager; a head press
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import press_on, to_list                       # one real click; the list's keys
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.waits import DONE                                    # a row that attaches

pytestmark = pytest.mark.browser                                             # collected only with --e2e
CTL = "#sessions .section-head .filter-ctl"                                  # the head's control
DRAWN = """(() => { const l = document.querySelector('#sessions .filter-line'), c = document.querySelector(%s);
  const f = document.querySelector('#sessions .filter-field'), a = document.activeElement;
  const shown = (e) => !!e && e.getClientRects().length > 0;
  return {ctl: c ? [c.querySelector('svg.icon') ? 'icon' : c.textContent, c.title, c.classList.contains('on')] : null,
          line: shown(l),
          placeholder: f ? f.placeholder : null, esc: shown(document.querySelector('#sessions .filter-esc'))
            ? document.querySelector('#sessions .filter-esc').textContent : null,
          close: shown(document.querySelector('#sessions .filter-close')),
          rows: document.querySelectorAll('#sessions .row').length,
          focus: a === f ? 'field' : a && a.closest('#term') ? 'terminal' : a && a.id === 'sessions' ? 'list' : 'other'};
  })()""" % json.dumps(CTL)                                                  # the line and the control as drawn
FITS = """(() => { const h = document.querySelector('#sessions .section-head'), r = h.getBoundingClientRect();
  const kids = [...h.children].filter((e) => e.getClientRects().length);
  return {width: Math.round(r.width), fits: h.scrollWidth <= h.clientWidth + 0.5,
          over: h.scrollWidth - h.clientWidth,
          out: kids.filter((e) => e.getBoundingClientRect().right > r.right + 0.5).map((e) => e.className)}; })()"""
                                                                             # the head's controls within its width
HEAD = """(() => { const h = document.querySelector('#sessions .section-head'), r = h.getBoundingClientRect();
  const ctls = [...h.querySelectorAll(':scope .ctl')].filter((c) => c.getClientRects().length);  // the drawn ones:
  const round = (v) => Math.round(v * 10) / 10;                // the arrow that keeps a peeked list has no box here
  const word = (sel) => { const e = h.querySelector(sel); return e && !e.hidden && e.getClientRects().length
    ? [e.textContent, e.scrollWidth <= e.clientWidth, round(e.getBoundingClientRect().width), e.scrollWidth] : null; };
  return {bar: round(document.getElementById('bar').getBoundingClientRect().width), right: round(r.right),
          arrow: round(ctls[ctls.length - 1].getBoundingClientRect().right),
          ctls: ctls.map((c) => round(c.getBoundingClientRect().width)), count: word(':scope > .dim'),
          need: word(':scope > .label-need'), wait: word(':scope > .need-waited')}; })()"""
                                                                             # the head's edges, controls and words


async def opened(person, how: str) -> dict:
    """Open the line by the control or by `/`, type a few letters, then read it."""
    page = person.page                                                       # the page
    if how == "control":                                                     # the head's control
        await press_head(person, ".filter-ctl")
    else:                                                                    # `/` with the focus in the list
        await to_list(page); await person.key("/")
    await until(page, "!!document.querySelector('#sessions .filter-line') && "
                      "!document.querySelector('#sessions .filter-line').hidden", 5.0)
    await settle(0.4); await person.type("flips"); await settle(0.8)         # the rows narrowed
    return await page.eval(DRAWN)


async def checks(person, _app) -> dict:
    """Closed; opened by the control and closed by it; by `/` and Esc; by the control and the `✕`; from the terminal."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager, the focus in the list
    await settle(0.5)
    seen["closed"] = await page.eval(DRAWN)                                  # the control alone
    seen["wide"] = await page.eval(FITS)                                     # the head at the bar's width here
    seen["by_control"] = await opened(person, "control")
    await person.shot("filter-control-01-open")
    await press_head(person, ".filter-ctl"); await settle(0.8)               # a second press
    seen["control_closed"] = await page.eval(DRAWN)
    seen["by_slash"] = await opened(person, "slash")
    await person.key("Escape"); await settle(0.8)                            # Esc
    seen["esc_closed"] = await page.eval(DRAWN)
    await opened(person, "control")
    await press_on(person, "#sessions .filter-close"); await settle(0.8)     # the `✕`
    seen["x_closed"] = await page.eval(DRAWN)
    await click_row(person, DONE)                                            # the row opened: the keys to its terminal
    await until(page, "!!(document.activeElement && document.activeElement.closest('#term'))", 8.0)
    seen["from_terminal"] = await opened(person, "control")
    await person.key("Escape"); await settle(0.8)                            # closed from its field
    seen["back"] = await page.eval(DRAWN)
    seen["head_closed"] = await page.eval(HEAD)                              # the default width, the line closed
    await opened(person, "control")                                          # the line open, a text typed
    seen["head_open"] = await page.eval(HEAD)                                # the default width
    await command(page, "widths", {"bar": 360}); await settle(1.0)           # the bar at 360 px
    seen["head_360"] = await page.eval(HEAD)
    await command(page, "widths", {"bar": 240}); await settle(1.0)           # the bar at its narrowest
    seen["says_240"] = await page.eval("document.querySelector('#sessions .filter-field').placeholder")  # what fits
    seen["narrow"] = await page.eval(FITS)                                   # reported, not judged (the brief: a
    await person.shot("filter-control-02-narrow-head")                       # head that no longer fits is said)
    return seen


def test_the_filter_has_a_control_says_what_it_is_and_how_it_closes(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    ctl = ["icon", "Search the sessions (/)"]                                # the control's drawing and title
    # Catches: a line drawn while closed, or no control to open it.
    assert seen["closed"]["ctl"] == [*ctl, False] and seen["closed"]["line"] is False and seen["closed"]["rows"] == 6
    # Catches: a control that opens nothing, leaves the keys elsewhere, is not lit, or a line that says nothing.
    o = seen["by_control"]                                                   # opened by the control
    assert o["ctl"] == [*ctl, True] and o["line"] is True and o["focus"] == "field"
    assert o["placeholder"] == "Filter by name, folder or state" and o["esc"] is None and o["close"] is True
    assert o["rows"] == 1                                                    # `flips` holds FLIP alone
    # Catches: words cut inside a letter in a narrow bar.
    assert seen["says_240"] == "Filter by name"                              # the longest that fits there
    # Catches: a close (second press, Esc, `✕`) that leaves the line, the list narrowed, the control lit.
    for case in ("control_closed", "esc_closed", "x_closed"):                # each way out
        assert seen[case]["line"] is False and seen[case]["rows"] == 6 and seen[case]["ctl"] == [*ctl, False], case
        assert seen[case]["focus"] == "list", case
    # Catches: `/` that no longer opens the line.
    assert seen["by_slash"]["line"] is True and seen["by_slash"]["focus"] == "field" and seen["by_slash"]["rows"] == 1
    # Catches: the keys lost at the close when the line was opened from the pane's terminal.
    assert seen["from_terminal"]["focus"] == "field" and seen["back"]["line"] is False
    assert seen["back"]["focus"] == "terminal"
    # Catches: a head whose words push its controls out (the `‹` that hides the bar cut, a control narrowed) when
    # sessions need you and the filter's line is open (red before the words gave way).
    for case in ("head_closed", "head_open", "head_360"):                    # the default width; at 360 px
        h = seen[case]                                                       # as measured
        assert h["arrow"] <= h["right"] + 0.5 and h["ctls"] == [24, 24, 24, 24, 24, 24], case
    # Catches: words cut where there is room: closed or open, «n need you» stays whole; the count goes as a whole.
    assert (seen["head_closed"]["count"] or ["", True])[1] is True and seen["head_closed"]["need"][1] is True
    assert seen["head_open"]["need"][1] is True and seen["head_360"]["need"][1] is True
