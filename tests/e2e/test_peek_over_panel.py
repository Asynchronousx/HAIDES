"""The edge peek over an open panel: the left edge shows the list over it, the lower and the right edges do not.
With the history open over the session alone, a rest at the left edge shows the list, and a press on a row closes the
history and selects that row (the press closes the open panel first, as everywhere). The lower edge, the menu hidden by
the setting `quick_commands`, and the right edge, a file put away by the last fold, each peek with no panel and open nothing
over one. On the fake app with the scene `whole` at 1440×900, the guide's row attached; no session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_over_panel.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import attach_guide, gone, move, none_after_a_second, peeked, window  # the peek's parts
from tests.e2e.test_peek_file import open_then_fold                          # a file put away by a fold
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PANEL = "(name => (document.dispatchEvent(new CustomEvent('ade:panel', {detail: name})), 1))"  # as its key opens it
OPEN = "document.getElementById('pane').classList.contains('panel-open') && !document.getElementById('panel').hidden"
CLOSED = "!document.getElementById('pane').classList.contains('panel-open') && document.getElementById('panel').hidden"
ROW_AT = """(i => { const r = document.querySelectorAll('#sessions .row')[i].getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                 # the middle of a row, as drawn
EDGES = {"left": (0, 450), "bottom": (720, 899), "right": (1439, 450)}      # a rest at each edge, 1440x900


async def rest(page, side: str) -> None:
    """From the middle, rest at `side`'s edge."""
    await move(page, 720, 450); await move(page, *EDGES[side])               # in the middle, then at the edge


async def opened(page, name: str) -> bool:
    """Open the panel `name` as its key does; True once it takes the centre."""
    await page.eval(f"{PANEL}({json.dumps(name)})")                          # routed by `js/main`
    return await until(page, OPEN)                                           # drawn


async def the_list_over_the_history(person) -> dict:
    """The history open over the session alone; a rest at the left edge; a press on the first row in the peek."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attach_guide(page)                                                 # the session alone: the bar hidden
    seen["open"] = await opened(page, "history")                             # the history takes the centre
    seen["bar_hidden"] = await page.eval("document.getElementById('bar').hidden")  # the left edge has a region
    await rest(page, "left")                                                 # a rest at the left edge
    seen["peeked"] = await peeked(page, "left")                              # the list over the history
    x, y = await page.eval(f"{ROW_AT}(0)")                                   # the first row, not the guide's
    key = await page.eval("window.__ade.state().rows[0].key")                # its key
    await move(page, x, y); await (await person.front()).mouse(x, y)         # into the peek, pressed and released
    seen["closed"] = await until(page, CLOSED)                               # the history closed
    seen["selected"] = await until(page, f"window.__ade.state().view.selected === {json.dumps(key)}")
    await move(page, 900, 450); seen["gone"] = await gone(page, "left")      # out of it: gone
    return seen                                                              # for the assertions


def test_with_the_history_open_the_left_edge_shows_the_list_and_a_row_pressed_closes_it(tmp_path):
    """The list peeked over the history; a row pressed in it closes the history and is selected."""
    # Catches: the left peek refused over an open panel (the list out of reach while the history is open), or a row
    # pressed in it that leaves the history over the session it selected.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            return await the_list_over_the_history(person)                   # the checks
    seen = asyncio.run(body())                                               # one run
    assert seen["open"] is True and seen["bar_hidden"] is True               # the precondition: a panel, the bar hidden
    assert seen["peeked"] is True and seen["closed"] is True and seen["selected"] is True and seen["gone"] is True


async def the_other_edges(person) -> dict:
    """The menu hidden by the setting and a file put away: each edge peeks with no panel, then nothing over one."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attach_guide(page)                                                 # the guide's terminal
    await command(page, "setting", {"name": "quick_commands", "value": "asked"})  # the menu hidden by the setting
    await command(page, "wing", {"wing": "bar", "shown": True})              # the manager, not the session alone
    await until(page, "!document.getElementById('bar').hidden && document.getElementById('keymenu').hidden")
    await rest(page, "bottom"); seen["bottom_alone"] = await peeked(page, "bottom")  # it peeks with no panel
    await move(page, 720, 450); await gone(page, "bottom")                   # gone
    seen["bottom_open"] = await opened(page, "settings")                     # a panel takes the centre
    seen["bottom_hidden"] = await page.eval("document.getElementById('keymenu').hidden")  # still hidden under it
    await rest(page, "bottom"); seen["bottom"] = await none_after_a_second(page)  # nothing over the panel
    await person.key("Escape"); await until(page, CLOSED)                    # the panel's own Esc
    await move(page, 720, 450)                                               # away
    await open_then_fold(page)                                               # a file put away
    seen["folded"] = (await command(page, "folded-file"))["result"] is not None  # the right edge has a file
    await rest(page, "right"); seen["right_alone"] = await peeked(page, "right")  # it peeks with no panel
    await move(page, 720, 450); await gone(page, "right")                    # gone
    seen["right_open"] = await opened(page, "settings")                      # a panel takes the centre
    await rest(page, "right"); seen["right"] = await none_after_a_second(page)  # nothing over the panel
    return seen                                                              # for the assertions


def test_the_lower_and_the_right_edges_open_nothing_over_a_panel(tmp_path):
    """Both edges able to open (each peeks with no panel), and nothing over the settings panel."""
    # Catches: a lower or right peek drawn over an open panel (only the left edge's list may cover one), proved with
    # each edge able to open: otherwise «nothing opens» would hold for any reason.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            return await the_other_edges(person)                             # the checks
    seen = asyncio.run(body())                                               # one run
    assert seen["bottom_alone"] is True and seen["bottom_open"] is True and seen["bottom_hidden"] is True
    assert seen["bottom"] == []                                              # the lower edge: nothing
    assert seen["folded"] is True and seen["right_alone"] is True and seen["right_open"] is True
    assert seen["right"] == []                                               # the right edge: nothing
