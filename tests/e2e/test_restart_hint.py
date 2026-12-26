"""`restart to update` in the key menu, in headless Chrome on the fake app with the scenes `waits` and `behind`
(four rows on an older Claude Code than the installed one, two on the installed one; a restart moves a row onto it)
at 1440×900. No session is started: an attach runs the fake `cat`.

- With the keys in the list, the entry `r restart to update` stands before `? help` only while the selected row is
  older, its actions hold `restart`, the edit mode is off and the agent view's row is not lit; its hint carries the
  row's words. A current row: no entry. The edit mode's keys are the mode's own. The agent view lit: no entry.
- `r` twice sends one `restart`: after the first the row reads `r again to restart · esc cancel` and the entry
  `r again to restart`; once the pushed row is no longer older the entry goes.
- Two presses of the entry from the list send one `restart`.
- From the session's keys with the list shown (`ctrl+q quick commands restart to update help`): a press brings the keys
  to the list, the row and the entry read their pending words, nothing is sent; `r` then sends one `restart`.
- The session alone (the key menu seen in the lower edge's peek): a press arms in place (the entry reads
  `again to restart`, the keys stay in the terminal, nothing sent); a second press sends one `restart`, nothing else
  focused; the push that empties the row's words takes the entry away.
- (scene `behind_keys`: a key map with no chord for `restart`) the entry is drawn with no key and works by a press.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_restart_hint.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, command, settle                        # every command sent; a command; a pause
from tests.e2e.peek_page import move, peeked, settled                        # the hidden menu, seen in its peek
from tests.e2e.test_menu_clicks import CLEAR, TO_LIST, WHERE, click_entry    # the record; the list's focus; a click
from tests.e2e.test_pane_views import AGENTS                                 # the agent view runs in the pane
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.behind import WORDS                                  # the older rows' words
from tests.fakes.scenes.waits import BUSY, DONE, FLIP, FOLDER, NEW, SHORT    # the scene's rows and folder

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MENU = "document.querySelector('#keymenu .menu-keys').innerText.replace(/\\s+/g, ' ').trim()"  # the keys as read
HINT = """(e => e ? e.title : null)([...document.querySelectorAll('#keymenu .menu-keys .ctl')].find(
  (x) => x.textContent.includes('restart')))"""                              # the entry's hint
LINE = """(k => { const e = document.querySelector(`#sessions .row[data-key="${k}"] .line + .line .where-state`);
  return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; })"""          # a row's second line, as drawn
NOW = "window.__sent.slice()"                                                # the commands sent since the record emptied
LIST_KEYS = "n new session ↵ open f session alone w waiting {}? help"  # the list's keys; the entry before help
LIST_OLD, LIST_NOW = LIST_KEYS.format("r restart to update "), LIST_KEYS.format("")  # an older row; a current one
LIST_AGAIN = LIST_KEYS.format("r again to restart ")                       # its first press pending
TERM_OLD, TERM_NOW = "ctrl+q quick commands restart to update help", "ctrl+q quick commands help"  # the session's keys
TERM_AGAIN = "ctrl+q quick commands again to restart help"                     # its first press pending there
EDIT = "↵ rename d hide p pin esc done"                                # the edit mode's own keys
PENDING = "r again to restart · esc cancel"                                 # an older row's line after one press


def menu_is(text: str) -> str:
    """A page condition: the menu reads `text` (its value then)."""
    return f"(m => m === {json.dumps(text)} && m)({MENU})"                   # truthy only then


async def picked(person, key: str, text: str) -> str:
    """`key` selected as an arrow selects it, the keys in the list, the record emptied once the menu reads `text`."""
    page = person.page                                                       # page 1
    await command(page, "select", {"session": key})                          # passing over: never an explicit open
    await page.eval(TO_LIST)                                                 # the keys in the list
    seen = await until(page, menu_is(text), 10.0)                            # drawn for that row
    await page.eval(CLEAR)                                                   # nothing sent from here
    return seen                                                              # the menu


async def in_list(person, seen: dict) -> None:
    """The entry's conditions from the list, then `r` twice on DONE, then two presses of the entry on BUSY."""
    page = person.page                                                       # page 1
    seen["list"] = [await picked(person, DONE, LIST_OLD), await page.eval(HINT)]  # an older row
    await person.shot("a_list")
    seen["none"] = await picked(person, FLIP, LIST_NOW)                      # a current row: no entry
    await person.shot("a_none")
    await picked(person, DONE, LIST_OLD); await person.key("m")              # the edit mode
    seen["edit"] = await until(page, menu_is(EDIT), 5.0)                     # the mode's own keys
    await person.key("Escape")                                               # left
    seen["edit_left"] = await until(page, menu_is(LIST_OLD), 5.0)            # the entry back
    await person.key("r"); await settle(0.5)                                 # once
    seen["r_once"] = [await page.eval(NOW), await page.eval(f"{LINE}({json.dumps(DONE)})"), await page.eval(MENU)]
    await person.shot("a_armed")
    await person.key("r"); await settle(0.8)                                 # again, within five seconds
    seen["r_twice"] = await page.eval(NOW)                                   # one restart
    seen["gone"] = await until(page, menu_is(LIST_NOW), 10.0)                # the next push: no longer older
    await picked(person, BUSY, LIST_OLD)                                     # another older row
    seen["click_once"] = [await click_entry(person, "r restart to update"), await until(page, menu_is(LIST_AGAIN), 5.0),
                          await page.eval(NOW)]                              # armed, the keys still in the list
    seen["click_twice"] = [await click_entry(person, "r again to restart"), await settle(0.8), await page.eval(NOW)]


