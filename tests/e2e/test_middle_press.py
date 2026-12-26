"""A middle press puts the desktop's marked text where the person points, and nowhere else (Linux: the browser pastes it
where the keys are, wherever the pointer is, so a press on an icon wrote it into the session). On the fake app in
headless Chrome, whose marked text is its own: the desktop's is never read. The session runs `cat -v`, so what reaches
it comes back as text.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_middle_press.py [--shots DIR]
"""
import asyncio                                                               # the wait for what must not come

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import WRITES, clipboard_on, drag, word_edges       # a drag that marks a word
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import attached                                    # the row attached
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW, WORD = "00000002", "marked"                                             # a running row; what is marked
TIMES = f"window.__ade.screen().split({WORD!r}).length - 1"                  # how often the session's screen has it
CENTRE = "(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector({0!r}).getBoundingClientRect())"
PLACES = ("#sessions .section-head", ".plus", ".filter-ctl", "#files .section-head", "#topbar", "#topbar .icon",
          "#sessions .row")                                                  # heads, icons, the bar, a row
KEYS = "document.querySelector('#term textarea')"                            # what takes the session's keys
SETTLE_S = 0.6                                                               # a paste is there in a tenth of it


async def middle_press(person, x: float, y: float) -> None:
    """The middle button pressed and released at (x, y)."""
    page = await person.front()                                              # drawn, in front
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    for kind, buttons in (("mousePressed", 4), ("mouseReleased", 0)):        # the press, then its release
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "middle",
                                                     "buttons": buttons, "clickCount": 1})


async def checks(person, _app) -> dict:
    """A word marked in the session, a middle press on every place that takes no text, then one in the session."""
    page, seen = person.page, {}                                             # page 1; what was found
    await clipboard_on(person)                                               # the page counts as focused
    await attached(person, ROW)                                              # the session, its terminal live
    await person.type(f"one {WORD} word ")                                   # echoed by `cat -v`
    await until(page, f"{TIMES} === 1")                                      # on the screen
    await page.eval(WRITES)                                                  # `drag` reads it
    await drag(person, *await word_edges(person, WORD))                      # marked
    for place in PLACES:                                                     # none of them takes text
        await page.eval(f"{KEYS}.focus() || true")                           # the keys are the session's before each
        x, y = await until(page, f"document.activeElement === {KEYS} && {CENTRE.format(place)}")
        await middle_press(person, x, y)
        await asyncio.sleep(SETTLE_S)                                        # what must not come has had its time
        seen[place] = await page.eval(TIMES)
    await middle_press(person, *await person.cell_xy(20, 10))                # the session itself, pointed at
    seen["session"] = await until(page, f"{TIMES} > {seen[PLACES[-1]]} && {TIMES}")
    return seen


def test_a_middle_press_writes_into_the_session_only_where_the_session_is_pointed_at(tmp_path, request):
    """On a head, an icon, the bar and a row it writes nothing; on the session it pastes, as everywhere on Linux."""
    seen = run_pair(tmp_path, request, ("shell",), checks)
    # catches the marked text written into the session by a press beside it
    assert [seen[place] for place in PLACES] == [1] * len(PLACES), seen
    # catches the desktop's own habit taken away from the terminal
    assert seen["session"] == 2, seen
