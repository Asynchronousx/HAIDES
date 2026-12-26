"""What a session row's menu (`js/sessions_menu`) has more once several accounts have sessions, and the line that goes on
with a session in a terminal of one's own; in headless Chrome at 1440×900 on the fake app, every command recorded. The
menu with one account alone: `test_sessions_menu.py`. No session starts.

M1. Six accounts (`five_accounts`): three groups, the third «Only <CLI>» · «History», the CLI as its maker writes it.
    «Copy the resume command» stands before «Remove», and only where the backend hands a line over (`resume_line`).
M2. «Copy the resume command» puts that line into the clipboard, as it was handed over, says «copied» and sends nothing.
M3. The menu opens at once and asks the backend nothing: it offers no worktree, in a repository's folder either. «Only …» lit, by the pointer or by the keys, changes nothing in the list.
M4. A press on it shows that CLI's sessions alone, whichever of its accounts they are of, the row of signs open, the
    keys where they were; the line then reads «Every CLI», and a press on it shows every session again, the row of signs
    still open.
M5. Two accounts of one CLI (`two_accounts`): no such line; «Every account» while one of them is left out.
M6. A CLI whose sessions are all there is: no such line, though others are signed in.
M7. «Only Claude Code» on a row of its second account: the sessions of both stay.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_menu_clis.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # the modifier bit
from tests.e2e.clip_page import SAID, WRITES, clipboard_on                   # the message line; the clipboard
from tests.e2e.pair_rig import unfolded                                      # the manager, the keys in the list
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.peek_page import move                                         # the pointer moved, no button
from tests.e2e.sessions_menu_page import (MENU, choose, esc, point, press, record, row, row_menu, run, sent,
                                          to_list)                           # the menu's shared means
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIX, TWO = ("whole", "tests.fakes.clis.five_accounts"), ("tests.fakes.clis.two_accounts",)  # the scenes
GUIDE, WORK, CODEX = "0000000d", "claude@work/00000004", "codex/00000002"    # among the first rows, in view always
LINE = "window.__ade.state().rows.find((r) => r.key === 'codex/00000002').resume_line"  # as handed over
WITH = """(async (key, change) => { const { getState, setState } = await import('./js/store.js'), was = getState();
  setState(change(was)); const row = document.querySelector(`#sessions .row[data-key="${key}"]`), at = row.getBoundingClientRect();
  row.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, clientX: at.left + 90, clientY: at.top + 9}));
  const seen = [...document.querySelector('.popup-menu').children].map((e) => (e.querySelector('.popup-words') || e).textContent || '|'); setState(was);
  return seen; })"""                                                         # the menu over another state, in one go
UNSAID = "(s) => ({...s, rows: s.rows.map(({ resume_line, ...r }) => r)})"   # no line handed over
ALONE = "(s) => ({...s, rows: s.rows.filter((r) => r.source === 'codex')})"  # no session of another account
LOWERED = """(() => { const own = Object.fromEntries(window.__ade.state().rows.map((r) => [r.key, r.source ?? '']));
  const rows = [...document.querySelectorAll('#sessions .row[data-key]')], low = (e) => getComputedStyle(e).opacity === '0.28';
  const whose = (some) => [...new Set(some.map((e) => own[e.dataset.key]))].sort();
  return [whose(rows.filter(low)), whose(rows.filter((e) => !low(e)))]; })()"""  # lowered; not lowered
STILL = "!document.getAnimations().some((a) => a instanceof CSSTransition)"  # no row on its way
MIDDLE = """((label) => { const r = [...document.querySelectorAll('.popup-menu .popup-line')].find((e) =>
  (e.querySelector('.popup-words') || e).textContent === label).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })"""  # an entry's
LIT = "(document.querySelector('.popup-menu .popup-line.lit .popup-words') || document.querySelector('.popup-menu .popup-line.lit') || {}).textContent"  # the entry ↵ would run
OUT = "window.__ade.state().view.hidden_sources.length"                      # how many are left out, as pushed
KEYS = "!!document.activeElement.closest('#sessions')"                       # the keys are in the list


async def lowered(page) -> list:
    """The accounts whose rows are lowered, and those whose rows are not, once no row is on its way."""
    await settle(0.15); await until(page, STILL, 5.0)
    return await page.eval(LOWERED)


async def over(person, label: str) -> list:
    """The pointer on the menu's entry `label`; the rows then."""
    await move(person.page, *await person.page.eval(f"{MIDDLE}({json.dumps(label)})"))
    return await lowered(person.page)


