"""The notice at the top of the window («the notification in the app … at the top with the app minimal design: name
of the session, ready/waiting»), in headless Chrome on the fake app with the scene `notice_stack`, the stand-in of
`test_notify_page` installed first (no desktop notification is ever made), the calm row attached in the pane.

Checked, each in a run of its own: in front, another session's event draws one line centred on the window, its dot as
the list draws it, its name as the list shows it, «needs you» or «ready»; the pane's session draws no line while
another's does, and a line goes when its row is pressed in the list; hidden or behind, a bubble and no line; with
`notify` off no event and no line, with `all` again the next draws; a reload with events in the state draws no line.
Each «no line» is read in the same run as a drawn line, its control. Nothing moves: the centre's boxes and the
terminal's size are the same before, with three events and after; one line in every layout, the newest, in the top
bar's row (4 px from the top, 28 px high) over neither the tabs nor the terminal nor the session alone's way back; in a
narrow window with a long name the line lies inside the window and leaves the help control, the session alone control
and the bar's controls to their presses; a press beside a line is the page's under it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_notice_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import (BOXES, LINES, PANEL, SCENE, WATCH, attach, boxes, frames, hit, life, lines,  # the
                                   lines_until, middle, moved, ready, row, selected, words)  # notice's shared parts
from tests.e2e.margin_page import list_folded                                # the list folded: lines stack there
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.peek_page import CENTRE                                       # the centre's boxes
from tests.e2e.test_notify_page import MADE, install_wait                    # the bubbles made; back after a reload
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.notice_stack import FIRST, FOURTH, SECOND, THIRD, TURN  # the moving rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e


async def named(person, _app) -> dict:
    """A «needs you» of another session, then a «finished»: the lines and the list's rows."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await moved(page, FIRST, "needs")                                        # «needs approval»
    seen["one"] = await lines_until(page, [FIRST])                           # its line
    seen["width"] = await page.eval("window.innerWidth")                     # the window
    seen["first_row"] = await row(page, FIRST)                               # as the list draws it
    await list_folded(page)                                                  # folded: one line there too
    await moved(page, TURN, "finished")                                      # «your turn»
    seen["two"] = await lines_until(page, [TURN])                            # its line, in the older one's place
    seen["turn_row"] = await row(page, TURN)                                 # as the list draws it now
    await person.shot("notice-01-two-lines")
    return seen                                                              # for the assertions


def test_another_sessions_event_is_named_in_one_line_centred_at_the_top(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, named)                         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    one, (ready_line,) = seen["one"][0], seen["two"]                         # the lines as drawn
    # Catches: a line set off the window's middle (under the bar's side, say), or one with a box drawn around words
    # that are not the row's.
    assert abs(one["box"][0] + one["box"][2] / 2 - seen["width"] / 2) <= 1, one["box"]
    assert (one["n"], one["dot_cls"], one["dot"], one["name"], one["words"], one["words_cls"]) == (
        3, "dot orange", "●", "made-up first", "needs you", "orange")  # as on its row
    assert one["name"] == seen["first_row"]["name"] and one["dot_cls"] == seen["first_row"]["dot_cls"]
    # Catches: a dot made from the event's kind instead of the row (the ended turn's dot is the list's own: the ready
    # one, its turn ended while another row was in the pane), or «finished» written where the line says «ready».
    assert (ready_line["key"], ready_line["dot_cls"], ready_line["dot"], ready_line["name"], ready_line["words"]) == (
        TURN, "dot ready", "●", "made-up turn", "ready")
    assert (ready_line["dot_cls"], ready_line["dot"]) == (seen["turn_row"]["dot_cls"], seen["turn_row"]["dot"])
    assert len(seen["two"]) == 1                                             # the older line gone: one at a time


