"""What the Files rows' menu checks share (`test_files_menu.py`, `test_files_menu_box.py`, `test_files_menu_keys.py`):
the fake app with the scenes `files`, `files_sub` and `files_menu`, the manager at 1440×900 with row 00000002 selected
and its tree drawn, the clipboard granted and its writes recorded; a row brought into view, pressed with the right or
the left button, hovered; the menu as drawn (its entries, `|` for the rule, its box, its lit entry), an entry clicked;
the band's rows; and the fake programs' lines (`REVEALED`, `OPENED`)."""
from __future__ import annotations

import asyncio                                                               # the fake app's lines, bounded
import json                                                                  # values written into page scripts

from tests.e2e.clip_page import WRITES, clipboard_on, right_press            # the clipboard; a right press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.test_window import until                                      # a page condition

SCENES = ("files", "files_sub", "files_menu")                                # the checkout, a sub-folder row, the menu's
CHECKOUT = "/home/user/project-1"                                            # the scene's checkout
TOLD = ("REVEALED ", "OPENED ")                                              # the fake file manager's, the opener's
FILE_MENU = ["Open", "Show in the file manager", "Open with the default program", "|", "Copy path",
             "Copy relative path"]                                           # a file's entries, the rule as `|`
PAGE_MENU = ["Open", "Show as text", *FILE_MENU[1:]]                         # a file's with two views, shown formatted
FOLDER_MENU = ["Show in the file manager", "|", "Copy path", "Copy relative path"]  # a folder's, a link out's
OPEN_MENU, OPEN_PAGE_MENU = FILE_MENU[1:], PAGE_MENU[1:]                     # the same where the file is open
GHOST_MENU = ["Open", "|", "Copy path", "Copy relative path"]                # a deleted file's
MENU = """(() => { const b = document.querySelector('.popup-menu'); return b && !b.hidden ? [...b.children].map(
  (e) => e.classList.contains('popup-rule') ? '|' : (e.querySelector('.popup-words') || e).textContent) : null; })()"""  # the entries, or null when closed
BOX = """(() => { const b = document.querySelector('.popup-menu'); if (!b || b.hidden) return null;
  const r = b.getBoundingClientRect(); return {left: r.left, top: r.top, right: r.right, bottom: r.bottom,
  w: innerWidth, h: innerHeight}; })()"""                                     # the box and the window
LIT = "[...document.querySelectorAll('.popup-menu .popup-line')].findIndex((e) => e.classList.contains('lit'))"
BANDED = "[...document.querySelectorAll('#files .tree-line.menu-open')].map((e) => e.dataset.path)"
FOCUS = """(e => !e ? null : e.closest('#term') ? 'term' : e.closest('.popup-menu') ? 'menu'
  : e.closest('#sessions') ? 'sessions' : e.tagName.toLowerCase())(document.activeElement)"""  # where the keys are
SAID = "document.querySelector('#keymenu .said').textContent"                # the message line
WRITTEN = "window.__writes.slice()"                                          # the clipboard's writes, in order
FILE = "window.__ade.state().view.file"                                      # the file pane's file, or null


def row(path: str) -> str:
    """The selector of the Files row of `path` (relative to the folder Files shows)."""
    return f"#files .tree-line[data-path={json.dumps(path)}]"                # by its path


async def ready(person, session: str = "00000002") -> None:
    """The manager at 1440×900, `session` selected and its tree drawn, the clipboard granted, writes recorded."""
    page = person.page                                                       # page 1
    await unfolded(person, session)                                          # the manager, the row clicked
    await until(page, "document.querySelectorAll('#files .tree-line').length > 0", 15)  # drawn
    await clipboard_on(person)                                               # read and write, focus emulated
    await page.eval(WRITES)                                                  # each write kept


async def unfold(person, *folders: str) -> None:
    """Open each folder in turn by a plain click, waiting until its children are drawn."""
    for folder in folders:                                                   # in order, the deeper last
        await click(person, folder)                                          # a plain click: `ls`
        await until(person.page, f"[...document.querySelectorAll('#files .tree-line')].some((e) => "
                                 f"e.dataset.path.startsWith({json.dumps(folder + '/')}))", 10)


