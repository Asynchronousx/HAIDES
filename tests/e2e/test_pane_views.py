"""The pane's views (Claude Code's agent view, its login) over the list, in headless Chrome at 1440×900 on the fake app.
No `claude` runs: the login's line runs the scene `account_switch`'s stand-in (it ends at its first byte), the agent
view's the scene `view_dispatch`'s (the key `n` lists a dispatched session, `q` ends the view).

V1. (scenes `shell`, `account_switch`) A row attached, the login opened from the top bar's account menu: the list draws
    no row selected while it runs (the selection itself stays) and the tab line says «Claude Code login» in the
    Session tab's place; a real press on the row that was selected ends the login, «the login was cancelled» is said
    once, that row is attached and drawn selected again, and the account is read once more.
V2. (scenes `agents_row`, `view_dispatch`) A row attached, the agent view opened over it: no row drawn selected, «Claude
    Code's agent view» in the tab line; a session dispatched from the view shows on the left at the next push and
    nothing is selected for it; when the view ends, the dispatched session is the one selected and attached.
V3. (scene `agents_row`) The agent view open over a row: a real press on that row ends the view and attaches it; no
    words of a login.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pane_views.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a command as the page sends it; a pause
from tests.e2e.test_account_menu import LOGIN, READS, RECORD, TAB_WORD, opened, press_line  # the account's probes
from tests.e2e.test_window import click_row, until                           # a real press on a row; a condition
from tests.fakes.scenes.agents_row import GARDEN, WORKS                      # the row attached; its folder
from tests.fakes.scenes.view_dispatch import NEW                             # the dispatched session

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE = "00000002"                                                             # a running row of the default fixture
LIT = "[...document.querySelectorAll('#sessions .row.selected')].map((r) => r.dataset.key)"  # rows drawn selected
SAID = "document.querySelector('#keymenu .said').textContent"                # the key menu's message line
SELECTED = "window.__ade.state().view.selected"                              # the selection as pushed
AGENTS = "(t => t.kind === 'agents' && t.alive)(window.__ade.state().terminal)"  # the agent view runs


def attached_to(key: str) -> str:
    """The condition: `key` selected, attached and alive in the pane, its loader gone."""
    return (f"(t => t.kind === 'attach' && t.alive && t.session === {json.dumps(key)} && !t.card)"
            f"(window.__ade.state().terminal) && {SELECTED} === {json.dumps(key)}")  # as pushed


async def login_cancelled(person, _app) -> dict:
    """A row attached; the login from the account's menu; a press on that row."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, ONE)                                              # the manager, ONE pressed
    await until(page, attached_to(ONE), 15.0)                                # attached
    await page.eval(RECORD)                                                  # every command's name from now on
    await opened(person, "Not signed in")                                    # the icon, a real press: read once
    await press_line(person, "sign in")                                     # the menu's line, a real press
    await until(page, LOGIN, 15.0)                                           # the login in the pane
    await settle(0.5)                                                        # drawn
    seen["while"] = {"lit": await page.eval(LIT), "selected": await page.eval(SELECTED),
                     "tab": await page.eval(TAB_WORD)}                       # while it runs
    await person.shot("pane-views-01-login-over-a-row")
    reads = await page.eval(READS)                                           # before the press
    await click_row(person, ONE)                                             # the row that was selected
    seen["after"] = await until(page, f"{attached_to(ONE)} && {SAID}", 15.0)  # attached again; the words
    await settle(1.5)                                                        # later pushes
    seen["lit_after"] = await page.eval(LIT)                                 # drawn selected again
    seen["reads"] = await page.eval(READS) - reads                           # the account read again
    seen["said_after"] = await page.eval(SAID)                               # nothing more said
    return seen                                                              # for the assertions


