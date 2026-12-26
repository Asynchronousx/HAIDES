"""The look of the whole window, on the fake app with the scene `whole` at the
drawn 1440×900: the bar balanced (the person's word, rather than a share of 3 to 2): the guide's Files tree,
which fits, takes what its rows need, and Sessions' list, which does not, takes the rest; a palette's name has its first letter raised; the
pane has no outline. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_whole_look.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.settings_page import unfold                                   # a folding row opened
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LISTS = ("(() => { const h = (s) => document.querySelector(s).getBoundingClientRect().height;"
         " const tree = document.querySelector('#files .tree > .list-body'), lines = [...tree.children];"
         " const lines_h = lines.length ? lines[lines.length - 1].getBoundingClientRect().bottom"
         " - lines[0].getBoundingClientRect().top : 0;"
         " const dividers = [...document.querySelectorAll('#bar > .bar-divider')].filter((d) => !d.hidden)"
         ".reduce((a, d) => a + d.getBoundingClientRect().height, 0);"
         " return {tree: [Math.round(h('#files .tree > .list-body') * 10) / 10, Math.round(lines_h * 10) / 10],"
         " tree_more: !document.querySelector('#files .tree > .list-more').hidden,"
         " sessions_over: document.querySelector('#sessions .rows').classList.contains('list-overflow'),"
         " left: Math.round((h('#bar') - dividers - h('#sessions') - h('#files')) * 10) / 10,"
         " foot: parseFloat(getComputedStyle(document.getElementById('bar')).paddingBottom)}; })()")
                                                                             # the tree's room and its lines' height;
                                                                             # Sessions overflowing; the room left


async def look_checks(person, app) -> dict:
    """The lists' heights, the pane's outline, the palettes' names."""
    seen, page = {}, person.page                                             # what was found; the page
    await unfolded(person, "0000000d")                                       # the look's third row
    await until(page, "!!document.querySelector('#files .tree-line')")      # its tree drawn
    seen["lists"] = await page.eval(LISTS)                                   # Sessions' rows' room, the tree's
    seen["outline"] = await page.eval("getComputedStyle(document.getElementById('pane')).borderTopWidth")  # no outline
    await click(person, ".tb-settings")                                    # the settings panel
    await unfold(person, "Theme")                                            # the palettes, closed at opening
    seen["names"] = await until(page, "(() => { const n = [...document.querySelectorAll('.settings-themes "
                                      ".settings-name')].map((e) => e.innerText); return n.length && n; })()")
    return seen                                                              # for the assertions


def test_the_lists_split_and_the_names_raised(tmp_path, request):
    """The balance between the lists; `Haides`, `Haides-light`, `Dark`, `Light`; no outline."""
    seen = run_pair(tmp_path, request, ("whole",), look_checks)
    lists = seen["lists"]                                                    # px
    # Catches: a split that does not follow the balance: the tree given less than its lines (a line
    # cut, its `… n more`), Sessions not the one that overflows, or room left unused under the sections, but for the
    # 4 px of the bar's foot (bar.css).
    assert lists["tree"][0] >= lists["tree"][1] - 1 and lists["tree_more"] is False, lists
    assert lists["sessions_over"] is True and abs(lists["left"] - lists["foot"]) <= 0.5, lists  # the room left is the foot
    assert seen["outline"] == "0px"                                            # no outline
    assert seen["names"] == ["Haides", "Haides-light", "Dark", "Light"]          # the first letter raised by the sheet
