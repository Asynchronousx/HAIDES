"""What the session rows' menu checks share (`test_sessions_menu.py`, `test_sessions_menu_keys.py`): the menu as
drawn (its entries, `|` for the rule, its box), the banded rows, the panel shown, the edit mode and the rename field;
a row or the list's ground pressed with the right button, an entry clicked, Esc; every command the page sends with
its arguments (`SENT` and `TAKE` of `test_edit_mode.py`); the scenes' fake app and Chrome. No session is started."""
from __future__ import annotations

import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

from tests.e2e.clip_page import right_press                                  # a right press at a point
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition

AGAIN = "again to hide · esc cancel"                                         # «Hide» after its first press
VIEW_AGAIN = "again to remove · esc cancel"                                  # the agent view's «Remove»
VIEW_MENU = ["Remove", "|", "New session", "History"]                        # the agent view's row's
GROUND_MENU = ["New session", "History"]                                     # the ground's


def row_menu(folder: str) -> list:
    """A session row's entries: the start's entry names the row's folder (`row.folder`), whole up to 24 characters."""
    return ["Pin", "Rename", "Copy the resume command", "Add to a group", "Hide", "|",
            f"New session in {folder}", "History"]                           # in order


def bare_menu(folder: str) -> list:
    """A row with no conversation id's entries: the start in its folder, and History."""
    return [f"New session in {folder}", "History"]                           # neither act of a session
MENU = """(() => { const b = document.querySelector('.popup-menu'); return b && !b.hidden ? [...b.children].map(
  (e) => e.classList.contains('popup-rule') ? '|' : (e.querySelector('.popup-words') || e).textContent) : null; })()"""  # the entries, or null when closed
BOX = """(() => { const b = document.querySelector('.popup-menu'); if (!b || b.hidden) return null;
  const r = b.getBoundingClientRect(); return {left: r.left, top: r.top, right: r.right, bottom: r.bottom,
  w: innerWidth, h: innerHeight}; })()"""                                     # the box and the window
BANDED = "[...document.querySelectorAll('#sessions .row.menu-open')].map((e) => e.dataset.key)"  # banded rows
PANEL = "(p => p.dataset.panel || null)(document.getElementById('pane'))"   # the panel shown, or null
MODE_ON = "!!document.querySelector('#sessions .section-head .pencil.on')"   # the edit mode is on
PENCIL = "(document.querySelector('#sessions .section-head .pencil').click(), 1)"  # a click on the pencil
FIELD = "(f => f ? f.value : null)(document.querySelector('#sessions .rename-field'))"  # the field's text, or null
IN_FIELD = "!!(document.activeElement && document.activeElement.classList.contains('rename-field'))"  # typing there
KEYS = "window.__ade.state().rows.map((r) => r.key)"                         # the rows listed, as pushed
SELECTED = "window.__ade.state().view.selected"                              # the selection, as pushed
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # the keys to the list
GROUND = """(() => { const b = document.querySelector('#sessions .list-body'), r = b.getBoundingClientRect();
  const last = b.lastElementChild, y = last ? (last.getBoundingClientRect().bottom + r.bottom) / 2 : r.top + 10;
  const x = r.left + 20, hit = document.elementFromPoint(x, y);
  return hit && hit.matches('#sessions .rows, #sessions .list-body') ? [x, y] : null; })()"""  # a point on the ground


def row(key: str) -> str:
    """The selector of the session row `key` (the agent view's row: `agents`)."""
    return f"#sessions .row[data-key={json.dumps(key)}]"                     # by its key


async def point(person, selector: str, fx: float = 0.3) -> "tuple[float, float]":
    """A point on the element `selector`: `fx` of its width from its left edge, at its middle height."""
    r = await until(person.page, f"(e => e && (r => [r.left, r.top, r.width, r.height])(e.getBoundingClientRect()))"
                                 f"(document.querySelector({json.dumps(selector)}))", 5)  # drawn
    return (r[0] + r[2] * fx, r[1] + r[3] / 2)                               # on it


async def press(person, selector: str, fx: float = 0.3) -> "list | None":
    """A right press on the element `selector`; the menu as drawn then (None when none opened)."""
    x, y = await point(person, selector, fx)                                 # where
    await right_press(person, x, y)                                          # pressed and released
    await asyncio.sleep(0.2)                                                 # the page's handlers ran
    return await person.page.eval(MENU)                                      # its entries


async def press_ground(person) -> "list | None":
    """A right press on the list's ground, under the last row; the menu as drawn then."""
    x, y = await until(person.page, GROUND, 5)                               # a point that is the ground itself
    await right_press(person, x, y)                                          # pressed and released
    await asyncio.sleep(0.2)                                                 # the page's handlers ran
    return await person.page.eval(MENU)                                      # its entries


async def choose(person, label: str) -> None:
    """A click on the open menu's entry `label`."""
    x, y = await until(person.page, f"(e => {{ if (!e) return null; const r = e.getBoundingClientRect(); return "
                                    f"[r.left + r.width / 2, r.top + r.height / 2]; }})([...document.querySelectorAll("
                                    f"'.popup-menu .popup-line')].find((e) => (e.querySelector('.popup-words') || e)"
                                    f".textContent === {json.dumps(label)}))", 5)
    await (await person.front()).mouse(x, y)                                 # pressed and released
    await asyncio.sleep(0.2)                                                 # its act ran


async def esc(person) -> None:
    """Esc, and the menu closed."""
    await person.key("Escape")                                               # the key
    await until(person.page, f"{MENU} === null", 5)                          # closed


async def to_list(page) -> None:
    """The keys in the list, as the reserved chord gives them."""
    await page.eval(TO_LIST)                                                 # `ade:focus` list
    await settle(0.2)                                                        # routed


async def sent(page, wait: float = 0.6) -> list:
    """The commands sent since the last read, after a pause for any to go."""
    await settle(wait)                                                       # anything on its way
    return await page.eval(TAKE)                                             # name and arguments


async def record(page) -> None:
    """Every command recorded from here, the record emptied."""
    await page.eval(SENT)                                                    # the recorder, once
    await page.eval(TAKE)                                                    # nothing before


def run(tmp_path, request, scenes: "tuple[str, ...]", checks) -> dict:
    """The scenes' fake app and Chrome, `checks(person, app)` run once; what it saw."""
    return run_pair(tmp_path, request, scenes, checks)                       # one run
