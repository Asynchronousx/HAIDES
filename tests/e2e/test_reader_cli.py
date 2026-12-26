"""A session of another coding CLI as a screen reader is given it (the browser's own tree: `reader_page.py`), in
headless Chrome on the fake app with the scene `tests/fakes/clis/described.py`: the made-up CLI's own program in a real
terminal, beside Claude Code's sessions. The words are those of any session (`js/row_said`, `js/told`):

- With a second CLI in the app each session says whose it is after its state, in the list, the switcher and the
  history: the eye has it from a hint alone.
- One whose terminal is not open says what it did last, and when; its card is a button that opens it.
- One that rests and ends with the window says that it rests, which only its dot tells.
- It is told as any other: that it is open, that its terminal is not open any more once its program ended, and that it
  needs the person while another session is in front.
- Its menu, and the press that waits for a second one.
No reader runs, and no session of a real CLI.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_reader_cli.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed
import re                                                                    # a time of day

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.reader_page import heard                                      # the page as a reader is given it
from tests.e2e.sessions_menu_page import press as right_press                # a right press on an element
from tests.e2e.settings_page import click                                    # a real press
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_sessions_read import ROWS, SWITCHER                      # the list's rows; the switcher, opened
from tests.e2e.test_told import HEARD, LISTEN                                # what is told, from here on
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.clis.described import CALLED, KEY, LABEL                    # the made-up CLI's session

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENE = "tests.fakes.clis.described"                                         # the scene, by its dotted name
MINE = f"#sessions .row[data-key='{KEY}']"                                   # its row
CARD, TITLE = "#session-tab .pane-card", "#session-tab .pane-card-title"     # the pane's card; what a press opens
STATE = f"(window.__ade.state().rows.find((r) => r.key === '{KEY}') || {{}})"  # its row, as pushed
OPEN = (f"{STATE}.state === 'idle' && ((t) => t.alive && !t.card && !t.note)"
        "(window.__ade.state().terminal)")                                   # its program rests, in the pane
FIRST = "window.__ade.state().rows.find((r) => !r.source && r.pid && r.kind === 'background').key"  # Claude Code's
THEIRS = LABEL                                                               # whose it is, as the window writes it
CLAUDES = [f"made-up text {n}, {state}, Claude Code, folder project-1" for n, state in
           ((3, "working"), (2, "your turn"), (1, "your turn"))]             # the default fixture's sessions, said


def words(state: str) -> str:
    """What the made-up CLI's session says in this state."""
    return f"{CALLED}, {state}, {THEIRS}, folder photos"                     # in the order of any session


async def said(page) -> str:
    """What its row says now."""
    return (await heard(page, MINE))[0]["name"]                              # one row


async def opened(person, page, seen: dict) -> None:
    """Its row and its card before its terminal is open; the press that opens it; its end, and the same press again."""
    seen["rows"] = [row["name"] for row in await heard(page, ROWS)]          # every session, with whose it is
    await command(page, "select", {"session": KEY})                          # as an arrow does: nothing is opened
    await until(page, f"!!document.querySelector('{CARD}:not([hidden])')"); await settle(0.8)  # its card
    seen["card"] = [(await heard(page, CARD))[0], (await heard(page, TITLE))[0]]  # what it is; what a press does
    await page.eval(LISTEN); await click(person, TITLE)                      # opened
    await until(page, OPEN, 20); await settle(0.8)                           # its program has said that it rests
    seen["open"], seen["rests"] = await page.eval(HEARD), await said(page)   # told; its row
    await person.click_cell(3, 3); await person.type("exit"); await person.key("Enter")  # its program ends by itself
    await until(page, f"!{STATE}.pid && !!window.__ade.state().terminal.card", 10); await settle(0.6)  # its card again
    seen["ended"], seen["past"] = await page.eval(HEARD), await said(page)   # told; its row
    await click(person, TITLE); await until(page, OPEN, 20); await settle(0.6); seen["again"] = await page.eval(HEARD)


