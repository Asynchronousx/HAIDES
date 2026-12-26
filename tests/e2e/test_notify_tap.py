"""The tap with a desktop notice, in headless Chrome on the fake app (scene `notice_stack`), the
stand-in of `test_notify_page` installed first (no desktop notification is ever made; the test sets `document.hidden`
and `hasFocus()`). Chrome runs muted: what is checked is what the page recorded for each ask
(`window.__ade.noticeSounds`: the context's state, `running` or `suspended`) and each bubble's
options. The person's words: «i'm receiving the notification on the first monitor (my laptop) but not the sound».

Checked: the page behind (no focus), `sound` on, after the person's press: one event → one bubble made with
`silent: true` and one pop recorded; `sound` off → a bubble and no pop. The page behind with no key or press yet
→ a bubble and no pop. Whether the tap plays with the window really minimised is not measured (the harness stands
in `document.hidden`): the recorded state is the evidence.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_notify_tap.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import SCENE, attach, moved, ready, WATCH         # the notice's parts
from tests.e2e.notice_sound_page import ACTIVE, gesture, pops, pops_until    # the sound's parts
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_notify_page import install                               # the stand-in, a reload
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.notice_stack import CALM, FIRST, SECOND              # the calm row; two moving rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
RUNNING = {"state": "running"}                                               # a pop played
OPTIONS = "window.__note.made.map((n) => ({tag: n.options.tag, silent: n.options.silent === true}))"  # each bubble


async def behind_on_then_off(person, _app) -> dict:
    """The gesture; behind: an event with `sound` on, then one with `sound` off."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # in front, granted, the calm row
    await gesture(person)                                                    # the person's press
    await page.eval("window.__note.set(false, false)")                       # shown, another window in front
    await moved(page, FIRST, "needs")                                        # behind
    seen["made_on"] = await until(page, f"(m => m.length === 1 && m)({OPTIONS})")  # its bubble
    seen["on"] = await pops_until(page, 1)                                   # and one pop
    await settle(1.0)                                                        # past its length
    seen["off_set"] = (await command(page, "setting", {"name": "sound", "value": "off"}))["ok"]  # the setting off
    await until(page, "window.__ade.state().settings.values.sound === 'off'")  # pushed
    await moved(page, SECOND, "needs")                                       # behind again
    seen["made_off"] = await until(page, f"(m => m.length === 2 && m)({OPTIONS})")  # its bubble
    await settle(1.0)                                                        # a poll more
    seen["off"] = await pops(page)                                           # nothing more
    return seen                                                              # for the assertions


def test_behind_with_sound_on_one_silent_bubble_and_one_pop_and_none_with_sound_off(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, behind_on_then_off)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the person's second monitor: a bubble seen, no tap heard (the tap was played only in front).
    assert [b["silent"] for b in seen["made_on"]] == [True] and seen["on"] == [RUNNING]
    # Catches: a tap the person turned off, or a bubble that lets the system add its own sound.
    assert seen["off_set"] is True and [b["silent"] for b in seen["made_off"]] == [True, True]
    assert seen["off"] == [RUNNING]


async def behind_before_a_press(person, _app) -> dict:
    """No key at all; behind: an event."""
    page, seen = person.page, {}                                             # the page; what was found
    await install(person, "granted")                                         # a reload, no key
    await attach(page, CALM)                                                 # the calm row in the pane
    await page.eval(WATCH)                                                   # the frame stamps from now
    seen["active"] = await page.eval(ACTIVE)                                 # no key nor press yet
    await page.eval("window.__note.set(false, false)")                       # behind
    await moved(page, FIRST, "needs")                                        # an event
    seen["made"] = len(await until(page, f"(m => m.length === 1 && m)({OPTIONS})"))  # its bubble
    await settle(1.0)                                                        # a poll more
    seen["silent"] = await pops(page)                                        # nothing asked
    return seen                                                              # for the assertions


def test_behind_before_any_key_or_press_a_bubble_and_no_pop(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, behind_before_a_press)         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an audio context asked for before the person touched the page (kept suspended by the browser).
    assert (seen["active"], seen["made"], seen["silent"]) == (False, 1, [])