def test_a_press_on_the_row_under_the_login_cancels_it_and_attaches_the_row(tmp_path, request):
    """V1, one run."""
    seen = run_pair(tmp_path, request, ("shell", "account_switch"), login_cancelled)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: the person's «it remains selected and opens a terminal into it»: a row drawn selected while the pane
    # runs the login, or the session's name in the tab line over Claude Code's login.
    assert seen["while"] == {"lit": [], "selected": ONE, "tab": "Claude Code login"}
    # Catches: «when i switch back i cant click it and it remains stuck»: the press ignored, the row not attached, the
    # cancel unsaid (or said twice), or the account never read again after a cancel.
    assert seen["after"] == "the login was cancelled" and seen["lit_after"] == [ONE]
    assert seen["reads"] == 1 and seen["said_after"] == "the login was cancelled"


async def dispatched(person, _app) -> dict:
    """A row attached; the agent view over it; a dispatch; the view left."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, WORKS)                                            # the manager, WORKS pressed
    await until(page, attached_to(WORKS), 15.0)                              # attached
    seen["opened"] = (await command(page, "agent-view", {"folder": GARDEN}))["ok"]  # as the panel's last row sends it
    await until(page, AGENTS, 15.0)                                          # the view in the pane
    await person.click_cell(2, 2)                                            # the person's press on it: the keys go there
    await settle(0.5)                                                        # drawn
    seen["while"] = {"lit": await page.eval(LIT), "selected": await page.eval(SELECTED),
                     "tab": await page.eval(TAB_WORD)}                       # while it runs
    await person.type("n")                                                   # a session dispatched from the view
    seen["listed"] = await until(page, f"window.__ade.state().rows.some((r) => r.key === {json.dumps(NEW)})",
                                 15.0)                                       # on the left at the next push
    seen["during"] = {"lit": await page.eval(LIT), "selected": await page.eval(SELECTED), "view": await page.eval(AGENTS)}
    await person.shot("pane-views-02-dispatched-while-the-view-runs")
    await person.type("q")                                                   # the person leaves the view
    await until(page, attached_to(NEW), 15.0)                                # the dispatched one attached
    await settle(0.5)                                                        # drawn
    seen["end"] = {"lit": await page.eval(LIT), "selected": await page.eval(SELECTED)}  # where the pane went
    await person.shot("pane-views-03-the-view-left")
    return seen                                                              # for the assertions


def test_a_session_dispatched_from_the_agent_view_is_listed_then_selected_at_its_end(tmp_path, request):
    """V2, one run."""
    seen = run_pair(tmp_path, request, ("agents_row", "view_dispatch"), dispatched)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    assert seen["opened"] is True                                            # the view opened
    # Catches: a session row drawn selected under the view (the view's own row is), or the session's name over the
    # view in the tab line.
    assert seen["while"] == {"lit": ["agents"], "selected": WORKS, "tab": "Claude Code's agent view"}
    # Catches: the person's «it opens it and do not add to the left side»: the dispatched session not listed, or the
    # selection moved to it (the view closed) while the person is still in the view.
    assert seen["listed"] is True and seen["during"] == {"lit": ["agents"], "selected": WORKS, "view": True}
    # Catches: the view's end giving the pane back to the row it opened over instead of what was dispatched.
    assert seen["end"] == {"lit": [NEW], "selected": NEW}


async def view_pressed(person, _app) -> dict:
    """A row attached; the agent view over it; a press on that row."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, WORKS)                                            # the manager, WORKS pressed
    await until(page, attached_to(WORKS), 15.0)                              # attached
    await command(page, "agent-view", {"folder": GARDEN})                    # the view over it
    await until(page, AGENTS, 15.0)                                          # in the pane
    await settle(0.5)                                                        # drawn
    await click_row(person, WORKS)                                           # a press on the row under it
    await until(page, attached_to(WORKS), 15.0)                              # attached again
    await settle(1.0)                                                        # later pushes
    seen["lit"], seen["said"] = await page.eval(LIT), await page.eval(SAID)  # drawn; the message line
    return seen                                                              # for the assertions


def test_a_press_on_the_row_under_the_agent_view_ends_it_and_attaches_the_row(tmp_path, request):
    """V3, one run."""
    seen = run_pair(tmp_path, request, ("agents_row",), view_pressed)        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: the press rule kept for the login alone, or a login's words said for the agent view.
    assert seen["lit"] == [WORKS] and "login" not in seen["said"]
