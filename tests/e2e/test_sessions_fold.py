"""«Sessions» folds its list, and neither label is underlined (the person: «Session does not fold yet
and it's still underlined when selecting it»), in headless Chrome on
the fake app with the scene `whole` at the drawn 1440×900 (the first start's palette, 13 px, zoom 100, square): a click on
the label sends `collapse sessions`; while folded the rows and `… n more` are hidden, the head stays whole, and
Files, the last open section, takes the room (the balanced bar);
the fold survives a reload; a second click brings the rows back where they were. No session
is started.

The head's parts are read as its children: the plus, the pencil, the history's control and the filter's control stand
in one group (one child), every one a sign of the family with no words, as is the chevron that hides the bar, so the head
reads "" for the group and "" for the chevron.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sessions_fold.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the scene's third row
COMMAND = ("((name, args) => fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
           "body: JSON.stringify({name, args})}).then((r) => r.json()))")    # one command, as the page sends it
SEEN = """(() => { const r = (e) => e.getBoundingClientRect(), one = (v) => Math.round(v * 10) / 10;
  const rows = [...document.querySelectorAll('#sessions .row')].filter((e) => e.offsetParent).map((e) => [e.dataset.key, one(r(e).top)]);
  const more = document.querySelector('#sessions .list-more'), tree = r(document.querySelector('#files .tree .list-body'));
  const head = [...document.querySelector('#sessions .section-head').children].filter((e) => e.offsetParent
    && !e.classList.contains('need-waited')).map((e) => e.innerText.trim());  // the wait, a minute on, read apart (ad74d8)
  const lines = [...document.querySelectorAll('#files .tree .list-body > *')], files = r(document.getElementById('files'));
  return {rows, more: !!more.offsetParent, tree: [one(tree.top), one(tree.height)], head,
          tree_end: lines.length ? one(r(lines[lines.length - 1]).bottom) : null,
          under: one(r(document.getElementById('bar')).bottom - files.bottom),
          foot: parseFloat(getComputedStyle(document.getElementById('bar')).paddingBottom),
          collapsed: window.__ade.state().view.collapsed}; })()"""             # the list, its hint, the tree, the head,
                                                                             # its last line's end, the room under all
LINES = ("[...document.querySelectorAll('#sessions .section-head .label:not(.need-room)')]"
         ".map((e) => [e.textContent, getComputedStyle(e).textDecorationLine])")  # each label's decoration


async def checks(person, _app) -> dict:
    """Open, the focus in the list; folded by a click; after a reload; open again by a second click."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the guide's row selected
    await until(page, "!!(window.__ade.state().panels.files || {}).listings")  # its tree read
    await page.eval(f"{COMMAND}('ls', {{session: {GUIDE!r}, path: 'guide'}})")  # two levels down
    await until(page, "!!document.querySelector('#files .tree-line[data-path^=\"guide/\"]')")  # its second level drawn
    await page.eval("document.getElementById('sessions').focus()")           # the focus in the list
    await frames(page)                                                       # the bar's split, measured with the level
    seen["lines"] = await page.eval(LINES)                                   # no underline on either label
    seen["open"] = await page.eval(SEEN)                                     # as drawn before the fold
    await click(person, "#sessions .label-sessions")                         # the fold
    seen["folded"] = await until(page, f"(s => s.collapsed.includes('sessions') && !s.rows.length && s)({SEEN})")
    await person.shot("fold-01-folded")
    again = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a reload
    assert await person.wait_ready(page=again)                               # booted
    seen["reload"] = await until(again, f"(s => !s.rows.length && document.getElementById('sessions').classList"
                                        f".contains('collapsed') && s)({SEEN})")  # still folded
    await person.chrome.close_page(again)                                    # gone
    await click(person, "#sessions .label-sessions")                         # open again
    seen["again"] = await until(page, f"(s => !s.collapsed.includes('sessions') && s.rows.length && s)({SEEN})")
    await person.shot("fold-02-open-again")
    return seen                                                              # for the assertions


def test_sessions_folds_by_its_label_and_no_label_is_underlined(tmp_path, request):
    """The fold of mock-04, kept by the backend's view; no focus underline."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: «Sessions» and «n need you» underlined while the list holds the focus (none is drawn).
    assert seen["lines"] == [["Sessions", "none"], ["edit", "none"], ["2 need you", "none"]]  # the tag, hidden
    # Catches (row 1): a label that folds nothing, rows or their hint left on screen while folded, or a head that
    # loses a part (`+`, «n need you», the arrow; the count fits beside the label at this width: the label is one pixel above the body size).
    folded = seen["folded"]                                                  # after the click
    assert folded["collapsed"] == ["sessions"] and folded["rows"] == [] and folded["more"] is False
    assert folded["head"] == seen["open"]["head"] == ["SESSIONS", "8", "", "", "2 need you", "", ""]  # the count "8"; `+`: the group
                                                                             # of the five icon controls; ""
                                                                             # the spacer
    # Catches: the section keeping its share of the bar while folded, or a tree cut:
    # the tree's room starts right under the head (the scene's Files head is one line, so the room starts
    # at 147: the top bar's 36 and the 4 under it, then 40 + 31 + 28 + 8, within 2 px) and holds
    # its last line; the room it does not need is its own, as the last open section: nothing is left under it but the
    # 4 px of the bar's foot, which bring its last line onto the terminal's (bar.css, `test_foot_line`).
    top, height = folded["tree"]                                             # px
    assert abs(top - 147) <= 2 and top + height >= folded["tree_end"] - 1, folded
    assert abs(folded["under"] - folded["foot"]) <= 0.5, folded             # the room under Files is the bar's foot
    # Catches: a fold the backend keeps but a reload does not draw.
    assert seen["reload"]["rows"] == [] and seen["reload"]["tree"] == folded["tree"]
    # Catches: rows that come back elsewhere than where they were.
    assert seen["again"]["rows"] == seen["open"]["rows"] and seen["again"]["tree"] == seen["open"]["tree"]
