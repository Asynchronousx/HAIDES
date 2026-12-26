"""The page's part of the terminal's guards, in headless Chrome over the fake app (no session): a click attaches at
once; a large paste reaches the pane whole and the pane says only what the backend says; keys pressed while
↵'s open is on its way never run commands; a closed terminal socket stays said whatever the state pushes next;
a backend that ends is drawn as gone.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_review_page.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import signal                                                                # the fake app's end
import time                                                                  # a bounded wait across a reload
from pathlib import Path                                                     # the evidence folder

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_empty_window import fake_app                             # the fake app's process and address
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ATTACHED = "(() => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && t.session; })()"
NOTE = "(() => { const n = document.querySelector('.term-note'); return [n.hidden, n.textContent]; })()"
SAID = "document.querySelector('#keymenu .said').textContent"
CLOCKED = ("(() => { window.__t = {}; window.addEventListener('pointerdown', () => { window.__t.down = performance.now(); "
           "const tick = () => { const t = window.__ade.state().terminal; if (t.kind === 'attach' && t.alive) "
           "{ window.__t.up = performance.now(); } else { requestAnimationFrame(tick); } }; requestAnimationFrame(tick); "
           "}, { capture: true, once: true }); return true; })()")           # click to attach, timed in the page
PASTE = ("(() => { const t = document.querySelector('#term textarea'); const d = new DataTransfer(); "
         "d.setData('text/plain', 'x'.repeat(1100000)); t.dispatchEvent(new ClipboardEvent('paste', "
         "{clipboardData: d, bubbles: true, cancelable: true})); return true; })()")  # 1.1 MB through the widget
OPEN_THEN_S = ("(async () => { const s = document.getElementById('sessions'); s.focus(); "
               "const key = (k) => s.dispatchEvent(new KeyboardEvent('keydown', {key: k, bubbles: true, cancelable: true})); "
               "key('ArrowDown'); for (let i = 0; i < 100; i++) { const s = window.__ade.state(); "
               "if (s.view.selected === '00000001' && s.terminal.session === '00000001') break; "
               "await new Promise((r) => setTimeout(r, 5)); } const t = window.__ade.state().terminal; "
               "const resting = t.session === '00000001' && t.kind !== 'attach'; key('Enter'); key('s'); return resting; })()")
RECORD_SOCKETS = ("(() => { const W = window.WebSocket; window.__sockets = []; window.WebSocket = class extends W { "
                  "constructor(...a) { super(...a); window.__sockets.push(this); } }; })()")  # the page's sockets, kept
TERM_OPEN = ("(() => window.__sockets !== undefined && document.documentElement?.dataset.state === 'ready' && "
             "window.__sockets.some((s) => s.url.endsWith('/term') && s.readyState === 1))()")  # back, its socket open
CLOSE_TERM = "window.__sockets.find((s) => s.url.endsWith('/term')).close()"  # the terminal socket alone
SELECT_3 = ("fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
            "body: JSON.stringify({name: 'select', args: {session: '00000003'}})}).then((r) => r.ok)")  # a new state
CLOSED_NOTE = "the terminal socket closed: reload the page"                  # `js/terminal`'s old words, never written
TERM_REOPENED = ("(s => s.length >= 2 && s[s.length - 1].readyState === 1)"
                 "(window.__sockets.filter((s) => s.url.endsWith('/term')))")  # a new terminal socket, open


async def reload_recording_sockets(page) -> None:
    """Reload the page with its WebSockets kept in `window.__sockets` (no product change: the test's own script runs
    before the page's), and wait until it is back with its terminal socket open."""
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": RECORD_SOCKETS})  # every new document
    await page.send("Page.reload")                                           # the page again
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:                                            # until it is back
        try:
            if await page.eval(TERM_OPEN):                                   # drawn, its terminal socket open
                return                                                       # back
        except RuntimeError:                                                 # the old document is going
            pass                                                             # asked again
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError("the page did not come back with its terminal socket")  # a failure, not a hang


async def checks(person, app) -> dict:
    """The five checks in order; what each found."""
    seen, page = {}, person.page                                             # what was found; the page
    await person.key("q", CTRL)                                              # the reserved chord: the list
    await until(page, "!document.getElementById('bar').hidden")              # shown
    await page.eval(CLOCKED)                                                 # the click is timed
    await click_row(person, "00000002")                                      # a click on a running row
    await until(page, "window.__t.up !== undefined")                         # attached
    seen["click_ms"] = await page.eval("window.__t.up - window.__t.down")    # how long it took
    await person.shot("review-01-click-attached")
    await person.click_cell(2, 2)                                            # into the terminal: this page owns it
    await page.eval(PASTE)                                                   # a 1.1 MB paste
    await asyncio.sleep(3.0)                                                 # it travels and comes back from cat
    seen["after_paste"] = (await page.eval(NOTE), await page.eval(ATTACHED),
                           await page.eval("document.documentElement.dataset.state"))  # the pane, the pty, the page
    await person.type("zz")                                                  # the person goes on typing
    seen["typed_after"] = await person.wait_screen(lambda s: "zz" in s, timeout=20.0) is not None  # it arrived
    await person.shot("review-02-large-paste-whole")
    seen["resting"] = await page.eval(OPEN_THEN_S)                           # ↵ then `s` at once
    await asyncio.sleep(1.5)                                                 # any stop would have answered
    seen["said_after_open"] = await page.eval(SAID)                          # no «stop: …»
    await page.eval("document.getElementById('sessions').focus()")           # the list again
    await page.key("s", 0, "s")                                              # `s` with nothing pending: stop
    seen["said_control"] = await until(page, SAID)                           # the fake app refuses, said
    await person.shot("review-03-keys-while-opening")
    await reload_recording_sockets(page)                                     # the closed-socket words
    await page.eval(CLOSE_TERM)                                              # the terminal socket closes, the page stays
    await until(page, TERM_REOPENED, 5)                                      # opened again by itself
    assert await page.eval(SELECT_3) is True                                 # the selection moves: states are pushed
    await until(page, "window.__ade.state().view.selected === '00000003'")  # and drawn
    await asyncio.sleep(1.0)                                                 # the rest's pushes, drawn as well
    seen["note_after_close"] = await page.eval(NOTE)                         # the note as the state says it
    await person.shot("review-04-terminal-socket-closed")
    app.send_signal(signal.SIGTERM)                                          # the backend ends
    await until(page, "document.documentElement.dataset.link === 'reconnecting'", 15)  # the page says so after 2 s
    seen["closed_mark"] = await page.eval("getComputedStyle(document.body, '::before').content")  # drawn
    await person.shot("review-05-backend-gone")
    return seen                                                              # for the assertions


def test_the_page_against_the_reviews_findings(tmp_path, request):
    """The click, the paste, ↵ then `s`, the closed socket, the backend's end, in a real browser over the fake app."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await fake_app()                                          # the fixture's three rows, cat -v
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person, app)                                 # the five checks
        finally:
            await person.stop()                                              # Chrome ends
            if app.returncode is None:                                       # still running (a check failed early)
                app.send_signal(signal.SIGTERM)                              # ended
            assert await asyncio.wait_for(app.wait(), 15) == 0               # cleanly
    seen = asyncio.run(body())                                               # one run
    assert seen["click_ms"] < 350, seen["click_ms"]                          # at once: well under the 400 ms rest
    (hidden, text), attached, page_state = seen["after_paste"]               # the large paste
    assert attached == "00000002" and page_state == "ready" and (hidden, text) == (True, "")  # whole, socket open
    assert seen["typed_after"] is True                                       # typing goes on
    assert seen["resting"] is True and "stop:" not in seen["said_after_open"]  # `s` ran no command
    assert seen["said_control"] == "stop: the fake app stops no session"     # (a stop is said when it runs)
    assert CLOSED_NOTE not in seen["note_after_close"], seen["note_after_close"]  # no words: it opened again
    assert seen["closed_mark"] not in ("none", "")                           # the backend's end, drawn
