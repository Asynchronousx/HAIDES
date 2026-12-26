"""Desktop notifications in the page, in headless Chrome on the fake app with the
scene `notices` (a restart moves a row to «needs approval» or «your turn»). No real notification is ever made: a
stand-in of the test's own is installed before the page's scripts, then the page reloaded (as `test_review_page`
does): it records each `Notification` built and each permission asked, lets the test set the permission,
`document.hidden`, `visibilityState` and `hasFocus()` (firing `visibilitychange`), records `window.focus()`, every
error thrown, and every command sent with its arguments.

Checked: hidden and granted, one notification per event, its tag the event's number, its title and body as the state
gives them; in front none, and a later hide shows nothing old; a reload shows nothing old; the click sends `select`
with exactly `{session}` and asks the window forward; the permission `default` makes no notification, says its words
once in the key menu's message line (never with no event, never again at a second event), and a later grant shows no
passed event; with no `Notification` in the browser nothing is thrown and the list is still drawn; the settings line
shows the value and its note, and a click on the chosen `all` sends `setting` and asks the permission once.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_notify_page.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed
import time                                                                  # a bounded wait across a reload

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_settings import click                                    # a real click on an element
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.notices import ASKS, ENDS                            # the scene's two moving rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
STAND_IN = """(() => {
  const note = {made: [], asked: [], focused: 0, errors: [], hidden: false, focus: true, sent: [], said: 0};
  window.__note = note;
  class Stand {
    constructor(title, options) { this.title = title; this.options = options || {}; this.closed = false; note.made.push(this); }
    close() { this.closed = true; }
    static requestPermission() { note.asked.push(Stand.permission); return Promise.resolve(Stand.permission); }
  }
  Stand.permission = PERMISSION; note.Stand = Stand;
  if (PRESENT) { window.Notification = Stand; }
  else { Object.defineProperty(window, 'Notification', {value: undefined, configurable: true, writable: true}); }
  Object.defineProperty(document, 'hidden', {get: () => note.hidden, configurable: true});
  Object.defineProperty(document, 'visibilityState', {get: () => (note.hidden ? 'hidden' : 'visible'), configurable: true});
  document.hasFocus = () => note.focus;
  window.focus = () => { note.focused += 1; };
  note.set = (hidden, focus) => { note.hidden = hidden; note.focus = focus;
    document.dispatchEvent(new Event('visibilitychange')); return true; };
  window.addEventListener('error', (e) => note.errors.push(String(e.message)));
  window.addEventListener('unhandledrejection', (e) => note.errors.push(String(e.reason)));
  const f = window.fetch;
  window.fetch = (url, opts) => { try { const b = JSON.parse((opts && opts.body) || 'null');
    if (b && b.name) note.sent.push([b.name, b.args]); } catch (e) {} return f(url, opts); };
})()"""                                                                      # the test's own, before the page's
WATCH_SAID = """(() => { const s = document.querySelector('#keymenu .said');
  new MutationObserver(() => { window.__note.said += 1; }).observe(s, {childList: true, characterData: true, subtree: true});
  return true; })()"""                                                       # each time the line is written
MADE = "window.__note.made.map((n) => ({title: n.title, body: n.options.body, tag: n.options.tag}))"
EVENTS = "window.__ade.state().events.map((e) => ({number: e.number, title: e.title, body: e.body, key: e.key}))"
SAID = "document.querySelector('#keymenu .said').textContent"                # the key menu's message line
LINE = """(() => { const l = [...document.querySelectorAll('.settings-line')].find((e) =>
  e.querySelector('.settings-word').textContent === 'Notifications'); if (!l) return null;
  const note = l.nextElementSibling; return {words: l.innerText.replace(/\\s+/g, ' ').trim(),
  chosen: [...l.querySelectorAll('.chosen')].map((b) => b.textContent), place: [...document.querySelectorAll('.settings-line')].indexOf(l),
  note: note && note.classList.contains('settings-notify-note') ? note.textContent : null}; })()"""
MISSING = "a notification could not be shown: the browser has not allowed them (settings › Notifications)"
NONE = "a notification could not be shown: this browser has no desktop notifications"
NOTE_DEFAULT = "not allowed by the browser yet: a click on needs you or all asks it"


async def install(person, permission: str = "granted", present: bool = True) -> None:
    """The stand-in before the page's scripts, then a reload; back once the new document has drawn a state."""
    page = person.page                                                       # page 1
    source = STAND_IN.replace("PERMISSION", json.dumps(permission)).replace("PRESENT", json.dumps(present))
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": source})  # every new document
    await page.send("Page.reload")                                           # the page again
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:                                            # until it is back
        try:
            if await page.eval("window.__note !== undefined && document.documentElement?.dataset.state === 'ready'"):
                await page.viewport(1440, 900)                               # the drawn window's size
                return                                                       # back, with the stand-in
        except RuntimeError:                                                 # the old document is going
            pass                                                             # asked again
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError("the page did not come back with the stand-in")     # a failure, not a hang


