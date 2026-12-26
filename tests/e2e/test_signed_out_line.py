"""The bar's one line about accounts that are signed out (`js/problem_line`), in headless Chrome at 1440×900 on the
fake app. No coding CLI is run.

O1. (`signed_out`: Claude Code's second account, and Codex) One line counts them, `2 accounts are signed out open…`,
    drawn whole in the bar; `open…` is a button by its name and answers the pointer. One press opens the list of the
    accounts under the person's icon, both said as signed out there, and nothing of a session is opened.
O3. (the same) A line that comes while the pointer is over the list waits, so that no row moves away from under it: it
    is there as soon as the pointer has left the list, and after three seconds though it stays.
O2. (`unready_accounts`: Antigravity alone) The line says how to sign in, as it is written, and has no `open…`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_signed_out_line.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import holds, press                             # the box of the accounts; a real press
from tests.e2e.files_menu_page import move                                  # the pointer, no button
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = "#sessions .problem-open"                                             # the word that is pressed
LINE = """(() => { const p = document.querySelector('#sessions .problem'); if (!p || p.hidden) return null;
  const o = p.querySelector('.problem-open'), r = p.getBoundingClientRect(), bar = p.parentElement.getBoundingClientRect();
  return { words: p.textContent, inside: r.left >= bar.left && r.right <= bar.right && p.scrollWidth <= p.clientWidth,
    lines: document.querySelectorAll('#sessions .problem').length, open: o && [o.role, o.ariaLabel,
      getComputedStyle(o).cursor, o.getClientRects().length] }; })()"""      # the line as drawn
COLOUR = f"getComputedStyle(document.querySelector('{OPEN}')).color"         # the word's
SELECTED = "window.__ade.state().view.selected"                              # the row in front


async def counted(person, _app) -> dict:
    """O1: the line, the pointer on its word, a press."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager
    seen["line"] = await until(page, f"(l => l && l.open && l)({LINE})", 15.0)  # both were asked
    await person.shot("two-signed-out")
    seen["before"] = [await page.eval(COLOUR), await page.eval(SELECTED)]    # at rest
    await press(person, OPEN)                                                # the word
    seen["box"] = (await holds(page, "row Codex"))["lines"]                 # the accounts
    seen["after"] = [await until(page, f"(c => c !== {json.dumps(seen['before'][0])} && c)({COLOUR})", 3.0),
                     await page.eval(SELECTED)]                              # under the pointer still
    await person.shot("two-signed-out-open")
    return seen


PUSH = """((there) => import('./js/problem_line.js').then((m) => {
  m.draw(there ? window.__ade.state().rows_problem : null); window.__pushed = performance.now(); return 1; }))"""
TOP = "Math.round(document.querySelector('#sessions .row').getBoundingClientRect().top)"  # the first row's
SINCE = "(l => l && Math.round(performance.now() - window.__pushed))"        # milliseconds, once the line is there


async def waited(person, _app) -> dict:
    """O3: the line taken away and pushed again, the pointer over a row, then beside the list."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager
    await until(page, f"(l => l && l.open)({LINE})", 15.0)                   # both were asked
    row = await page.eval("(r => [r.left + r.width / 2, r.top + r.height / 2])"
                          "(document.querySelector('#sessions .row').getBoundingClientRect())")  # where a person aims
    await move(person, 1000, 500)                                            # beside the list
    seen["down"] = await page.eval(TOP)                                      # the line is there
    await page.eval(f"{PUSH}(false)")                                        # it goes at once
    seen["up"] = [await page.eval(LINE), await page.eval(TOP)]
    await move(person, *row)                                                 # a person aims
    await page.eval(f"{PUSH}(true)")
    seen["aimed"] = [await page.eval(LINE), await page.eval(TOP)]            # nothing moved
    await move(person, 1000, 500)                                            # away
    seen["left"] = [bool(await page.eval(LINE)), await page.eval(TOP)]       # there at once
    await page.eval(f"{PUSH}(false)"), await move(person, *row)              # gone; aiming again
    await page.eval(f"{PUSH}(true)")
    seen["stayed"] = await until(page, f"{SINCE}({LINE})", 6.0)              # though the pointer stays
    return seen


async def alone(person, _app) -> dict:
    """O2: the line of one account."""
    await unfolded(person)                                                   # the manager
    return await until(person.page, LINE, 15.0)                              # as drawn


def test_two_accounts_signed_out_are_one_line_that_opens_their_list(tmp_path, request):
    """O1, one run."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.signed_out"), counted)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line for each account, the first one's words alone, a line cut, a word no reader can press or name.
    assert seen["line"] == {"words": "2 accounts are signed out open…", "inside": True, "lines": 1,
                            "open": ["button", "open the list of the accounts", "pointer", 1]}, seen["line"]
    # Catches: a word that opens nothing, or a list where they are not said; a press that also opens a session.
    out = [one for one in seen["box"] if "| signed out |" in one]       # as the list says them
    assert out == ["row work | signed out | …", "row Codex | signed out | add | …"], seen["box"]
    assert seen["before"][0] != seen["after"][0] and seen["before"][1] == seen["after"][1], seen


def test_a_line_that_comes_under_the_pointer_waits_until_it_has_left(tmp_path, request):
    """O3, one run."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.signed_out"), waited)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a row that moves away while a person aims at it.
    assert seen["up"][1] < seen["down"] and seen["aimed"] == [None, seen["up"][1]], seen
    # Catches: a line that waits for ever, or that is not drawn once nobody aims.
    assert seen["left"] == [True, seen["down"]] and 2900 <= seen["stayed"] <= 4500, seen


def test_one_account_signed_out_says_how_as_before(tmp_path, request):
    """O2, one run."""
    line = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.unready_accounts"), alone)
    print(f"seen: {json.dumps(line, ensure_ascii=False)}")                   # before it is judged
    assert line["words"] == "Antigravity is not signed in: agy login open…" and line["open"][1] == "open the list of the accounts", line
