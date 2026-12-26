"""A folded section below the last open one stands at the bar's bottom, in headless Chrome at 1440×900 on the fake app,
scene `files` (two short sections), row `00000002` selected. No session is started; the folds are the page's own
`collapse` commands; a row comes and goes in pushed states the page is given (the scene's rows are not the app's
own, so `hide` refuses them; the fake list has no way to add one). In the balance the room the sections leave goes to the last open section.

1. Sessions open, Files folded: its head at the bar's bottom, Sessions as tall as the room above it, its rows at its
   top, uncut, no `… n more`.
2. Both open: Sessions as tall as its rows, Files right under it with the room left, uncut.
3. Sessions folded, Files open: Sessions' head on top, Files under it down to the bar's bottom.
4. (a guard) Both folded: the two heads on top, the room under them.
5. In case 1, a session added, then removed: the head of Files does not move.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_bar_fold_down.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW, NEW = "00000002", "000000f1"                                            # the row selected; a row that comes
ROWS = """import('./js/store.js').then((m) => { const s = JSON.parse(JSON.stringify(window.__ade.state()));
  const extra = Object.assign(JSON.parse(JSON.stringify(s.rows[s.rows.length - 1])), {key: %r});
  s.rows = %s; m.setState(s); return s.rows.length; })"""                     # a state with the rows changed, pushed
COMES = ROWS % (NEW, "[...s.rows, extra]")                                    # one row more
GOES = ROWS % (NEW, "s.rows.filter((r) => r.key !== %r)" % NEW)               # that row gone again
BAR = """(() => { const r = (v) => Math.round(v * 10) / 10, box = (e) => e.getBoundingClientRect();
  const bar = document.getElementById('bar'), b = box(bar), foot = parseFloat(getComputedStyle(bar).paddingBottom);
  const out = {top: r(b.top), bottom: r(b.bottom - foot), foot};
  out.lines = [...bar.querySelectorAll(':scope > .bar-divider')].filter((d) => !d.hidden).map((d) => r(box(d).height));
  out.room = r(b.height - foot - out.lines.reduce((a, v) => a + v, 0));
  const px = (v) => parseFloat(getComputedStyle(document.documentElement).getPropertyValue(v));  // a measure, in px
  out.align = {open: px('--s20') - px('--control') / 2,                 // the bottom line's foot, Files open (bar.css)
    folded: px('--s20') - px('--head') / 2};                            // the same, Files folded
  for (const id of ['sessions', 'files']) {
    const s = document.getElementById(id), head = s.querySelector(':scope > .section-head');
    const region = s.querySelector(':scope > :is(.rows, .tree)'), body = region && region.querySelector(':scope > .list-body');
    const open = !!body && region.getClientRects().length > 0, kids = open ? [...body.children].filter((c) => c.getClientRects().length) : [];
    const more = region && region.querySelector('.list-more');
    out[id] = {top: r(box(s).top), bottom: r(box(s).bottom), h: r(box(s).height), head: r(box(head).height),
      head_top: r(box(head).top), open, first: kids.length ? r(box(kids[0]).top - box(body).top) : null,
      end: kids.length ? r(box(kids[kids.length - 1]).bottom) : null, cut: open ? body.scrollHeight - body.clientHeight : null,
      more: !!(more && more.getClientRects().length && more.textContent.trim())};
  }
  return out; })()"""                                                        # each section as drawn, over the bar's foot


async def fold(page, **folded) -> dict:
    """Each named section folded (True) or unfolded (False) by its command; the bar as drawn after."""
    for section, collapsed in folded.items():                                # in the order given
        assert (await command(page, "collapse", {"section": section, "collapsed": collapsed}))["ok"]
    await settle(0.8)                                                        # the push, its frame, the split
    return await page.eval(BAR)                                              # as drawn


async def cases(person, _app) -> dict:
    """The five cases, one after the other, from one start."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person, ROW)                                              # the bar shown, the row selected
    await until(page, "!!document.querySelector('#files .tree-line')", 10.0)  # its tree
    await settle(0.6)                                                        # both lists drawn, split
    seen["case2"] = await page.eval(BAR)                                     # both open
    seen["case1"] = await fold(page, files=True)                             # Files folded
    await page.eval(COMES); await settle(0.3)                                # a session comes; its frame
    seen["case5"] = {"comes": await page.eval(BAR)}                          # the same fold, one row more
    await page.eval(GOES); await settle(0.3)                                 # and goes
    seen["case5"]["goes"] = await page.eval(BAR)                             # as in case 1 again
    seen["case3"] = await fold(page, sessions=True, files=False)             # Sessions folded, Files open
    seen["case4"] = await fold(page, files=True)                             # both folded
    return seen


