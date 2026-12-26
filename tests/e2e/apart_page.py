"""What the checks of a session's own window share (`test_apart_page`, `test_apart_notice`): what the scene's parent was
asked, and the own window's page, a second page of the browser at the address with `?apart=<id>`."""
from __future__ import annotations

import asyncio                                                               # pauses
import json                                                                  # the parent's file

from tests.e2e.groups_page import point                                      # a point on a row, as laid out now
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.test_window import until                                      # a page condition

ATTACHED = "(t => t.kind === 'attach' && t.alive && !t.card)(window.__ade.state().terminal)"  # a terminal in the pane
WINDOW = """(() => { window.adeHost = { chooseFolder: () => Promise.resolve({ path: null }) };
  const parse = JSON.parse; JSON.parse = (...given) => { const v = parse(...given); if (v && v.type === 'state')
    Object.assign(v.state, { keys: { ...v.state.keys, ...%s } }, %s); return v; }; })()"""  # the app's window; pushes, changed
LIVE = "!!window.__ade && !!window.__ade.state() && document.documentElement.dataset.state === 'ready'"  # a page that draws


def asked(tmp) -> dict:
    """What the parent was asked, whole."""
    found = sorted(tmp.glob("ade-fake-app-*/windows.json"))                  # one app
    return json.loads(found[0].read_text()) if found else {"apart": [], "raised": []}  # nothing yet


async def raised(tmp, key: str) -> list:
    """The window raised last, once it is that of `key` (`""`: the main one), or after five seconds."""
    for _ in range(50):                                                      # bounded
        if asked(tmp)["raised"][-1:] == [key]:                               # asked for
            break
        await asyncio.sleep(0.1)                                             # a pause
    return asked(tmp)["raised"][-1:]


async def own_page(person, key: str):
    """The session `key` sent out from the main page, and the page of its window, its terminal drawn."""
    answer = await command(person.page, "out", {"session": key})             # as `js/apart_out.show`
    assert answer["ok"], answer
    href = await person.page.eval("location.href")                           # under the secret
    page = await person.chrome.new_page(f"{href}?apart={key}")               # as the shell opens it
    assert await person.wait_ready(page=page)                                # drawn
    await until(page, ATTACHED, 15.0)                                        # attached there
    return page


async def on_row(page, key: str, part: str = "") -> "tuple[float, float]":
    """A point on a row of the list, or on a part of it, brought into sight first."""
    await page.eval("(document.querySelector(`#sessions [data-key=${JSON.stringify(%s)}]`).scrollIntoView("
                    "{block: 'center'}), 1)" % json.dumps(key))              # the list may be longer than its room
    return await point(page, key, part)                                      # where it is drawn now


async def loaded_with(page, source: str) -> None:
    """The page loaded again with `source` run before its own scripts."""
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": source})  # at every load from now on
    await page.eval("(document.documentElement.dataset.old = '1')")          # the document that goes
    await page.send("Page.reload")
    await until(page, f"!!document.documentElement && !document.documentElement.dataset.old && {LIVE}", 20)  # drawn


async def windowed(page, keys: "dict | None" = None, **state) -> None:
    """The main page as the app's window has it, which can open others; each push with these keys, and these parts, over
    its own."""
    await loaded_with(page, WINDOW % (json.dumps(keys or {}), json.dumps(state)))
