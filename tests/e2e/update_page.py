"""What the update line's browser checks share: a stand-in host window put on the page before its
scripts (`Page.addScriptToEvaluateOnNewDocument`, as `test_updates_row.py` does), which counts every call it receives
and holds each answer back until the check gives it (`window.__host.check(answer)`, `.install(answer)`; the progress
through the listener the page gave at the check, `window.__host.listener({percent})`); a reload (a new page life);
the line and the message line as drawn; pushes that change nothing of the line.
"""
from __future__ import annotations

import asyncio                                                               # pauses
import json                                                                  # values written into page scripts
import time                                                                  # a bounded wait

from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_window import until                                      # a page condition

STAND_IN = """window.__host = { checks: 0, installs: 0, listener: null, check: null, install: null };
window.adeHost = { chooseFolder: () => Promise.resolve({ path: null }),
  checkForUpdates: (onEvent) => { const h = window.__host; h.checks += 1; h.listener = onEvent;
    return new Promise((done) => { h.check = done; }); },
  installUpdate: () => { const h = window.__host; h.installs += 1;
    return new Promise((done) => { h.install = done; }); } };"""            # every answer held back
LINE = """(() => { const left = document.querySelector('#keymenu .menu-left'), l = left.querySelector('.update-line');
  const c = l && l.querySelector('.update-install');
  return {nodes: left.childNodes.length, words: l && l.querySelector('.update-words').textContent, title: l && l.title,
    parts: l ? l.children.length : null, control: c && c.textContent, hint: c && c.title,
    markup: l && l.querySelectorAll('b').length,
    drawn: !!l && l.getClientRects().length > 0, said: document.querySelector('#keymenu .said').textContent,
    calls: window.__host ? [window.__host.checks, window.__host.installs] : null}; })()"""  # the line as drawn
WATCH_SAID = """(() => { window.__said = []; new MutationObserver(() => window.__said.push(
  document.querySelector('#keymenu .said').textContent)).observe(document.querySelector('#keymenu .said'),
  {childList: true, characterData: true, subtree: true}); return 1; })()"""  # every message said from now on
INSTALL = "document.querySelector('#keymenu .update-install')"               # the one control
PUSHES = ("session", "diff")                                                 # two tabs: a push each, the line unchanged


async def with_host(page) -> None:
    """The stand-in before the page's scripts from now on, then a new page life."""
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": STAND_IN})  # every new document
    await again(page)                                                        # the page again, with it


async def again(page) -> None:
    """A reload (a new page life: a new check); back once the new document has drawn a state."""
    await page.send("Page.reload")                                           # the page again
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:                                            # until it is back
        try:
            if await page.eval("document.documentElement?.dataset.state === 'ready' && "
                               "(window.adeHost === undefined || window.__host !== undefined)"):
                await page.viewport(1440, 900)                               # the drawn window's size
                return                                                       # back
        except RuntimeError:                                                 # the old document is going
            pass                                                             # asked again
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError("the page did not come back")                       # a failure, not a hang


async def line(page) -> dict:
    """The line, the message line and the stand-in's counts, as drawn now."""
    return await page.eval(LINE)                                             # plain values


async def checked(page, answer: dict) -> dict:
    """The page's one check answered with `answer` (it waits for the check to be asked); the line once drawn."""
    await until(page, "window.__host.check !== null")                        # asked
    await page.eval(f"(window.__host.check({json.dumps(answer)}), 1)")       # answered
    await asyncio.sleep(0.4)                                                 # drawn
    return await line(page)                                                  # as drawn


async def answer_install(page, answer: dict) -> dict:
    """The pending install answered with `answer`; the line once drawn."""
    await until(page, "window.__host.install !== null")                      # asked
    await page.eval(f"(window.__host.install({json.dumps(answer)}), 1)")     # answered
    await asyncio.sleep(0.4)                                                 # drawn
    return await line(page)                                                  # as drawn


async def progress(page, event: str) -> dict:
    """One progress event on the check's listener (`event` is page script: `{percent: NaN}` passes as it is)."""
    await page.eval(f"(window.__host.listener({event}), 1)")                 # as the shell sends it
    await asyncio.sleep(0.3)                                                 # drawn
    return await line(page)                                                  # as drawn


async def pushes(page, count: int = 10) -> None:
    """`count` pushes that change nothing of the line (the Diff tab and back, in turn)."""
    for i in range(count):                                                   # each one a push
        await command(page, "tab", {"tab": PUSHES[i % 2]})                   # the tab shown
        await asyncio.sleep(0.15)                                            # pushed and drawn
    await command(page, "tab", {"tab": "session"})                           # the session's tab at the end
    await asyncio.sleep(0.3)                                                 # drawn


async def setting(page, name: str, value: str) -> None:
    """The person's setting `name` set to `value`, waited until pushed."""
    await command(page, "setting", {"name": name, "value": value})           # as the panel's row sends it
    await until(page, f"window.__ade.state().settings.values[{json.dumps(name)}] === {json.dumps(value)}")
