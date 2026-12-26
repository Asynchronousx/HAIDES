"""The notice's soft tap waits for the person: in headless Chrome on the fake app with the scene `notice_stack`, the
stand-in of `test_notify_page` installed first (no desktop notification is ever made). Chrome runs muted: what is
checked is what the page recorded (`window.__ade.noticeSounds`).

Checked, each in a run of its own: before any key or press in the page a line is drawn and nothing is asked of the
audio (no context made, nothing recorded); after a press on the terminal the next line brings its pop. After a reload
the page names nothing already there, so it plays nothing either, even once the person has pressed in the new page; the
next event's line brings its pop.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_notice_sound_gate.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import WATCH, attach, frames, lines, lines_until, moved, ready, words  # the notice's parts
from tests.e2e.notice_sound_page import ACTIVE, gesture, pops, pops_until    # the sound's parts
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_notify_page import install, install_wait                 # the stand-in; back after a reload
from tests.fakes.scenes.notice_stack import CALM, FIRST, SECOND              # the calm row; two moving rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENE = ("notice_stack",)                                                    # the fake app's scene
RUNNING = {"state": "running"}                                               # a pop played


async def before_a_press(person, _app) -> dict:
    """No key at all: the stand-in, the calm row attached, the watcher; a line; the press; a line."""
    page, seen = person.page, {}                                             # the page; what was found
    await install(person, "granted")                                         # a reload, no key
    await attach(page, CALM)                                                 # the calm row in the pane
    await page.eval(WATCH)                                                   # the frame stamps from now
    seen["active"] = await page.eval(ACTIVE)                                 # no key nor press yet
    await moved(page, FIRST, "needs")                                        # «needs approval»
    seen["drawn"] = [line["key"] for line in await lines_until(page, [FIRST])]  # its line, the control
    await settle(1.0)                                                        # a poll more
    seen["silent"] = await pops(page)                                        # nothing asked
    await gesture(person)                                                    # the person's press
    await moved(page, SECOND, "needs")                                       # another
    await lines_until(page, [SECOND])                                        # its line, in the older one's place
    seen["heard"] = await pops_until(page, 1)                                # its pop
    return seen                                                              # for the assertions


def test_before_a_key_or_a_press_a_line_and_no_pop(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, before_a_press)                # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["active"] is False and seen["drawn"] == [FIRST]              # no input yet; the line drawn
    # Catches: an audio context asked for before the person touched the page (the browser keeps it suspended: a
    # pop recorded and never heard), or the line dropped while the sound waits.
    assert seen["silent"] == [] and seen["heard"] == [RUNNING]


async def after_a_reload(person, _app) -> dict:
    """A pop; a reload; the press in the new page; a push with no event; then an event."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await gesture(person)                                                    # the person's press
    await moved(page, FIRST, "needs")                                        # «needs approval»
    await lines_until(page, [FIRST])                                         # its line
    seen["control"] = await pops_until(page, 1)                              # the control: a pop
    await page.send("Page.reload")                                           # a reload, the event still in the state
    await install_wait(person)                                               # back, the stand-in fresh
    await page.eval(WATCH)                                                   # the frame stamps of the new page
    await attach(page, CALM)                                                 # the calm row's terminal drawn again
    await gesture(person)                                                    # the press on the new page
    await words(page, FIRST, "working")                                      # a push, no event
    await settle(2.0)                                                        # two polls
    seen["lines"] = [line["key"] for line in await lines(page)]              # nothing old drawn
    seen["frames"] = [now for _t, now in await frames(page)]                 # every frame since the reload
    seen["silent"] = await pops(page)                                        # nothing asked
    await moved(page, SECOND, "needs")                                       # a new event
    await lines_until(page, [SECOND])                                        # its line
    seen["heard"] = await pops_until(page, 1)                                # its pop
    return seen                                                              # for the assertions


def test_a_reload_plays_nothing_already_there(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, after_a_reload)                # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["control"] == [RUNNING]                                      # the control: a pop before the reload
    # Catches: the events already in the state taken as new by the reloaded page (a line and a pop for an old one).
    assert seen["lines"] == [] and all(now == [] for now in seen["frames"]) and seen["silent"] == []
    assert seen["heard"] == [RUNNING]                                        # the next event is heard
