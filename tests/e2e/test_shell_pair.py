"""The drawer's two shells, its «+» and «✕», and its grip, on the fake app with the scene `shell_pair` in headless
Chrome at 1440×900. Each shell's stand-in is the fake composition's `cat -v` in raw mode: what reaches it comes back
as text in its own widget. No session and no shell of the person is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_shell_pair.py [--shots DIR]
"""
import asyncio                                                               # the two-press time, waited out
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import DRAWN, IN_TERM, PASTE, RUNNING, TOGGLE, attached, toggled  # the drawer's helpers
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE, TWO = "00000002", "00000003"                                            # two running rows of the default fixture
WAIT_S = 5.0                                                                 # `js/twice.WAIT_MS`: the two-press time
SLOTS = "(window.__ade.state().shell.slots || [])"                           # the places drawn, left to right
FOCUS = ("(e => e ? (e.id === 'shell-term' ? 0 : 1) : null)(document.activeElement && "
         "document.activeElement.closest('#shell .shell-box'))")              # the place whose widget has the keys
BOXES = ("[...document.querySelectorAll('#shell .shell-box')].map((e) => (r => e.hidden ? null : "
         "[Math.round(r.left), Math.round(r.width)])(e.getBoundingClientRect()))")  # each place's box, as drawn
PANES = "Math.round(document.querySelector('#shell .shell-panes').getBoundingClientRect().width)"  # the row's width
PLUS = "#shell .shell-plus"                                                  # the «+»
ARMED = "(e => !e.hidden && e.innerText)(document.querySelector('#shell .shell-cell[data-slot=\"{}\"] .shell-armed'))"
PROBE = ("(v => {{ const p = document.createElement('span'); p.style.color = `var(${{v}})`; document.body.append(p); "
         "const c = getComputedStyle(p).color; p.remove(); return c; }})({!r})")  # a role's colour, as computed
GRIP = ("(g => g && (r => ({w: Math.round(r.width), h: Math.round(r.height), bg: getComputedStyle(g).backgroundColor, "
        "mid: Math.round(r.left + r.width / 2 - (b => b.left + b.width / 2)(document.getElementById('shell')"
        ".getBoundingClientRect()))}))(g.getBoundingClientRect()))"
        "(document.querySelector('#handle-shell .shell-grip'))")         # the grip: its size, colour, offset
EDGE = "getComputedStyle(document.getElementById('shell')).borderTopColor"   # the drawer's top line, as drawn


def end(slot: int) -> str:
    """The selector of a place's «✕»."""
    return f'#shell .shell-cell[data-slot="{slot}"] .shell-end'              # in its cell


def has_in(slot: int, text: str) -> str:
    """A script: the place's screen holds `text`, and returns it."""
    return f"(s => s.includes({json.dumps(text)}) && s)(window.__ade.shellSlotScreen({slot}))"  # truthy when seen


async def click(person, selector: str) -> None:
    """A real press and release in the middle of the element `selector`."""
    box = await until(person.page, f"(e => e && !e.hidden && (r => r.width > 0 && [r.left + r.width / 2, r.top + "
                                   f"r.height / 2])(e.getBoundingClientRect()))(document.querySelector({selector!r}))")
    await (await person.front()).mouse(box[0], box[1])                       # pointer pressed and released


async def two(person) -> None:
    """The row attached, its first shell shown and typed into, the «+», the second drawn with the keys, typed into."""
    page = person.page                                                       # page 1
    await attached(person, ONE)                                              # the session, its terminal live
    await toggled(person, True)                                              # the drawer, the focus in the first
    await person.type("left")                                                # into the first
    await until(page, has_in(0, "left"))                                     # echoed there
    await click(person, PLUS)                                                # the «+»
    await until(page, f"{SLOTS}.length === 2 && {FOCUS} === 1", 15)          # the second drawn, the keys in it
    await person.type("right")                                               # into the second
    await until(page, has_in(1, "right"))                                    # echoed there


async def hide_show_checks(person, app) -> dict:
    """Two shells; the focus put in the first; hidden and shown; another session; back."""
    page, seen = person.page, {}                                             # page 1; what was found
    await two(person)                                                        # two shells, typed into
    seen["apart"] = [await page.eval(f"window.__ade.shellSlotScreen({s})") for s in (0, 1)]  # each its own text
    seen["boxes"], seen["panes"] = await page.eval(BOXES), await page.eval(PANES)  # side by side
    await click(person, "#shell-term")                                       # a press in the first widget
    seen["focus"] = await until(page, f"{FOCUS} === 0 && window.__ade.state().shell.focus === 0 && 'first'")
    await person.shot("shell-pair-two")
    await toggled(person, False)                                             # hidden: the keys to the session
    await page.eval(TOGGLE)                                                  # shown again
    seen["again"] = await until(page, f"{DRAWN} && {FOCUS} === 0 && {has_in(0, 'left')} && {has_in(1, 'right')} "
                                      f"&& {SLOTS}.join()", 15)              # the same two, the keys where they were
    seen["boxes_again"] = await page.eval(BOXES)                             # the same places
    await click_row(person, TWO)                                             # another session
    seen["other"] = await until(page, f"window.__ade.state().view.selected === {TWO!r} && !({DRAWN}) && 'none'")  # none
    seen["other_slots"] = await page.eval(SLOTS)                             # none
    await click_row(person, ONE)                                             # back
    seen["back"] = await until(page, f"{has_in(0, 'left')} && {has_in(1, 'right')} && {SLOTS}.join()", 15)
    return seen


