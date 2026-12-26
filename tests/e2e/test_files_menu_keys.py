"""The Files rows' menu from the keyboard, in headless Chrome at 1440×900 on the fake app with the scenes `files`,
`files_sub` and `files_menu`. The Menu key and Shift+F10 open the menu of the row under the pointer, at the row's left
edge under it, its first entry lit, while the keys are in the lists; not with another modifier, not with no row under
the pointer, not while the terminal or a field has the keys. While it is open: ↓ ↑ light and stop at the ends (a
held ↓ too, and the list under it never moves), ↵ runs the lit entry, Esc closes it, a plain key of the key map does
nothing, a window chord closes it and acts. The focus goes back where it was. Whether a row rebuilt under a resting
pointer is hovered again (so that the Menu key finds it with no move) is measured and printed.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_files_menu_keys.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT, key_codes                             # the modifier bits; a key's codes
from tests.e2e.files_menu_page import (BOX, FILE, PAGE_MENU, FOCUS, FOLDER_MENU, LIT, MENU, SAID, WRITTEN, esc, hover,
                                       move, ready, run, unfold)             # the shared means
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW_BOX = """(p => { const r = document.querySelector('#files .tree-line[data-path="' + p + '"]')
  .getBoundingClientRect(); return {left: r.left, bottom: r.bottom}; })"""   # where a keyboard opening places it
PANEL = "(e => !!e && !e.hidden)(document.getElementById('panel'))"         # a panel drawn
FILTER = "(e => !!e && e.matches('input'))(document.activeElement)"          # a field has the keys
SELECTED = "window.__ade.state().view.selected"                              # the list's selected row
ZOOM = "window.__ade.state().settings.vars['--zoom']"                        # the zoom, as pushed
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # the keys to the list


async def held_down(person, times: int) -> None:
    """↓ held: one press, then `times` repeats of the system's, then the release."""
    page, (code, vk) = await person.front(), key_codes("ArrowDown")          # in front; its codes
    base = {"key": "ArrowDown", "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk}
    for i in range(times + 1):                                               # the press, then its repeats
        await page.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "autoRepeat": i > 0, **base})
    await page.send("Input.dispatchKeyEvent", {"type": "keyUp", **base})     # released


