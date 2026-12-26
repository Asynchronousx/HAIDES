"""The session rows' menu on the targets the scene `waits` does not have, in headless Chrome at 1440×900 on the fake
app, every command the page sends recorded. Scenes `agents_row` and `view_row`: the agent view's row opens «Remove» ‖
«New session» · «History»; «Remove» pressed twice sends `agent-view-close` once and the row goes; with the menu armed,
the view removed by another call closes the menu and nothing more is sent. Scene `bring`: a row with no conversation
id (keyed by its process) gets «New session in bring» · «History» alone, a row with one the whole menu (its start
named by its folder too). Scene `files`: a right
press on the word of the session's pages opens no menu; with Sessions given room under its rows (the divider over Files dragged
down: in the balance the section ends at its last row and has no ground), a right press on that ground opens «New
session» · «History», and so does Shift+F10 with the pointer resting there, whose ↵ opens the new-session panel.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sessions_menu_targets.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # the modifier bit
from tests.e2e.pair_rig import unfolded                                      # the manager, the keys in the list
from tests.e2e.pane_page import command, settle                              # a command as the page sends it; a pause
from tests.e2e.peek_page import move                                         # the pointer moved, no button
from tests.e2e.sessions_menu_page import (VIEW_AGAIN, GROUND, GROUND_MENU, MENU, PANEL, VIEW_MENU, bare_menu, choose, esc,
                                          press, press_ground, record, row, row_menu, run, sent,
                                          to_list)                           # the shared means
from tests.e2e.pages_menu import WORD, pages_drawn                           # the pages over the session
from tests.e2e.test_bar_pass import drag                                     # a divider dragged
from tests.e2e.test_pane_views import AGENTS, attached_to                    # the pane's probes
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import GARDEN, WORKS                      # the scene's facts
from tests.fakes.scenes.bring import HERE, PID_ONLY                          # a row with an id, one without

pytestmark = pytest.mark.browser                                             # collected only with --e2e
VIEW = "agents"                                                              # the agent view's row's key
PLACE = "window.__ade.state().view.agents"                                   # the view's place, as pushed


async def view_shown(page) -> None:
    """The agent view opened in the pane, its row drawn, the record emptied."""
    await command(page, "agent-view", {"folder": GARDEN})                    # as the panel's last row sends it
    await until(page, AGENTS, 15.0)                                          # running
    await until(page, f"!!document.querySelector({json.dumps(row(VIEW))})", 5)  # its row drawn
    await sent(page)                                                         # that command: dropped


async def view_checks(person, _app) -> dict:
    """The view's row: its menu, «Remove» twice; then armed while another call removes the view."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, WORKS); await until(page, attached_to(WORKS), 15.0)  # a session attached
    await record(page); await view_shown(page)                               # the view and its row
    seen["menu"] = await press(person, row(VIEW))                            # its menu
    await choose(person, "Remove")                                           # the first press
    seen["first"] = {"menu": await page.eval(MENU), "sent": await sent(page)}
    await person.shot("sessions-menu-05-view-armed")
    await choose(person, VIEW_AGAIN)                                              # the second
    seen["second"] = {"sent": await sent(page, 1.0), "place": await until(page, f"{PLACE} === null && 'gone'", 10)}
    await view_shown(page)                                                   # the view again
    await press(person, row(VIEW)); await choose(person, "Remove")           # armed
    await command(page, "agent-view-close")                                  # gone by another call
    seen["left"] = await until(page, f"{MENU} === null && 'closed'", 5)      # the menu with it
    seen["left_sent"] = await sent(page, 1.0)                                # the check's one call
    return seen


async def bring_checks(person, _app) -> dict:
    """A row keyed by its process and a row with a conversation id."""
    await unfolded(person)                                                   # the manager, the keys in the list
    await record(person.page)                                                # every command from here
    seen = {"pid": await press(person, row(PID_ONLY))}                       # no conversation id
    await esc(person)                                                        # closed
    seen["sid"] = await press(person, row(HERE)); await esc(person)          # one
    seen["sent"] = await sent(person.page)                                   # nothing
    return seen


async def files_checks(person, _app) -> dict:
    """A right press on the pages' word; the ground made by a drag, pressed, then Shift+F10 and ↵ there."""
    page = person.page                                                       # page 1
    await unfolded(person, "00000002")                                       # a session, its pages listed
    await pages_drawn(page, 7)                                               # its word
    seen = {"pages": await press(person, WORD, 0.5)}                         # no menu
    await settle(0.5); await drag(page, 0, 150)                              # Sessions 150 px taller than its rows
    seen["ground"] = await press_ground(person)                              # under the last row
    await person.shot("sessions-menu-06-ground"); await esc(person)
    await to_list(page); await move(page, *await until(page, GROUND, 5))     # resting on the ground
    await person.key("F10", SHIFT)                                           # Shift+F10
    seen["keys"] = await until(page, MENU, 5)                                # the ground's menu
    await person.key("Enter")                                                # its first entry, lit
    seen["panel"] = await until(page, f"{PANEL} === 'new' && 'new'", 5)      # the new-session panel
    return seen


def test_the_agent_views_row_a_row_with_no_id_and_the_pages(tmp_path, request):
    """Three runs, every value read once, then judged."""
    view = run(tmp_path / "view", request, ("agents_row", "view_row"), view_checks)  # the agent view's row
    bring = run(tmp_path / "bring", request, ("bring",), bring_checks)       # a row keyed by its process
    files = run(tmp_path / "files", request, ("files",), files_checks)       # the pages
    print(f"seen: {json.dumps({'view': view, 'bring': bring, 'files': files}, ensure_ascii=False)}")
    # Catches: «Rename» offered on the view's row; a first press that sends; a second that sends twice or nothing.
    assert view["menu"] == VIEW_MENU, view
    assert view["first"] == {"menu": [VIEW_AGAIN, "|", "New session", "History"], "sent": []}, view
    assert view["second"] == {"sent": [["agent-view-close", {}]], "place": "gone"}, view
    # Catches: a menu left open on a row that left, or a second `agent-view-close` from it.
    assert view["left"] == "closed" and view["left_sent"] == [["agent-view-close", {}]], view
    # Catches: «Rename» and «Remove» offered on a row with no conversation id; a row with one losing them; either
    # offering the panel's «New session» where its folder is known.
    assert bring == {"pid": bare_menu("bring"), "sid": row_menu("bring"), "sent": []}, bring
    # Catches: a menu at a right press on the pages' word; no ground menu where Sessions has room; Shift+F10 deaf there.
    assert files == {"pages": None, "ground": GROUND_MENU, "keys": GROUND_MENU, "panel": "new"}, files