async def at(person, path: str, dx: "float | None" = None) -> "tuple[float, float]":
    """The row brought into the list's view; a point on it: `dx` from its left edge, else its middle."""
    r = await until(person.page, f"(e => {{ if (!e) return null; e.scrollIntoView({{block: 'center'}}); "
                                 f"const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }})"
                                 f"(document.querySelector({json.dumps(row(path))}))", 10)
    return (r[0] + (r[2] / 2 if dx is None else dx), r[1] + r[3] / 2)        # on the row


async def press(person, path: str, dx: "float | None" = None) -> "list | None":
    """A right press on the row; the menu as drawn then (None when none opened)."""
    x, y = await at(person, path, dx)                                        # where
    await right_press(person, x, y)                                          # pressed and released
    await asyncio.sleep(0.2)                                                 # the page's handlers ran
    return await person.page.eval(MENU)                                      # its entries


async def click(person, path: str, modifiers: int = 0) -> None:
    """A left click on the row, with `modifiers` (Ctrl, Meta)."""
    x, y = await at(person, path)                                            # its middle
    await (await person.front()).mouse(x, y, modifiers=modifiers)            # pressed and released


async def hover(person, path: str) -> None:
    """The pointer moved onto the row and left there."""
    x, y = await at(person, path)                                            # its middle
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # resting
    await asyncio.sleep(0.2)                                                 # hovered


async def move(person, x: float, y: float) -> None:
    """The pointer moved to (x, y), no button."""
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # moved
    await asyncio.sleep(0.15)                                                # the page's handlers ran


async def entry_at(person, label: str) -> "tuple[float, float]":
    """The middle of the open menu's entry `label`."""
    return await until(person.page, f"(e => {{ if (!e) return null; const r = e.getBoundingClientRect(); return "
                                    f"[r.left + r.width / 2, r.top + r.height / 2]; }})([...document.querySelectorAll("
                                    f"'.popup-menu .popup-line')].find((e) => (e.querySelector('.popup-words') || e)"
                                    f".textContent === {json.dumps(label)}))", 5)


async def choose(person, label: str) -> None:
    """A click on the open menu's entry `label`."""
    x, y = await entry_at(person, label)                                     # its middle
    await (await person.front()).mouse(x, y)                                 # pressed and released


async def act(person, app, path: str, label: str) -> dict:
    """The row's menu, its entry `label` clicked: the fake programs' lines, the clipboard's writes since, the message
    line, the file pane's file, the menu after."""
    page = person.page                                                       # page 1
    await page.eval("(window.__writes.length = 0, 1)")                       # counted from here
    assert await press(person, path), path                                   # the menu open
    await choose(person, label)                                              # chosen
    await asyncio.sleep(0.4)                                                 # answered, said
    return {"lines": await told(app), "writes": await page.eval(WRITTEN), "said": await page.eval(SAID),
            "file": await page.eval(FILE), "menu": await page.eval(MENU)}


async def told(app, seconds: float = 1.0) -> "list[str]":
    """The fake programs' lines printed within `seconds`, in order (every other line of the app left out)."""
    loop, out = asyncio.get_running_loop(), []                               # the clock; what was printed
    end = loop.time() + seconds                                              # the bound
    while (left := end - loop.time()) > 0:                                   # until the bound
        try:
            line = await asyncio.wait_for(app.stdout.readline(), left)       # one line, or the bound
        except asyncio.TimeoutError:                                         # nothing more in time
            break                                                            # done
        if not line:                                                         # the app's output ended
            break                                                            # done
        text = line.decode().rstrip("\n")                                    # one line
        if text.startswith(TOLD):                                            # a fake program's
            out.append(text)                                                 # kept
    return out


async def esc(person) -> None:
    """Esc, and the menu closed."""
    await person.key("Escape")                                               # the key
    await until(person.page, f"{MENU} === null", 5)                          # closed


def run(tmp_path, request, checks) -> dict:
    """The scenes' fake app and Chrome, `checks(person, app)` run once; what it saw."""
    return run_pair(tmp_path, request, SCENES, checks)                       # one run