async def restart(page, key: str) -> None:
    """A restart of a row from the page (the scene moves it to its next state), answered ok."""
    assert (await command(page, "restart", {"session": key}))["ok"]          # read at once by the restart


async def events_count(page, n: int) -> list:
    """Wait until the state carries `n` events; them."""
    return await until(page, f"(e => e.length === {n} && e)({EVENTS})", 10.0)  # as pushed


async def shown(person, _app) -> dict:
    """Granted: hidden, two events, the click; in front, then hidden again; a reload."""
    page, seen = person.page, {}                                             # the page; what was found
    await install(person, "granted")                                         # allowed
    await page.eval("window.__note.set(true, false)")                        # hidden, not in front
    await restart(page, ASKS)                                                # «needs you»
    seen["one"] = await until(page, f"(m => m.length === 1 && m)({MADE})")   # one notification
    seen["events_one"] = await events_count(page, 1)                         # and its event
    await restart(page, ENDS)                                                # «finished»
    seen["two"] = await until(page, f"(m => m.length === 2 && m)({MADE})")   # two
    seen["events_two"] = await events_count(page, 2)                         # their events
    await page.eval("window.__note.made[0].onclick({})")                     # the person clicks the first bubble
    seen["selected"] = await until(page, f"window.__ade.state().view.selected === {json.dumps(ASKS)} && "
                                         "window.__ade.state().view.selected")  # selected
    seen["sent_select"] = await page.eval("window.__note.sent.filter((s) => s[0] === 'select')")
    seen["focused"], seen["closed"] = await page.eval("[window.__note.focused, window.__note.made[0].closed]")
    await page.eval("window.__note.set(false, true)")                        # in front
    await restart(page, ASKS)                                                # working
    await restart(page, ASKS)                                                # «needs you» again
    await events_count(page, 3)                                              # a third event
    await settle(1.0)                                                        # drawn
    seen["in_front"] = len(await page.eval(MADE))                            # no bubble for it
    await page.eval("window.__note.set(true, false)")                        # hidden again
    await settle(2.5)                                                        # two polls
    seen["hidden_again"] = len(await page.eval(MADE))                        # nothing old
    await person.shot("notify-01-shown")
    await page.send("Page.reload")                                           # a reload
    await install_wait(person)                                               # back, the stand-in fresh
    await page.eval("window.__note.set(true, false)")                        # hidden at once
    await settle(2.5)                                                        # two polls
    seen["after_reload"] = len(await page.eval(MADE))                        # nothing old
    seen["errors"] = await page.eval("window.__note.errors")                 # nothing thrown
    return seen                                                              # for the assertions


async def install_wait(person) -> None:
    """Wait for the reloaded document with the stand-in (already installed on every new document)."""
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:                                            # until it is back
        try:
            if await person.page.eval("window.__note !== undefined && window.__note.made.length === 0 && "
                                      "document.documentElement?.dataset.state === 'ready'"):
                return                                                       # back
        except RuntimeError:                                                 # going
            pass                                                             # asked again
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError("the page did not come back")                       # a failure, not a hang


def test_hidden_and_granted_shows_each_event_once_and_a_click_selects(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, ("notices",), shown)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    first, second = seen["events_two"]                                       # as the state gives them
    # Catches: a notification with other words than the backend's, or a tag that is not the event's number (two
    # open pages would show two bubbles, or a reload would take a new event as shown).
    assert seen["one"] == [{"title": "made-up asks needs you", "body": "notices, needs approval", "tag": first["number"]}]
    assert seen["two"][1] == {"title": "made-up ends finished", "body": "notices, your turn", "tag": second["number"]}
    assert (first["title"], first["key"], second["key"]) == ("made-up asks needs you", ASKS, ENDS)
    assert first["number"].endswith("-1") and second["number"].endswith("-2")  # numbered in order
    # Catches: a click that opens (wakes) the session, sends anything but the row, or leaves the window behind.
    assert seen["sent_select"] == [["select", {"session": ASKS}]] and seen["selected"] == ASKS
    assert seen["focused"] == 1 and seen["closed"] is True
    # Catches: a bubble while the person looks at the window, an old event shown on a later hide or after a reload.
    assert (seen["in_front"], seen["hidden_again"], seen["after_reload"]) == (2, 2, 0)
    assert seen["errors"] == []