async def six(person, _app) -> dict:
    """M1 to M4, M6."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await clipboard_on(person); await page.eval(WRITES); await record(page)
    seen["work"] = await press(person, row(WORK)); await esc(person)
    seen["codex"] = await press(person, row(CODEX)); await person.shot("row-menu-01-clis")
    seen["lit"] = await over(person, "Only Codex"); await person.shot("row-menu-02-only")
    seen["other"] = await over(person, "History"); await over(person, "Only Codex")
    await esc(person); seen["closed"] = await lowered(page)
    await press(person, row(CODEX)); await choose(person, "Copy the resume command"); await settle(0.3)
    seen["copy"] = [await page.eval("window.__writes"), await page.eval(SAID), await page.eval(MENU)]
    seen["line"] = await page.eval(LINE)
    await to_list(page); await move(page, *await point(person, row(CODEX)))
    await person.key("F10", SHIFT)                                           # by the keys: its first entry lit
    await until(page, MENU, 5.0)
    for _ in range(8):
        if await page.eval(LIT) != "Only Codex":
            await person.key("ArrowDown")                                    # down to it
    seen["keys"] = await lowered(page); await esc(person); seen["sent"] = await sent(page)
    await press(person, row(CODEX)); await choose(person, "Only Codex"); await until(page, f"{OUT} === 5", 5.0)
    seen["alone"] = [await lowered(page), await page.eval(KEYS), await press(person, row(CODEX))]
    seen["every"] = await over(person, "Every CLI")
    await choose(person, "Every CLI"); await until(page, f"{OUT} === 0", 5.0)
    seen["back"], seen["moved"] = await page.eval("window.__ade.state().rows.length"), await sent(page)
    seen["signs"] = await page.eval("window.__ade.state().view.cli_row")     # the row that says so
    await press(person, row(WORK)); await choose(person, "Only Claude Code"); await until(page, f"{OUT} === 4", 5.0)
    await settle(0.5); seen["both"] = [await page.eval("window.__ade.state().view.hidden_sources"), (await sent(page))[-2:]]  # its two accounts
    assert (await command(page, "filter-source"))["ok"]; await until(page, f"{OUT} === 0", 5.0); await settle(0.4)
    seen["unsaid"] = await page.eval(f"{WITH}({json.dumps(CODEX)}, {UNSAID})"); await esc(person)
    seen["one"] = await page.eval(f"{WITH}({json.dumps(CODEX)}, {ALONE})"); await esc(person)
    return seen


async def two(person, _app) -> dict:
    """M5."""
    page, seen = person.page, {}
    await unfolded(person, "00000003")
    seen["usual"] = await press(person, row("00000003")); await esc(person)
    assert (await command(page, "filter-source", {"source": "claude@work"}))["ok"]; await until(page, f"{OUT} === 1", 5.0)
    seen["narrowed"] = await press(person, row(WORK))                        # one of the two, left out elsewhere
    return seen


def test_a_rows_menu_shows_its_account_alone_and_hands_over_its_line(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run(tmp_path, request, SIX, six)
    print(json.dumps(seen, ensure_ascii=False))
    others = ["", "agy", "claude@work", "opencode", "your-cli"]              # every account but codex
    shop = ["Unpin", *row_menu("shop")[1:]]                                  # codex's row is pinned in the scene
    # Catches: an account named where the CLI is left out whole; another order; a copy of nothing offered.
    assert seen["work"] == [*row_menu("books")[:-1], "|", "Only Claude Code", "History"], seen["work"]
    assert seen["codex"] == [*shop[:-1], "|", "Only Codex", "History"], seen["codex"]
    assert seen["unsaid"] == [one for one in seen["codex"] if one != "Copy the resume command"], seen["unsaid"]
    # Catches: a line cut or written anew, a copy never told, a copy that starts something.
    assert seen["copy"] == [[seen["line"]], "copied", None] and seen["line"].startswith("made-up resume ")
    # Catches: rows that change under the pointer before anything is chosen.
    assert seen["lit"] == seen["keys"] == seen["other"] == seen["closed"] == [[], sorted([*others, "codex"])]
    assert seen["sent"] == []                                                # nothing until it is chosen
    # Catches: a list narrowed to another CLI, the keys lost, no way back from the row, the way back that lowers.
    assert seen["alone"] == [[[], ["codex"]], True, [*shop[:-1], "|", "Every CLI", "History"]], seen["alone"]
    assert seen["every"] == [[], ["codex"]] and seen["back"] == 30 and seen["signs"] is True
    # The row of signs opens with the first press and asks once which CLIs are not in the app (`js/cli_away`).
    # Catches: that question asked at each push, or again with the row open already.
    assert seen["moved"] == [["filter-source", {"source": "codex"}], ["accounts", {}], ["filter-source", {}]]
    assert seen["both"] == [["agy", "codex", "opencode", "your-cli"], [["filter-source", {"source": "claude@work"}],
                            ["filter-source", {"source": "", "shown": True}]]], seen["both"]
    assert seen["one"] == shop, seen["one"]                                  # nothing to leave out: no line, no group


def test_two_accounts_of_one_cli_leave_nothing_out(tmp_path, request):
    """Catches: «Only Claude Code» where every session is of it; no way back while one of its accounts is left out."""
    seen = run(tmp_path, request, TWO, two)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["usual"][-1] == "History" and not [one for one in seen["usual"] if one.startswith("Only")], seen["usual"]
    assert seen["narrowed"][-3:] == ["|", "Every account", "History"]
