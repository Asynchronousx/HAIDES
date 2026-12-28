"""The window's browser checks against the fake app (no session is started): headless Chrome, real key and mouse
events. The rows of the fixture are listed with their states; selecting a row shows the terminal; typed keys come
back from `cat`; Shift+Enter arrives as a line feed; a resize reaches the pty; a second page does not write.
A screenshot of each lands in the test's folder, or under `--shots DIR`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_window.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
import time                                                                  # deadlines
from pathlib import Path                                                     # the evidence folder

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.native_page import NOT_ABOVE                                  # a row not scrolled out above its list
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_empty_window import fake_app                             # the fake app's process and address

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = (f"[...document.querySelectorAll('#sessions .row')].filter({NOT_ABOVE})"
        ".map((r) => [r.dataset.key, r.innerText.replace(/\\s+/g, ' ').trim()])")  # what the list shows


async def until(page, expression: str, timeout: float = 10.0):
    """Evaluate `expression` in the page until it is truthy; its value, or an assertion error at the deadline."""
    end = time.monotonic() + timeout                                         # bounded
    while time.monotonic() < end:                                            # until the deadline
        value = await page.eval(expression)                                  # now
        if value:                                                            # holds
            return value                                                     # seen
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError(f"never held: {expression}")                        # a failure, not a hang


async def frames(page) -> None:
    """Two animation frames of the page, awaited: what the page measures one frame after a change is then done (the
    terminal fitted to its pane's new box, the left bar's split after a fold)."""
    await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")  # two


async def click_row(person, key: str) -> None:
    """A real click in the middle of the row `key`."""
    box = await person.page.eval(f"(() => {{ const r = document.querySelector('#sessions .row[data-key={json.dumps(key)}]')"
                                 ".getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    await (await person.front()).mouse(box[0], box[1])                       # pointer pressed and released


async def window_checks(person) -> dict:
    """The six checks, in the order a person meets them; what was seen, as plain values."""
    seen, page = {}, person.page                                             # what the checks found; page 1
    await person.shot("01-first-start")                                      # the session alone, nothing selected
    await person.key("q", CTRL)                                              # the reserved chord, focus in the terminal
    await until(page, "!document.getElementById('bar').hidden")              # the manager unfolded
    seen["focus_in_list"] = await until(page, "document.getElementById('sessions').contains(document.activeElement)")
    seen["rows"] = await until(page, ROWS)                                   # the list as drawn
    await person.shot("02-rows-listed")
    await click_row(person, "00000002")                                      # select a row by a click
    seen["attached"] = await until(page, "(() => { const t = window.__ade.state().terminal; "
                                         "return t.kind === 'attach' && t.alive && t.session; })()")
    await person.shot("03-row-selected-terminal-shown")
    await person.click_cell(2, 2)                                            # into the terminal: this page owns it
    await person.type("hello")                                               # typed keys
    seen["echo"] = await person.wait_screen(lambda s: "hello" in s)          # back from cat
    await person.shot("04-typed-keys-back-from-cat")
    await person.type("x1")                                                  # then an Enter, a Shift+Enter
    await person.key("Enter")                                                # a carriage return: cat -v shows ^M
    await person.type("x2")
    await page.key("Enter", SHIFT, "\r")                                     # the page's line feed; `keypress` fires too
    await person.type("x3")
    seen["shift_enter"] = await person.wait_screen(lambda s: "x3" in s)      # the screen after both
    await person.shot("05-shift-enter-is-a-line-feed")
    before = await page.eval("window.__ade.state().terminal.cols")           # the pty's columns
    seen["cols_reached"] = await person.resize_cols(70)                      # a narrower window
    seen["resized"] = await until(page, "(() => { const s = window.__ade.state().terminal; "
                                        f"return s.cols !== {before} && s.cols === window.__ade.size().cols "
                                        "&& [s.cols, s.rows]; })()")          # the backend told the pty
    await person.shot("06-resize-reached-the-pty")
    seen["second"] = await second_page(person)                               # a second page
    return seen                                                              # for the assertions


async def second_page(person) -> dict:
    """Open the same window in a second page; text it pastes (no key, no pointer press: it does not own the
    size) never reaches the pty; what page 1 types shows in both."""
    href = await person.page.eval("location.href")                           # under the secret
    two = await person.chrome.new_page(href)                                 # a second page
    assert await person.wait_ready(page=two)                                 # booted
    await two.eval("(() => { const t = document.querySelector('#term textarea'); const d = new DataTransfer(); "
                   "d.setData('text/plain', 'zzz'); t.dispatchEvent(new ClipboardEvent('paste', "
                   "{clipboardData: d, bubbles: true, cancelable: true})); })()")  # the widget's own paste handler
    await asyncio.sleep(1.0)                                                 # it would have arrived by now
    pasted = await person.screen()                                           # page 1's screen
    await person.shot("07-second-page-pasted-nothing-arrived")
    await person.type("ok")                                                  # page 1 types
    shown_two = await person.wait_screen(lambda s: "ok" in s, page=two)      # drawn by page 2 too
    await person.shot("08-second-page-draws-page-1s-keys", page=two)
    return {"pasted": pasted, "shown_two": shown_two}                        # for the assertions


def test_window_against_the_fake_app(tmp_path, request):
    """The fixture's rows with their states; a selected row's terminal; keys back from cat; Shift+Enter a line
    feed; a resize told to the pty; a second page that does not write."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await fake_app()                                          # serving the fixture's three rows
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await window_checks(person)                               # the six checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())                                               # one run
    assert seen["rows"] == [["00000003", "made-up text 3 ● project-1 working"],
                            ["00000002", "made-up text 2 ● project-1"],
                            ["00000001", "made-up text 1 ● project-1"]]  # their states, as listed: at rest, no words
    assert seen["focus_in_list"] is True                                     # the reserved chord put the focus there
    assert seen["attached"] == "00000002"                                    # the clicked row's terminal
    assert "hello" in seen["echo"]                                           # typed keys came back
    lines = seen["shift_enter"].split("\n")                                  # the screen's rows
    at = next(i for i, line in enumerate(lines) if "x1^Mx2" in line)         # Enter arrived as a carriage return
    assert lines[at + 1].strip() == "x3"                                     # Shift+Enter as a line feed: a new row
    assert "^J" not in seen["shift_enter"] and "x2^M" not in seen["shift_enter"]  # nor anything else
    assert abs(seen["cols_reached"] - 70) <= 1 and seen["resized"][0] == seen["cols_reached"]  # the pty's size
    assert "zzz" not in seen["second"]["pasted"]                             # page 2's paste never arrived
    assert "ok" in seen["second"]["shown_two"]                               # page 1's keys drawn in page 2
    assert len(list(evidence.glob("*.png"))) >= 8                            # a screenshot of each
