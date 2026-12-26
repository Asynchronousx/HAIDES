"""How a page tells the end of a turn of a session that is not in the pane, on the fake app in headless Chrome: folded
away in a group, in a window of its own that is in front or behind, a turn that fails; and a session that leads the
others and waits for its person's yes. No desktop notification is made; no session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_turn_told.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e import lead_page                                              # a session that leads
from tests.e2e.apart_page import own_page                                    # its own window's page
from tests.e2e.groups_page import group                                      # a group, made
from tests.e2e.notice_page import LINES, attach                              # the lines as drawn; a row in the pane
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome
from tests.e2e.test_apart_notice import FRONT, KEYBOARD                      # which window has the keyboard
from tests.e2e.test_notify_page import install, restart                      # the stand-in; a row's next state
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.ready_mark import FINISH, HERE, IDLE                 # the one at work; two at rest

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DOT = """((key) => { const r = document.querySelector(`#sessions .row[data-key="${key}"]`);
  return r && r.getClientRects().length
    ? [r.querySelector('.dot').className, [...r.querySelector('.where').children].map((e) => e.textContent).filter(Boolean).join(' ')] : null; })(%s)"""
FOLDED = "document.querySelector('#sessions .group-line.folded .dot').className"  # what a folded group says
STATE = "window.__ade.state().rows.find((r) => r.key === %s).state === %s"   # as pushed


async def moves(page, state: str) -> None:
    """The next state of the row, on the page."""
    await restart(page, FINISH)
    await until(page, STATE % (json.dumps(FINISH), json.dumps(state)), 10.0)
    await asyncio.sleep(0.6)                                                 # drawn, and a line with it


async def lines(page) -> list:
    """The lines at the top: whose, their words, their dot."""
    return [(line["key"], line["words"], line["dot_cls"]) for line in await page.eval(LINES)]


async def begins(person) -> None:
    """One at rest in the pane, the other at work."""
    await install(person, "granted")
    await unfolded(person)
    await attach(person.page, HERE)
    await until(person.page, STATE % (json.dumps(FINISH), '"working"'), 10.0)


async def folded(person, _app) -> dict:
    """In a folded group: its turn ends, the next one fails."""
    await begins(person)
    page, seen = person.page, {}
    await group(page, IDLE, FINISH, name="the shop", folded=True)
    await until(page, FOLDED)
    seen["works"] = await page.eval(FOLDED)
    await moves(page, "done")
    seen["over"] = await page.eval(FOLDED), await lines(page)
    await moves(page, "working")
    await moves(page, "failed")
    seen["failed"] = await page.eval(FOLDED), await lines(page)
    await person.shot("turn-told-failed")
    return seen


async def apart(person, _app) -> dict:
    """In a window of its own: in front, then behind, then in front again. One that fails goes back to the main one."""
    await begins(person)
    main, seen, row = person.page, {}, DOT % json.dumps(FINISH)
    own = await own_page(person, FINISH)
    await person.front(main)
    await own.eval(f"{KEYBOARD}(true)")
    await until(main, FRONT)
    await moves(main, "done")
    seen["in front"] = await main.eval(row), await lines(main)
    await moves(main, "working")
    await own.eval(f"{KEYBOARD}(false)")
    await until(main, f"!{FRONT}")
    await moves(main, "done")
    seen["behind"] = await main.eval(row), await lines(main)
    await person.shot("turn-told-behind")
    await own.eval(f"{KEYBOARD}(true)")
    await until(main, f"{FRONT} && !({row})[0].includes('ready')")
    seen["looked at"] = await main.eval(row)
    return seen


def test_a_folded_group_and_the_line_say_how_a_turn_ended(tmp_path, request):
    # Catches: a session that is folded away and whose end nobody hears of; a failed turn that is told as «ready», or
    # drawn with its dot.
    seen = run_pair(tmp_path, request, ("turn_ends",), folded)
    assert seen["works"] == "dot alive"
    assert seen["over"] == ("dot ready", [(FINISH, "ready", "dot ready")])
    assert seen["failed"] == ("dot dim", [(FINISH, "failed", "dot dim")])


def test_the_line_and_the_row_agree_on_a_session_in_a_window_of_its_own(tmp_path, request):
    # Catches: a line that says «ready» of a row that is grey, because its window stands somewhere behind.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()
    seen = run_pair(tmp_path, request, ("ready_mark", "apart"), apart, tmp=tmp)
    assert seen["in front"][0][0] == "dot dim" and seen["in front"][1] == []
    assert seen["behind"][0][0] == "dot ready" and seen["behind"][1] == [(FINISH, "ready", "dot ready")]
    assert seen["looked at"][0] == "dot dim"


def test_a_leading_session_that_waits_for_a_yes_calls_its_person(tmp_path, request):
    # Catches: a question that only the colour of a sign tells, in a list that may be folded away.
    tmp = tmp_path / "app-tmp"
    tmp.mkdir()

    async def asks(person, _app) -> dict:
        page, seen = person.page, {}
        await install(person, "granted")
        await unfolded(person)
        one = await until(page, lead_page.ROWS)
        calm = [row["key"] for row in await page.eval("window.__ade.state().rows")
                if row["key"] in (one["lead"], one["next"], *one["led"]) and not row["orange"]]
        await lead_page.leads(page, calm[0])
        await lead_page.in_front(page, calm[1])                              # the person works in another one
        before = await page.eval("window.__ade.state().need_you")
        lead_page.tells(tmp, left=9, given={}, needs=["account", calm[1]])
        await until(page, f"({DOT % json.dumps(calm[0])})[0].includes('orange')")
        await asyncio.sleep(0.4)
        seen["row"], seen["lines"] = await page.eval(DOT % json.dumps(calm[0])), await lines(page)
        seen["more"] = await page.eval("window.__ade.state().need_you") - before
        await person.shot("lead-asks-row")
        lead_page.tells(tmp, left=9, given={}, needs=None)                   # the person said yes
        await until(page, f"!({DOT % json.dumps(calm[0])})[0].includes('orange')")
        return {**seen, "key": calm[0]}
    seen = run_pair(tmp_path, request, lead_page.SCENES, asks, tmp=tmp)
    assert seen["row"][0] == "dot orange" and "needs you: use another account?" in seen["row"][1]
    assert seen["lines"] == [(seen["key"], "needs you", "dot orange")] and seen["more"] == 1
