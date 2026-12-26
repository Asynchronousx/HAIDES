"""The three dots of the Sessions head, in the real page over the fake app; every press and key is a real one.

- Where the pencil and the history fit there are no dots. Where they do not, both stand behind the dots, the last of the
  icons, and `+`, the lens and the robot stay, each box as wide as it was; at 240 px, zoom 100 and 140, nothing is cut.
- The dots open a menu with the drawing, the words and the key of each: the edit mode, the history. A second press on
  them closes it; the keys go back where they were.
- In the edit mode the pencil stands in their place: it is the way out.
"""
import json                                                                  # values, compared as text

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import SCENES                                     # sessions of five CLIs
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.sessions_menu_page import MENU, MODE_ON                       # the menu's words; the edit mode
from tests.e2e.test_groups_look import picture                               # a picture of the bar alone
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DOTS = ".dots-ctl"                                                           # the control
HEAD = """(() => { const h = document.querySelector('#sessions .section-head'), label = h.querySelector('.label-sessions');
  const shown = [...h.querySelectorAll('.ctl')].filter((e) => e.getClientRects().length), box = h.getBoundingClientRect();
  return { names: shown.map((e) => e.classList[1]), wide: shown.map((e) => Math.round(e.getBoundingClientRect().width * 10) / 10),
    whole: label.scrollWidth <= label.clientWidth, over: shown.at(-1).getBoundingClientRect().right - box.right
      + parseFloat(getComputedStyle(h).paddingRight) }; })()"""             # as drawn
LINES = """[...document.querySelectorAll('.popup-menu .popup-line')].map((e) => [e.firstElementChild.dataset.icon,
  e.querySelector('.popup-words').textContent, e.querySelector('.popup-key').textContent, e.ariaLabel])"""


async def sized(page, bar: int, zoom: int) -> dict:
    """The bar's units and the zoom; the head as drawn."""
    await command(page, "zoom", {"percent": zoom}); await command(page, "widths", {"bar": bar}); await settle(0.6)
    return await page.eval(HEAD)


def test_the_pencil_and_the_history_stand_behind_three_dots_where_they_do_not_fit(tmp_path, request):
    # Catches: dots where all fits, or beside what they stand for; an icon lost with no other way to it; a menu without the
    # keys; the dots in the edit mode, in place of the way out.
    async def checks(person, app):
        page, seen = person.page, {}
        await unfolded(person)
        for bar, zoom in ((336, 100), (240, 140), (240, 100), (240, 200)):
            seen[f"{bar} {zoom}"] = await sized(page, bar, zoom)
        print(json.dumps(seen))
        whole, tight = seen["336 100"], await sized(page, 240, 100)
        await press_head(person, DOTS); await until(page, f"{MENU} !== null"); await settle(0.3)
        lines, lit = await page.eval(LINES), await page.eval(f"document.querySelector('{DOTS}').ariaExpanded")
        await picture(person, "head-dots-open", (390, 300))
        await press_head(person, DOTS); await until(page, f"{MENU} === null")  # a second press: closed
        await press_head(person, DOTS); await until(page, f"{MENU} !== null")
        await person.key("ArrowDown"); await person.key("Enter"); await until(page, MODE_ON)  # the first: the edit mode
        await settle(0.4); editing = await page.eval(HEAD)
        await press_head(person, ".pencil"); await until(page, f"!({MODE_ON})")  # the way out
        await settle(0.4); after = await page.eval(HEAD)
        await press_head(person, DOTS); await until(page, f"{MENU} !== null")
        await person.key("ArrowUp"); await person.key("Enter")               # the last: the history
        await until(page, "document.querySelector('.history-ctl').ariaExpanded === 'true'")
        print(json.dumps([lines, lit, editing, after], ensure_ascii=False))
        assert whole["names"][:5] == ["plus", "pencil", "history-ctl", "filter-ctl", "robot-ctl"]
        assert tight["names"][:4] == ["plus", "filter-ctl", "robot-ctl", "dots-ctl"] and after == tight
        assert set(tight["wide"]) == {24} and all(one["whole"] and one["over"] <= 0.6 for one in seen.values()), seen
        assert lines == [["pencil", "Edit the list", "m", "Edit the list"], ["rotate-ccw-clock", "History", "h", "History"]]
        assert lit == "true" and "pencil" in editing["names"] and "dots-ctl" not in editing["names"]
    run_pair(tmp_path, request, SCENES, checks)
