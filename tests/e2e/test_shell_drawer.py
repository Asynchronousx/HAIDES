"""The shell's drawer, on the fake app with the scene `shell` in headless Chrome at 1440×900. The
shell's stand-in is the fake composition's `cat -v` in raw mode: what reaches it comes back as text. No session and no
shell of the person is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_shell_drawer.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import (COMMAND, DRAWN, IN_SHELL, PASTE, SHELL_SCREEN, attached, drawer_box, has,  # the
                                  toggled, typed)                            # drawer's helpers
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE, TWO = "00000002", "00000003"                                            # two running rows of the default fixture
SESSION = "window.__ade.screen()"                                            # the session's screen


async def typing_checks(person, app) -> dict:
    """Opened with the focus in it; keys of the map typed there; the terminal refit; a paste; hidden again."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the session, its terminal live
    await person.type("made up session text")                                # the session's own row
    await until(page, f"{SESSION}.includes('made up session text')")         # echoed there
    rows = await page.eval("window.__ade.size().rows")                       # the terminal's rows alone
    await toggled(person, True)                                              # the drawer, the focus in it
    view = await page.eval("window.__ade.state().view")                      # before the keys
    seen["under"] = await page.eval("(t => t.bottom <= document.getElementById('shell').getBoundingClientRect().top + 1)"
                                    "(document.getElementById('session-tab').getBoundingClientRect())")  # under it
    await typed(person, "sdfnm/")                                            # the map's keys in the list
    seen["echo"] = await until(page, has("sdfnm/"))                          # echoed by `cat -v`
    seen["view"] = (view, await page.eval("window.__ade.state().view"))      # no command ran
    seen["rows"] = (rows, await until(page, f"(r => r < {rows} && r)(window.__ade.size().rows)"))  # refit, smaller
    seen["session"] = await page.eval(f"{SESSION}.includes('made up session text')")  # no row of its own lost
    await page.eval(f"{PASTE}('a\\x1b[201~b')")                              # a paste with an escape in it
    seen["paste"] = await until(page, has("a[201~b"))                        # what reached the stand-in
    await person.shot("drawer-typed-and-pasted")
    await toggled(person, False)                                             # hidden: the focus to the terminal
    seen["hidden"] = await page.eval("window.__ade.state().view.shell")      # the view says it
    return seen


def test_the_drawer_opens_with_the_focus_and_keeps_its_keys(tmp_path, request):
    """Opened under the session with the focus in it; its keys are the shell's; the terminal refits and keeps its
    text; a paste is cleaned; hidden, the focus goes back to the terminal."""
    seen = run_pair(tmp_path, request, ("shell",), typing_checks)            # the scene's checks
    assert seen["under"] is True                                             # catches a drawer drawn over the session
    # catches a key of the map (s stop, d hide, f fold, n new, m edit, / filter) run from the shell
    assert "sdfnm/" in seen["echo"] and seen["view"][0] == seen["view"][1]
    assert seen["rows"][1] < seen["rows"][0] and seen["session"] is True     # catches a terminal not refit, or emptied
    # catches ESC kept in a paste (a bracket ended early, the rest run at the prompt)
    assert "a[201~b" in seen["paste"] and "^[" not in seen["paste"]
    assert seen["hidden"] is False                                           # catches a toggle that does not hide


async def sessions_checks(person, app) -> dict:
    """Two sessions' shells; a reload; the wheel over the drawer; a session with no shell; a panel; the file alone."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the first session
    await toggled(person, True)                                              # its shell
    await person.type("first")                                               # its text
    await until(page, has("first"))                                          # echoed
    for _ in range(40):                                                      # a history: line feeds (Ctrl+J)
        await person.key("j", CTRL)                                          # LF, through the stand-in
    await person.type("end")                                                 # the last line's text
    await until(page, has("end"))                                            # echoed at the bottom
    await click_row(person, TWO)                                             # the second session
    seen["words"] = await until(page, f"window.__ade.state().view.selected === {TWO!r} && !({DRAWN}) && "
                                      "!window.__ade.state().shell.running && 'none'")  # never picked: no drawer
    await toggled(person, True)                                              # opened by the person: its shell
    await until(page, f"window.__ade.state().shell.running && {IN_SHELL}")   # started, the focus in it
    await person.type("second")                                              # its own text
    seen["second"] = await until(page, has("second"))                        # shown
    await click_row(person, ONE)                                             # back to the first
    seen["first"] = await until(page, has("end"))                            # its tail again
    seen["first_alone"] = "second" not in seen["first"]                      # not the other's
    await page.send("Page.reload")                                          # a reload
    await until(page, "document.documentElement?.dataset.state === 'ready'", 20)  # booted again
    seen["reloaded"] = await until(page, has("end"), 15)                     # the drawer and the tail again
    box = await drawer_box(page)                                             # where the drawer is
    before, session = await page.eval(SHELL_SCREEN), await page.eval(SESSION)  # both screens now
    await page.wheel(box["x"], box["y"], -600)                               # the wheel over the drawer, up
    seen["scrolled"] = await until(page, f"{SHELL_SCREEN} !== {before!r}", 5)  # its own history moved
    seen["session_same"] = await page.eval(f"{SESSION} === {session!r}")     # the session got nothing
    await page.eval("import('./js/shell.js').then((m) => (m.focus(), true))")  # the focus in the drawer
    await until(page, IN_SHELL)                                              # there
    await page.eval(COMMAND.format("open-file", "{path: 'made-up.txt'}"))    # a file opened …
    await page.eval(COMMAND.format("centre", "{shown: false}"))              # … alone in the centre's place
    seen["file_alone"] = await until(page, f"!({DRAWN}) && !{IN_SHELL}")     # not drawn, the focus out of it
    await page.eval(COMMAND.format("close-file", "{}"))                      # closed
    await until(page, DRAWN)                                                 # drawn again
    await person.key(",")                                                    # the settings panel (the focus in the list)
    seen["panel"] = await until(page, f"!document.getElementById('panel').hidden && !({DRAWN})")  # not under a panel
    return seen


def test_each_session_has_its_shell_and_the_drawer_is_drawn_where_it_should(tmp_path, request):
    """Each session shows its own shell; a reload draws it again; the wheel scrolls the drawer alone; a session with
    no shell says so and a press starts one; under a panel and with the file alone the drawer is not drawn."""
    seen = run_pair(tmp_path, request, ("shell",), sessions_checks)          # the scene's checks
    # catches a selection that starts a shell, or the first session's drawer drawn over the second
    assert seen["words"] == "none"
    assert "second" in seen["second"] and seen["first_alone"] is True        # catches one session's text in another's
    assert "end" in seen["reloaded"]                                         # catches a reload that loses the tail
    # catches a wheel over the drawer that scrolls the session, or a drawer with no history of its own
    assert seen["scrolled"] and seen["session_same"] is True
    assert seen["file_alone"] and seen["panel"]                              # catches a drawer over the file or a panel
