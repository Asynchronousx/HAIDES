"""«New session in <folder>» of a session row's menu (the person: «Revise "New Session Here" to have a better and
explicative name»), in headless Chrome at 1440×900 on the fake app with the scene `start_here`, every command the page
sends recorded with its arguments.

H1. A session row's menu names its folder, «New session in garden», and has no «New session» (the ground's and the
    agent view's row's keep it: `test_sessions_menu_targets.py`, whose scenes give the list a ground). A folder's name
    of 30 characters is cut to its first 24 and `…`, on one line as high as every other entry.
H2. One press, with the new-session panel open: the panel closes first, the message line says «starting a session in
    garden…», and one `start` is sent with the row's folder, no prompt, and the person's last choice of model and effort
    (`sonnet`, `high`); a second press while that start is pending sends nothing. The new row is then selected, its pane
    attached, and the message line is empty.
H3. A start the backend refuses (the row's folder is gone) says its words in the message line; the next press starts
    again, from a session that is in a group now: the new one is drawn in it, right under that one.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_here.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import unfolded                                      # the manager, the keys in the list
from tests.e2e.sessions_menu_page import (MENU, PANEL, choose, esc, press, record, row, row_menu, run, sent,
                                          to_list)                           # the shared means
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.start_here import (BOOKS_DIR, GARDEN, GARDEN_DIR, LEDGER, LONG, LOST, NEW_KEYS)  # the rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LINE = "document.querySelector('#keymenu .said').textContent"                # the message line's words
HEIGHTS = "[...document.querySelectorAll('.popup-menu .popup-line')].map((e) => Math.round(e.getBoundingClientRect().height))"
CHOICE = {"model": "sonnet", "effort": "high"}                               # the scene's last choice


def attached(key: str) -> str:
    """A page condition: the row `key` selected and its pane attached."""
    return (f"(s => s.view.selected === {key!r} && s.terminal.kind === 'attach' && s.terminal.session === {key!r})"
            "(window.__ade.state())")                                        # as pushed


async def menus(person) -> dict:
    """H1: a row's menu, a long folder's and its entries' heights."""
    seen = {"row": await press(person, row(GARDEN))}; await esc(person)      # a session row
    seen["long"] = await press(person, row(LONG))                            # a folder of 30 characters
    seen["heights"] = await person.page.eval(HEIGHTS); await esc(person)    # each entry's height
    return seen


async def starts(person) -> dict:
    """H2: the panel open, one press, a second while pending; then the new row."""
    page, seen = person.page, {}                                             # the page; per step
    await to_list(page); await person.key("n")                               # the new-session panel open
    seen["panel_before"] = await until(page, f"{PANEL} === 'new' && 'new'", 5)
    await press(person, row(GARDEN)); await choose(person, "New session in garden")  # one press
    seen["said"], seen["panel_after"] = await page.eval(LINE), await page.eval(PANEL)  # at once
    await press(person, row(LEDGER)); await choose(person, "New session in books")  # while it is pending
    seen["selected"] = await until(page, f"{attached(NEW_KEYS[0])} && 'attached'", 20)  # the new row, its pane
    seen["cleared"] = await until(page, f"{LINE} === '' && 'cleared'", 5)    # the line taken away
    seen["sent"] = [c for c in await sent(page) if c[0] == "start"]          # what was sent
    return seen


async def refused(person) -> dict:
    """H3: a refused start's words; then a start again."""
    page, seen = person.page, {}                                             # the page; per step
    await press(person, row(LOST)); await choose(person, "New session in gone")  # its folder is gone
    seen["said"] = await until(page, f"(t => t.startsWith('start: ') && t)({LINE})", 10)  # the refusal's words
    assert (await command(page, "group", {"session": LEDGER, "name": "Books"}))["ok"]  # its row is in a group now
    await until(page, "!!document.querySelector('#sessions .row.in-group')", 5)
    await press(person, row(LEDGER)); await choose(person, "New session in books")  # again
    seen["again"] = await until(page, f"{attached(NEW_KEYS[1])} && 'attached'", 20)  # started
    seen["sent"] = [c for c in await sent(page) if c[0] == "start"]          # what was sent
    seen["group"] = await page.eval("[...document.querySelectorAll('#sessions .row.in-group')].map((e) => e.dataset.key)")
    return seen


async def checks(person, _app) -> dict:
    """H1-H3, on one page, in this order."""
    await unfolded(person)                                                   # the manager, nothing selected
    await record(person.page)                                                # every command from here
    seen = {"menus": await menus(person), "starts": await starts(person), "refused": await refused(person)}
    seen["menu_open"] = await person.page.eval(MENU)                         # no menu left open
    return seen


def test_a_session_rows_menu_starts_one_more_session_in_its_folder(tmp_path, request):
    """Every value read once, then judged."""
    seen = run(tmp_path, request, ("start_here",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    m, s, r = seen["menus"], seen["starts"], seen["refused"]                 # H1, H2, H3
    # Catches: the panel's «New session» kept on a session row, or the folder not named.
    assert m["row"] == row_menu("garden") and "New session" not in m["row"], m
    # Catches: a long name not cut, cut elsewhere than at 24 characters, or an entry that wraps onto a second line.
    assert m["long"] == row_menu("made-up-folder-of-thirty…") and len(set(m["heights"])) == 1, m
    # Catches: an open panel left over the new session; no word while the start runs.
    assert (s["panel_before"], s["panel_after"], s["said"]) == ("new", None, "starting a session in garden…"), s
    # Catches: a prompt sent, the panel's choice ignored, another folder, or a second start sent while one is pending.
    assert s["sent"] == [["start", {"folder": GARDEN_DIR, **CHOICE}]], s
    # Catches: the new row not selected or its pane not opened; the line left saying it is starting.
    assert (s["selected"], s["cleared"]) == ("attached", "cleared"), s
    # Catches: a refusal not said, said in other words than the backend's, or a refused start that blocks the next.
    assert "cannot be used" in r["said"] and r["again"] == "attached", r
    assert r["sent"] == [["start", {"folder": "/home/user/gone", **CHOICE}], ["start", {"folder": BOOKS_DIR, **CHOICE, "beside": LEDGER}]]
    assert r["group"] == [LEDGER, NEW_KEYS[1]], r                            # Catches: one more session outside the group
    assert seen["menu_open"] is None, seen                                   # every menu closed