def test_hide_and_show_keep_both_shells_their_places_and_the_focus(tmp_path, request):
    """Two shells side by side, each with its own text; hidden and shown, the same two in the same places with the
    keys where they were; another session shows its own (none); back, the two again."""
    seen = run_pair(tmp_path, request, ("shell_pair",), hide_show_checks)    # one run
    # catches one widget's text in the other (a byte typed in one reaching the other's shell)
    assert "left" in seen["apart"][0] and "right" not in seen["apart"][0] and "right" in seen["apart"][1]
    (l0, w0), (l1, w1) = seen["boxes"]                                       # the two places as drawn
    assert l0 < l1 and abs(w0 - w1) <= 2 and abs((w0 + w1 + 1) - seen["panes"]) <= 2  # catches a pair not side by side
    assert seen["focus"] == "first"                                          # catches a press that moves no keys
    # catches a hide that ends a shell or a show that swaps the places or loses the focus
    assert seen["again"] == "0,1" and seen["boxes_again"] == seen["boxes"]
    assert seen["other"] == "none" and seen["other_slots"] == []             # its own (never picked): no drawer
    assert seen["back"] == "0,1"                                             # catches the pair lost by a selection


async def close_checks(person, app) -> dict:
    """The «✕» of the second pressed once, then twice; the first's armed and left to expire, armed again, ended."""
    page, seen = person.page, {}                                             # page 1; what was found
    await two(person)                                                        # two shells
    await click(person, end(1))                                              # the second's «✕», once
    seen["armed"] = await until(page, ARMED.format(1))                       # the control says so
    await asyncio.sleep(0.5)                                                 # an end would have come
    seen["armed_slots"] = await page.eval(f"{SLOTS}.join()")                 # nothing ended
    await person.shot("shell-pair-armed")
    await click(person, end(1))                                              # twice, within the time
    seen["one"] = await until(page, f"{SLOTS}.join() === '0' && 'one'", 10)  # that shell ended
    seen["width"] = await until(page, f"(b => b[0] && Math.abs(b[0][1] - {PANES}) <= 1 && b[0][1])({BOXES})")
    seen["focus"] = await until(page, f"{FOCUS} === 0 && 'first'")           # the keys in the other
    await click(person, end(0))                                              # the first's «✕», once
    await until(page, ARMED.format(0))                                       # armed
    await asyncio.sleep(WAIT_S + 0.5)                                        # the time runs out
    seen["expired"] = await page.eval(f"!{ARMED.format(0)}")                 # disarmed
    await click(person, end(0))                                              # a press after the time
    seen["rearmed"] = await until(page, ARMED.format(0))                     # arms again
    seen["rearmed_slots"] = await page.eval(f"{SLOTS}.join()")               # nothing ended
    await click(person, end(0))                                              # its second press
    seen["closed"] = await until(page, f"!({DRAWN}) && !{RUNNING} && {IN_TERM} && 'closed'", 10)
    return seen


def test_a_close_pressed_twice_ends_its_shell_and_the_other_takes_the_width(tmp_path, request):
    """«✕» once: nothing ends, its words say so; twice within the time: that shell ends and the other takes the width
    and the keys; a second press after the time arms again; the last one ended closes the drawer."""
    seen = run_pair(tmp_path, request, ("shell_pair",), close_checks)        # one run
    # catches a «✕» that ends at its first press, or arms without saying so
    assert seen["armed"] == "again to end this shell · esc cancel" and seen["armed_slots"] == "0,1"
    assert seen["one"] == "one" and seen["width"] > 0                        # catches a half left empty
    assert seen["focus"] == "first"                                          # catches the keys lost with the shell
    # catches a second press counted after the time (an end the person did not confirm)
    assert seen["expired"] is True and seen["rearmed"] == "again to end this shell · esc cancel"
    assert seen["rearmed_slots"] == "0"
    assert seen["closed"] == "closed"                                        # catches a drawer left open on no shell


