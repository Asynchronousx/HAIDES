"""The browser checks of the layout and the help panel, on the fake app (its three made-up rows) in headless
Chrome: the bar's handle dragged (the width follows, is sent with `widths`, and a reload draws it again), the file's
handle dragged, fold and unfold bringing back exactly the wings and the file, a narrow window (a file takes the
centre's place; narrower, the bar starts hidden, and the bar control shows it in that page only), and the help
panel opened with `?`, drawing the key map as pushed and the table's commands. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_layout.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_settings import click, scene_app                         # a real click; the fake app
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WIDTH = "Math.round(document.getElementById({!r}).getBoundingClientRect().width)"  # a box's width as drawn
VIEW = "window.__ade.state().view"                                           # the shared view as pushed
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send


async def drag(page, handle: str, dx: float) -> None:
    """Press in the middle of a handle, move by `dx` in steps, release: real pointer events."""
    x, y = await page.eval(f"(() => {{ const r = document.getElementById({handle!r}).getBoundingClientRect(); "
                           "return [r.left + r.width / 2, r.top + r.height / 2]; })()")  # its middle
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # over it
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left",
                                                 "buttons": 1, "clickCount": 1})  # pressed
    for step in range(1, 6):                                                 # five moves
        await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + dx * step / 5, "y": y,
                                                     "button": "left", "buttons": 1})  # held
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x + dx, "y": y, "button": "left",
                                                 "buttons": 0, "clickCount": 1})  # released


async def handles(person, seen: dict) -> None:
    """The bar's handle, then a file opened and its handle; a reload draws both widths again."""
    page = person.page                                                       # page 1
    seen["bar-before"] = [await page.eval(WIDTH.format("bar")), await page.eval(f"{VIEW}.widths.bar")]
    await drag(page, "handle-bar", 60)                                       # 60 px to the right
    seen["bar-after"] = await until(page, f"{VIEW}.widths.bar === 420 && [{WIDTH.format('bar')}, {VIEW}.widths.bar]")
    await page.eval(COMMAND.format("open-file", '{path: "src/a.py"}'))       # a file of the selected checkout
    seen["file-before"] = await until(page, f"{VIEW}.file && !document.getElementById('filepane').hidden && "
                                            f"!document.getElementById('handle-file').hidden && {WIDTH.format('filepane')}")
    await drag(page, "handle-file", -40)                                     # 40 px to the left: wider
    seen["file-after"] = await until(page, f"{VIEW}.widths.file === 502 && [{WIDTH.format('filepane')}, {VIEW}.widths.file]")
    await person.shot("layout-01-handles-dragged")
    again = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a reload
    assert await person.wait_ready(page=again)                               # booted
    seen["reloaded"] = await until(again, f"[{WIDTH.format('bar')}, {WIDTH.format('filepane')}]")  # drawn again
    await person.chrome.close_page(again)                                    # gone


async def fold(person, seen: dict) -> None:
    """The fold control hides the wings and the file; the way back brings back exactly those (the two
    wings there are, and the file; the line's one control folds, the way back in the window's top bar brings back)."""
    page = person.page                                                       # page 1
    await until(page, f"{VIEW}.wings.length === 2 && {VIEW}.file !== null")  # both wings and a file shown
    await click(person, "#controls .fold-ctl")                               # the fold control, by its class
    seen["folded"] = await until(page, f"{VIEW}.wings.length === 0 && [{VIEW}.file, document.getElementById('filepane')"
                                       f".hidden, document.getElementById('bar').hidden, JSON.stringify({VIEW}.remembered)]")
    await click(person, "#topbar .tb-back")                                  # nothing shown: the session alone, its
                                                                             # way back in the top bar
    seen["unfolded"] = await until(page, f"{VIEW}.wings.length > 0 && [{VIEW}.wings.join(','), {VIEW}.file, "
                                         "document.getElementById('keymenu').hidden, document.getElementById('filepane').hidden]")