async def opening(person) -> dict:
    """The Menu key over a file row in the list: placed under the row, the first entry lit, the keys in the menu."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.eval(TO_LIST)                                                 # the keys in the list
    seen["focus_before"] = await page.eval(FOCUS)                            # the list's
    await hover(person, "README.md")                                         # the pointer on the row
    await person.key("ContextMenu")                                          # the Menu key
    seen["menu"] = await until(page, MENU, 5)                                # opened
    seen["box"], seen["row"] = await page.eval(BOX), await page.eval(f"{ROW_BOX}('README.md')")  # the two places
    seen["lit"], seen["focus_open"] = await page.eval(LIT), await page.eval(FOCUS)  # the first entry; the menu's keys
    await person.shot("files-menu-04-keys")
    return seen


async def moving(person) -> dict:
    """↓ ↑ to the ends and past them; ↓ held; a plain key of the key map; ↵ on the last entry."""
    page, seen = person.page, {}                                             # the page; what was found
    selected = await page.eval(SELECTED)                                     # the list's row before
    for _ in range(2):                                                       # two down
        await person.key("ArrowDown")                                        # one entry
    seen["two"] = await page.eval(LIT)                                       # the third
    for _ in range(9):                                                       # past the top
        await person.key("ArrowUp")                                          # one entry up
    seen["top"] = await page.eval(LIT)                                       # stays at the first
    await held_down(person, 8)                                               # held past the end
    seen["held"] = {"lit": await page.eval(LIT), "selected": await page.eval(SELECTED) == selected}
    await person.type("n")                                                   # a plain key: the new-session panel
    await asyncio.sleep(0.3)                                                 # it would have opened
    seen["plain"] = {"menu": await page.eval(MENU), "panel": await page.eval(PANEL)}
    await page.eval("(window.__writes.length = 0, 1)")                       # counted from here
    await person.key("Enter")                                                # the lit entry: the last
    seen["enter"] = {"writes": await until(page, f"{WRITTEN}.length && {WRITTEN}", 5),
                     "said": await until(page, SAID, 5),
                     "menu": await page.eval(MENU), "focus": await page.eval(FOCUS)}
    return seen


async def chords(person) -> dict:
    """Esc gives the focus back; Ctrl+0 (a window chord) closes the menu and resets the zoom; Shift+F10 on a folder."""
    page, seen = person.page, {}                                             # the page; what was found
    await hover(person, "README.md")                                         # again: the said line moved the rows
    await person.key("ContextMenu")                                          # open again
    await until(page, MENU, 5)
    await esc(person)                                                        # closed by Esc
    seen["esc_focus"] = await page.eval(FOCUS)                               # back in the list
    await command(page, "zoom", {"percent": 110})                            # a zoom to reset
    await until(page, f"{ZOOM} !== '1'", 5)
    await hover(person, "README.md")                                         # the row, at the new zoom
    await person.key("ContextMenu")                                          # open
    await until(page, MENU, 5)
    await person.key("0", CTRL)                                              # the window's chord
    seen["chord"] = {"menu": await until(page, f"{MENU} === null && 'closed'", 5),
                     "zoom": await until(page, f"{ZOOM} === '1' && 'reset'", 5)}
    await hover(person, "billing")                                           # a folder row
    await person.key("F10", SHIFT)                                           # Shift+F10
    seen["f10"] = await until(page, MENU, 5)                                 # the folder's menu
    await esc(person)                                                        # closed
    await person.key("F10", SHIFT | CTRL)                                    # another modifier
    seen["f10_ctrl"] = await page.eval(MENU)                                 # nothing
    return seen


async def refusals(person) -> dict:
    """No row under the pointer, the terminal's keys, a field's keys: the Menu key opens nothing."""
    page, seen = person.page, {}                                             # the page; what was found
    await move(person, 900, 450)                                             # the pointer in the centre
    await person.key("ContextMenu")                                          # no row there
    seen["no_row"] = await page.eval(MENU)                                   # nothing
    await hover(person, "README.md")                                         # a row again
    await page.eval("(window.__ade.focus(), 1)")                             # the terminal has the keys
    await person.key("ContextMenu")                                          # the terminal's key
    await person.key("F10", SHIFT)                                           # and Shift+F10
    seen["term"] = {"menu": await page.eval(MENU), "focus": await page.eval(FOCUS)}
    await page.eval(TO_LIST)                                                 # the list's keys again
    await person.type("/")                                                   # the filter's line
    seen["field"] = await until(page, FILTER, 5)                             # a field has the keys
    await hover(person, "README.md")                                         # the row
    await person.key("ContextMenu")                                          # the field's key
    seen["in_field"] = await page.eval(MENU)                                 # nothing
    await person.key("Escape")                                               # the line closed
    return seen


async def rebuilt(person) -> dict:
    """K0.5, measured: the pointer resting on a row, the rows rebuilt by a push, the Menu key with no move."""
    page = person.page                                                       # page 1
    await page.eval(TO_LIST)                                                 # the keys in the list
    await hover(person, "README.md")                                         # resting on it
    await page.eval(f"(window.__old = document.querySelector('#files .tree-line[data-path=\"README.md\"]'), 1)")
    await command(page, "open-file", {"path": "Makefile"})                   # a push that rebuilds the rows
    await until(page, f"{FILE} === 'Makefile'", 5)
    await asyncio.sleep(0.3)                                                 # a frame or more
    seen = {"rebuilt": await page.eval("window.__old !== document.querySelector('#files .tree-line"
                                       "[data-path=\"README.md\"]')")}       # a new element
    await person.key("ContextMenu")                                          # with no move
    await asyncio.sleep(0.3)                                                 # handled
    seen["menu"] = await page.eval(MENU)                                     # the row found, or nothing
    if seen["menu"]:                                                         # found: closed again
        await esc(person)                                                    # closed
    return seen


async def checks(person, app) -> dict:
    """Every value read once, then judged."""
    await ready(person)                                                      # row 00000002, its tree
    await unfold(person, "billing")                                          # a folder with children
    return {"opening": await opening(person), "moving": await moving(person), "chords": await chords(person),
            "refusals": await refusals(person), "rebuilt": await rebuilt(person)}


def test_the_menu_from_the_keyboard(tmp_path, request):
    """Every value read once, then judged."""
    seen = run(tmp_path, request, checks)                                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    o, m, c, r = (seen[n] for n in ("opening", "moving", "chords", "refusals"))
    # Catches: the Menu key not opening the hovered row's menu, a box away from the row, nothing lit, keys not taken.
    assert o["menu"] == PAGE_MENU and o["lit"] == 0 and o["focus_open"] == "menu", o
    assert abs(o["box"]["left"] - o["row"]["left"]) <= 1 and abs(o["box"]["top"] - o["row"]["bottom"]) <= 1, o
    # Catches: arrows that wrap or run past the ends, a held key reaching the list, a plain key reaching the key map.
    assert (m["two"], m["top"]) == (2, 0) and m["held"] == {"lit": 5, "selected": True}, m
    assert m["plain"] == {"menu": PAGE_MENU, "panel": False}, m
    # Catches: ↵ not running the lit entry inside the key's handler (the clipboard refuses a write without it, K0.2).
    assert m["enter"]["writes"] == ["README.md"] and m["enter"]["said"] == "relative path copied", m
    assert m["enter"]["menu"] is None and m["enter"]["focus"] == o["focus_before"], (m, o)
    # Catches: Esc losing the focus; a window chord held by the menu; Shift+F10 not opening; another modifier opening.
    assert c["esc_focus"] == o["focus_before"], c
    assert c["chord"] == {"menu": "closed", "zoom": "reset"} and c["f10"] == FOLDER_MENU and c["f10_ctrl"] is None, c
    # Catches: a menu with no row under the pointer, or opened over the terminal's keys or a field's.
    assert r["no_row"] is None and r["term"] == {"menu": None, "focus": "term"} and r["field"], r
    assert r["in_field"] is None, r
    assert seen["rebuilt"]["rebuilt"] is True, seen["rebuilt"]                # the measure is of a rebuilt row
