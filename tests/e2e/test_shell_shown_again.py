"""A shell of the Shell tab whose pane was wider for a while, left for another session and shown again, on the fake app in
headless Chrome: it stands as it was left (`js/term_replay`). Its stand-in is the fake composition's `cat -v` in raw
mode: what is typed comes back as text. No session and no shell of the person is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_shell_shown_again.py
"""
import json                                                                  # what was found, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import attached                                    # a row attached
from tests.e2e.shell_tab_page import IN_TAB_SHELL, SHELL_TAB, TAB_RUNNING, TAB_SCREEN, VIEW_TAB, click, has  # the tab
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE, TWO = "00000002", "00000003"                                            # two running rows of the default fixture
LINE = "the first of them " * 6 + "end"                                      # 111 letters: longer than the narrow pane
SELECTED = "window.__ade.state().view.selected"                              # as pushed


async def left_and_back(person, _app) -> list:
    """A long line typed on a wide pane, one more word on a narrow one, another session looked at and this one again:
    the shell's rows before and after, twice."""
    page, seen = person.page, []                                             # page 1; what was found
    await attached(person, ONE)                                              # the session, its terminal live
    await click(person, SHELL_TAB)                                           # its shell
    await until(page, f"{VIEW_TAB} === 'shell' && {TAB_RUNNING} && {IN_TAB_SHELL}", 15)  # it runs, the keys in it
    await page.viewport(1900, 900)                                           # wide: the line on one row
    await until(page, f"{TAB_SCREEN}.length >= 0 && window.innerWidth === 1900")  # drawn
    await page.eval("new Promise((done) => setTimeout(done, 400))")          # its shell told: 120 ms after the change
    await person.type(LINE)                                                  # typed
    await until(page, has(TAB_SCREEN, LINE), 10)                             # drawn on one row
    for width, word in ((1100, " then"), (1500, " and")):                    # narrower than the line; between the two
        await page.viewport(width, 900)                                      # the window's edge moved
        await page.eval("new Promise((done) => setTimeout(done, 400))")      # its shell told
        await person.type(word)                                              # drawn on that grid
        await until(page, has(TAB_SCREEN, word.strip()), 10)                 # there
        left = await page.eval(TAB_SCREEN)                                   # as it is left
        await click_row(person, TWO)                                         # another session
        await until(page, f"{SELECTED} === {TWO!r} && !{TAB_RUNNING}", 10)   # with no shell of its own
        await click_row(person, ONE)                                         # and back
        await until(page, f"{SELECTED} === {ONE!r} && {VIEW_TAB} === 'shell' && {TAB_RUNNING}", 10)  # on its tab again
        await until(page, has(TAB_SCREEN, word.strip()), 10)                 # its tail written
        seen.append([left, await page.eval(TAB_SCREEN)])                     # both
    await person.type("typed")                                               # its bytes go to the shell again
    seen.append(bool(await until(page, has(TAB_SCREEN, "typed"), 10)))       # drawn
    return seen                                                              # for the assertions


def test_a_shell_stands_as_it_was_left_whatever_width_its_pane_had(tmp_path, request):
    # Catches: a shell drawn again on the grid of now alone: rows wrapped that were not, on Windows the cursor rows away
    # from the prompt; a widget left on a grid of its past; a shell that is typed into no more after it.
    narrow, between, typed = run_pair(tmp_path, request, ("shell",), left_and_back)  # one run
    print(f"seen: {json.dumps([narrow, between, typed])}")                   # every row
    assert narrow[0] == narrow[1] and between[0] == between[1]               # the same rows
    assert typed                                                             # it goes on
