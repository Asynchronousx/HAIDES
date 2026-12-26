"""The page over a program that is busy and paints its ground once (`tests/fakes/layer_ground`), in headless Chrome: no
cell of the widget keeps the terminal's own ground, whenever the session is shown, and after a grid that was smaller
for an instant. The same is asked of a session kept open and of one attached by its line. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_ground_page.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # folders

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # the reserved chord's modifier
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_held_page import LINE_ROW                                # a session attached by its line
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.layer_held import KEY                                       # the session that is kept open

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the worktree's root
BARE = """(() => { const t = window.__ade.widget(), b = t.buffer.active, cell = b.getNullCell(); let bare = 0;
  for (let y = 0; y < t.rows; y++) for (let x = 0; x < t.cols; x++)
    if (b.getLine(b.viewportY + y).getCell(x, cell).isBgDefault()) bare += 1;
  return bare; })()"""                                                       # cells the program has not painted
PAINTED = ("(k => { const s = window.__ade.state(), t = s.terminal, w = window.__ade.widget(); "
           "return s.view.selected === k && t.session === k && !t.card && window.__ade.screen().startsWith("
           "`ground ${w.cols}x${w.rows}`) && %s === 0; })(%%r)" % BARE)      # whole, and for the grid the widget has
# the terminal loses four rows for two frames of the page, as when a bar comes and goes; how small its grid was
DIP = """(async () => { const host = document.getElementById('term'), rows = window.__ade.widget().rows;
  const frame = () => new Promise((done) => requestAnimationFrame(() => setTimeout(done, 0)));
  host.style.maxHeight = (host.clientHeight - 80) + 'px'; await frame(); await frame();
  const low = window.__ade.widget().rows; host.style.maxHeight = ''; await frame(); await frame();
  return [rows, low, window.__ade.widget().rows, %s]; })()""" % BARE

# «Session alone» left and taken again as soon as the grid has followed: the grids there were, and how long it took
TWICE = """(async () => { const w = window.__ade.widget(), size = () => w.cols + 'x' + w.rows, seen = [size()];
  const ear = w.onResize(() => seen.push(size())), press = () => document.querySelector('.fold-ctl').click();
  const until = async (holds) => { const end = performance.now() + 3000;
    while (!holds() && performance.now() < end) await new Promise((done) => setTimeout(done, 4)); };
  press(); await until(() => seen.length > 1); const cut = performance.now();
  press(); await until(() => size() === seen[0]); ear.dispose();
  return {seen, ms: performance.now() - cut}; })()"""


async def fake_app(tmp: Path) -> "tuple[asyncio.subprocess.Process, str]":
    """The fake app over the busy program, its folder made under `tmp`; its process and its address."""
    tmp.mkdir(parents=True, exist_ok=True)
    layer = "tests.fakes.layer_ground"
    app = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "tests.fakes.app", "--layer", layer, "--scene", f"{layer}.scene", cwd=str(REPO),
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp)}, stdout=asyncio.subprocess.PIPE)
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line
    return app, line.split(" ", 1)[1].strip()


async def whole(person, key: str, what: str) -> None:
    """The session's whole screen is there within a few steps of its program, and stays."""
    try:
        await until(person.page, PAINTED % key, 8.0)
    except AssertionError:
        bare, first = await person.page.eval(BARE), await person.page.eval("window.__ade.screen().split('\\n')[0]")
        await person.shot("bare")
        raise AssertionError(f"{what}: {bare} cells were never painted; the first line is {first!r}") from None
    await asyncio.sleep(0.5)
    assert await person.page.eval(BARE) == 0, what


async def checks(person) -> None:
    """Each kind of session: shown at its start, a grid cut for an instant, gone and come back at several moments."""
    page = person.page
    await page.viewport(1200, 800)
    await person.key("q", CTRL)                                              # the reserved chord: the list
    await until(page, "!document.getElementById('bar').hidden")
    await until(page, f"window.__ade.state().rows.some((r) => r.key === {KEY!r})", 15.0)  # it has joined
    line = await page.eval(LINE_ROW)
    for key, other in ((KEY, line), (line, KEY)):
        await click_row(person, key)
        await whole(person, key, f"{key}, just started")
        rows, low, back, bare = await page.eval(DIP)
        assert low < rows == back and bare > 0, (rows, low, back, bare)      # the page alone cut it, and told no size
        await whole(person, key, f"{key}, after a grid cut for an instant")
        await page.eval("document.querySelector('.fold-ctl').click()")       # the session alone
        await asyncio.sleep(1.0)
        await whole(person, key, f"{key}, alone")
        twice = await page.eval(TWICE)                                       # two quick presses: the list there and gone
        print("two presses", key, twice)
        assert len(twice["seen"]) > 2 and twice["seen"][-1] == twice["seen"][0], twice
        await asyncio.sleep(0.3)                                             # past the telling of a size
        await whole(person, key, f"{key}, after two quick presses")
        await page.eval("document.querySelector('.fold-ctl').click()")       # the list again
        await until(page, "!document.getElementById('bar').hidden")
        await whole(person, key, f"{key}, with the list")
        for moment in (0.05, 0.25, 0.45):
            await click_row(person, other)
            await whole(person, other, f"{other}, on the way")
            await asyncio.sleep(moment)                                      # another moment of the program's step
            await click_row(person, key)
            await whole(person, key, f"{key}, come back")
    await person.shot("ground")


def test_no_cell_keeps_the_terminals_own_ground(tmp_path, request):
    """Shown at its start, come back, or cut for an instant: every cell is the program's."""
    # Catches: an empty pane or pieces of a screen over a program that was busy when its size changed; a foot of the
    # screen that stays empty after a bar has come and gone.
    shots = request.config.getoption("--shots")

    async def body() -> None:
        """The app, the browser, the checks; both end after."""
        app, url = await fake_app(tmp_path / "app-tmp")
        person = AutoPerson(url, Path(shots).resolve() if shots else tmp_path / "evidence", tmp_path / "chrome")
        try:
            await person.start()
            assert await person.wait_ready()                                 # the first state drawn
            await checks(person)
        finally:
            await person.stop()
            app.send_signal(signal.SIGTERM)
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    asyncio.run(body())
