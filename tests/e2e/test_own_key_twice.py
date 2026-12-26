"""An act that asks for a second press of the mouse asks a key of one's own for it too, with the same words at the same
place: `forget-all` in the history's head, which opens for it; `hide-all` on the line under the list's head;
`agent-view-close` in the view's row; `delete` in the row of the session; one with no place in sight on the message
line. In headless Chrome on the fake app with a `keys.json` that binds them (scene `own_keys`).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_own_key_twice.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.pane_page import command, settle                                 # a command sent by the page itself
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.agents_row import GARDEN, WORKS                      # the scene's facts

pytestmark = pytest.mark.browser                                             # collected only with --e2e
READS = ("history", "collapse", "select")                                    # what is asked beside the acts
ROWS = "document.querySelectorAll('#panel .history-row').length"             # what the history lists
WORDS = """({head: (e => e && e.innerText)(document.querySelector('#panel .history-note')),
  line: (e => e && !e.hidden ? e.innerText : '')(document.querySelector('#sessions .hide-all-line')),
  row: [...document.querySelectorAll('#sessions .row .pending')].map((e) => e.hidden ? '' : e.textContent).join(''),
  view: (e => e ? e.innerText.replace(/\\s+/g, ' ').trim() : '')(
    document.querySelector('#sessions .row[data-key="agents"] .where')),
  page: document.body.innerText})"""                                         # where each act says what to press


async def pressed(person, key: str) -> list:
    """One press of `key`; the acts it sent, and the words that stand on the page then."""
    await person.key(key); await settle(0.7)                                 # a real press
    names = [n for n, _a in await person.page.eval(TAKE) if n not in READS]  # the panel's own reads left out
    return [names, await person.page.eval(WORDS)]                            # what went, what is said


async def checks(person, _app) -> dict:
    """Each key once, then Esc; the history's and the list's twice, last."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await person.key("ArrowDown"); await until(page, "!!window.__ade.state().view.selected", 5.0)
    await page.eval(SENT)                                                    # every command and its arguments
    for key, name in (("k", "delete"), ("z", "logout"), ("y", "hide"), ("x", "forget")):
        seen[name] = await pressed(person, key)                              # a first press
        await person.shot(f"own-key-{name}")
        seen[f"{name} esc"] = await pressed(person, "Escape")                # taken back
        if name == "forget":                                                 # the panel is open: its own Esc
            await person.key("Escape"); await settle(0.4)
    await pressed(person, "x"); shown = await page.eval(ROWS)                # the panel read, its first press waiting
    late = await page.eval("window.__ade.state().view.selected")             # hidden from elsewhere meanwhile
    await command(page, "hide", {"session": late}); await page.eval(TAKE)
    seen["forgotten"] = await pressed(person, "x")  # twice: sent once
    await settle(0.6); seen["left"] = [shown, await page.eval(ROWS)]         # those listed went; the late one stands
    await person.key("Escape"); await settle(0.5); await page.eval(TAKE)     # the panel closed, the list's keys
    await pressed(person, "y"); seen["hidden"] = await pressed(person, "y")  # twice: sent once
    return seen                                                              # for the assertions


def test_a_key_of_ones_own_asks_for_a_second_press_as_the_mouse_does(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("hidden", "forget_all", "own_keys"), checks)  # one run
    print("seen:", json.dumps({k: [v[0], {w: t for w, t in v[1].items() if w != "page"}] for k, v in seen.items() if k != "left"},
                              ensure_ascii=False))                           # every value, before any is judged
    # Catches: an act that a first press sent.
    for name in ("delete", "logout", "hide", "forget"):
        assert seen[name][0] == [] and seen[f"{name} esc"][0] == [], name
    # Catches: words that are not there, or not where the mouse's stand.
    assert seen["delete"][1]["row"] == "k again to delete · esc cancel"
    assert "z again to sign out · esc cancel" in seen["logout"][1]["page"]
    assert seen["hide"][1]["line"] == "press again: hide all 2" and seen["hide esc"][1]["line"] == ""
    assert seen["forget"][1]["head"] == "again to forget all · esc cancel" and seen["forget esc"][1]["head"] == "the last first"
    # Catches: a second press that sends nothing, or sends twice.
    assert seen["forgotten"][0] == ["forget-all"] and seen["hidden"][0] == ["hide-all"]
    # Catches: a session hidden while the panel stood open, forgotten unseen with those it listed.
    assert seen["left"][0] > 1 and seen["left"][1] == 1


async def view_checks(person, _app) -> dict:
    """The agent view opened, its row in the list, then its key twice."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, WORKS)                                            # a session in the pane, the list shown
    await command(page, "agent-view", {"folder": GARDEN})                    # its row stands in the list from now on
    await until(page, "!!document.querySelector('#sessions .row[data-key=\"agents\"]')", 15.0)
    await click_row(person, WORKS); await settle(1.0)                        # the session in front again
    await page.eval("document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'}))"); await settle(0.3)
    await page.eval(SENT)                                                    # every command and its arguments
    seen["once"] = await pressed(person, "v")                                # a first press
    seen["twice"] = await pressed(person, "v")                               # the second
    return seen                                                              # for the assertions


def test_the_agent_views_row_asks_a_key_twice_too(tmp_path, request):
    """In the row's own line, as its trash does."""
    seen = run_pair(tmp_path, request, ("agents_row", "view_row", "own_keys"), view_checks)  # one run
    print("seen:", [(v[0], v[1]["view"]) for v in seen.values()])            # before any is judged
    assert seen["once"][0] == [] and seen["once"][1]["view"] == "again to remove · esc cancel"  # nothing sent, said there
    assert seen["twice"][0] == ["agent-view-close"]                          # sent once