async def withheld(person, _app) -> dict:
    """The permission `default`: no event, then two; the settings line; a grant afterwards."""
    page, seen = person.page, {}                                             # the page; what was found
    await install(person, "default")                                         # not allowed yet
    await page.eval(WATCH_SAID)                                              # the line's writes counted
    await page.eval("window.__note.set(true, false)")                        # hidden, not in front
    await settle(3.0)                                                        # three polls, no event
    seen["no_event"] = await page.eval(SAID)                                 # nothing said
    await restart(page, ASKS)                                                # «needs you»
    seen["said"] = await until(page, f"(t => t.length > 0 && t)({SAID})")    # said
    await restart(page, ENDS)                                                # «finished»
    await events_count(page, 2)                                              # a second event
    await settle(1.0)                                                        # drawn
    seen["writes"], seen["made"] = await page.eval("window.__note.said"), len(await page.eval(MADE))
    await page.eval("window.__note.set(false, true)")                        # back in front
    await command(page, "unfold")                                            # the key menu shown
    await until(page, "!document.getElementById('keymenu').hidden")          # unfolded
    await click(person, ".tb-settings")                                    # the settings panel
    seen["line"] = await until(page, f"(l => l && l.note && l)({LINE})")     # its line and note (Alerts: shown)
    await person.shot("notify-02-settings-line")
    await page.eval("([...document.querySelectorAll('.settings-line .settings-btn.chosen')].find((b) => b.innerText.trim() === 'all').scrollIntoView({block: 'center'}), 1)")  # in the panel's view, as a wheel would
    await click(person, ".settings-line .settings-btn.chosen", "all")        # the chosen one, clicked
    seen["sent_setting"] = await until(page, "(s => s.length && s)(window.__note.sent.filter((s) => s[0] === 'setting'))")
    await settle(0.5)                                                        # asked
    seen["asked"] = await page.eval("window.__note.asked")                   # the permission asked
    await person.key("Escape")                                               # the panel closed
    await page.eval("window.__note.Stand.permission = 'granted'; window.__note.set(true, false)")  # granted, hidden
    await restart(page, ASKS)                                                # working: a push, no event
    await settle(1.5)                                                        # drawn
    seen["after_grant"] = len(await page.eval(MADE))                         # the passed events stay passed
    await restart(page, ASKS)                                                # «needs you» again
    seen["new_after_grant"] = await until(page, f"(m => m.length === 1 && m)({MADE})")  # shown now
    return seen                                                              # for the assertions


def test_without_the_permission_the_line_says_so_once_and_the_settings_line_asks(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, ("notices",), withheld)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: words in the message line while nothing happened (many tests pin it empty), none when an event could
    # not be shown, or the words said again at every event.
    assert seen["no_event"] == "" and seen["said"] == MISSING and seen["writes"] == 1 and seen["made"] == 0
    # Catches: the line missing, out of its place (tests read those lines by place), the value not marked, or no
    # word of the missing permission.
    assert seen["line"] == {"words": "Notifications off needs you all", "chosen": ["all"], "place": 5,  # the first
                                                                             # line of Alerts, after Look's five
                            "note": NOTE_DEFAULT}
    # Catches: a click on the chosen value that sends nothing, or that does not ask the browser (the one way to allow).
    assert seen["sent_setting"] == [["setting", {"name": "notify", "value": "all"}]] and seen["asked"] == ["default"]
    # Catches: a grant that shows the events passed before it, or one that is never read again.
    assert seen["after_grant"] == 0 and [m["title"] for m in seen["new_after_grant"]] == ["made-up asks needs you"]


async def absent(person, _app) -> dict:
    """No `Notification` at all: an event while hidden, the list, the line, the settings note."""
    page, seen = person.page, {}                                             # the page; what was found
    await install(person, "default", present=False)                          # a browser without it
    await page.eval("window.__note.set(true, false)")                        # hidden
    await restart(page, ASKS)                                                # «needs you»
    seen["said"] = await until(page, f"(t => t.length > 0 && t)({SAID})")    # said
    seen["words"] = await until(page, f"document.querySelector('#sessions .row[data-key={json.dumps(ASKS)}] .words')"
                                      ".textContent === 'needs approval' && 'drawn'")  # the list still drawn
    await page.eval("window.__note.set(false, true)")                        # in front
    await command(page, "unfold")                                            # the key menu shown
    await until(page, "!document.getElementById('keymenu').hidden")          # unfolded
    await click(person, ".tb-settings")                                    # the settings panel
    seen["line"] = await until(page, f"(l => l && l.note && l)({LINE})")     # its note
    seen["errors"] = await page.eval("window.__note.errors")                 # nothing thrown
    return seen                                                              # for the assertions


def test_a_browser_without_notifications_draws_everything_else(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, ("notices",), absent)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a page that throws when the browser has no notifications and stops drawing the list.
    assert seen["errors"] == [] and seen["words"] == "drawn" and seen["said"] == NONE
    assert seen["line"]["note"] == "this browser has no desktop notifications"
