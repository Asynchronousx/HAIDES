"""↓ and ↑ in a formatted file that has the keys, in headless Chrome on the fake app with the scenes of the views: they
are the file's, as in its text, and never bring another session in front. A table scrolls; in a JSON file they go to the
branches in sight, and scroll where there is none.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_formatted_arrows.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_line_ref import DRAWN                                    # the stand-in's screen
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.two_views_page import press                                   # a real press
from tests.e2e.views_page import GUIDE, SCENES, formatted, shown             # a view opened
from tests.fakes.scenes.views import MANY, TABLE                             # thousands of branches; of cells

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = "(v => [v.selected, v.file])(window.__ade.state().view)"              # the session in front, the open file
BODY = "document.querySelector('#filepane .file-body')"                      # what scrolls
BRANCH = "Number(document.activeElement.dataset.branch ?? -1)"               # the branch that has the keys


async def table(person, page) -> dict:
    """A press in it, then ↓ and ↑."""
    await shown(person, TABLE); await press(person, "#filepane .sheet tbody tr:nth-child(5) td"); await settle(0.3)
    before, tops = await page.eval(OPEN), [await page.eval(f"{BODY}.scrollTop")]
    for key in ("ArrowDown", "ArrowDown", "ArrowUp"):
        await person.key(key); await settle(0.4)
        tops.append(await page.eval(f"{BODY}.scrollTop"))
    return {"stays": before == await page.eval(OPEN) == [GUIDE, TABLE], "tops": tops}


async def tree(person, page) -> dict:
    """The keys in its body, ↓ twice and ↑; then from far down, its branch out of sight."""
    await shown(person, MANY); await page.eval(f"{BODY}.focus()")
    went = []
    for key in ("ArrowDown", "ArrowDown", "ArrowUp"):
        await person.key(key); await settle(0.2)
        went.append(await page.eval(BRANCH))
    await page.eval(f"{BODY}.scrollTop = 900"); await settle(0.4)
    await person.key("ArrowDown"); await settle(0.4)
    return {"stays": await page.eval(OPEN) == [GUIDE, MANY], "went": went, "far": await page.eval(BRANCH),
            "top": await page.eval(f"{BODY}.scrollTop")}


async def body(person, _app) -> dict:
    """Both, formatted."""
    page = person.page                                                       # the page
    await unfolded(person, GUIDE); await until(page, DRAWN)                  # the guide in front
    await formatted(page, "csv", "json")
    return {"table": await table(person, page), "tree": await tree(person, page)}


def test_the_arrows_of_a_formatted_file_are_the_file_s(tmp_path, request):
    # Catches: a person who reads a table, presses ↓ to read on, and has another session in front of them; a JSON file
    # whose branches no key reaches; one that jumps back to a branch left far above.
    seen = run_pair(tmp_path, request, SCENES, body)                         # one run
    print(json.dumps(seen, ensure_ascii=False))
    (start, one, two, back), went = seen["table"]["tops"], seen["tree"]["went"]
    assert seen["table"]["stays"] and start < one < two and back < two, seen
    assert seen["tree"]["stays"] and went[0] == went[2] and went[1] > went[0] >= 0, seen
    assert seen["tree"]["far"] > went[1] and abs(seen["tree"]["top"] - 900) < 60, seen
