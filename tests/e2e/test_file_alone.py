"""The file alone, on the fake app with the scene `whole` in headless Chrome at 1440×900:
the control on the file's head hides the session and the file takes all the room right of the bar; the focus leaves
the terminal and nothing typed reaches a pty; a second file stays
alone; the control, `×`, the key `e` from the bar and a click on the selected row bring the session back with its grid
as it was; a reload shows what was left; a panel opens where it is seen, the file pane hidden meanwhile, here and in
a window under 1,100 px. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_file_alone.py [--shots DIR]
"""
import asyncio                                                               # the quiet period passes

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the guide's row: a checkout with files
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
CENTRE = "window.__ade.state().view.centre"                                  # the shared view's centre
PANE_GONE = "getComputedStyle(document.getElementById('pane')).display === 'none'"  # the session takes no room
FILE_BOX = ("(() => { const r = document.getElementById('filepane').getBoundingClientRect(); "
            "return [Math.round(r.left), Math.round(r.right)]; })()")        # the file pane's edges
LIT = "document.querySelector('#filepane .file-alone').classList.contains('on')"  # the control lit
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the focus in the terminal
SHOWN = "(e => !!e && e.offsetWidth > 0)(document.getElementById({!r}))"     # a region laid out in sight


async def alone(person, seen: dict) -> None:
    """Open a file, click the control: the file alone, the focus out of the terminal, nothing typed reaches it."""
    page = person.page                                                       # the page
    await page.eval(COMMAND.format("open-file", '{path: "guide/build.py"}'))  # a file of the guide
    await until(page, f"{SHOWN.format('filepane')} && !!document.querySelector('#filepane .file-alone')")
    await click(person, "#term")                                             # the focus in the terminal first
    await asyncio.sleep(0.5)                                                 # the widget refits beside the file
    seen["grid"] = await page.eval("JSON.stringify(window.__ade.size())")    # the terminal's grid beside the file
    await click(person, "#filepane .file-alone")                             # the control
    seen["alone"] = await until(page, f"{CENTRE} === false && {PANE_GONE} && [{FILE_BOX}, {LIT}, {IN_TERM}]")
    await person.shot("file-alone-01")
    before = await page.eval("window.__ade.screen()")                        # the fake terminal's screen
    await person.type("xyz")                                                 # keys pressed where the focus is
    await asyncio.sleep(0.6)                                                 # an echo would be drawn by now
    seen["typed"] = await page.eval("window.__ade.screen()") == before       # nothing reached its pty


async def browse_and_back(person, seen: dict) -> None:
    """A second file from the tree stays alone; the control brings the session back with its grid."""
    page = person.page                                                       # the page
    await click(person, "#files .tree-line .name", "README.md")              # another file, from the tree
    seen["second"] = await until(page, f"window.__ade.state().view.file === 'README.md' && [{CENTRE}, {PANE_GONE}]")
    await click(person, "#filepane .file-alone")                             # the control again
    seen["back"] = await until(page, f"{CENTRE} === true && !({PANE_GONE}) && !({LIT})")
    await asyncio.sleep(0.5)                                                 # the widget refits on the resize
    seen["grid-back"] = await page.eval("JSON.stringify(window.__ade.size())")  # the grid now
    await click(person, "#filepane .file-alone")                             # alone again
    await until(page, f"{CENTRE} === false")
    await click(person, "#filepane .file-close")                             # `×`
    seen["closed"] = await until(page, f"window.__ade.state().view.file === null && [{CENTRE}, !({PANE_GONE})]")


async def key_and_row(person, seen: dict) -> None:
    """The key `e` from the bar, both ways; a click on the selected row brings the session back."""
    page = person.page                                                       # the page
    await page.eval(COMMAND.format("open-file", '{path: "guide/build.py"}'))  # a file again
    await until(page, SHOWN.format("filepane"))
    await page.eval("document.getElementById('sessions').focus()")           # the focus in the bar
    await person.type("e")                                                   # the key map's `e`
    seen["key"] = await until(page, f"{CENTRE} === false && {PANE_GONE}")
    await page.eval("document.getElementById('sessions').focus()")           # still in the bar
    await person.type("e")                                                   # again: back
    seen["key-back"] = await until(page, f"{CENTRE} === true && !({PANE_GONE})")
    await click(person, "#filepane .file-alone")                             # alone
    await until(page, f"{CENTRE} === false")
    await click(person, f"#sessions .row[data-key='{GUIDE}']")               # a click on the selected row
    seen["row"] = await until(page, f"{CENTRE} === true && !({PANE_GONE})")


