"""What the pair checks share: the fake app with its scenes, Chrome on its page, the
manager unfolded, a row clicked, a control of the Sessions head pressed where it stands at the press. Each pair has
its own test file beside this one."""
from __future__ import annotations

import asyncio                                                               # the browser and the app's process
import json                                                                  # a selector into a page expression
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_settings import scene_app                                # the fake app with scenes
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

PLACE = """(sel => { const e = document.querySelector('#sessions .section-head ' + sel);
  if (!e || !e.getClientRects().length) return null; const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                 # a head control's middle as laid out now


async def unfolded(person, row: str | None = None) -> None:
    """The drawn window's size, the manager unfolded (the focus in the list), and `row` clicked when given."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the reserved chord
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    if row is not None:                                                      # a row of the scene
        await click_row(person, row)                                         # selected, attached
        await until(page, f"window.__ade.state().view.selected === {row!r}")  # as pushed


async def press_head(person, control: str, page=None) -> None:
    """A real press and release on the Sessions head's control `control` (`.plus`, `.pencil`, `.history-ctl`,
    `.filter-ctl`, `.hide-all`): once it is drawn, its place is read again in the step that presses it, never a place
    read earlier; no pause, no second try."""
    page = page or person.page                                               # page 1 by default
    target = await person.front(page)                                        # in front before its place is read
    place = f"{PLACE}({json.dumps(control)})"                                # its middle, as laid out
    await until(page, place)                                                 # drawn
    x, y = await page.eval(place)                                            # read again: where it stands now
    for kind in ("mouseMoved", "mousePressed", "mouseReleased"):             # onto it, pressed, released
        extra = {} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}  # a press names its button
        await target.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **extra})  # at that place


def run_pair(tmp_path, request, scenes: "tuple[str, ...]", checks, tmp: "Path | None" = None) -> dict:
    """Start the fake app with `scenes`, open Chrome on it, run `checks(person, app)`; what it saw. Both end after.
    With `tmp`, the app's own folder is made there."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app(*scenes, tmp=tmp)                         # the scenes' fakes
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person, app)                                 # the pair's checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    return asyncio.run(body())                                               # one run
