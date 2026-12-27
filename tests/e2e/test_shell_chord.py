"""The shell's chord, its control, its height and its two other places, on the fake app with the
scene `shell` in headless Chrome at 1440×900. The chords are sent as the layouts in use deliver them:
`key` "`" (a plain US layout), `key` "Dead" with `code` "Backquote" (`us+intl`, the layout in
use), `key` "S" with Ctrl and Shift; and `key` "\\" with `code` "Backquote" (the Italian layout) toggles nothing. The
stand-ins are `cat -v`: a chord's character that reached a pty would show (`^@`, `^S`, `` ` ``).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_shell_chord.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import (COMMAND, DRAWN, IN_SHELL, IN_TERM, RUNNING, SHELL_SCREEN, attached, has)  # helpers
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE = "00000002"                                                             # a running row of the default fixture
CHORDS = {"us": ("`", "Backquote", CTRL, 192), "intl": ("Dead", "Backquote", CTRL, 192),  # the backquote's two
          "s": ("S", "KeyS", CTRL | SHIFT, 83), "it": ("\\", "Backquote", CTRL, 220)}  # Ctrl+Shift+S; Italian `\`
IN_LIST = "!!(document.activeElement && document.activeElement.closest('#sessions'))"  # the keys go to the list
SHOWN = "window.__ade.state().view.shell"                                    # the drawer, as pushed
SESSION = "window.__ade.screen()"                                            # the session's screen
ONE_TONE = ("(s => s.color === getComputedStyle(document.querySelector('#keymenu')).color)("
            "getComputedStyle(document.querySelector('#keymenu .menu-shell')))")  # the control in the menu's colour


async def chord(person, name: str) -> None:
    """One chord pressed and released as the layout delivers it: no text, no Alt."""
    key, code, mods, vk = CHORDS[name]                                       # how the layout reports it
    page = await person.front()                                              # in front
    for kind in ("rawKeyDown", "keyUp"):                                     # pressed, released
        await page.send("Input.dispatchKeyEvent", {"type": kind, "key": key, "code": code, "modifiers": mods,
                                                   "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk})


async def flip(person, name: str, shown: bool) -> bool:
    """A chord that should show (`shown`) or hide the drawer; True once the view says so."""
    await chord(person, name)                                                # pressed
    return bool(await until(person.page, f"{SHOWN} === {'true' if shown else 'false'}"))  # pushed


async def chord_checks(person, app) -> dict:
    """Each chord from the terminal, from the shell and from the list; the Italian backquote; the reserved chord."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the focus in the terminal
    for name in ("us", "intl", "s"):                                         # the chords that toggle
        await flip(person, name, True)                                       # from the terminal: shown
        await until(page, f"{RUNNING} && {IN_SHELL}")                        # the focus in the shell
        await flip(person, name, False)                                      # from the shell: hidden
        await until(page, IN_TERM)                                           # the focus back in the terminal
    await person.type("z")                                                   # a marker typed in the session
    seen["session"] = await until(page, f"{SESSION}.includes('z') && {SESSION}")  # what reached its pty
    await flip(person, "us", True)                                           # shown again
    await until(page, IN_SHELL)                                              # the focus in it, its tail written
    await person.type("y")                                                   # a marker in the shell
    seen["shell"] = await until(page, has("y"))                              # what reached its pty
    await chord(person, "it")                                                # the Italian backquote: Ctrl+\
    seen["it"] = await until(page, has("^\\"))                               # FS, where it went before: the shell
    seen["it_shown"] = await page.eval(SHOWN)                                # nothing toggled
    await person.key("q", CTRL)                                              # the reserved chord, from the shell
    seen["reserved"] = await until(page, f"!document.getElementById('bar').hidden && {IN_LIST}")  # the manager
    for name in ("us", "s"):                                                 # from the list
        seen[f"list_{name}"] = await flip(person, name, False) and await flip(person, name, True)  # hidden, shown
    seen["menu"] = await until(page, f"{IN_SHELL} && document.querySelector('#keymenu .menu-keys').innerText"
                                     ".replace(/\\s+/g, ' ').trim()")        # the words, as test_key_menu reads them
    return seen


def test_each_chord_toggles_the_drawer_wherever_the_focus_is_and_reaches_no_pty(tmp_path, request):
    """Ctrl+` (US and us+intl's dead key) and Ctrl+Shift+S from the terminal, the shell and the list; Ctrl+\\ of the
    Italian layout toggles nothing; the reserved chord from the shell; the key menu's words there."""
    seen = run_pair(tmp_path, request, ("shell",), chord_checks)             # the scene's checks
    # catches a chord's character typed into a session or a shell (NUL, XOFF as Ctrl+S, the backquote)
    for screen in (seen["session"], seen["shell"]):                          # both stand-ins
        assert "^@" not in screen and "^S" not in screen and "`" not in screen, screen
    # catches the Italian key read from its physical place (`code`) and taken from the shell
    assert "^\\" in seen["it"] and seen["it_shown"] is True
    assert seen["reserved"] and seen["list_us"] and seen["list_s"]           # catches a chord that acts nowhere
    assert seen["menu"] == "ctrl+q quick commands ctrl+` hide shell help"      # catches a menu that names the list's keys