async def pane_session(person, _app) -> dict:
    """A moving row in the pane: its event and another's in the same run; then the other's row pressed in the list."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane first
    await attach(page, FIRST)                                                # a moving row selected into the pane
    await moved(page, FIRST, "needs")                                        # the pane's session needs you
    await moved(page, SECOND, "needs")                                       # another needs you
    seen["drawn"] = await lines_until(page, [SECOND])                        # the other's line alone
    await settle(1.0)                                                        # a poll more
    seen["still"] = [line["key"] for line in await lines(page)]              # the pane's never came
    seen["selected_then"] = await page.eval("window.__ade.state().view.selected")  # still the moving row
    await click_row(person, SECOND)                                          # its row pressed in the list
    seen["selected"] = await selected(page, SECOND)                          # the pane's session now
    seen["after"] = await lines_until(page, [])                              # its line gone
    seen["life"] = life(await frames(page), SECOND)                          # drawn and gone, stamped in the page
    return seen                                                              # for the assertions


def test_the_panes_session_draws_no_line_and_a_line_goes_when_its_row_is_pressed(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, pane_session)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line naming the session the person is looking at (the pane's), or no line for another's event.
    assert [line["key"] for line in seen["drawn"]] == [SECOND] and seen["still"] == [SECOND]
    assert seen["selected_then"] == FIRST
    # Catches: a line left standing for the session the person just opened from the list (it is the pane's now).
    (drawn, gone), = seen["life"]                                            # the one line of SECOND
    assert seen["selected"] == SECOND and seen["after"] == "none" and gone is not None and gone - drawn < 5800, seen["life"]


async def behind(person, _app) -> dict:
    """A line in front, its control; then hidden, then visible but not in front: a bubble each and no line."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # in front, granted
    await moved(page, FIRST, "needs")                                        # in front
    seen["front"] = await lines_until(page, [FIRST])                         # the control: a line drawn
    await page.eval("window.__note.set(true, false)")                        # hidden
    await moved(page, SECOND, "needs")                                       # while hidden
    seen["hidden_made"] = await until(page, f"(m => m.length === 1 && m)({MADE})")  # a bubble
    await settle(1.0)                                                        # a poll more
    seen["hidden_lines"] = [line["key"] for line in await lines(page)]       # no line of it
    await page.eval("window.__note.set(false, false)")                       # shown, but another window in front
    await moved(page, THIRD, "needs")                                        # while behind
    seen["behind_made"] = await until(page, f"(m => m.length === 2 && m)({MADE})")  # a bubble
    await settle(1.0)                                                        # a poll more
    seen["behind_lines"] = [line["key"] for line in await lines(page)]       # no line of it
    await page.eval("window.__note.set(false, true)")                        # in front again
    await words(page, FIRST, "working")                                      # a push in front, no event
    await settle(1.0)                                                        # drawn
    seen["front_again"] = [line["key"] for line in await lines(page)]        # nothing old drawn
    return seen                                                              # for the assertions


def test_hidden_or_behind_a_bubble_and_no_line(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, behind)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert [line["key"] for line in seen["front"]] == [FIRST]                # the control: in front, a line
    # Catches: a line drawn while nobody looks at the window (the bubble is the notice then), or an event shown in
    # both ways, or one shown late once the window comes back in front.
    assert [m["title"] for m in seen["hidden_made"]] == ["made-up second needs you"]
    assert [m["title"] for m in seen["behind_made"]][1:] == ["made-up third needs you"]
    assert SECOND not in seen["hidden_lines"] and THIRD not in seen["behind_lines"]
    assert SECOND not in seen["front_again"] and THIRD not in seen["front_again"]


