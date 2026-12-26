"""The Files tree's browser checks against the fake app with the scene `files` (no session is started): headless Chrome,
real mouse events. The Files tree one level at a time with its marks, a folder opened and folded away, a file sent
to the pane, the section collapsed and back; the pages over the session (seven lines in their menu) and one opened in
the browser. The real `Changes` reads the scene's git.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_files.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository, the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.native_page import NOT_ABOVE                                  # the bar's lists, scrolled natively
from tests.e2e.pages_menu import MENU, SAID, TITLES, open_pages, press_page  # the pages over the session
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
TREE = (f"[...document.querySelectorAll('#files .tree-line')].filter((e) => e.offsetParent && {NOT_ABOVE}(e))"
        ".map((e) => e.innerText.replace(/\\s+/g, ' ').trim())")             # the tree as drawn
TEXT = "((sel) => { const e = document.querySelector(sel); return e && e.offsetParent ? e.innerText.replace(/\\s+/g, ' ').trim() : null; })"


async def scene_app() -> "tuple[asyncio.subprocess.Process, str]":
    """Start `python -m tests.fakes.app --scene files` and read the address it prints."""
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", "--scene", "files",
                                               cwd=str(REPO), stdout=asyncio.subprocess.PIPE)  # the scene
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


async def opened_address(app) -> str:
    """The next address the fake browser was handed (it prints each as `ADDRESS <url>`), skipping other lines."""
    while True:                                                              # the launcher's own line comes first
        line = (await asyncio.wait_for(app.stdout.readline(), 10)).decode().strip()  # bounded
        if line.startswith("ADDRESS https://"):                              # not the window's own loopback address
            return line.split(" ", 1)[1]                                     # the address


async def click(person, selector: str) -> None:
    """A real click in the middle of the first element `selector` names."""
    box = await person.page.eval(f"(() => {{ const r = document.querySelector({json.dumps(selector)})"
                                 ".getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    await (await person.front()).mouse(box[0], box[1])                       # pressed and released


def line(path: str) -> str:
    """The selector of the tree line of `path`."""
    return f"#files .tree-line[data-path={json.dumps(path)}]"                # by its path


async def tree_checks(person) -> dict:
    """The tree of row 00000002, a folder opened twice deep, a file sent to the pane, a fold, a collapse."""
    seen, page = {}, person.page                                             # what was found; the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, "00000002")                                      # the row with the transcript
    await until(page, "(() => { const f = window.__ade.state().panels.files; return f && f.listings[''] && "
                      "document.querySelectorAll('#files .tree-line').length > 0; })()")  # listed and drawn
    seen["head"] = await page.eval(f"{TEXT}('#files .section-head')")        # label, path
    seen["top"] = await page.eval(TREE)                                      # one level
    seen["branch"] = await page.eval("document.querySelector('#files .branch').innerText.trim()")  # pushed
    await click(person, line("billing"))                                     # open a folder
    await until(page, "'billing' in window.__ade.state().panels.files.listings")
    await click(person, line("billing/config"))                              # and one inside it
    await until(page, f"!!document.querySelector({json.dumps(line('billing/config/loader.py'))})")  # drawn
    seen["deep"] = await page.eval(TREE)                                     # three levels
    seen["struck"] = await page.eval(f"getComputedStyle(document.querySelector('{line('billing/config/legacy.py')} .name'))"
                                     ".textDecorationLine")                  # a deleted file
    await person.shot("files-01-tree-opened")
    await click(person, line("billing/config/loader.py"))                    # a file
    seen["file"] = await until(page, "(() => { const s = window.__ade.state(); return s.view.file === "
                                     "'billing/config/loader.py' && s.panels.file && s.panels.file.path; })()")
    await click(person, line("billing"))                                     # folded away on this page
    seen["folded"] = await until(page, f"(() => {{ const t = {TREE}; return t.length === 7 && t; }})()")
    await click(person, "#files .label")                                     # the section collapsed
    seen["collapsed"] = await until(page, "window.__ade.state().view.collapsed.includes('files') && "
                                          "document.querySelector('#files .tree').hidden")
    await click(person, "#files .label")                                     # and back
    seen["back"] = await until(page, "!window.__ade.state().view.collapsed.includes('files') && "
                                     "!document.querySelector('#files .tree').hidden")
    return seen                                                              # for the assertions


async def page_checks(person, app) -> dict:
    """The pages' word and its menu, seven lines; a click hands the first page to the browser."""
    seen, page = {}, person.page                                             # what was found; the page
    seen["word"] = await page.eval(SAID)                                     # its word, their number
    await open_pages(person)                                                 # the menu
    seen["pages"] = await page.eval(TITLES)                                  # its lines
    seen["scrolls"] = await page.eval(f"(e => e.scrollHeight > e.clientHeight)(document.querySelector('{MENU}'))")
    await person.shot("files-02-artifacts")
    await press_page(person)                                                 # the first page
    seen["opened"] = await opened_address(app)                               # what the browser was handed
    return seen                                                              # for the assertions


