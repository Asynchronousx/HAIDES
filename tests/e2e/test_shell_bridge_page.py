"""The folder field with a host window: the app's own window puts `window.adeHost` on the page
before its scripts run, and the browse control asks it for the desktop's folder dialog instead of the backend's
`pick-folder`. On the fake app in headless Chrome at 1440×900, with NO dialog of the backend's (no scene: its
`folder_dialog` is false). The harness puts a stand-in `adeHost` on the page before it loads
(`Page.addScriptToEvaluateOnNewDocument`, as `test_notify_page.py` does; no hook in the page): the control is drawn at
the end of the field in the list of `in`; the dialog is asked with the field's text made absolute by `folders`; a press
meanwhile says «the folder dialog is already open» (the stand-in answers as `shell/folder.js` does); the chosen folder
is taken as `~/…`, as `pick-folder`'s is, and the list closes; a cancel says nothing; a refusal's words are said;
`pick-folder` is never sent. Without a host window, `has()` is false and nothing changes
(`test_folder_dialog_page.py` keeps today's two cases).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_shell_bridge_page.py [--shots DIR]
"""
import asyncio                                                               # pauses
import time                                                                  # a bounded wait

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.new_session_page import holds, press_line, record, sent       # New session as drawn; what it sends
from tests.e2e.resume_page import OPEN_NEW                                   # `+`
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
STAND_IN = """window.__host = { asked: [], open: false, answers: [{ path: '/home/user/work/zephyr' }, { path: null },
  { error: 'the folder dialog could not open' }] };
window.adeHost = { chooseFolder: (start) => { const h = window.__host; h.asked.push(start);
  if (h.open) return Promise.resolve({ error: 'the folder dialog is already open' });
  h.open = true; const next = h.answers.shift();
  return new Promise((done) => setTimeout(() => { h.open = false; done(next); }, 1000)); } };"""  # as folder.js answers
CONTROL = """(() => { const c = document.querySelector('.panel-new .other-box .browse');
  return c && c.offsetParent ? [c.title, c.getAttribute('aria-label')] : null; })()"""  # drawn, or not
BROWSE = ".panel-new .other-box .browse"                                     # the control
FIELD = "document.querySelector('.other-folder').value"                      # what the field holds
HAS = "import('./js/shell_bridge.js').then((m) => m.has())"                  # the page module's own answer


async def with_host(person) -> None:
    """The stand-in before the page's scripts, then a reload; back once the new document has drawn a state."""
    page = person.page                                                       # the page
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": STAND_IN})  # every new document
    await page.send("Page.reload")                                           # the page again
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:                                            # until it is back
        try:
            if await page.eval("window.__host !== undefined && document.documentElement?.dataset.state === 'ready'"):
                await page.viewport(1440, 900)                               # the drawn window's size
                return                                                       # back, with the stand-in
        except RuntimeError:                                                 # the old document is going
            pass                                                             # asked again
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError("the page did not come back with the stand-in")     # a failure, not a hang


async def host_window(person, app) -> dict:
    """Without a host first (has() false), then with the stand-in: chosen (pressed twice), cancelled, refused."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    seen["has-before"] = await page.eval(HAS)                                # no host window
    await with_host(person)                                                  # the stand-in, then the page again
    seen["has"] = await page.eval(HAS)                                       # now one
    seen["backend-dialog"] = await page.eval("window.__ade.state().settings.folder_dialog")  # still none
    await page.eval(OPEN_NEW); await holds(page, "p.lines.length > 1")       # New session
    await record(page)                                                       # what the page sends, from here
    await press_line(person, "in")                                           # its list: the keys in the field
    seen["control"] = await page.eval(CONTROL)
    await person.type("~/work/"); await asyncio.sleep(0.5)                   # where the dialog opens
    await click(person, BROWSE)                                              # opened: held a second
    seen["choosing"] = (await holds(page, "p.dim === 'choosing a folder…'", 3.0))["dim"]
    await click(person, BROWSE)                                              # a second press meanwhile
    seen["again"] = (await holds(page, "p.dim === 'the folder dialog is already open'", 3.0))["dim"]
    seen["chosen"] = (await holds(page, "p.open === null"))["folder"]        # taken, the list closed
    await person.shot("shell-bridge-chosen")
    await press_line(person, "in"); await holds(page, "p.dim === '↵ keeps ~/work/zephyr'")  # its list again: a cancel
    await click(person, BROWSE)                                              # asked at the home
    await holds(page, "p.dim === 'choosing a folder…'", 3.0)
    kept = await holds(page, "p.dim !== 'choosing a folder…'")               # as it was
    seen["cancel"] = [kept["dim"], kept["open"], kept["folder"], await page.eval(FIELD)]
    await click(person, BROWSE)                                              # a refusal
    seen["failed"] = (await holds(page, "p.dim === 'the folder dialog could not open'"))["dim"]
    seen["asked"] = await page.eval("window.__host.asked")                   # every start the dialog was given
    seen["sent"] = await sent(page, "pick-folder", "start")                  # neither
    return seen                                                              # for the assertions


def test_the_browse_control_asks_the_host_window(tmp_path, request):
    """The folder picker through the host window's bridge."""
    seen = run_pair(tmp_path, request, (), host_window)                      # no dialog of the backend's
    # Catches: a page that believes a host window is there in a plain browser (the run from source would change).
    assert (seen["has-before"], seen["has"], seen["backend-dialog"]) == (False, True, False)
    # Catches: the control hidden where only the host window has a dialog.
    assert seen["control"] == ["Choose a folder…"] * 2
    # Catches: a press that says nothing while the dialog is open, or a second press not said in the dialog's words.
    assert (seen["choosing"], seen["again"]) == ("choosing a folder…", "the folder dialog is already open")
    # Catches: the chosen folder written absolute (a value says it as it is read, as pick-folder's), or not taken.
    assert seen["chosen"] == "~/work/zephyr"
    # Catches: the dialog given `~/…` (it does not read `~`), or an empty field given anything but "" (the home).
    assert seen["asked"] == ["/home/user/work/", "/home/user/work/", "", ""]
    # Catches: a cancel that says something or changes the folder; a refusal not said; the backend's dialog asked.
    assert seen["cancel"] == ["↵ keeps ~/work/zephyr", "in", "~/work/zephyr", ""], seen["cancel"]
    assert seen["failed"] == "the folder dialog could not open"
    assert seen["sent"] == []                                                # no pick-folder, no start
