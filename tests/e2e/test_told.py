"""What a screen reader is told with no key moved (`js/told`, `js/told_pushes`), in headless Chrome on the fake app: the
one line of the page that is read when it changes, `#told`, with the scenes `whole`, `notice_stack` and `pane`.

- One such line on the whole page, never seen, whatever is open.
- The filter: how many sessions it shows, once typing rests, never at its opening nor letter by letter.
- A row moved: its name and its place. The same words said twice are heard twice; two messages of one moment are heard
  one after the other, and the same words told by two at that moment once.
- A session that starts to need the person while another is in front: its name and what it waits for, once.
- A press that waits for its second, the edit mode, a read that ended after its sign was seen, a session in front that
  woke, or whose terminal ended and was opened again, the link to the backend lost and back.
- An arrow, a push that changes nothing and a page that loads tell nothing.
No session is started and no screen reader runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_told.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import attach                                     # a row in the pane, its terminal drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.test_review_page import reload_recording_sockets             # the page again, its sockets kept
from tests.fakes.scenes.notice_stack import CALM                             # the row attached first
from tests.fakes.scenes.pane import ASLEEP, ENDS                             # a sleeping row; one whose terminal ends

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the row of the guide, with files
LISTEN = """(() => { const told = document.getElementById('told'); let was = told.textContent; window.__heard = [];
  new MutationObserver(() => { const now = told.textContent; if (now && now !== was) window.__heard.push(now);
    was = now; }).observe(told, {childList: true, characterData: true, subtree: true}); return 1; })()"""
                                                                             # every message, in order: the words that
                                                                             # stood there already are no change
HEARD = "window.__heard.splice(0)"                                           # those since the last look
LINES = """[...document.querySelectorAll('[aria-live], [role=status], [role=alert], [role=log], output')]
  .map((e) => [e.id, e.getAttribute('role'), e.getBoundingClientRect().width <= 1])"""  # what is read when it changes
READING = """(async (pending) => { const store = await import('./js/store.js');
  const now = window.__pushed ||= store.getState(), none = {files: null, pending: ['files']};
  store.setState(pending ? {...now, panels: {...now.panels, ...none}} : now); return 1; })"""  # Files read, or there
TWO = "import('./js/told.js').then(({ tell }) => { for (const w of ['one', 'two', 'two']) tell(w); return 1; })"
ENDED = "the attach ended: enter attaches again"                             # its note, as it is heard
REFUSED = """(() => { window.__open = window.WebSocket; window.WebSocket = class extends EventTarget {
    constructor() { super(); setTimeout(() => { const gone = new CloseEvent('close', {code: 1006});
      this.onclose?.(gone); this.dispatchEvent(gone); }, 20); } send() {} close() {} };
  window.__sockets.forEach((s) => s.close()); return 1; })()"""              # none open, and none opens


async def window(person, _app) -> dict:
    """The filter, a row moved, a first press, the edit mode, a read, a refusal; and what tells nothing."""
    page, heard = person.page, {}                                            # page 1; what was told
    await unfolded(person, GUIDE)                                            # the manager, the guide's session
    await until(page, "document.querySelectorAll('#files .tree-line').length > 0"); await settle(0.6)  # all drawn
    heard["loaded"] = await page.eval("document.getElementById('told').textContent")  # a page that loads: nothing
    await page.eval(LISTEN); await to_list(page)                             # from here
    for key in ("ArrowDown", "ArrowUp"):                                     # two rows reached
        await person.key(key); await settle()                                # each named by the list itself
    await command(page, "setting", {"name": "notify", "value": "all"}); await settle()  # a push of nothing here
    heard["arrows"] = await page.eval(HEARD)                                 # none
    await person.key("/"); await until(page, "document.activeElement.matches('.filter-field, #sessions input')")
    await settle(0.8); heard["opened"] = await page.eval(HEARD)              # the line, empty
    for letter in "shop":                                                    # letter by letter, as a person types:
        await person.type(letter); await settle(0.2)                         # each one drawn before the next
    await settle(1.4); heard["filter"] = await page.eval(HEARD)              # once, at rest
    await person.key("Escape"); await person.key("Escape"); await settle(0.8); await page.eval(HEARD)  # closed
    await to_list(page)                                                      # the list whole again
    for _ in range(2):                                                       # down, and down again
        await page.key("ArrowDown", 1); await settle(0.4)                    # Alt+↓
    heard["moved"] = await page.eval(HEARD)                                  # its place, each time
    await person.key("d"); await settle(0.4); heard["once"] = await page.eval(HEARD)  # what a second press does
    await person.key("Escape"); await settle(0.2)                            # let go
    await person.key("d"); await settle(0.4); heard["twice"] = await page.eval(HEARD)  # the same words, heard again
    await person.key("Escape"); await person.key("m"); await settle(0.4); await person.key("m"); await settle(0.4)
    heard["mode"] = await page.eval(HEARD)                                   # on, off
    await page.eval(TWO); await settle(0.7); heard["both"] = await page.eval(HEARD)  # three calls in one turn
    await page.eval(f"{READING}(true)"); await settle(0.6); heard["lines"] = [await page.eval(LINES)]  # its sign seen
    await page.eval(f"{READING}(false)"); await settle(0.4); heard["read"] = await page.eval(HEARD)  # there: told
    await page.eval(f"{READING}(true)"); await settle(0.1); await page.eval(f"{READING}(false)"); await settle(0.4)
    heard["short"] = await page.eval(HEARD)                                  # it never was: not told
    await person.key(","); await settle(0.4)                                 # a panel
    heard["lines"].append(await page.eval(LINES))                            # one line, whatever is drawn
    return heard


def test_one_line_tells_what_changed_with_no_key_moved(tmp_path, request):
    """Catches: a second live region; the whole list told at every push; a count told at each letter; a place not told,
    or told once for two moves; two messages in one, or one of them lost; a pending press only the eye sees; a sign's
    end told when no sign was seen."""
    heard = run_pair(tmp_path, request, ("whole",), window)                  # one page for all
    print(json.dumps(heard, indent=1, ensure_ascii=False))                   # every value
    assert (heard["loaded"], heard["arrows"], heard["opened"]) == ("", [], [])  # nothing but what changed by itself
    assert heard["filter"] == ["3 of 8 sessions shown"]                      # once, for four letters
    assert heard["moved"] == [f"write the api guide, place {n} of 8" for n in (4, 5)]  # each move
    assert heard["once"] == heard["twice"] == ["d again: stops it, hides it"]       # the same words, both times
    assert heard["mode"] == ["edit mode on", "edit mode off"]                # the keys do other things now
    assert heard["both"] == ["one", "two"]                                   # each alone, none lost, none twice
    assert (heard["read"], heard["short"]) == (["Files loaded"], [])         # when its sign was seen, and only then
    assert heard["lines"] == [[["told", "status", True]]] * 2                # one, never seen


async def others(person, _app) -> dict:
    """A session that starts to need the person while another is in front; then the one in front."""
    page = person.page                                                       # page 1
    await unfolded(person); await attach(page, CALM); await page.eval(LISTEN)  # another session in front
    await command(page, "restart", {"session": "00000062"})                  # moves on to needs approval
    await until(page, "document.querySelectorAll('#notice .notice-line').length > 0"); await settle(1.0)  # drawn
    return {"needs": await page.eval(HEARD)}                                 # whom, and what for


def test_a_session_that_needs_the_person_is_told_once(tmp_path, request):
    """Catches: a line at the top of the window that only the eye sees, or its words told at every push."""
    heard = run_pair(tmp_path, request, ("notice_stack",), others)           # one page
    print(json.dumps(heard, indent=1, ensure_ascii=False))                   # every value
    assert heard["needs"] == ["made-up first, needs approval"]               # its name, what it waits for


async def asleep(person, _app) -> dict:
    """A sleeping session reached by an arrow, then woken; one whose terminal ends by itself; one opened again after."""
    page, heard = person.page, {}                                            # page 1; what was told
    await unfolded(person); await page.eval(LISTEN)                          # from here
    await command(page, "select", {"session": ASLEEP}); await settle(1.5)    # as an arrow does: its card is drawn
    heard["reached"] = await page.eval(HEARD)                                # its row has said it
    await command(page, "select", {"session": ASLEEP, "open": True}); await settle(3.0)  # as a press on its card does
    heard["woken"] = await page.eval(HEARD)                                  # when its terminal is there
    await command(page, "select", {"session": ENDS, "now": True}); await settle(3.0)  # one that ends at once
    heard["ended"] = await page.eval(HEARD)                                  # and why
    await to_list(page); await person.key("Enter"); await settle(3.0)        # opened again, as it says; it ends again
    heard["again"] = await page.eval(HEARD)                                  # both
    return heard


def test_what_becomes_of_the_session_in_front_is_told(tmp_path, request):
    """Catches: a card read at every arrow; a session that wakes, ends or is opened again in silence."""
    heard = run_pair(tmp_path, request, ("pane",), asleep)                   # one page
    print(json.dumps(heard, indent=1, ensure_ascii=False))                   # every value
    assert heard == {"reached": [], "woken": ["made-up asleep session is open"],  # not at the arrow; when it is there
                     "ended": [ENDED], "again": ["made-up attach that ends is open", ENDED]}  # and what is to be done


async def link(person, _app) -> dict:
    """The page's sockets closed and refused for a while, then let through."""
    page, heard = person.page, {}                                            # page 1; what was told
    await reload_recording_sockets(page); await unfolded(person); await page.eval(LISTEN)  # its sockets kept
    await page.eval(REFUSED); await settle(3.2); heard["lost"] = await page.eval(HEARD)  # after two seconds
    await page.eval("(window.WebSocket = window.__open, 1)"); await settle(6.0)  # the next try opens
    heard["back"] = await page.eval(HEARD)                                   # and it is over
    return heard


def test_a_backend_that_is_not_reached_is_told_and_that_it_is_back(tmp_path, request):
    """Catches: a line drawn by a sheet alone, which no reader is given."""
    heard = run_pair(tmp_path, request, ("whole",), link)                    # one page
    print(json.dumps(heard, indent=1, ensure_ascii=False))                   # every value
    assert (heard["lost"], heard["back"]) == (["reconnecting…"], ["connected again"])  # once each
