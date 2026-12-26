"""«Show in the file manager» where a file manager comes forward only for the program in front, in headless Chrome at
1440×900 on the fake app (the scene `files_behind`) with a stand-in for the app's own window (`window.adeHost`, put on the
page before its scripts run, as `test_shell_bridge_page.py` does): each way to ask goes to that window once, with the
absolute path, and the backend shows nothing; when the window cannot, and in a plain browser, the backend does.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_show_in_folder.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # the Ctrl modifier bit
from tests.e2e.files_menu_page import CHECKOUT, SAID, SCENES, choose, click, press, ready, told  # the rows, their menu
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_link_click import SEGS, rest_on                          # a name in the terminal's text
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.update_page import again                                      # a new page life

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WINDOW = """window.__host = []; window.__can = true;
window.adeHost = { chooseFolder: () => Promise.resolve({ path: null }),
  showItem: (place) => { window.__host.push(place); return Promise.resolve(window.__can); } };"""  # it says it did, or not
SHOWN = "window.__host.splice(0)"                                            # what the window was asked for since
ENTRY = "Show in the file manager"                                           # the menu's
FILE = "README.md"                                                           # a row of the scene, and a name on the screen


async def asked(page, app) -> dict:
    """What the window and the backend's file manager were asked for since the last look, and the message line."""
    return {"backend": await told(app), "window": await page.eval(SHOWN), "said": await page.eval(SAID)}


async def ways(person, app) -> dict:
    """The menu, a Ctrl+click on the row, one on the name in the session's text; then a window that cannot; then none."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": WINDOW})  # from the page's next life on
    await again(page)                                                        # with the window's bridge
    await ready(person)                                                      # a session, its files
    assert await press(person, FILE), FILE                                   # its menu, open
    await choose(person, ENTRY)                                              # the entry
    seen["menu"] = await asked(page, app)
    await click(person, FILE, CTRL)                                          # the row itself
    seen["row"] = await asked(page, app)
    await page.eval("(window.__ade.focus(), 1)")                             # the keys to the session
    await person.type(f"see {FILE} ")                                        # echoed as text
    _grid, at = await rest_on(person, FILE)                                  # the pointer on it
    await until(page, SEGS, 5.0)                                             # underlined: the backend knows it
    await (await person.front()).mouse(at[2], at[3], modifiers=CTRL)         # pressed and released
    seen["text"] = await asked(page, app)
    await page.eval("(window.__can = false, 1)")                             # a window that cannot
    await click(person, FILE, CTRL)                                          # asked once more
    seen["cannot"] = await asked(page, app)
    await page.eval("(delete window.adeHost, 1)")                            # as in a browser
    await click(person, FILE, CTRL)                                          # asked once more
    seen["browser"] = await asked(page, app)
    return seen


def test_each_way_to_ask_goes_to_the_window_in_front(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, (*SCENES, "files_behind"), ways)      # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    full, line = f"{CHECKOUT}/{FILE}", f"REVEALED {CHECKOUT}/{FILE}"         # the path; the backend's showing of it
    # Catches: a file manager that opens behind the app from one of the ways, or twice; a word on the message line.
    for way in ("menu", "row", "text"):
        assert seen[way] == {"backend": [], "window": [full], "said": ""}, way
    # Catches: a window that cannot show it, and nothing seen at all; a page in a browser that waits for a window.
    assert seen["cannot"] == {"backend": [line], "window": [full], "said": ""}
    assert seen["browser"] == {"backend": [line], "window": [], "said": ""}