async def narrow(person, seen: dict) -> None:
    """At 1000 px an open file takes the centre's place; at 650 px the bar starts hidden in this page; the bar's
    arrow `›` at the line's left end shows it here (the bar's control left the line); nothing of it
    reaches the shared view."""
    page = person.page                                                       # page 1
    await page.viewport(1000, 800)                                           # narrower than 1100
    seen["file-only"] = await until(page, "getComputedStyle(document.getElementById('pane')).display === 'none' && "
                                          f"[document.getElementById('handle-file').hidden, {WIDTH.format('filepane')}]")
    await person.shot("layout-02-narrow-file-takes-the-centre")
    await page.eval(COMMAND.format("close-file", "{}"))                      # the file closed
    await page.viewport(650, 800)                                            # narrower than 700
    seen["bar-hidden"] = await until(page, f"document.getElementById('bar').hidden && {VIEW}.wings.join(',')")
    await person.shot("layout-03-narrower-bar-hidden")
    await click(person, "#tabs > .ctl[aria-label='Show the left bar']")    # the bar's arrow `›`
    seen["bar-here"] = await until(page, f"!document.getElementById('bar').hidden && {VIEW}.wings.join(',')")
    await page.viewport(1440, 900)                                           # wide again
    seen["wide"] = await until(page, "getComputedStyle(document.getElementById('pane')).display !== 'none' && "
                                     f"!document.getElementById('bar').hidden && {VIEW}.widths.bar")


async def help_panel(person, seen: dict) -> None:
    """`?` with the focus in the list opens the help: the key map as pushed, the table's commands; Esc closes."""
    page = person.page                                                       # page 1
    await page.eval("document.getElementById('sessions').focus()")           # the focus in the bar
    await person.type("?")                                                   # the key map's `?`
    seen["help-title"] = await until(page, "!document.getElementById('panel').hidden && "
                                           "document.getElementById('pane-title').innerText")
    rows = "[...document.querySelectorAll('{} .help-row')].filter((r) => !r.hidden).map((r) => r.innerText.replace(/\\s+/g, ' '))"
    seen["help-keys"] = await until(page, rows.format(".help-keys"))         # the key map
    seen["help-commands"] = await until(page, f"(() => {{ const r = {rows.format('.help-commands')}; return r.length && r; }})()")
    seen["help-more"] = await page.eval("document.querySelector('.help-commands .list-more').innerText")  # clipped
    await person.shot("layout-04-help")
    await person.key("Escape")                                               # `esc close`
    seen["help-closed"] = await until(page, "document.getElementById('panel').hidden")


async def layout_checks(person) -> dict:
    """The checks in the order a person meets them."""
    seen, page = {}, person.page                                             # what was found; page 1
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the reserved chord: the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await page.eval(COMMAND.format("select", '{session: "00000002", now: true}'))  # a checkout for the file
    await until(page, f"{VIEW}.selected === '00000002'")                     # selected
    await handles(person, seen)                                              # the two handles
    await fold(person, seen)                                                 # fold, unfold
    await narrow(person, seen)                                               # the narrow rules
    await help_panel(person, seen)                                           # `?`
    return seen                                                              # for the assertions


def test_handles_fold_narrow_windows_and_help(tmp_path, request):
    """A handle dragged and kept, fold and unfold, a narrow window, the help panel."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app()                                         # the fixture's three rows
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await layout_checks(person)                               # the checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())                                               # one run
    assert seen["bar-before"] == [360, None]                                 # the page's rule at 1440: 360, unset
    assert seen["bar-after"] == [420, 420]                                   # followed the pointer, sent, kept
    assert seen["file-before"] == 462 and seen["file-after"] == [502, 502]   # the page's width rule, dragged
    assert seen["reloaded"] == [420, 502]                                    # a reload draws both again
    assert seen["folded"] == [None, True, True, '{"wings":["bar","menu"],"file":"src/a.py","centre":true}']  # hidden, remembered
    assert seen["unfolded"] == ["bar,menu", "src/a.py", False, False]        # exactly those back, the key
                                                                             # menu with them (no top line)
    assert seen["file-only"] == [True, 600]                                  # 1000 - 48 margins - 320 bar - 32 gutter
    assert seen["bar-hidden"] == "bar,menu" and seen["bar-here"] == "bar,menu"  # the view unchanged both times
    assert seen["wide"] == 420                                               # back at 1440: the kept width
    assert seen["help-title"] == "Help"                                      # over the panel
    keys = [line.split(" ")[0] for line in seen["help-keys"][:8]]            # the first group's, moving
    assert keys == ["↑", "↓", "↵", "w", "ctrl+tab", "/", "←", "→"]           # ← → fold and unfold a group
    assert seen["help-keys"][2] == "↵ type in the session, or open it"       # what a press does, in words
    assert any(line.startswith("ctrl+q the quick commands") for line in seen["help-keys"])  # told here, in no upper line
    assert "n or + a new session" in seen["help-keys"]                       # each action once, with all its chords
    assert seen["help-commands"][0].startswith("about the app's name, version, creator, repository and licence")  # the
                                                                             # table, by name (`about` first)
    assert seen["help-more"].startswith("… ") and seen["help-closed"] is True  # clipped, said; Esc closed it
