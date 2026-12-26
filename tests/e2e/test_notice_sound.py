"""The notice's soft tap, in headless Chrome on the fake app (scenes `notice_stack` and `notice_chord`), the stand-in of
`test_notify_page` installed first (no desktop notification is ever made), the calm row attached in the pane, then the
person's press on the terminal (the page counts as activated). Chrome runs muted: what is checked is what the page
recorded for each ask (`window.__ade.noticeSounds`): the context's state.

Checked, each in a run of its own: a «needs you» line brings one pop, a «ready» line one pop, the same, a push
with no event none; the pane's session's event (no line) none; with the setting `sound` off a line and no pop, on again
one pop; hidden or behind a bubble and one pop. Events that come in one push draw one line (the window shows one at a
time) and bring one pop, also when one of them needs you; a second ask within a pop's length of the first is
recorded `skipped`, never played. Each «no pop» is read after a
drawn line and a pause, beside a pop of the same run.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_notice_sound.py [--shots DIR]
"""
import asyncio                                                               # the two restarts apart
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import SCENE, attach, frames, lines_until, moved, ready, words  # the notice's parts
from tests.e2e.notice_sound_page import chord_ready, gesture, lines_with, pops, pops_until  # the sound's parts
from tests.e2e.margin_page import list_folded                                # the list folded: lines stack there
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_notify_page import MADE, restart                         # the bubbles made; a row moved on
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes import notice_chord as chord                         # the rows that move together
from tests.fakes.scenes.notice_stack import FIRST, SECOND, THIRD, TURN       # the moving rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE_OF = """(ks => (l => l.length === 1 && ks.includes(l[0]) && l[0])([...document.querySelectorAll(
  '#notice .notice-line')].map((e) => e.dataset.key)))"""                    # one line, of one of `ks`
RUNNING = {"state": "running"}                                               # a pop played: the one tap


async def with_lines(person, _app) -> dict:
    """The gesture; a «needs you» line; a «ready» line; a push with no event."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await list_folded(page)                                                  # folded: one line there too
    await gesture(person)                                                    # the person's press
    seen["none"] = await pops(page)                                          # nothing asked yet
    await moved(page, FIRST, "needs")                                        # «needs approval»
    await lines_until(page, [FIRST])                                         # its line
    seen["one"] = await pops_until(page, 1)                                  # its pop
    await settle(1.0)                                                        # past the pop's length
    await moved(page, TURN, "finished")                                      # «your turn»
    await lines_until(page, [TURN])                                          # its line, in the older one's place
    seen["two"] = await pops_until(page, 2)                                  # its pop
    await words(page, FIRST, "working")                                      # a push, no event
    await settle(1.0)                                                        # drawn
    seen["still"] = await pops(page)                                         # nothing more
    return seen                                                              # for the assertions


def test_a_line_brings_one_pop_whatever_it_says_and_a_push_without_one_none(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, with_lines)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a pop at every push, or at the gesture, instead of with a line; two taps for a «needs you».
    assert seen["none"] == [] and seen["one"] == [RUNNING]
    # Catches: a «ready» line with another sound, or a second pop for a push that drew nothing.
    assert seen["two"] == [RUNNING, RUNNING] and seen["still"] == [RUNNING, RUNNING]


async def pane_session(person, _app) -> dict:
    """A moving row in the pane, the gesture; its «needs you», then another's."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane first
    await attach(page, FIRST)                                                # a moving row selected into the pane
    await gesture(person)                                                    # the person's press, on its terminal
    await moved(page, FIRST, "needs")                                        # the pane's session needs you
    await settle(1.0)                                                        # drawn, a poll more
    seen["pane"] = await pops(page)                                          # no line, no pop
    await moved(page, SECOND, "needs")                                       # another needs you
    seen["drawn"] = [line["key"] for line in await lines_until(page, [SECOND])]  # its line, the control
    seen["other"] = await pops_until(page, 1)                                # its pop
    await settle(1.0)                                                        # a poll more
    seen["after"] = await pops(page)                                         # nothing more
    return seen                                                              # for the assertions


def test_the_panes_session_brings_no_pop(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, pane_session)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a pop for the session the person is looking at (its event draws no line), counted from the events.
    assert seen["pane"] == [] and seen["drawn"] == [SECOND]
    assert seen["other"] == [RUNNING] and seen["after"] == [RUNNING]


async def setting_off(person, _app) -> dict:
    """The gesture; the setting `sound` off: a line; on again: a line."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await gesture(person)                                                    # the person's press
    seen["off"] = await command(page, "setting", {"name": "sound", "value": "off"})  # the person's setting
    await until(page, "window.__ade.state().settings.values.sound === 'off'")  # pushed
    await moved(page, FIRST, "needs")                                        # «needs approval»
    seen["drawn"] = [line["key"] for line in await lines_until(page, [FIRST])]  # its line, the control
    await settle(1.0)                                                        # a poll more
    seen["silent"] = await pops(page)                                        # no pop
    seen["on"] = await command(page, "setting", {"name": "sound", "value": "on"})  # on again
    await until(page, "window.__ade.state().settings.values.sound === 'on'")  # pushed
    await moved(page, SECOND, "needs")                                       # another
    await lines_with(page, [SECOND])                                         # its line
    seen["heard"] = await pops_until(page, 1)                                # its pop
    return seen                                                              # for the assertions


