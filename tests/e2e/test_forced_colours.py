"""With a contrast theme of the desktop (forced colours) the lit line of a menu and the button that has the keys in the
question of a closing window look marked, as in the app's own colours: ↵ acts on neither unseen."""
import json                                                                  # what was seen, printed

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import right_press                                  # what opens a menu
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_closing_page import ASK, BOX, LOSE, TWO, with_window     # the question of a closing window
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # a row of the scene
PLACE = "(r => [r.x, r.y, r.width, r.height])(document.querySelector({0!r}).getBoundingClientRect())"
BUTTON, ENTRY, ROW = ".closing .act", ".popup-line", f"#sessions .row[data-key='{GUIDE}']"  # the first of each; a row


async def looks(page, css: str) -> str:
    """The picture of the first `css` and of its edge, every point of it."""
    await settle(0.4)                                                        # nothing still moves
    x, y, width, height = await page.eval(PLACE.format(css))                 # where it stands
    clip = {"x": x - 4, "y": y - 4, "width": width + 8, "height": height + 8, "scale": 1}  # with its edge
    return (await page.send("Page.captureScreenshot", {"format": "png", "clip": clip}))["data"]


async def question(person) -> bool:
    """Whether «keep it open» looks another way once the keys are on the other button."""
    page = person.page                                                       # the page
    await page.eval(f"{LOSE}({json.dumps(TWO)})"); await page.eval(ASK); await until(page, BOX, 5)  # it stands
    first = await looks(page, BUTTON); await person.key("Tab")               # the keys go to «Close»
    other = first != await looks(page, BUTTON)
    await person.key("Escape"); await page.eval(f"{LOSE}([])")               # as before
    return other


async def menu(person) -> bool:
    """Whether a menu's first line looks another way once the next one is lit."""
    page = person.page                                                       # the page
    x, y, *_ = await page.eval(PLACE.format(ROW)); await right_press(person, x + 60, y + 12)  # a session's own menu
    await until(page, f"!!document.querySelector('{ENTRY}')", 5); await person.key("ArrowDown")  # the first one, lit
    first = await looks(page, ENTRY); await person.key("ArrowDown")          # the next one
    other = first != await looks(page, ENTRY)
    await person.key("Escape")                                               # shut
    return other


async def body(person, _app) -> dict:
    """Both, in the app's own colours and in forced ones."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_window(person); await unfolded(person, GUIDE)
    for name, value in (("own", "none"), ("forced", "active")):              # the desktop's choice
        await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "forced-colors", "value": value}]})
        seen[name] = {"button": await question(person), "menu": await menu(person)}
    return seen


def test_what_is_marked_looks_marked_in_forced_colours(tmp_path, request):
    # Catches: ↵ on «Close», or on «Remove» in a menu, while nothing shows which one is marked.
    seen = run_pair(tmp_path, request, ("whole",), body)                     # one run
    print(json.dumps(seen))
    assert seen["own"] == {"button": True, "menu": True}, seen               # in the app's own colours they differ
    assert seen["forced"] == {"button": True, "menu": True}, seen
