"""The clicked row in Files takes the selected look (the person: «we do not have highlight on file click
(nor artifact …)»), in headless Chrome on the fake app, scene `whole`, the guide attached. No session is started.

A file clicked in the tree: its row drawn as a selected session's row (the raised band, the accent's marker with
    its aura); another file clicked: the look moves to it; a folder's row never takes it; the file pane closed: no row.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_open_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import guide_in_list                              # the guide attached, the list's keys
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = """(() => [...document.querySelectorAll('#files .open-row')].map((e) => {
  const c = getComputedStyle(e); return [e.dataset.path, c.backgroundColor, c.boxShadow]; }))()"""
CLICK = "((sel) => (document.querySelector(sel).click(), 1))"               # a click on a row, as a press sends it


async def checks(person, _app) -> dict:
    """Each press, and the row that has the look after it."""
    page, seen = person.page, {}                                             # page 1; what was found
    await guide_in_list(person)                                              # the guide attached
    seen["roles"] = {n: await page.eval(f"{ROLE}({n!r})") for n in ("raised", "accent", "text")}
    await page.eval(f"{CLICK}('#files .tree-line[data-path=\"README.md\"]')")  # a file
    seen["first"] = await until(page, f"(o => o.length && o)({OPEN})")       # its row
    await page.eval(f"{CLICK}('#files .tree-line.dir[data-path=\"docs\"]')")  # a folder, opened
    await until(page, "!!document.querySelector('#files .tree-line[data-path=\"docs/style.md\"]')", 10)
    seen["folder"] = await page.eval(OPEN)                                   # still the file's row only
    await page.eval(f"{CLICK}('#files .tree-line[data-path=\"docs/style.md\"]')")  # another file
    seen["second"] = await until(page, f"(o => o.length && o[0][0] === 'docs/style.md' && o)({OPEN})")
    await command(page, "close-file")                                        # the file pane closed
    seen["closed"] = await until(page, f"(o => o.length === 0 && 'none')({OPEN})")
    return seen                                                              # for the assertions


def test_the_clicked_row_takes_the_selected_look(tmp_path, request):
    """One run."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role = seen["roles"]                                                     # the roles
    look = lambda path: [path, role["raised"], seen["first"][0][2]]          # a row with the selected look
    # Catches: no look on the open file's row, or a marker in another colour than the accent.
    assert seen["first"] == [look("README.md")] and seen["first"][0][2].startswith(f"{role['accent']} 2px 0px 0px 0px inset, ")
    # Catches: a folder's row taking the look, or the look kept on the file no longer shown.
    assert (seen["folder"], seen["second"], seen["closed"]) == ([look("README.md")], [look("docs/style.md")], "none")