async def at_work(person, page, seen: dict) -> None:
    """It works, then needs the person while another session is in front; the switcher says the same words."""
    await person.click_cell(3, 3); await person.type("permission 2"); await person.key("Enter")  # typed to the program
    await until(page, f"{STATE}.state === 'working'"); await settle(0.2); seen["works"] = await said(page)
    await command(page, "select", {"session": await page.eval(FIRST), "now": True})  # another one in front
    await until(page, f"{STATE}.orange", 10); await settle(0.6)              # it waits
    seen["needs"], seen["asks"] = await page.eval(HEARD), await said(page)   # told; its row
    await page.eval(SWITCHER); await settle()                                # opened over the page
    seen["switcher"] = [one["name"] for one in await heard(page, ".switcher .switch-entry")]  # its entries
    await person.key("Escape"); await settle()                               # closed


async def acts(person, page, seen: dict) -> None:
    """Its menu; a first press of its hide, then the second; its entry in the history."""
    await right_press(person, MINE)                                          # the row's menu
    seen["menu"] = await heard(page, ".popup-menu .popup-line")              # its entries
    await person.key("Escape"); await settle(); await page.eval(HEARD)       # closed
    await command(page, "select", {"session": KEY, "now": True}); await to_list(page)  # the keys on it
    await person.key("d"); await settle(0.4); seen["armed"] = [await page.eval(HEARD), await said(page)]  # once
    await person.key("d"); await until(page, f"!{STATE}.key", 20)            # its work is ended, then it is hidden
    await person.key("h"); await until(page, "document.querySelectorAll('.history-row').length > 0"); await settle()
    seen["hidden"] = [row["name"] for row in await heard(page, "#panel .history-row")]  # its entry


async def checks(person, _app) -> dict:
    """The made-up CLI's session, from its closed terminal to the history."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person); await until(page, f"!!document.querySelector(\"{MINE}\")", 15)  # its account has joined
    await opened(person, page, seen); await at_work(person, page, seen); await acts(person, page, seen)
    return seen


def test_a_session_of_another_cli_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a session nobody can tell from Claude Code's by ear; one that rests and says only that it ends with the
    window; a card, a menu or a change of it that is given in silence because no Claude Code stands behind it."""
    seen = run_pair(tmp_path, request, (SCENE,), checks)                     # one page for all
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert seen["rows"] == [*CLAUDES, words("at rest, 20 Jul")]              # whose each is; what it did last, and when
    card, title = seen["card"]                                               # before its terminal is open
    assert (card["role"], card["name"], title["role"], title["name"]) == ("group", "Not open", "button", "Not open")
    assert title["more"] == "enter or a click opens its terminal. Its conversation is kept."  # what a press does
    assert seen["open"] == seen["again"] == [f"{CALLED} is open"]            # told, once it is there
    assert seen["ended"] == [f"Not open. {title['more']}"]                   # that it went, and what to do; once
    assert re.fullmatch(words(r"at rest, \d\d:\d\d"), seen["past"])          # and when it last did something
    assert seen["rests"] == words("at rest, ends with the window")           # its state, though it draws only the end
    assert seen["works"] == words("working, ends with the window")           # as its second line
    assert seen["needs"] == [f"{CALLED}, needs approval, ends with the window"]  # told, with another one in front
    assert seen["asks"] == words("needs approval, ends with the window")     # its row
    assert seen["switcher"] == [*CLAUDES, seen["asks"]]                      # the same words
    assert [(one["role"], one["name"]) for one in seen["menu"]] == [("menuitem", name) for name in (
        "Pin", "Rename", "Copy the resume command", "Add to a group", "Hide", "New session in photos",  # what can be done with it
        "Only Made up", "History")]                                          # and no more
    assert seen["armed"] == [["d again: stops it, hides it"], seen["asks"]]         # what a second press does
    assert seen["hidden"] == [f"{CALLED}, hidden just now, {THEIRS}, folder photos"]  # its work ended, its entry