@pytest.fixture(scope="module")
def seen(tmp_path_factory, request) -> dict:
    """One run for the five cases, every value printed before any is judged."""
    got = run_pair(tmp_path_factory.mktemp("fold-down"), request, ("files",), cases)  # one run
    print(f"seen: {json.dumps(got)}")                                        # the evidence
    return got


def near(a: float, b: float, by: float = 1.0) -> bool:
    """`a` and `b` within `by` px."""
    return abs(a - b) <= by


def test_1_files_folded_under_sessions_stands_at_the_bottom(seen):
    b = seen["case1"]                                                        # Files folded
    # Catches: its head right under the last session, the blank room under it.
    assert near(b["files"]["bottom"], b["bottom"]) and near(b["files"]["h"], b["files"]["head"]) and near(b["foot"], b["align"]["folded"], 0.05)
    assert near(b["sessions"]["h"], b["room"] - b["files"]["h"])             # the room above it
    # Catches: rows pushed down, cut, or a `… n more` in a section that has the room.
    assert b["sessions"]["first"] is not None and b["sessions"]["first"] <= 1
    assert b["sessions"]["cut"] == 0 and b["sessions"]["more"] is False


def test_2_both_open_the_room_left_is_the_tree_s(seen):
    b = seen["case2"]                                                        # nothing folded
    # Catches: Sessions given room it does not need, or a blank left at the bar's bottom under Files, but for its foot.
    assert near(b["sessions"]["bottom"] - b["sessions"]["end"], 0) and b["sessions"]["cut"] == 0 and near(b["foot"], b["align"]["open"], 0.05)
    assert near(b["files"]["top"], b["sessions"]["bottom"] + b["lines"][0]) and len(b["lines"]) == 1
    assert near(b["files"]["bottom"], b["bottom"]) and near(b["files"]["h"], b["room"] - b["sessions"]["h"])
    assert b["files"]["first"] <= 1 and b["files"]["cut"] == 0 and b["files"]["more"] is False  # its rows at its top


def test_3_sessions_folded_on_top_files_with_the_room(seen):
    b = seen["case3"]                                                        # Sessions folded, Files open
    # Catches: room left under the tree; Sessions' head not on top.
    assert near(b["sessions"]["top"], b["top"]) and near(b["sessions"]["h"], b["sessions"]["head"])
    assert near(b["files"]["bottom"], b["bottom"]) and near(b["files"]["h"], b["room"] - b["sessions"]["h"])
    assert b["files"]["cut"] == 0                                            # every line in view


def test_4_all_folded_stand_on_top(seen):
    b = seen["case4"]                                                        # both folded
    # Catches: heads pushed to the bottom when nothing is open.
    assert near(b["sessions"]["top"], b["top"]) and all(near(b[s]["h"], b[s]["head"]) for s in ("sessions", "files"))
    assert b["files"]["bottom"] < b["bottom"] - 100                          # the room under them


def test_5_a_session_coming_or_going_does_not_move_the_folded_head(seen):
    before, comes, goes = seen["case1"], seen["case5"]["comes"], seen["case5"]["goes"]  # one row more, then less
    # Catches: a folded head that follows the last row up and down.
    for after in (comes, goes):                                              # each change
        assert after["files"]["head_top"] == before["files"]["head_top"]
    assert comes["sessions"]["end"] > before["sessions"]["end"] and goes["sessions"]["end"] == before["sessions"]["end"]