async def switched_off(person, _app) -> dict:
    """`notify` off: a row turns orange, no event, no line; `all` again: the next draws."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # in front
    assert (await command(page, "setting", {"name": "notify", "value": "off"}))["ok"]  # the person's setting
    await until(page, "window.__ade.state().settings.values.notify === 'off'")  # as pushed
    seen["events_before"] = await page.eval("window.__ade.state().events.length")  # none yet
    await words(page, FIRST, "needs approval")                               # orange, the setting off
    await settle(1.5)                                                        # a poll more
    seen["events_off"] = await page.eval("window.__ade.state().events.length")  # still none
    seen["lines_off"] = [line["key"] for line in await lines(page)]          # no line
    assert (await command(page, "setting", {"name": "notify", "value": "all"}))["ok"]  # back to all
    await until(page, "window.__ade.state().settings.values.notify === 'all'")  # as pushed
    await moved(page, SECOND, "needs")                                       # the next one
    seen["on"] = await lines_until(page, [SECOND])                           # the control: drawn
    return seen                                                              # for the assertions


def test_notify_off_draws_no_line_and_all_draws_again(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, switched_off)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line drawn while the person switched notifications off (the setting governs both).
    assert (seen["events_before"], seen["events_off"], seen["lines_off"]) == (0, 0, [])
    # Catches: a notice that stays off once the setting is back.
    assert [line["key"] for line in seen["on"]] == [SECOND]


async def reloaded(person, _app) -> dict:
    """A line drawn, then a reload with that event in the state, a push after: no line."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # in front
    await moved(page, FIRST, "needs")                                        # an event
    seen["before"] = await lines_until(page, [FIRST])                        # the control: drawn
    await page.send("Page.reload")                                           # a reload
    await install_wait(person)                                               # back, the stand-in fresh
    await page.eval(WATCH)                                                   # the watcher again
    seen["events"] = await page.eval("window.__ade.state().events.map((e) => e.key)")  # still carried
    await words(page, FIRST, "working")                                      # a push, no new event
    await settle(2.0)                                                        # two polls
    seen["after"] = [line["key"] for line in await lines(page)]              # none drawn
    seen["drawn_ever"] = await frames(page)                                  # nothing since the reload
    return seen                                                              # for the assertions


def test_a_reload_with_events_in_the_state_draws_no_line(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, reloaded)                      # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert [line["key"] for line in seen["before"]] == [FIRST]               # the control: drawn before
    # Catches: a page that takes the events already in the state at its load as new and names them again.
    assert seen["events"] == [FIRST] and seen["after"] == []
    assert all(now == [] for _t, now in seen["drawn_ever"]), seen["drawn_ever"]


async def unmoved(person, _app) -> dict:
    """Three events in the session alone, one line; then gone; one folded (no wing, a panel open); one alone."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the manager, the calm row in the pane
    await list_folded(page)                                                  # folded (the session alone): one line
    await until(page, f"(c => {{ const now = JSON.stringify(c), w = window.__was; if (!w || w[0] !== now) "
                      f"{{ window.__was = [now, performance.now()]; return false; }} return performance.now() - w[1] > 800; }})"
                      f"({CENTRE})", 10.0)                                   # refitted to the fold: unchanged for 0.8 s
    seen["before"] = await page.eval(CENTRE)                                 # the centre and the terminal's size
    for key in (FIRST, SECOND, THIRD):                                       # three
        await moved(page, key, "needs")                                      # «needs approval»
    seen["open_lines"] = await lines_until(page, [THIRD])                    # drawn: the newest only
    seen["with"] = await page.eval(CENTRE)                                   # with them
    seen["open"] = await boxes(page)                                         # the line over the session
    await lines_until(page, [], 15.0)                                        # gone
    seen["after"] = await page.eval(CENTRE)                                  # after them
    await command(page, "wing", {"wing": "bar", "shown": False})             # no bar
    await command(page, "wing", {"wing": "menu", "shown": False})            # no key menu's wing
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # a panel: the manager
    await until(page, f"(b => b.folded && !b.alone && b.tabs && b)({BOXES})")  # folded, the line there
    await until(page, f"({PANEL}) === 'help'")                              # the panel open
    await moved(page, FOURTH, "needs")                                       # a line, folded
    seen["folded_lines"] = await lines_until(page, [FOURTH])                 # drawn
    seen["folded"] = await boxes(page)                                       # the line over the session, folded
    await person.key("Escape")                                               # the panel closed: the session alone
    await until(page, f"(b => b.alone && b)({BOXES})")                    # alone
    await moved(page, TURN, "finished")                                      # a line, alone
    await until(page, f"(l => l.length && l[0].key === {json.dumps(TURN)})({LINES})")  # on top
    seen["alone_lines"] = await lines(page)                                  # drawn
    seen["alone"] = await boxes(page)                                        # the bar's way back
    await person.shot("notice-04-session-alone")
    return seen                                                              # for the assertions


def test_nothing_moves_and_the_lines_stand_under_the_line_over_the_session(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, unmoved)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line in the flow that pushes the pane or resizes the terminal (each would resize the session's pty).
    assert seen["before"] == seen["with"] == seen["after"]
    # Catches: a line stacked over the terminal or the tabs (it would cover the Diff tab and take its press).
    for case in ("open_lines", "folded_lines", "alone_lines"):               # alone, folded, alone again
        assert len(seen[case]) == 1 and seen[case][0]["box"][1] == 4 and seen[case][0]["box"][3] == 28, (case, seen[case])
    tabs = seen["folded"]["tabs"]                                            # folded: the line over the session
    assert seen["folded_lines"][0]["box"][1] + 28 <= tabs[1], ("folded", tabs)  # above the tabs, in the bar's row
    assert seen["folded"]["folded"] is True and seen["folded"]["alone"] is False
    # Catches: a line over the session alone's way back (a press there would open a session instead).
    back, line = seen["alone"]["bar_back"], seen["alone_lines"][0]["box"]    # the way back; the line
    assert seen["alone"]["alone"] is True and (line[0] + line[2] <= back[0] or back[0] + back[2] <= line[0]), (line, back)


async def narrow(person, _app) -> dict:
    """At 800x600 a line of the sixty-character name, in the manager and in the session alone; then narrower."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the manager
    await page.viewport(800, 600)                                            # a narrow window
    await settle(0.5)                                                        # laid out again
    await moved(page, FOURTH, "needs")                                       # the long name
    seen["manager_line"] = (await lines_until(page, [FOURTH]))[0]            # drawn
    seen["manager"] = b = await boxes(page)                                  # the controls
    seen["hit_help"], seen["hit_fold"] = await hit(page, *middle(b["help"])), await hit(page, *middle(b["fold"]))
    await command(page, "fold")                                              # the session alone
    await until(page, f"(b => b.alone && b)({BOXES})")                    # alone
    await words(page, FOURTH, "working")                                     # and back to
    await moved(page, FOURTH, "needs")                                       # «needs approval»: a line, alone
    seen["alone_line"] = (await lines_until(page, [FOURTH]))[0]              # drawn
    seen["alone"] = b = await boxes(page)                                    # the bar's controls, at rest
    seen["hit_bar_help"] = await hit(page, *middle(b["bar_help"]))           # what a press there finds
    seen["hit_bar_back"] = await hit(page, *middle(b["bar_back"]))
    await page.viewport(520, 600)                                            # narrower than a column and its margins
    await settle(0.3)                                                        # laid out again
    seen["thin_line"] = (await lines(page))[0]                               # the same line
    return seen                                                              # for the assertions