def test_files_and_the_pages_against_the_scene(tmp_path, request):
    """The tree, its marks, a folder opened and folded, a file to the pane, the collapse; the pages."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app()                                         # the scene
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await tree_checks(person), await page_checks(person, app)
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    tree, pages = asyncio.run(body())
    assert tree["head"] == "FILES ~/project-1 refactor/made-up ↑2"          # the folder as read; the branch
    assert tree["top"] == ["billing M", "docs M", "tests M", "leak", "Makefile", "pyproject.toml", "README.md"]
    assert tree["branch"] == "refactor/made-up ↑2"                           # as the scene's git says it
    assert tree["deep"] == ["billing M", "config M", "__init__.py M", "legacy.py D", "loader.py M", "parser.py A",
                            "schema.py", "empty", "invoices", "docs M", "tests M", "leak", "Makefile",
                            "pyproject.toml", "README.md"]                   # one level at a time, marked
    assert tree["struck"] == "line-through"                                  # the deleted file struck
    assert tree["file"] == "billing/config/loader.py"                        # sent to the pane
    assert tree["folded"][0] == "billing M"                                  # folded away, still marked
    assert tree["collapsed"] is True and tree["back"] is True                # the section's label
    assert pages["word"].split()[-1] == "7"                                  # the count; its word where there is room
    assert pages["pages"] == [f"made-up page {i}" for i in range(1, 8)]      # all seven, in order
    assert pages["scrolls"] is False                                         # and in view
    assert pages["opened"] == "https://claude.ai/made-up-page-1"             # the browser, and nothing else


STRIP = "[...document.querySelectorAll('#strip .entry')].map((e) => [e.innerText.replace(/\\s+/g, ' ').trim(), e.className])"
ITEMS = "[...document.querySelectorAll('.agent-view .item')].filter((e) => !e.hidden).map((e) => e.innerText.replace(/\\s+/g, ' ').trim())"
ALIVE = "(() => { const t = window.__ade.state().terminal; return t.alive && t.kind === 'attach' && t.session; })()"


async def strip_checks(person) -> dict:
    """The strip of row 00000002; a subagent's items in the terminal's place, the terminal hidden and still
    attached; `main` brings the terminal back."""
    seen, page = {}, person.page                                             # what was found; the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, "00000002")                                      # the row with two subagents
    seen["strip"] = await until(page, f"(() => {{ const s = {STRIP}; return s.length === 3 && s; }})()")
    seen["attached"] = await until(page, ALIVE)                              # its terminal
    await click(person, "#strip .entry[data-agent='a0000000000000001']")     # the finished one
    seen["items"] = await until(page, f"(() => {{ const i = {ITEMS}; return i.length === 4 && i; }})()")
    seen["shown"] = await page.eval("window.__ade.state().view.subagent")    # the shared view
    seen["term_hidden"] = await page.eval("document.getElementById('term').offsetParent === null")
    seen["note"] = await page.eval(f"{TEXT}('.agent-view .agent-note')")     # read-only, and why
    seen["still"] = await page.eval(ALIVE)                                   # hidden, not closed
    await person.shot("files-03-subagent-shown")
    await click(person, "#strip .entry[data-agent='']")                      # `main`
    seen["back"] = await until(page, "window.__ade.state().view.subagent === null && "
                                     "document.getElementById('term').offsetParent !== null && "
                                     "document.querySelector('.agent-view').hidden")
    seen["after"] = await page.eval(ALIVE)                                   # the same pty
    return seen                                                              # for the assertions


async def link_checks(person, app) -> dict:
    """A path and an address typed on the screen (cat echoes them): a plain click opens nothing, a Shift+click on
    the path opens it in the pane, one on the address hands it to the browser."""
    seen, page = {}, person.page                                             # what was found; the page
    await person.click_cell(2, 2)                                            # this page owns the terminal
    await person.type("see billing/config/loader.py:12 or https://example.org/x")  # back from cat
    screen = await person.wait_screen(lambda s: "example.org/x" in s)        # drawn
    row = next(i for i, text in enumerate(screen.split("\n")) if "loader.py" in text)  # where it stands
    text = screen.split("\n")[row]                                           # that row
    await person.click_cell(text.index("loader.py"), row)                    # a plain click: the session's
    await asyncio.sleep(1.0)                                                 # it would have opened by now
    seen["plain"] = await page.eval("window.__ade.state().view.file")        # nothing
    await person.click_cell(text.index("see"), row, SHIFT)                   # a word that is no candidate
    await person.click_cell(text.index("loader.py"), row, SHIFT)             # the path, with Shift
    seen["path"] = await until(page, "window.__ade.state().view.file")       # opened in the pane
    seen["pane"] = await page.eval("window.__ade.state().panels.file")       # its panel
    # the pane narrows the terminal and this row may wrap: the address is read whole all the same (the
    # integration's fix, tests/e2e/test_pair_links_wrap.py)
    await person.click_cell(text.index("example.org"), row, SHIFT)           # the address, with Shift
    seen["address"] = await opened_address(app)                              # what the browser was handed
    await person.shot("files-04-links")
    await click_row(person, "00000001")                                      # a row with no subagent
    seen["empty_strip"] = await until(page, "window.__ade.state().view.selected === '00000001' && (s => { "
                                            "const r = s.getBoundingClientRect(); return s.hidden && r.height === 0 && "
                                            "!s.querySelector('.entry'); "
                                            "})(document.getElementById('strip'))")  # another session: no room
    return seen                                                              # for the assertions


def test_strip_and_links_against_the_scene(tmp_path, request):
    """The strip, a subagent's items in the terminal's place and back; Shift+click on a path and an address."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app()                                         # the scene
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await strip_checks(person), await link_checks(person, app)
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    strip, links = asyncio.run(body())
    assert strip["strip"] == [["main", "entry on"], ["general-purpose: made-up task 2 ●", "entry"],
                              ["Explore: made-up task 1", "entry"]]        # main first, each with its mark (a tick is drawn); the
                                                                             # running one first
    assert strip["items"] == ["> made-up question 1", "● made-up answer 1", '● Grep({"pattern": "made-up-1"})',
                              "⎿ made-up result 1"]                          # prompt, text, tool call, result
    assert strip["shown"] == "a0000000000000001" and strip["term_hidden"] is True
    assert strip["note"] == "Read-only: a subagent of this session. Its permission prompts appear in main."
    assert strip["attached"] == strip["still"] == strip["after"] == "00000002"  # hidden, never closed
    assert strip["back"] is True                                             # main: the terminal again
    assert links["plain"] is None                                            # no Shift: nothing opened
    assert links["path"] == "billing/config/loader.py"                       # the position cut, confined
    assert links["pane"] == {"path": "billing/config/loader.py", "mode": "diff", "note": None, "file_kind": "code"}  # the Diff tab lists it
    assert links["address"] == "https://example.org/x"                      # the browser alone
    assert links["empty_strip"] is True                                      # no subagent: no room