def test_with_the_setting_off_a_line_and_no_pop(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, setting_off)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["off"]["ok"] and seen["on"]["ok"] and seen["drawn"] == [FIRST]  # set; the line drawn all the same
    # Catches: the setting not read (a tap the person turned off), or the line itself dropped with the sound.
    assert seen["silent"] == [] and seen["heard"] == [RUNNING]


async def behind(person, _app) -> dict:
    """The gesture; in front a pop; hidden, then behind: a bubble and a pop each."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # in front, granted
    await gesture(person)                                                    # the person's press
    await moved(page, FIRST, "needs")                                        # in front
    await lines_until(page, [FIRST])                                         # its line
    seen["front"] = await pops_until(page, 1)                                # the control: a pop
    await settle(1.0)                                                        # past its length
    await page.eval("window.__note.set(true, false)")                        # hidden
    await moved(page, SECOND, "needs")                                       # while hidden
    seen["hidden_made"] = len(await until(page, f"(m => m.length === 1 && m)({MADE})"))  # a bubble
    seen["hidden"] = await pops_until(page, 2)                               # and its pop
    await settle(1.0)                                                        # a poll more, past its length
    await page.eval("window.__note.set(false, false)")                       # shown, another window in front
    await moved(page, THIRD, "needs")                                        # while behind
    seen["behind_made"] = len(await until(page, f"(m => m.length === 2 && m)({MADE})"))  # a bubble
    seen["behind"] = await pops_until(page, 3)                               # and its pop
    await settle(1.0)                                                        # a poll more
    seen["after"] = await pops(page)                                         # nothing more
    return seen                                                              # for the assertions


def test_hidden_or_behind_a_bubble_and_one_pop(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, behind)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["front"] == [RUNNING]                                        # the control: in front, a pop
    # Catches: a bubble with no tap (the person's second monitor: the notice seen, never heard), or a tap per bubble.
    assert (seen["hidden_made"], seen["behind_made"]) == (1, 2)
    assert seen["hidden"] == [RUNNING, RUNNING] and seen["behind"] == seen["after"] == [RUNNING, RUNNING, RUNNING]


async def chorded(person, _app) -> dict:
    """Three events in one push; three again with a «needs you»; then two pushes 0.2 s apart."""
    page, seen = person.page, {}                                             # the page; what was found
    await chord_ready(person, chord.CALM)                                    # the calm row in the pane
    await list_folded(page)                                                  # folded: one line there too
    await gesture(person)                                                    # the person's press
    await moved(page, chord.A, "finished")                                   # A, B and C: «your turn» in one read
    await until(page, f"{ONE_OF}({json.dumps([chord.A, chord.B, chord.C])})")  # one line, of one of them
    seen["one_line"] = max(len(now) for _t, now in await frames(page))       # never more than one drawn
    seen["first"] = await pops_until(page, 1)                                # one pop
    await settle(1.0)                                                        # past its length
    await words(page, chord.A, "working")                                    # A, B and C working: no event
    await moved(page, chord.D, "needs")                                      # D needs you, A and B «your turn»
    await until(page, f"{ONE_OF}({json.dumps([chord.D, chord.A, chord.B])})")  # one line, of one of them
    seen["second"] = await pops_until(page, 2)                               # one pop more
    await settle(1.0)                                                        # past its length
    start = len(await frames(page))                                          # the frames seen so far
    await restart(page, chord.C)                                             # C «your turn»: a push
    await asyncio.sleep(0.2)                                                 # then, inside the pop's length,
    await restart(page, chord.E)                                             # E «your turn»: another push
    await lines_with(page, [chord.E])                                        # E's line, in C's place
    seen["four"] = await pops_until(page, 4)                                 # two asks more
    seen["apart"] = any(k == chord.C for _t, now in (await frames(page))[start:] for _n, k in now)  # C's drawn first
    return seen                                                              # for the assertions


def test_lines_of_one_push_bring_one_pop_and_a_second_inside_its_length_is_skipped(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, ("notice_chord",), chorded)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: one pop per event (three taps at once for one read of the list), or lines stacked again.
    assert seen["one_line"] == 1 and seen["first"] == [RUNNING]
    # Catches: a second tap because one of the lines that come together needs you.
    assert seen["second"] == [RUNNING, RUNNING]
    # Catches: a second pop played over the first (heard as a double tap), or one queued after it.
    assert seen["apart"] is True
    assert seen["four"] == [RUNNING, RUNNING, RUNNING, {"state": "skipped"}]
