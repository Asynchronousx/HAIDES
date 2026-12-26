"""The «ready» marks kept across a start, in headless Chrome on the fake app with the scenes `ready_mark` and
`ready_kept` (the fake `ready.json` as a last run left it: the fake app cannot start twice on one folder, so the two
real starts are the use case's check, `tests/usecases/test_ready_mark.py`).

Checked in one run, every value read, then judged: at the page's first drawn list, with no press, `HERE` (ready at the
close, still «your turn») and `IDLE` (working at the close, «your turn» now) carry the lit dot and «ready» after their folder;
`WORKS` (works again) and `NEEDS` (asks) do not. What changed while the app was closed is told once, a moment after the
page is there: `IDLE` ended its turn, `NEEDS` asks; `HERE` was ready before and is not told again. A click on `IDLE` makes it an idle row again; `HERE` stays.
The picture of the first list is taken here (`--shots DIR`).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_ready_kept.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_ready_mark import dot                                    # a row's dot as drawn
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.ready_mark import FINISH, HERE, IDLE, NEEDS, WORKS   # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
KEYS = (NEEDS, HERE, WORKS, FINISH, IDLE)                                    # the five rows, in the list's order
DRAWN = "(() => document.querySelectorAll('#sessions .row').length === 5)()"  # the first list drawn
TOLD = """(() => { const told = window.__ade.state().events.map((one) => [one.key, one.kind]);
  return told.length && told; })()"""                                        # who is told of what, once anybody is
TONES = "(() => Object.fromEntries(window.__ade.state().rows.map((r) => [r.key, [r.tone, r.words]])))()"


async def checks(person, _app) -> dict:
    """The first list as drawn and pushed, with no press; the start's events; then `IDLE` clicked."""
    page, seen = person.page, {}                                             # page 1; what was found
    await until(page, DRAWN, 10.0)                                           # the first list
    seen["first"] = {key: await page.eval(dot(key)) for key in KEYS}         # each row's dot and second line
    seen["pushed"] = await page.eval(TONES)                                  # each row's tone and words, as pushed
    seen["events"] = await page.eval("window.__ade.state().events.length")   # what the start made
    await unfolded(person)                                                   # the manager at 1440x900
    await person.shot("ready-kept-first")                                    # the list after a start
    await click_row(person, IDLE)                                            # a press: looked at
    seen["opened"] = await until(page, f"(d => d && d.cls === 'dot dim' && d)({dot(IDLE)})", 10.0)
    seen["here"] = await page.eval(dot(HERE))                                # the other mark, untouched
    seen["later"] = await until(page, TOLD, 10.0)                            # what ended or asks since, once each
    return seen                                                              # for the assertions


def test_marks_kept_by_the_last_run_are_lit_at_the_first_picture_and_cleared_by_a_press(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, ("ready_mark", "ready_kept"), checks)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    first = {key: (got["cls"], got["where"]) for key, got in seen["first"].items()}  # each row as first drawn
    # Catches: a row that finished while the app was closed, or one still ready, drawn grey after a start; a kept
    # mark shown on a row that works again or asks.
    assert first == {NEEDS: ("dot orange", "shop needs approval"), HERE: ("dot ready", "guide ready"),
                     WORKS: ("dot alive", "books working"), FINISH: ("dot alive", "books working"),
                     IDLE: ("dot ready", "books ready")}, first
    assert seen["pushed"][HERE] == ["ready", "ready"] and seen["pushed"][IDLE] == ["ready", "ready"], seen["pushed"]
    # Catches: a turn that ended while the app was closed and is told to nobody; one told again that was ready before
    # the close; one told before the page is there to say it.
    assert seen["events"] == 0 and sorted(seen["later"]) == sorted([[IDLE, "finished"], [NEEDS, "needs"]]), seen
    # Catches: a kept mark that stays once its row is looked at, or a press that clears another row's mark.
    assert (seen["opened"]["cls"], seen["opened"]["where"]) == ("dot dim", "books"), seen["opened"]
    assert seen["here"]["cls"] == "dot ready", seen["here"]
