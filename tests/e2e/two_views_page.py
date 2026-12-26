"""What the checks of a file's two views share (`test_two_views*.py`): the pane's other view asked for in each of the
three ways (the switch in its head, a right press, the key), what the switch, the key line and a reader say of it, where
the keys are, and what the key did to its event. A file is opened and waited for as in `test_markdown_pane.py`."""
from __future__ import annotations

import json                                                                  # values written into page scripts

from tests.e2e.cdp import CTRL, SHIFT                                        # the chord's modifiers
from tests.e2e.clip_page import right_press                                  # a right press at a point
from tests.e2e.files_menu_page import MENU, choose                           # the menu as drawn; an entry pressed
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.reader_page import heard                                      # what a reader is given
from tests.e2e.test_window import until                                      # a page condition

SCENES = ("whole", "file_pane")                                              # the guide, then its files and its input
GUIDE = "0000000d"                                                           # the guide's row
BODY = "document.querySelector('#filepane .file-body')"                      # what scrolls, and what has the keys
SETTINGS = "window.__ade.state().settings.values"                            # as every window has them
SWITCH = """(() => { const e = document.querySelector('#filepane .file-view'); return e.hidden ? null
  : [e.querySelector('svg').dataset.icon, e.title, e.getAttribute('aria-disabled') === 'true',
     getComputedStyle(e).opacity]; })()"""                                   # its icon, its words, whether it is out
NOTE = "[...document.querySelectorAll('#filepane .file-body > .diff-note')].map((e) => e.textContent)"  # over the text
HERE = """(e => !e ? null : e.closest('#term') ? 'session' : e.id === 'sessions' ? 'list' : e.matches('.file-body')
  ? 'file' : e.matches('.gutter') ? `line ${e.dataset.line}` : e.tagName.toLowerCase())(document.activeElement)"""
LINE = r"document.querySelector('#keymenu .menu-keys').innerText.replace(/\s+/g, ' ').trim()"  # the key line as drawn
CHORDS = """(() => { window.__chords = []; window.addEventListener('keydown', (e) => { if (e.key.toLowerCase() === 'v')
  setTimeout(() => window.__chords.push(e.defaultPrevented)); }, true); return 1; })()"""  # each, taken or left alone
MIDDLE = """((sel) => { const e = document.querySelector(sel); if (!e || !e.getClientRects().length) return null;
  const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + Math.min(r.height, innerHeight - r.top) / 2]; })"""  # of what is on screen


async def middle(page, selector: str) -> "list[float]":
    """The middle of what is on screen of the element `selector`."""
    return await until(page, f"{MIDDLE}({json.dumps(selector)})")            # once it is drawn


async def press(person, selector: str) -> None:
    """A real press and release in the middle of `selector`."""
    x, y = await middle(person.page, selector)                               # where it stands
    await (await person.front()).mouse(x, y)                                 # pressed there


async def menu_on(person, selector: str) -> "list | None":
    """A right press in the middle of `selector`: the menu's entries, None when none opened."""
    await right_press(person, *await middle(person.page, selector))          # pressed and released
    await settle(0.2)                                                        # the page's handlers ran
    return await person.page.eval(MENU)                                      # as drawn


async def by_menu(person, selector: str, entry: str) -> None:
    """A right press in the middle of `selector`, then the menu's `entry`."""
    assert entry in (await menu_on(person, selector) or []), entry           # offered
    await choose(person, entry)                                              # chosen


async def chord(person) -> None:
    """Ctrl+Shift+V, wherever the keys are."""
    await (await person.front()).key("V", CTRL | SHIFT)                      # as the browser names it
    await settle(0.3)                                                        # its answer drawn


async def said(page) -> dict:
    """What a reader is given of the file with the keys, and of the switch."""
    body, view = await heard(page, "#filepane .file-body"), await heard(page, "#filepane .file-view")
    return {"file": body[0], "switch": view[0]}                              # each as the browser computes it