def test_a_narrow_window_keeps_the_line_inside_and_the_controls_free(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, narrow)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line wider than the window, or one lying over the help control, the session alone control or the
    # bar's controls (a press there would open a session instead).
    for where, width, height in (("manager_line", 800, 600), ("alone_line", 800, 600), ("thin_line", 520, 600)):
        left, top, w, h = seen[where]["box"]                                 # as drawn
        assert left >= 0 and top >= 0 and left + w <= width and top + h <= height, (where, seen[where]["box"])
    assert seen["hit_help"]["help"] is True and seen["hit_fold"]["fold"] is True
    assert seen["hit_bar_help"]["bar_help"] is True and seen["hit_bar_back"]["bar_back"] is True
    # Catches: a line that keeps its column's width in a window narrower than it, the name not cut.
    assert seen["thin_line"]["box"][2] <= 520 - 2 * 20 and seen["thin_line"]["cut"] is True, seen["thin_line"]


async def beside(person, _app) -> dict:
    """A line drawn; what a press finds 8 px left and right of it, and on it."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the manager
    await moved(page, FIRST, "needs")                                        # a line
    box = (await lines_until(page, [FIRST]))[0]["box"]                       # drawn
    x, y = middle(box)                                                       # its middle
    seen["left"], seen["right"] = await hit(page, box[0] - 8, y), await hit(page, box[0] + box[2] + 8, y)
    seen["on"] = await hit(page, x, y)                                       # the control: the line itself
    await person.shot("notice-00-one-line")
    return seen                                                              # for the assertions


def test_the_layer_lets_presses_beside_a_line_through(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, beside)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["on"]["notice"] is True                                      # the control: the line takes its press
    # Catches: a layer across the window's top that swallows the presses meant for the terminal under it.
    assert (seen["left"]["notice"], seen["left"]["term"]) == (False, False), seen["left"]  # the margin, not the line
    assert (seen["right"]["notice"], seen["right"]["term"]) == (False, False), seen["right"]
