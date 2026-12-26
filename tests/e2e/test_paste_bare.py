"""A paste that brings the page no text, on the fake app (scene `shell`) in headless Chrome: a file copied in a file
manager and pasted with Ctrl+Shift+V. The browser fires such a paste with no type in it, while the clipboard read as
text holds the file's path. Headless Chrome keeps its own clipboard, the desktop's is never read or written: it is
emptied here, and what the file manager offers as text is said by a stand-in `readText`. No session is started.

- In the session and in the Shell tab: the path is pasted, in the session as one piece, once.
- With no text there either: one line on the message line says so, and nothing is typed.
- A text's own paste asks nothing and goes in as before.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_paste_bare.py [--shots DIR]
"""
import asyncio                                                               # a moment for what must not come
import json                                                                  # values printed, and written into scripts

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.clip_page import SAID, clipboard_on, put                      # the message line; the clipboard
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, a row clicked
from tests.e2e.shell_tab_page import IN_TAB_SHELL, SHELL_TAB, TAB_SCREEN, click  # the Shell tab, its screen
from tests.e2e.test_paste_keys import ROW, TYPES                             # a running row; its terminal has the keys
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PATH = "/home/user/a plan.pdf"                                               # what the file manager offers as text
EMPTY = """navigator.clipboard.write([new ClipboardItem({'web text/x-file':
  new Blob(['x'], {type: 'web text/x-file'})})]).then(() => true)"""         # something that is no type of the page's
OFFERS = """((text) => { window.__asked = 0; window.__types = [];
  navigator.clipboard.readText = () => { window.__asked += 1; return Promise.resolve(text); };
  window.addEventListener('paste', (e) => window.__types.push([...e.clipboardData.types]), true); return true; })"""
SCREEN = "window.__ade.screen()"                                             # the session's rows


async def pasted(person, screen: str, text: str) -> dict:
    """Ctrl+Shift+V with a clipboard that shows the page no type; `text` is what it holds read as text."""
    page = person.page
    await page.eval(EMPTY); await page.eval(f"{OFFERS}({json.dumps(text)})")  # as after a copy in a file manager
    await person.key("V", CTRL | SHIFT); await asyncio.sleep(0.8)            # pressed; it arrives, or does not
    lines = [line.rstrip() for line in (await page.eval(screen)).split("\n") if line.strip()]
    return {"types": await page.eval("window.__types.at(0)"), "screen": lines, "said": await page.eval(SAID)}


async def checks(person, _app) -> dict:
    """The session, then the Shell tab: nothing there, the path, and last a text's own paste."""
    page, seen = person.page, {}
    await clipboard_on(person); await unfolded(person, ROW); await until(page, TYPES, 15.0)  # attached, with the keys
    await page.eval("new Promise((r) => window.__ade.widget().write('\\x1b[?2004h', () => r(1)))")  # it takes a paste as one
    seen["session none"] = await pasted(person, SCREEN, "")
    await person.shot("paste-bare-01-said")
    seen["session path"] = await pasted(person, SCREEN, PATH)
    await put(page, "words"); await page.eval("window.__asked = 0")          # a text of its own
    await person.key("V", CTRL | SHIFT); await asyncio.sleep(0.8)
    seen["session text"] = [await page.eval("window.__asked"), (await page.eval(SCREEN)).strip()]
    await click(person, SHELL_TAB); await until(page, IN_TAB_SHELL, 15.0)    # its shell runs, with the keys
    seen["shell none"] = await pasted(person, TAB_SCREEN, "")
    seen["shell path"] = await pasted(person, TAB_SCREEN, PATH)
    return seen


def test_a_paste_with_no_text_asks_the_clipboard_and_says_when_there_is_none(tmp_path, request):
    seen = run_pair(tmp_path, request, ("shell",), checks)
    print(json.dumps(seen, ensure_ascii=False))                              # every value, before any is judged
    bare = [seen[name]["types"] for name in ("session none", "session path", "shell none", "shell path")]
    assert bare == [[]] * 4                                                  # the paste this is about
    # Catches: a copied file pasted to nothing and in silence, in the session or in the shell; an empty paste sent.
    none = "paste: the clipboard holds no text"
    assert seen["session none"]["said"] == none and seen["shell none"]["said"] == none
    assert "200~" not in "".join(seen["session none"]["screen"])
    assert "".join(seen["session path"]["screen"]).endswith(f"^[[200~{PATH}^[[201~")
    assert "".join(seen["shell path"]["screen"]).count(PATH) == 1
    # Catches: a text's own paste that goes the long way round, or twice.
    assert seen["session text"][0] == 0 and seen["session text"][1].endswith("^[[200~words^[[201~")
