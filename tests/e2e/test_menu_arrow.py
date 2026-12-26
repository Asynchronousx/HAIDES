"""Settings stands in the top bar, right before the person icon, in every layout, and the key menu keeps the commands and
the shell alone: no control of its own for the settings, none that hides it or keeps it shown (`quick_commands`, in
Settings, does). In headless Chrome on the fake app with the scene `whole` at 1440×900, the guide's row attached; no
session is started.

The rest at the lower edge is made at x 300, away from the arrow in its corner (`test_quick_arrow`), so that it proves
that the edge itself brings the menu back.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_arrow.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed
from pathlib import Path                                                     # a person's folder for the pictures

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.peek_page import attach_guide, focus, gone, move, peeked, settled, window  # the edge peek's parts
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
BOTH = """(() => { const c = document.querySelector('#topbar .tb-settings'), r = c.getBoundingClientRect();
  return { right: [...document.querySelector('#keymenu .menu-right').children].map((e) => e.innerText.trim()),
    icon: c.querySelector('svg').dataset.icon, name: c.getAttribute('aria-label'), at: [r.left, r.top, r.width, r.height],
    drawn: c.getClientRects().length > 0, next: c.nextElementSibling.getAttribute('aria-label'),
    alone: document.getElementById('app').hasAttribute('data-alone') }; })()"""  # the two ends
PANEL = "document.getElementById('pane').dataset.panel === 'settings'"      # the settings panel took the centre


def pictures(person, request) -> None:
    """The look's pictures go to `--shots DIR` when it is given, else to the test's own folder."""
    shots = request.config.getoption("--shots")                              # a person's folder, or none
    if shots:                                                                # given
        person.dir = Path(shots).resolve()                                   # there
        person.dir.mkdir(parents=True, exist_ok=True)                        # made when missing


async def opened(person, at: list) -> list:
    """A press on the control: the settings open; Esc: the keys where they were before it."""
    page, had = person.page, await focus(person.page)                        # who has the keys
    await (await person.front()).mouse(at[0] + 12, at[1] + 12)               # pressed and released
    there = bool(await until(page, PANEL, 5.0)); await asyncio.sleep(0.3)    # open
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden", 5.0)
    await asyncio.sleep(0.4)                                                 # drawn
    return [there, had, await focus(page)]


async def the_ends(person) -> dict:
    """The session alone, its peek, then the manager."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.eval("document.querySelector('#term textarea').focus()")       # the keys in the session
    seen["alone"] = await page.eval(BOTH); seen["alone_opens"] = await opened(person, seen["alone"]["at"])
    await move(page, 720, 450); await move(page, 300, 899)                   # a rest at the lower edge, off the grip
    assert await peeked(page, "bottom"); await settled(page, "bottom")       # shown whole, its slide ended
    seen["peek"] = await page.eval(BOTH)                                     # the menu's right end there
    await move(page, 720, 450); assert await gone(page, "bottom")            # out of it: gone
    await person.key("q", CTRL)                                              # the manager, the focus in the list
    await until(page, "!document.getElementById('bar').hidden && !document.getElementById('keymenu').hidden")
    await asyncio.sleep(0.4); await person.shot("menu-settings-up")          # drawn
    seen["manager"] = await page.eval(BOTH); seen["manager_opens"] = await opened(person, seen["manager"]["at"])
    return seen                                                              # for the assertions


def test_settings_stands_beside_the_person_and_the_menu_keeps_the_shell(tmp_path, request):
    """One control for the settings, in the top bar in every layout; the key menu's right end holds the shell alone."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            pictures(person, request)                                        # where the look's pictures go
            await attach_guide(person.page)                                  # the guide's terminal: the session alone
            return await the_ends(person)                                    # the checks
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for case in ("alone", "peek", "manager"):                                # every layout
        one = seen[case]
        # Catches: a control for the settings, or one that hides the menu, left at the menu's right end.
        assert one["right"] == ["shell"], case
        # Catches: Settings drawn in one layout alone, elsewhere than right before the person, or in another box.
        assert (one["icon"], one["name"], one["next"], one["drawn"]) == ("sliders-horizontal", "Settings",
                                                                        "CLIs and accounts (c)", True), case
        assert one["at"] == seen["alone"]["at"] and one["at"][2:] == [24, 24], case
    assert (seen["alone"]["alone"], seen["manager"]["alone"]) == (True, False)
    for case in ("alone_opens", "manager_opens"):                            # Catches: a press that takes the keys
        assert seen[case][0] is True and seen[case][1] == seen[case][2], (case, seen[case])
