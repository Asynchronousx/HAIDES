"""The box to choose a session goes round (`js/switcher`), in headless Chrome on the fake app with the scene `switcher`
(five rows, a start on the session alone). No session is started.

R1. ↓ and the chord step from the last entry to the first, ↑ and the chord with Shift from the first to the last; every
    entry comes once in a whole round, each way. Nothing is sent.
R2. The box opened by ↓ with the last session selected marks the first; by ↑ with the first selected, the last.
R3. With one session left, each of the four leaves the mark on it. With none the box does not open (`test_switcher`, W9).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_switcher_round.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.switcher_page import BOX, ROWS, SENT, SHUT, blurred, chord, opened, sent  # the box; what was sent
from tests.e2e.test_pane_views import attached_to                            # a session in the pane
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e


async def mark(page) -> str:
    """The marked entry's key."""
    return (await page.eval(BOX))["mark"]                                    # as drawn


async def steps(person) -> dict:
    """Each of the four ways to step → what does it."""
    page = person.page
    return {"down": lambda: person.key("ArrowDown"), "chord": lambda: chord(page),
            "up": lambda: person.key("ArrowUp"), "chord back": lambda: chord(page, shift=True)}


async def checks(person, _app) -> dict:
    """R1, R2, R3."""
    page, seen = person.page, {}
    await page.viewport(1440, 900); await until(page, f"{ROWS}.length === 5 && !!document.querySelector('.start-act')", 15.0)
    seen["rows"] = rows = await page.eval(ROWS); await page.eval(SENT); await blurred(page)
    await person.key("ArrowDown"); await opened(page)                        # on the first
    for name, step in (await steps(person)).items():                         # a whole round each way: back on the first
        seen[name] = []
        for _ in rows:
            await step(); seen[name].append(await mark(page))
    await person.key("Escape"); await until(page, SHUT); seen["sent"] = await sent(page)
    for key, arrow in ((rows[-1], "ArrowDown"), (rows[0], "ArrowUp")):       # opened past an end
        await command(page, "select", {"session": key, "now": True}); await until(page, attached_to(key), 15.0)
        await blurred(page); await person.key(arrow); seen[arrow] = (await opened(page))["mark"]
        await person.key("Escape"); await until(page, SHUT)
    for left, key in zip((4, 3, 2, 1), rows[1:]):                            # the others hidden, one by one
        assert (await command(page, "hide", {"session": key}))["ok"]; await until(page, f"{ROWS}.length === {left}", 10.0)
    await blurred(page); await person.key("ArrowDown"); await opened(page); seen["one"] = []
    for step in (await steps(person)).values():
        await step(); seen["one"].append(await mark(page))
    return seen


def test_the_box_goes_round_both_ways(tmp_path, request):
    """One run; every value read, then judged."""
    seen = run_pair(tmp_path, request, ("switcher",), checks); rows = seen["rows"]
    print(json.dumps(seen, ensure_ascii=False))
    # Catches: a mark that stops at an end, skips an entry there, or a Shift that steps forward.
    assert seen["down"] == seen["chord"] == [*rows[1:], rows[0]] and seen["sent"] == []
    assert seen["up"] == seen["chord back"] == rows[::-1]
    assert (seen["ArrowDown"], seen["ArrowUp"]) == (rows[0], rows[-1])       # Catches: an opening that stays where it is
    assert seen["one"] == [rows[0]] * 4                                      # Catches: a mark lost with one entry
