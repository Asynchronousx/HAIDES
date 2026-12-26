"""A resting row says no words (the person: «if "your turn" really needs to stay when it isn't doing nothing and the
grey dot already state that the session isnt doing anything»), in headless Chrome on the fake app with the scene
`dots` at 1440×900: the two rows whose model words are «your turn» (`IDLE`, `DONE`) draw their second line as their
folder alone, with nothing after it, in the list and in the session switcher (opened by ↓ at the start, where the
list is not shown); every other row keeps its words after its folder; the hover still begins «your turn: …». No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_quiet_rows.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.facts_page import row_facts                                   # what a rest of the pointer says
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.switcher_page import blurred, opened                          # the keys on the page; the box drawn
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.dots import APPROVAL, BUSY, DONE, ELSEWHERE, IDLE, STOPPED  # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FOLDER = "dots"                                                              # every row's folder, by its name
SECOND = """((sel) => Object.fromEntries([...document.querySelectorAll(sel)].filter((e) => e.dataset.key).map((e) =>
  [e.dataset.key, e.querySelector('.where').innerText.replace(/\\s+/g, ' ').trim()])))"""  # each row's second line, by key


async def checks(person, _app) -> dict:
    """The switcher from the start, then the list."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, "window.__ade.state().rows.length === 6 && !!document.querySelector('.start-act')", 15.0)
    await blurred(page)                                                      # the keys on the page
    await person.key("ArrowDown"); await opened(page)                        # the switcher, the list not shown
    seen["switcher"] = await page.eval(f"{SECOND}('#app > .switcher .switch-entry')")  # its entries
    await person.shot("quiet-rows-01-switcher")
    await person.key("Escape")                                               # closed
    await unfolded(person)                                                   # the manager
    await until(page, "document.querySelectorAll('#sessions .row').length === 6", 10.0)  # the six rows drawn
    seen["list"] = await page.eval(f"{SECOND}('#sessions .row')")            # its rows
    seen["facts"] = await row_facts(page)                                    # the hover's words, one for both
    await person.shot("quiet-rows-02-list")
    return seen                                                              # for the assertions


def test_a_resting_row_draws_its_folder_alone(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("dots",), checks)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for where in ("list", "switcher"):                                       # both draw the list's rule
        lines = seen[where]                                                  # by key
        # Catches: «your turn» still drawn, or anything else after the folder.
        assert lines[IDLE] == FOLDER and lines[DONE] == FOLDER, (where, lines)
        # Catches: the words of a row that works, needs the person, ended or runs elsewhere dropped with them.
        assert lines[BUSY] == f"{FOLDER} working" and lines[STOPPED] == f"{FOLDER} stopped", lines
        assert lines[APPROVAL].startswith(f"{FOLDER} needs approval"), lines
    # Catches: the hover no longer saying what the dot means once the words are gone.
    assert seen["facts"][IDLE]["state"].startswith("at rest: nothing is running")
    assert seen["facts"][DONE]["state"] == "your turn: it finished"
    assert seen["list"][ELSEWHERE] == f"{FOLDER} open in another terminal"   # the interactive row's words