async def control_checks(person, app) -> dict:
    """The control (in the key menu, never lit): the focus where the command puts it; the drag within
    its bounds, kept by a reload; the Diff tab; the session alone."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the focus in the terminal
    await click(person, "#keymenu .menu-shell")                              # the control, in the key menu
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 720, "y": 300})  # the pointer off it
    seen["lit"] = await until(page, f"{DRAWN} && {IN_SHELL} && {ONE_TONE}")  # shown, the focus in it, never lit
    await click(person, "#keymenu .menu-shell")                              # again
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 720, "y": 300})  # the pointer off it
    seen["off"] = await until(page, f"!({DRAWN}) && {IN_TERM} && {ONE_TONE}")  # hidden, the focus back
    await click(person, "#keymenu .menu-shell")                              # shown for the drag
    await until(page, DRAWN)                                                 # drawn
    pane = await page.eval("document.getElementById('pane').getBoundingClientRect().height")  # the pane's height
    for dy in (-2000, 2000, -80):                                            # up past 70 %, down past six lines, a little
        await vertical(page, dy)                                             # the drawer's top edge dragged
        seen.setdefault("heights", []).append(await until(page, "(h => h > 0 && Math.abs(h - window.__ade.state().view.widths"
                                                                 ".shell) <= 1 && h)(document.getElementById('shell')"
                                                                 ".getBoundingClientRect().height)"))  # once it is pushed:
                                                                             # a push of this drag may not come into the next
    seen["pane"] = pane                                                      # for the bounds
    last = round(seen["heights"][-1])                                        # what the last drag left
    kept = await until(page, f"(h => Math.abs(h - {last}) <= 1 && h)(window.__ade.state().view.widths.shell)")  # sent
                                                                             # with `widths`: the last one, not the one before
    await page.send("Page.reload")                                           # a reload
    await until(page, "document.documentElement?.dataset.state === 'ready'", 20)  # booted again
    seen["kept"] = (kept, await until(page, "(e => !e.hidden && Math.round(e.getBoundingClientRect().height))"
                                            "(document.getElementById('shell'))"))
    await page.eval(COMMAND.format("tab", "{tab: 'diff'}"))                  # the Diff tab
    seen["diff"] = await until(page, "(d => !document.getElementById('diff-tab').hidden && d.bottom <= "
                                     "document.getElementById('shell').getBoundingClientRect().top + 1)"
                                     "(document.getElementById('diff-tab').getBoundingClientRect())")
    await page.eval(COMMAND.format("tab", "{tab: 'session'}"))               # back
    await page.eval(COMMAND.format("fold", "{}"))                            # the session alone
    seen["alone"] = await until(page, f"document.getElementById('app').hasAttribute('data-alone') && {DRAWN} && "
                                      "document.querySelector('#keymenu .menu-shell').getClientRects().length === 0")  # control not drawn
    await person.shot("session-alone-with-the-shell")
    return seen


async def vertical(page, dy: float) -> None:
    """Drag the drawer's top edge by `dy` with real pointer events (negative: up, taller)."""
    box = await until(page, "(r => [r.left + r.width / 2, r.top + 2])(document.getElementById('handle-shell')"
                            ".getBoundingClientRect())")                     # the edge
    x, y = box                                                               # where the press lands
    end = max(2, min(await page.eval("window.innerHeight") - 2, y + dy))     # within the window: the browser drops
    dy = end - y                                                             # a pointer outside it
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # over it
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left",
                                                 "clickCount": 1})           # pressed
    for step in range(1, 6):                                                 # a few moves
        await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y + dy * step / 5,
                                                     "button": "left", "buttons": 1})
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y + dy, "button": "left",
                                                 "clickCount": 1})           # released


def test_the_control_the_height_and_the_two_other_places(tmp_path, request):
    """The control toggles, in the menu's one tone; the drag stays within six lines and 70 % and a reload keeps it;
    under the diff on the Diff tab; under the session in the session alone, with no control drawn."""
    seen = run_pair(tmp_path, request, ("shell",), control_checks)           # the scene's checks
    assert seen["lit"] and seen["off"]                                       # catches a control that leaves the focus behind
    tall, short, last = seen["heights"]                                      # the three drags
    assert abs(tall - 0.7 * seen["pane"]) <= 2 and abs(short - (6 * 19.5 + 16 + 24 + 1)) <= 1 and last > short  # catches
                                                                             # a height past 70 % or under six lines
    assert abs(seen["kept"][0] - seen["kept"][1]) <= 1                       # catches a height lost by a reload
    assert seen["diff"] and seen["alone"]                                    # catches a drawer drawn in the wrong place