async def view_lit(person, seen: dict) -> None:
    """The agent view lit with an older row the hidden selection: no entry; then back to a session row."""
    page = person.page                                                       # page 1
    await picked(person, NEW, LIST_OLD)                                      # an older row selected
    await command(page, "agent-view", {"folder": FOLDER})                    # the view in the pane
    await until(page, AGENTS, 15.0)                                          # running
    await settle(0.8)                                                        # drawn
    seen["view"] = [await page.eval("window.__ade.state().view.selected"), await page.eval(MENU)]
    await command(page, "select", {"session": NEW, "now": True})             # a session row again
    await until(page, "window.__ade.state().terminal.kind !== 'agents'", 15.0)  # the view left


async def from_session(person, seen: dict) -> None:
    """The session's keys with the list shown (SHORT), then the session alone (NEW)."""
    page = person.page                                                       # page 1
    await click_row(person, SHORT)                                           # attached, the keys in the terminal
    await until(page, f"(w => w === 'terminal' && w)({WHERE})", 10.0)
    seen["session"] = await until(page, menu_is(TERM_OLD), 10.0)             # the entry, no key drawn
    await person.shot("a_session")
    await page.eval(CLEAR)                                                   # nothing sent yet
    held = await click_entry(person, "restart to update")                    # pressed from the terminal
    seen["to_list"] = [held, await until(page, f"(w => w === 'list' && w)({WHERE})", 5.0),
                       await until(page, menu_is(LIST_AGAIN), 5.0), await page.eval(f"{LINE}({json.dumps(SHORT)})"),
                       await page.eval(NOW)]                                 # the keys in the list, armed, nothing sent
    await person.key("r"); await settle(0.8)                                 # the second press, by its key
    seen["to_list_sent"] = await page.eval(NOW)                              # one restart
    await click_row(person, NEW)                                             # another older row, attached
    await until(page, f"(w => w === 'terminal' && w)({WHERE})", 10.0)
    await command(page, "fold")                                              # the session alone: no list
    await until(page, "document.getElementById('bar').hidden", 5.0)         # the list not shown
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'terminal'})), 1)")
    await move(page, 720, 899); await peeked(page, "bottom"); await settled(page, "bottom")  # the menu's peek
    await until(page, menu_is(TERM_OLD), 10.0); await page.eval(CLEAR)       # the session's keys, nothing sent
    held = await click_entry(person, "restart to update")                    # a first press
    seen["alone_once"] = [held, await until(page, menu_is(TERM_AGAIN), 5.0), await page.eval(WHERE),
                          await page.eval(NOW)]                              # armed in place
    await person.shot("a_alone_armed")
    held = await click_entry(person, "again to restart"); await settle(0.8)  # the second press
    seen["alone_twice"] = [held, await page.eval(NOW), await page.eval(WHERE)]  # one restart, the focus kept
    seen["alone_gone"] = await until(page, menu_is(TERM_NOW), 10.0)          # the push that emptied its words


