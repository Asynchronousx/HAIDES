"""The page while it shows a session whose terminal the backend keeps open (`ade/web/js/terminal_replies.js`), on the
fake app with the described CLI of `tests/fakes/layer_held` in headless Chrome. The same program runs in that terminal
and in the pane of a session attached by its line: it asks its terminal everything the widget has an answer to, and
records what reaches it. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_held_page.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import re                                                                    # the answers, told apart
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # folders

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # the reserved chord's modifier
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.layer_held import DRAWN, KEY                                # the session; how much it draws

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the worktree's root
SHOWN = ("(k => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && t.session === k "
         "&& !t.card && window.__ade.screen().includes('made-up line %d'); })(%%r)" % DRAWN)  # attached, and drawn
LINE_ROW = ("(rows => (rows.find((r) => r.kind === 'background' && r.pid && !r.key.includes('/')) || {}).key)"
            "(window.__ade.state().rows)")                                   # a session attached by its line
WIDGET = """(() => { const t = window.__ade.widget(), b = t.buffer.active; return {lines: t.options.scrollback,
  above: b.baseY, first: b.getLine(0).translateToString(true), cols: t.cols, rows: t.rows}; })()"""  # what it keeps
COLOUR = rb"rgb:[0-9a-f]{4}/[0-9a-f]{4}/[0-9a-f]{4}(?:\x07|\x1b\\)"        # as both write one
BACKEND = (rb"\x1b\[\?62;22c", rb"\x1b\[1;1R", rb"\x1b\]4;1;" + COLOUR, rb"\x1b\]10;" + COLOUR, rb"\x1b\]11;" + COLOUR,
           rb"\x1b\]12;" + COLOUR)                                          # each once an asking; to the rest, silence
WIDGETS = (rb"\x1b\[\?1;2c", rb"\x1b\[>0;276;0c", rb"\x1b\[0n", rb"\x1b\[\d+;\d+R", rb"\x1b\[\?\d+;\d+R",
           rb"\x1b\[4;\d\$y", rb"\x1b\[\?7;\d\$y", rb"\x1bP1\$r0m\x1b\\", rb"\x1b\]4;1;" + COLOUR,
           rb"\x1b\]10;" + COLOUR, rb"\x1b\]11;" + COLOUR, rb"\x1b\]12;" + COLOUR)  # one for each question it is asked


async def fake_app(tmp: Path) -> "tuple[asyncio.subprocess.Process, str]":
    """The fake app with the described CLI, its folder made under `tmp`; its process and its address."""
    tmp.mkdir(parents=True, exist_ok=True)                                   # read by the checks
    layer = "tests.fakes.layer_held"
    app = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "tests.fakes.app", "--layer", layer, "--scene", f"{layer}.scene", cwd=str(REPO),
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp)}, stdout=asyncio.subprocess.PIPE)
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line
    return app, line.split(" ", 1)[1].strip()


def told(tmp: Path, name: str) -> "tuple[bytes, int, list[int]]":
    """What reached one program, how often it had asked, and the size it was told last."""
    file, = tmp.glob(f"ade-fake-app-*/{name}")
    sizes = Path(f"{file}.asked").read_text(encoding="utf-8").splitlines()
    return file.read_bytes(), len(sizes), [int(n) for n in sizes[-1].split()]


def without(data: bytes, answers) -> "tuple[bytes, list[int]]":
    """What is left once these answers are taken out, and how often each was there."""
    counts = []
    for answer in answers:
        data, count = re.subn(answer, b"", data)
        counts.append(count)
    return data, counts


async def shows(person, key: str) -> dict:
    """A click on a row, until its program has drawn at the size the widget has; what the widget keeps."""
    await click_row(person, key)
    await until(person.page, SHOWN % key, 15.0)
    await asyncio.sleep(1.0)                                                 # a new size is told after 120 ms
    return await person.page.eval(WIDGET)


async def checks(person, tmp: Path) -> dict:
    """The held session, typed in; one attached by its line, typed in; the held one again."""
    page, seen = person.page, {}
    await page.viewport(1440, 900)
    await person.key("q", CTRL)                                              # the reserved chord: the list
    await until(page, "!document.getElementById('bar').hidden")
    await until(page, f"window.__ade.state().rows.some((r) => r.key === {KEY!r})", 15.0)  # it has joined
    seen["held"] = await shows(person, KEY)
    await person.click_cell(3, 3)                                            # the focus in the terminal
    await person.type("typed")
    await asyncio.sleep(0.5)
    await person.shot("held")
    seen["held_told"] = told(tmp, "held.bin")
    other = await page.eval(LINE_ROW)
    seen["line"] = await shows(person, other)
    await person.click_cell(3, 3)
    await person.type("typed")
    await asyncio.sleep(0.5)
    seen["line_told"] = told(tmp, "line-1.bin")
    seen["held_away"] = told(tmp, "held.bin")
    seen["again"] = await shows(person, KEY)
    seen["again_told"] = told(tmp, "held.bin")
    return seen


def test_who_answers_the_program(tmp_path, request):
    """Of the session that is kept open, the program hears the backend's answers alone, one set for each asking, and
    what the person types; the lines above its screen are kept, and its grid leaves room for the bar beside them. Of
    the session attached by its line, the widget answers everything and keeps no line, as before."""
    # Catches: a second answer read as typed keys; a session of the other kind that waits for an answer nobody gives; a
    # question the widget has learnt to answer and that nobody silences.
    shots = request.config.getoption("--shots")

    async def body() -> dict:
        """The app, the browser, the checks; both end after."""
        app, url = await fake_app(tmp_path / "app-tmp")
        person = AutoPerson(url, Path(shots).resolve() if shots else tmp_path / "evidence", tmp_path / "chrome")
        try:
            await person.start()
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person, tmp_path / "app-tmp")
        finally:
            await person.stop()
            app.send_signal(signal.SIGTERM)
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())
    print(seen)
    for name, widget, typed in (("held_told", "held", b"typed"), ("again_told", "again", b"typed")):
        got, asked, size = seen[name]
        left, counts = without(got, BACKEND)
        assert left == typed and counts == [asked] * len(BACKEND), (name, left, counts, asked)
        kept = seen[widget]
        assert size == [kept["cols"], kept["rows"]] and kept["lines"] == 5000, (name, size, kept)
        assert kept["first"] == "made-up line 1" and kept["above"] > DRAWN - kept["rows"], (name, kept)
    assert seen["held_away"] == seen["held_told"]                            # nothing reached it meanwhile
    got, asked, size = seen["line_told"]
    left, counts = without(got, WIDGETS)
    assert left == b"typed" and counts == [asked] * len(WIDGETS), (left, counts, asked)
    assert seen["line"]["lines"] == 0 and seen["line"]["above"] == 0 and seen["line"]["cols"] > seen["held"]["cols"]
    assert size == [seen["line"]["cols"], seen["line"]["rows"]]
