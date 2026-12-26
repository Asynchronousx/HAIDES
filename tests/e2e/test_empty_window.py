"""The window at its first start, in a real browser: headless Chrome opens the fake app, the page boots, the state
socket delivers the first state (the fixture's three rows and the default settings, the home view,
nothing selected), and a screenshot lands in the test's temporary folder. It starts no session.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_empty_window.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # the fixture
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository, the fixture

import pytest                                                                # the `browser` marker

from tests.e2e.person import AutoPerson                                      # headless Chrome on the page

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
EMPTY = json.loads((REPO / "tests" / "fixtures" / "state-empty.json").read_text(encoding="utf-8"))  # written by hand
REGIONS = ["bar", "sessions", "files", "pane", "tabs", "marks", "session-tab", "term", "strip",
           "diff-tab", "panel", "filepane", "keymenu"]                       # the window's regions, by id (no top
                                                                             # line region)
PAGE_FACTS = ("({path: location.pathname, regions: %s.filter((id) => document.getElementById(id) !== null), "
              "hidden: ['bar', 'filepane'].every((id) => document.getElementById(id).hidden), "
              "menu: !document.getElementById('keymenu').hidden, alone: document.getElementById('app').hasAttribute('data-alone'), "
              "scroll: document.documentElement.scrollHeight <= innerHeight, window: [innerWidth, innerHeight], "
              "pane: (() => { const r = document.getElementById('pane').getBoundingClientRect(); "
              "return [r.left, r.top, r.width, r.height]; })()})" % json.dumps(REGIONS))


async def fake_app() -> "tuple[asyncio.subprocess.Process, str]":
    """Start `python -m tests.fakes.app` and read the address it prints."""
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", cwd=str(REPO),
                                               stdout=asyncio.subprocess.PIPE)  # the real server over the fakes
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


async def open_window(tmp_path: Path) -> dict:
    """Open the fake app in headless Chrome; what the page shows, as plain values."""
    app, url = await fake_app()                                              # serving
    person = AutoPerson(url, tmp_path / "evidence", tmp_path / "chrome-profile")  # nothing outside the test's folder
    try:
        await person.start()                                                 # Chrome, then the page on the code
        booted = await person.wait_ready()                                   # `js/main` drew from a first state
        facts = await person.page.eval(PAGE_FACTS) if booted else {}         # where it landed, what the shell holds
        state = await person.state() if booted else None                     # what the state socket delivered
        picture = await person.shot("empty-window") if booted else None      # what eyes would see
    finally:
        await person.stop()                                                  # Chrome ends
        app.send_signal(signal.SIGTERM)                                      # the fake app ends
        code = await asyncio.wait_for(app.wait(), 10)                        # reaped
    return {"booted": booted, "facts": facts, "state": state, "picture": picture, "url": url, "exit": code}


def test_empty_window(tmp_path):
    """The page boots from the one-time code, lands under the secret, receives the first state and draws the
    window's shell with every wing hidden, the pane filling the window and no page scroll; a screenshot is saved;
    the fake app ends cleanly."""
    seen = asyncio.run(open_window(tmp_path))                                # one browser, one page
    assert seen["booted"], "the page never reported a first state"           # the socket delivered
    state = seen["state"]                                                    # the first state drawn
    assert sorted(state) == sorted([*EMPTY, "sources"]) and state["view"] == EMPTY["view"]  # the shape; the home view
    assert [row["key"] for row in state["rows"]] == ["00000003", "00000002", "00000001"]  # the fixture, polled
    assert state["terminal"]["kind"] is None and state["driving"] == EMPTY["driving"]  # no pty; the switch off
    assert state["extensions"] == [] and state["rows_problem"] is None and state["need_you"] == 0  # no layer; read
    settled = {**EMPTY["settings"]["values"], "quick_commands": "always"}    # the fake app's own one: the key menu there
    assert state["settings"]["values"] == settled and state["keys"] == EMPTY["keys"]  # defaults
    assert state["settings"]["kind"] == "dark" and state["settings"]["vars"]["--radius"] == "0px"  # the default palette; square
    folders = [{"path": "/home/user/project-1", "shown": "~/project-1"}]     # under the fake app's home
    assert state["panels"] == {**EMPTY["panels"], "folders": folders}        # what New session begins with
    assert state["terminal"]["card"] == {"kind": "none", "title": "No session selected", "opens": False,
                                         "lines": [], "control": None}  # the backend's
    code = seen["url"].rsplit("/", 1)[1]                                     # the one-time code of the address
    path = seen["facts"]["path"]                                             # where the redirect led
    assert path.endswith("/") and path.count("/") == 2 and code not in path  # `/<secret>/`, not the code
    assert seen["facts"]["regions"] == REGIONS                               # every region of the shell exists
    assert seen["facts"]["hidden"] and seen["facts"]["scroll"]               # no wing, no file; no page scroll
    # Catches: a first start with nothing selected drawn as the session alone (an empty
    # window): the manager is drawn, its key menu included.
    assert seen["facts"]["menu"] is True and seen["facts"]["alone"] is False
    assert seen["facts"]["window"] == [1280, 800]                            # the harness's viewport
    assert seen["facts"]["pane"] == [8, 36, 1248, 728]                       # right under the 36 px top bar,
                                                                             # 8 px at the left and the arrow's
                                                                             # 24 at the right; the key menu
                                                                             # under it: 28 high, 16 above, 8
                                                                             # below (800 - 36 - 16 - 28 - 8)
    picture = seen["picture"]                                                # the screenshot
    assert picture.parent == tmp_path / "evidence" and picture.stat().st_size > 1000  # a real PNG, in the test's folder
    assert picture.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"                  # its signature
    assert seen["exit"] == 0                                                 # SIGTERM ends the backend cleanly