async def checks(person, _app) -> dict:
    """Every case in turn, read once."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # 1440×900, the keys in the list
    await page.eval(SENT)                                                    # every command from here
    await in_list(person, seen)                                              # from the list
    await view_lit(person, seen)                                             # the agent view lit
    await from_session(person, seen)                                         # from the session's keys
    return seen                                                              # for the assertions


async def no_chord(person, _app) -> dict:
    """With no chord for `restart`: the entry with no key, pressed twice."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # 1440×900, the keys in the list
    await page.eval(SENT)                                                    # every command from here
    seen["menu"] = await picked(person, DONE, LIST_KEYS.format("restart to update "))  # no key drawn
    seen["once"] = [await click_entry(person, "restart to update"), await settle(0.5), await page.eval(NOW)]
    seen["twice"] = [await click_entry(person, "again to restart"), await settle(0.8), await page.eval(NOW)]
    return seen                                                              # for the assertions


def test_restart_to_update_is_drawn_only_where_it_applies_and_sends_one_restart(tmp_path, request):
    """Every case, read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits", "behind"), checks)          # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: no entry for an older row, an entry in the wrong place, or a hint without the row's words.
    assert seen["list"] == [LIST_OLD, f"This session {WORDS}. Restart it to update (pressed twice)."]
    # Catches: an entry for a current row, or in the edit mode (whose keys must stay its own).
    assert seen["none"] == LIST_NOW and seen["edit"] == EDIT and seen["edit_left"] == LIST_OLD
    # Catches: a restart sent at one press, or no pending words on the row and the entry.
    assert seen["r_once"] == [[], PENDING, LIST_AGAIN]
    # Catches: the second press lost or sent twice; an entry kept after the pushed row is no longer older.
    assert seen["r_twice"] == ["restart"] and seen["gone"] == LIST_NOW
    # Catches: an entry whose press sends at once, or whose second press does not send exactly once.
    assert seen["click_once"] == ["list", LIST_AGAIN, []] and seen["click_twice"][2] == ["restart"]
    # Catches: an entry drawn while the agent view's row is lit (its press would act on no session).
    assert seen["view"] == [NEW, TERM_NOW] or seen["view"] == [NEW, LIST_NOW], seen["view"]
    # Catches: a press from the session's keys armed before the keys moved (cancelled), or sent at once.
    assert seen["session"] == TERM_OLD
    assert seen["to_list"] == ["terminal", "list", LIST_AGAIN, PENDING, []] and seen["to_list_sent"] == ["restart"]
    # Catches: the session alone's press invisible, moving the focus, or not sending once at the second press.
    assert seen["alone_once"] == ["terminal", TERM_AGAIN, "terminal", []]
    assert seen["alone_twice"] == ["terminal", ["restart"], "terminal"] and seen["alone_gone"] == TERM_NOW


def test_with_no_chord_for_restart_the_entry_has_no_key_and_works_by_a_press(tmp_path, request):
    """The key map kept without `r`."""
    seen = run_pair(tmp_path, request, ("waits", "behind", "behind_keys"), no_chord)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an entry hidden with its chord, or one that needs a key to work.
    assert seen["menu"] == LIST_KEYS.format("restart to update ")
    assert seen["once"][2] == [] and seen["twice"][2] == ["restart"]
