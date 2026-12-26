"""A path inside a tool's line of the session's screen (`Update(made-up/in.md:3)`), in headless Chrome at 1440×900 on the
fake app (the scenes of `test_link_click.py`: the attach's stand-in echoes what is typed, one file lies in the session's
folder): the pointer resting on the path underlines the path alone, on its own cells; on the word before the bracket it
underlines nothing; a plain click on the path opens the file beside the session, once.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_link_tool_line.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_link_click import FILE, LINKS, SEGS, placed, rest_on     # the underline, its cells, the pointer
from tests.e2e.test_wheel_session import MOUSE_ASKED, attached               # the row attached, the mouse asked
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WORD, INSIDE = "Update", "made-up/in.md:3"                                   # the tool; the path, with its line


async def checks(person, _app) -> dict:
    """The pointer on the path, then on the word, then a click on the path."""
    page, seen = person.page, {}                                             # the page; what was found
    await attached(person)                                                   # no press anywhere
    await until(page, MOUSE_ASKED, 20)                                       # the stand-in asked for the mouse
    await page.eval("(window.__ade.focus(), 1)")                             # the keys to the session
    await person.type(f"{WORD}({INSIDE}) ")                                  # echoed as text
    await person.wait_screen(lambda s: f"{WORD}({INSIDE})" in s, 10.0)       # on the screen
    await page.eval(SENT)                                                    # every command and its arguments
    grid, at = await rest_on(person, INSIDE)                                 # the path
    seen["placed"] = placed(await until(page, SEGS, 5.0), grid, at, len(INSIDE))  # underlined on its cells
    await person.shot("tool-line-01-underlined")
    await rest_on(person, WORD)                                              # the word before the bracket
    await settle(1.0)                                                        # a rest and an answer have passed
    seen["word"] = await page.eval(SEGS)                                     # nothing drawn
    grid, at = await rest_on(person, INSIDE)                                 # the path again
    await until(page, SEGS, 5.0)                                             # underlined again
    await page.eval(TAKE)                                                    # counted from the click
    await (await person.front()).mouse(at[2], at[3])                         # pressed and released on it
    seen["file"] = await until(page, FILE, 5.0)                              # once the pane opened it
    seen["sent"] = [a for a in await page.eval(TAKE) if a[0] in LINKS]       # the click's one command
    return seen                                                              # for the assertions


def test_the_path_inside_a_tools_line_is_the_link(tmp_path, request):
    """The underline, the word left alone and the click, in one run."""
    seen = run_pair(tmp_path, request, ("mouse", "link_reveal"), checks)     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: no underline on the path a session prints for each file it touches, or one over the word and brackets.
    assert seen["placed"] is True and seen["word"] is None
    # Catches: a click there that opens nothing, as before, or another file.
    assert seen["sent"] == [["open-link", {"text": INSIDE}]] and seen["file"] == "made-up/in.md"
