"""The application's own menu, as the page hears it (`ade/web/js/app_menu.js`), in headless Chrome on the fake app
(scene `whole`). A stand-in `adeHost` put before the page's scripts keeps the page's listener, and each entry is chosen
through it as the app's window does on the one system that has such a menu; the menu itself is
`shell/test/unit/menu.test.js`'s.

M1. From a session: «Settings…» opens the settings, which have the keys; Esc gives them back to the session.
M2. A panel that is open already is left as it is: what was typed in New session stays, and nothing is built again.
M3. From one panel to another, by the menu alone: each closes the one before.
M4. While the window's own question stands nothing opens; and a word that is none of the three does nothing.
M5. In a page with no such window nothing listens, and the page starts as ever.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_app_menu_page.py [--shots DIR]
"""
import json                                                                  # a list into the page

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_closing_page import FOCUS, GONE, GUIDE, LOSE, TWO        # who has the keys; the window's question
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOST = """window.adeHost = { chooseFolder: () => Promise.resolve({ path: null }),
  onClosing: (ask) => { window.__ask = ask; }, closing: () => Promise.resolve(true),
  onMenu: (told) => { window.__menu = told; } };"""                          # the window, with a menu
READY = "(d => !!d && !d.dataset.old && d.dataset.state === 'ready')(document.documentElement)"  # the new document
PANEL = """(() => { const p = document.querySelector('#panel'); if (!p || p.hidden) return null;
  return { keys: p.contains(document.activeElement), kept: p.querySelector('[data-kept]') !== null }; })()"""  # shown
SHOWN = """(() => { window.__shown = [];
  document.addEventListener('ade:panel-shown', (e) => window.__shown.push(e.detail)); return 1; })()"""  # each one told
KEEP = "(document.querySelector('#panel').firstElementChild.setAttribute('data-kept', '1'), 1)"  # marks what is built
PROMPT = "document.querySelector('#panel textarea').value"                   # what is typed in New session


async def chosen(page, word: str) -> dict:
    """One entry of the menu; the panels told of since, and the one that is shown."""
    await page.eval(f"(window.__shown.length = 0, window.__menu({word!r}), 1)")  # as the window tells it
    await settle(0.3)                                                       # drawn
    return {"told": await page.eval("window.__shown.slice()"), "panel": await page.eval(PANEL),
            "keys": await page.eval(FOCUS)}


async def by_the_menu(person, _app) -> dict:
    """M5, then M1 to M4 with the window there."""
    page, seen = person.page, {}                                             # the page; what was found
    seen["none"] = await page.eval("window.__menu === undefined")            # M5: the page is there, nobody listens
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": HOST})  # from the page's next life on
    await page.eval("(document.documentElement.dataset.old = '1')")          # the document that goes
    await page.send("Page.reload")
    await until(page, READY, 20)
    await unfolded(person, GUIDE); await page.eval(SHOWN)                    # the list, a session in the pane
    await page.eval("(window.__ade.focus(), 1)")                             # M1: the keys to the session
    await until(page, f"{FOCUS} === 'term'", 5)
    seen["settings"] = await chosen(page, "settings"); await person.shot("menu-settings")
    await page.eval(KEEP); seen["again"] = await chosen(page, "settings")    # M2
    await person.key("Escape"); await settle(0.3)
    seen["back"] = [await page.eval(PANEL), await page.eval(FOCUS)]
    seen["new"] = await chosen(page, "new")
    await person.type("tidy the made-up reports"); await page.eval(KEEP)     # typed in its field
    seen["new-again"] = [await chosen(page, "new"), await page.eval(PROMPT)]
    seen["help"] = await chosen(page, "help")                                # M3
    seen["from-help"] = await chosen(page, "settings")
    await person.key("Escape"); await settle(0.3)
    seen["other"] = [await chosen(page, word) for word in ("history", "page:edit", "", "stop")]  # M4: none of the three
    await page.eval(f"{LOSE}({json.dumps(TWO)})")                            # something would be lost
    await page.eval("(window.__ask(), 1)"); await until(page, f"!{GONE}", 5)  # the window asks
    seen["asked"] = [await chosen(page, "settings"), await page.eval(GONE)]
    return seen


def test_an_entry_of_the_menu_opens_its_panel_and_never_twice(tmp_path, request):
    """Would catch: «Settings…» of a Mac's menu that does nothing, one that throws away a prompt being written, one that
    leaves the keys nowhere once closed, or a panel opened under the question of a closing window."""
    seen = run_pair(tmp_path, request, ("whole",), by_the_menu)              # every value read once
    assert seen["none"], seen                                                # M5
    assert seen["settings"]["told"] == ["settings"] and seen["settings"]["panel"]["keys"], seen["settings"]  # M1
    assert seen["back"] == [None, "term"], seen["back"]                      # the session has them again
    assert seen["again"]["told"] == [] and seen["again"]["panel"]["kept"], seen["again"]  # M2: the same one
    assert seen["new"]["told"] == ["new"] and seen["new"]["panel"]["keys"], seen["new"]
    again, typed = seen["new-again"]                                         # asked for once more
    assert again["told"] == [] and again["panel"]["kept"] and typed == "tidy the made-up reports", seen["new-again"]
    assert seen["help"]["told"][-1] == "help" and seen["from-help"]["told"][-1] == "settings", seen  # M3
    assert all(one["told"] == [] and one["panel"] is None for one in seen["other"]), seen["other"]  # M4
    asked, gone = seen["asked"]                                              # under the window's question
    assert asked["told"] == [] and asked["panel"] is None and gone is False, seen["asked"]