async def grip_checks(person, app) -> dict:
    """The grip drawn; the edge and the grip under the pointer, then away; the edge dragged."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the session
    await toggled(person, True)                                              # the drawer
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'terminal'})), 1)")  # the keys
    await until(page, IN_TERM)                                               # back in the session: its line at rest
    await asyncio.sleep(0.3)                                                 # the 120 ms colour change ended
    seen["roles"] = {v: await page.eval(PROBE.format(v)) for v in ("--dim", "--accent", "--line")}  # as computed
    seen["grip"] = await page.eval(GRIP)                                     # drawn at rest
    seen["edge"] = await page.eval(EDGE)                                     # the line at rest
    x, y = await page.eval("(r => [r.left + r.width / 3, r.top + r.height / 2])"
                           "(document.getElementById('handle-shell').getBoundingClientRect())")  # over the band
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # the pointer over the edge
    seen["hover"] = await until(page, f"(g => g.bg === {seen['roles']['--accent']!r} && [g.bg, {EDGE}])({GRIP})")
    await person.shot("shell-pair-grip-hover")
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y + 120})  # away, into the widget
    seen["away"] = await until(page, f"(g => g.bg === {seen['roles']['--dim']!r} && [g.bg, {EDGE}])({GRIP})")
    before = await page.eval("window.__ade.state().view.widths.shell")      # the height kept so far
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # over the edge
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left",
                                                 "buttons": 1, "clickCount": 1})  # pressed
    for step in range(1, 6):                                                 # dragged up in five moves
        await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y - 16 * step,
                                                     "button": "left", "buttons": 1})  # held
    await asyncio.sleep(0.3)                                                 # the 120 ms colour change ended
    seen["dragging"] = await page.eval(f"[{GRIP}.bg, {EDGE}]")               # while it drags
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y - 80, "button": "left",
                                                 "buttons": 0, "clickCount": 1})  # released
    seen["kept"] = await until(page, f"(h => typeof h === 'number' && h !== {json.dumps(before)} && h)"
                                     "(window.__ade.state().view.widths.shell)")  # sent with `widths`
    return seen


def test_the_grip_is_drawn_lights_with_the_edge_and_the_drag_still_sends_the_height(tmp_path, request):
    """A short bar at the middle of the drawer's top edge in `dim`; over the edge, or dragging it, the edge's line and
    the grip take the accent (the quiet look); the drag still sends the height with `widths`."""
    seen = run_pair(tmp_path, request, ("shell_pair",), grip_checks)         # one run
    roles, grip = seen["roles"], seen["grip"]                                # the roles; the grip at rest
    # catches an edge that draws nothing to grab (no grip at all, the line the bar handle's)
    assert grip is not None and (grip["w"], grip["h"]) == (24, 3) and abs(grip["mid"]) <= 1  # at the middle
    assert grip["bg"] == roles["--dim"]                                      # in `dim` at rest
    assert seen["edge"] == roles["--line"]                                   # the line at rest, as before
    # catches an edge that does not answer the pointer (no hover rule on any handle)
    assert seen["hover"] == [roles["--accent"], roles["--accent"]] and seen["away"] == [roles["--dim"], roles["--line"]]
    assert seen["dragging"] == [roles["--accent"], roles["--accent"]]        # lit while it drags
    assert isinstance(seen["kept"], int) and seen["kept"] > 0                # catches the drag no longer sent


async def paste_checks(person, app) -> dict:
    """A paste with an escape in each of the two shells."""
    page, seen = person.page, {}                                             # page 1; what was found
    await two(person)                                                        # two shells, the keys in the second
    await page.eval(f"{PASTE.replace('#shell textarea', '#shell .shell-box:not(#shell-term) textarea')}"
                    "('c\\x1b[201~d')")                                     # into the second widget
    seen["second"] = await until(page, has_in(1, "c[201~d"))                 # what reached its stand-in
    await click(person, "#shell-term")                                       # the first widget, owned again
    await until(page, f"{FOCUS} === 0")                                      # the keys there
    await page.eval(f"{PASTE}('a\\x1b[201~b')")                              # into the first widget
    seen["first"] = await until(page, has_in(0, "a[201~b"))                  # what reached its stand-in
    seen["second_after"] = await page.eval("window.__ade.shellSlotScreen(1)")  # the second untouched
    return seen


def test_a_paste_into_either_shell_loses_its_unsafe_control_bytes(tmp_path, request):
    """Each widget's paste goes through its own cleaning: ESC never reaches either shell, and a paste in one never
    reaches the other."""
    seen = run_pair(tmp_path, request, ("shell_pair",), paste_checks)        # one run
    # catches ESC kept in a paste of the second widget (a bracket ended early, the rest run at its prompt)
    assert "c[201~d" in seen["second"] and "^[" not in seen["second"]
    assert "a[201~b" in seen["first"] and "^[" not in seen["first"]          # the same for the first
    assert "a[201~b" not in seen["second_after"]                             # catches a paste typed into both
