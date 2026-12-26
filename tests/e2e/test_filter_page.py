"""The filter's line, in headless Chrome on the fake app with the scene
`hidden`: `/` opens the line; typing narrows the rows, the head says `n of m`; the `history` line and its entries show
when a hidden entry matches; ↑ ↓ ↵ work across both; a selected row that stops matching stays selected; a push does
not rewrite the field; Esc closes it and the whole list is back; with the line closed nothing of it is drawn. No
session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.hidden import GONE, HELD, LISTED, OTHER, sid         # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DRAWN = """({line: (l => l ? !l.hidden : null)(document.querySelector('#sessions .filter-line')),
  field: (f => f ? f.value : null)(document.querySelector('#sessions .filter-field')),
  rows: [...document.querySelectorAll('#sessions .row')].map((r) => [r.dataset.key, r.getAttribute('aria-posinset')]),
  count: document.querySelector('#sessions .section-head .dim').textContent,
  history: !!document.querySelector('#sessions .filter-history'),
  hidden: [...document.querySelectorAll('#sessions .filter-hidden')].map((r) => [r.dataset.sid, r.classList.contains('chosen')]),
  selected: window.__ade.state().view.selected})"""                        # the list as drawn


async def typed(person, text: str) -> None:
    """Type `text` in the field, then let the push answer."""
    await person.type(text)                                                  # key by key, as a person types
    await settle(0.8)                                                        # the debounce and the push


async def open_and_narrow(person) -> dict:
    """`/`, then words that narrow the rows, then words only hidden entries hold."""
    page, seen = person.page, {}                                             # the page; per case
    seen["closed"] = await page.eval(DRAWN)                                  # nothing of it
    await person.key("/"); await settle(0.6)                                 # the line
    seen["opened"] = [await page.eval(DRAWN), await page.eval("document.activeElement.className")]
    await typed(person, "e2")                                                # OTHER only
    seen["e2"] = await page.eval(DRAWN)
    await person.shot("filter-01-rows")
    await command(page, "collapse", {"section": "files", "collapsed": True})  # a push, the field focused
    await person.type("x"); await command(page, "collapse", {"section": "files", "collapsed": False})
    await settle(0.8)
    seen["pushed"] = (await page.eval(DRAWN))["field"]                       # not rewritten by the push
    await person.key("Backspace"); await settle(0.8)                         # `e2` again
    for _ in range(3):
        await person.key("Backspace")
    await typed(person, "hidden")                                            # only hidden entries hold it
    seen["hidden"] = await page.eval(DRAWN)
    return seen


async def across_both(person) -> dict:
    """`garden`: every row and every hidden entry; ↓ over the rows then the history, ↵ restores; Esc closes."""
    page, seen = person.page, {}                                             # the page; per case
    for _ in range(6):
        await person.key("Backspace")
    await typed(person, "garden")                                            # every row, every hidden entry
    seen["garden"] = await page.eval(DRAWN)
    await person.shot("filter-02-history")
    await person.key("ArrowDown"); await settle(0.4); await person.key("ArrowDown"); await settle(0.4)  # the rows
    seen["rows"] = (await page.eval(DRAWN))["selected"]
    await person.key("ArrowDown"); await settle(0.4)                         # past the last row: the history
    seen["into"] = (await page.eval(DRAWN))["hidden"][:2]
    await page.eval(TAKE)
    await person.key("Enter"); await settle(1.0)                             # restore the highlighted entry
    seen["restore"] = await page.eval(TAKE)
    await typed(person, "zz")                                                # the selected row stops matching
    seen["unmatched"] = (await page.eval(DRAWN))["selected"]
    await page.eval(TAKE)                                                    # the text sent while typing
    await person.key("Escape"); await settle(0.8)                            # closed
    seen["esc"] = [await page.eval(DRAWN), await page.eval(TAKE)]
    return seen


async def checks(person, _app) -> dict:
    """The list, the line opened from it."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT)                                                    # every command and its arguments
    return {"narrow": await open_and_narrow(person), "both": await across_both(person)}


def test_the_filter_narrows_the_list_and_the_history_and_esc_gives_the_list_back(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("hidden",), checks)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    n, b = seen["narrow"], seen["both"]                                      # the two parts
    # Catches: a permanent bar, or a line that does not take the keys.
    assert n["closed"]["line"] is False and n["closed"]["count"] == "2" and n["closed"]["history"] is False
    assert n["opened"][0]["line"] is True and n["opened"][1] == "filter-field"
    # Catches: rows left in that do not match, numbers of the whole list, a count of the whole list.
    assert n["e2"]["rows"] == [[OTHER, "1"]] and n["e2"]["count"] == "1 of 2" and n["pushed"] == "e2x"
    assert n["hidden"]["rows"] == [] and n["hidden"]["history"] is True
    assert [h[0] for h in n["hidden"]["hidden"]] == [sid(k) for k in GONE]   # HELD's name is its listed one
    # Catches: ↓ that stops at the last row, ↵ that opens instead of restoring a hidden entry.
    assert b["garden"]["rows"] == [[LISTED, "1"], [OTHER, "2"]] and b["rows"] == OTHER
    assert b["into"] == [[sid(HELD), True], [sid(GONE[0]), False]]
    assert b["restore"] == [["restore", {"session_id": sid(HELD)}]]
    # Catches: a selection moved when its row stops matching; Esc that leaves the list narrowed.
    assert b["unmatched"] == HELD
    assert b["esc"][0]["line"] is False and b["esc"][0]["count"] == "3" and b["esc"][1] == [["filter", {}]]
