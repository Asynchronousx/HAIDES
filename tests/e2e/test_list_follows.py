"""The session list follows the selection, never a push alone (a list the person scrolled away from the selected
row stays where it is at a push). On the fake app with the scene `whole` and its control file, in headless Chrome at
1280×576, where the session list overflows (8 rows of 55 px over Files, `… 4 more`):
1. the list turned to its end by the browser's own wheel (the selected row 3 out of view above it; the
   browser scrolls the list), then a push that does not move the
   selection (a read by another program, twice: the `driving` part, drawn in the pane's tab row, never in the bar): the
   place, the hint and the last row's place unchanged, sampled for a second after each push;
2. ↑ from the bar moves the selection to row 2, hidden above: it comes wholly into view (guard);
3. `select` of row 8, hidden below, through `POST /control` once the quiet period passed: it comes wholly into view
   (guard);
4. a second page's first draw shows the selected row 8 wholly (guard).
No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_list_follows.py [--shots DIR]
"""
import asyncio                                                               # the quiet period, the samples
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import unfolded                                      # the manager unfolded, a row clicked
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.native_page import IN_ROOM                                    # a row against the rows' room
from tests.e2e.test_list_end import CENTRE, FRAMES, PUSHES, SESSIONS, STATE, look, quiet, sig, window  # the list end's reads
from tests.e2e.test_panels_rule import control_app, outside                  # the scene with its control file
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # row 3 of the scene, selected first
WHOLE = f"((key) => {IN_ROOM}({json.dumps(SESSIONS)}, key) === 'in')"       # wholly in the rows' room
KEYS = "window.__ade.state().rows.map((r) => r.key)"                         # the rows' keys, in the list's order


async def still(page, before: dict, pushed: int) -> list:
    """A push arrived after `pushed`; then five reads over a second: the list's state each time."""
    await until(page, f"window.__pushes.n > {pushed}")                       # the push came
    out = []                                                                 # what the list showed
    for _ in range(5):                                                       # over a second
        await page.eval(FRAMES)                                              # drawn
        out.append(sig(await page.eval(f"{STATE}({json.dumps(SESSIONS)})")))  # first row, hint, last row's place
        await asyncio.sleep(0.2)                                             # a pause
    return [sig(before), out]                                                # before, then after


async def to_end(page) -> dict:
    """Turn the session list down by the browser's wheel until a turn changes nothing; its state there."""
    x, y = await page.eval(f"{CENTRE}({json.dumps(SESSIONS)})")              # over the list
    last = None                                                              # the state before the turn
    for _ in range(20):                                                      # bounded
        await page.wheel(x, y, 100)                                          # one turn down
        now = await look(page, SESSIONS)                                     # settled
        if last and sig(now) == sig(last):                                   # changed nothing: the end
            return now                                                       # there
        last = now                                                           # one more
    raise AssertionError("the session list never reached its end")          # it kept moving


async def follow_checks(person, control) -> dict:
    """The four cases in one window, in order."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the guide selected (row 3)
    await window(person, 1280, 576)                                          # the list overflows
    await person.front()                                                     # in front: frames run
    keys = await page.eval(KEYS)                                             # the eight rows' keys
    seen["top"] = (await look(page, SESSIONS))["hint"]                       # it overflows here
    await quiet(page)                                                        # no push meanwhile
    end = await to_end(page)                                                 # the person scrolled away
    seen["end"] = [end["first"], await page.eval(f"{WHOLE}({json.dumps(GUIDE)})")]  # the selected row out of view
    for name in ("state", "about"):                                          # two pushes, the selection unchanged
        pushed = (await page.eval(PUSHES))["n"]                              # pushes so far
        assert (await outside(control, name, {}))["ok"]                      # the notice of another program
        seen[f"push-{name}"] = await still(page, end, pushed)                  # the list as left
    await person.shot("list-follows-after-pushes")                           # as drawn
    await page.eval("document.getElementById('sessions').focus()")           # the focus in the bar
    await person.key("ArrowUp")                                              # the selection to row 2
    await until(page, f"window.__ade.state().view.selected === {keys[1]!r}")  # as pushed
    await page.eval(FRAMES)                                                  # drawn
    seen["arrow"] = await page.eval(f"{WHOLE}({json.dumps(keys[1])})")       # wholly in view
    await asyncio.sleep(5.5)                                                 # past the quiet period of the press
    seen["outside"] = await outside(control, "select", {"session": keys[7]})  # another session selects row 8
    await until(page, f"window.__ade.state().view.selected === {keys[7]!r}")  # as pushed
    await page.eval(FRAMES)                                                  # drawn
    seen["control"] = await page.eval(f"{WHOLE}({json.dumps(keys[7])})")     # wholly in view
    second = await person.chrome.new_page(await page.eval("location.href"), 1280, 576)  # a second page
    assert await person.wait_ready(page=second)                              # booted
    await until(second, "!document.getElementById('bar').hidden && document.querySelectorAll('#sessions .row').length === 8")
    await second.eval(FRAMES)                                                # its first draw laid out
    seen["first-draw"] = await second.eval(f"{WHOLE}({json.dumps(keys[7])})")  # the selected row in view
    await person.chrome.close_page(second)                                   # gone
    return seen                                                              # for the assertions


def test_the_session_list_follows_the_selection_not_every_push(tmp_path, request):
    """A push that leaves the selection alone never moves the list; a new selection is brought into view."""
    async def body():
        app, url, control = await control_app()                              # the scene `whole`, its control file
        person = AutoPerson(url, tmp_path / "evidence", tmp_path / "chrome-profile")  # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await follow_checks(person, control)                      # the cases
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())                                               # one run
    # The case holds: the list overflows here, and at its end the selected row is out of view.
    assert seen["top"] == "… 4 more" and seen["end"][0] > 2 and seen["end"][1] is False, seen
    # Catches: a push that leaves the selection alone pulling the list back to the selected row.
    for name in ("state", "about"):
        before, after = seen[f"push-{name}"]
        assert after == [before] * 5, (name, before, after)
    # Guards: a selection moved by ↑, or by another session, is brought wholly into view.
    assert seen["arrow"] is True and seen["outside"]["ok"] is True and seen["control"] is True, seen
    # Guard: a page's first draw shows the selected row.
    assert seen["first-draw"] is True, seen