async def reload_and_panels(person, seen: dict) -> None:
    """Left alone, a reload shows it alone; a panel opens where it is seen and Esc gives the file back; the same in
    a window under 1,100 px with the file beside nothing."""
    page = person.page                                                       # the page
    await click(person, "#filepane .file-alone")                             # alone, the file still open
    await until(page, f"{CENTRE} === false")
    again = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a reload
    assert await person.wait_ready(page=again)                               # booted
    seen["reload"] = await until(again, f"{CENTRE} === false && {PANE_GONE} && {SHOWN.format('filepane')}")
    await person.chrome.close_page(again)                                    # gone
    seen["panel"] = await panel_seen(person)                                 # the settings panel, alone
    await click(person, "#filepane .file-alone")                             # the session back
    await until(page, f"{CENTRE} === true")
    await page.viewport(1000, 900)                                           # under 1,100 px: the narrow rule
    seen["narrow"] = await until(page, f"{PANE_GONE} && [document.querySelector('#filepane .file-alone')"
                                       f".offsetParent === null, {CENTRE}]")  # the control has nothing to do
    seen["panel-narrow"] = await panel_seen(person)                          # the settings panel, narrow
    await page.viewport(1440, 900)                                           # back


async def panel_seen(person) -> list:
    """Open the settings panel from the key menu and close it with Esc: [panel seen and file hidden, file back]."""
    page = person.page                                                       # the page
    await click(person, ".tb-settings")                                    # the key menu's button
    opened = await until(page, f"{SHOWN.format('panel')} && !{SHOWN.format('filepane')} && "
                               "document.querySelector('.panel-settings').getBoundingClientRect().width > 0")
    await person.shot("file-alone-panel")
    await person.key("Escape")                                               # `esc close`
    back = await until(page, f"document.getElementById('panel').hidden && {SHOWN.format('filepane')} && {PANE_GONE}")
    return [opened, back]                                                    # both held


async def alone_checks(person, app) -> dict:
    """The checks in the order a person meets them."""
    seen = {}                                                                # what was found
    await unfolded(person, GUIDE)                                            # the wings, the guide selected
    await alone(person, seen)                                                # the control, the focus
    await browse_and_back(person, seen)                                      # a second file; back; `×`
    await key_and_row(person, seen)                                          # `e`; a click on the row
    await reload_and_panels(person, seen)                                    # a reload; the panels
    return seen                                                              # for the assertions


def test_the_file_alone(tmp_path, request):
    """The file alone, on the page."""
    seen = run_pair(tmp_path, request, ("whole",), alone_checks)             # one run
    # Catches: the session still drawn, the file not given the room, the control not lit, the focus left in a
    # terminal nobody sees.
    (left, right), lit, in_term = seen["alone"]                              # as drawn
    assert left == 416 and right == 1416 and lit is True and in_term is False  # bar 360 + gutter 32 + 24; margin 24
    # Catches: keys written into a session the person cannot see.
    assert seen["typed"] is True
    assert seen["second"] == [False, True]                                   # browsing keeps the file alone
    assert seen["back"] is True and seen["grid-back"] == seen["grid"]        # the session back, its grid as it was
    assert seen["closed"] == [True, True]                                    # `×`: the session back
    assert seen["key"] is True and seen["key-back"] is True and seen["row"] is True  # `e` both ways; the row
    assert seen["reload"] is True                                            # as left
    # Catches: a panel opened inside a pane that takes no room (unseen), or the file not given back after it.
    assert seen["panel"] == [True, True] and seen["panel-narrow"] == [True, True]
    assert seen["narrow"] == [True, True]                                    # under 1,100 px: no control, view unmoved
