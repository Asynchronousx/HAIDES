"""What happens around a session row while the person holds it (`test_row_drag.py` is the gesture itself): the browser's
own pointer events in headless Chrome, on the scenes `agents_row` and `hide_all` (the agent view's row above six made-up
rooms).

- A push changes words in place and moves no row; what came or went shows at the drop, and the row stands beside the
  neighbour it was dropped on.
- The held session goes: the hold ends, nothing is sent, the list is as pushed. The neighbour goes: the next one is
  named. The filter opens or the section folds: the row goes back.
- A list longer than its room: near an edge it scrolls, the row under the pointer; it lands at the very end,
  and does not jump. The wheel scrolls under a held row.
- With a word in the filter, two rows drawn one under the other may have others between: nothing lifts, nor when every
  row holds the word (the next read of the list may take one away).
- Two windows show one order, and a row held in one is not moved by the other.
- Less motion: the rows stand where they go at once. The selected row steps aside as any other.
- A refused move is said and the row goes back; an answer that never comes holds the list three seconds at most. A
  second drag begun before the first one's answer opens nothing, and lifts its row once the list is drawn.
- On the scene `bring`: a row known by its process only is not lifted and its arrows lead nowhere, though another may be
  put beside it; a finger drawn over the list lifts nothing.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_drag_while.py [--shots DIR]
"""
import asyncio                                                               # the pace of a scroll
import json                                                                  # keys written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app and Chrome
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import KEYS, PINNED, REST, Hand, at_rest, middle, seen, sent, watch  # the hand, the list
from tests.e2e.test_edit_mode import PENCIL                                  # the edit mode's control
from tests.e2e.test_row_drag import ORDER, SCENES, carry, drop, ready        # a row carried over a place, let go
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.bring import BUSY, PID_ONLY                          # a row known by its process only
from tests.fakes.scenes.hide_all import ATTIC, CELLAR, KITCHEN, NEWCOMER, PORCH, ROOF, SHED  # the rooms

pytestmark = pytest.mark.browser                                             # collected only with --e2e
NAMES = """Object.fromEntries([...document.querySelectorAll('#sessions .row[data-key]')].map((r) =>
  [r.dataset.key, r.querySelector('.name').textContent]))"""                 # each row's name as drawn
SAID = "document.querySelector('#keymenu .said').textContent"                # the message line
LIST = """(b => { const r = b.getBoundingClientRect(); return {top: r.top, bottom: r.bottom, left: r.left,
  scroll: b.scrollTop, end: b.scrollHeight - b.clientHeight}; })(document.querySelector('#sessions .list-body'))"""
DRAWN = "document.querySelectorAll('#sessions .row:not([data-key=\"agents\"])').length"  # the session rows in the page
FRAME = "new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(() => ok(true))))"  # two frames drawn
IDLE = """(k => [...document.querySelectorAll(`#sessions .row[data-key="${k}"] .row-move`)].map((a) =>
  a.classList.contains('idle')))(%s)"""                                      # a row's two arrows that lead nowhere
ANSWER = """((how) => { const real = window.fetch; window.fetch = (...a) => { const b = JSON.parse(a[1].body);
  if (b.name !== 'move') return real(...a); window.fetch = real; if (how === 'never') return new Promise(() => {});
  if (how === 'late') return new Promise((ok) => setTimeout(ok, 1200)).then(() => real(...a));
  return Promise.resolve(Response.json({ok: false, error: 'move: made-up refusal'})); }; return true; })(%s)"""


async def pushes(person, app) -> dict:
    """A new name, a new session and a pin while a row is held; then its neighbour, and itself, gone."""
    page, hand = await ready(person)
    out, held = {}, await carry(hand, CELLAR, 4)                             # two places down
    await command(page, "rename", {"session": ATTIC, "label": "made-up new name"})  # words
    await command(page, "restart", {"session": SHED})                        # one more session at the next read
    await until(page, f"{KEYS}[0] === {NEWCOMER!r}"); await settle(0.4)      # pushed
    now = await seen(page); out["held"] = [now["order"], now["boxes"] == held["boxes"], now["numbers"] == [],
                                           now["held"], (await page.eval(NAMES))[ATTIC]]
    out["dropped"] = [(await drop(hand))["order"], await page.eval(KEYS)]    # the new one on top, the row in its place
    await watch(page); await carry(hand, KITCHEN, 6)                         # the last place
    await command(page, "hide", {"session": SHED}); await until(page, f"!{KEYS}.includes({SHED!r})")  # its neighbour
    out["neighbour"] = [(await drop(hand))["order"], await page.eval(KEYS), (await sent(page, "move"))[0]["args"]]
    await watch(page); await carry(hand, PORCH, 0)                           # held on top
    await command(page, "hide", {"session": PORCH}); await until(page, REST)  # itself: the hold is over
    gone = await seen(page); await hand.let_go(); await settle(0.4)
    out["gone"] = [gone["order"], (await seen(page))["order"], await page.eval(KEYS), await sent(page, "move")]
    for name, on, off in (("filter", {"text": ""}, {}), ("collapse", {"section": "sessions", "collapsed": True},
                          {"section": "sessions", "collapsed": False})):     # the line opened; the section folded
        await watch(page); await carry(hand, ATTIC, 0); before = await page.eval(KEYS)
        done = await command(page, name, on); await until(page, REST); await hand.let_go(); await settle(0.4)
        out[name] = [done["ok"], await page.eval(KEYS) == before, await sent(page, "move")]
        assert (await command(page, name, off))["ok"]; await settle(0.4)     # closed; open again
    return out


def test_a_push_moves_no_row_and_a_session_gone_ends_the_hold(tmp_path, request):
    # Catches: a row that jumps under the hand at a push, words that wait for the drop, a row beside the wrong neighbour
    # after a new session came, a picture left on the list of a session that is gone, a move sent for it.
    s = run_pair(tmp_path, request, SCENES, pushes)
    order = [KITCHEN, ATTIC, PORCH, ROOF, CELLAR, SHED]
    assert s["held"] == [order, True, True, [CELLAR], "made-up new name"], s["held"]
    assert s["dropped"] == [[NEWCOMER, *order]] * 2, s["dropped"]
    order = [NEWCOMER, ATTIC, PORCH, ROOF, CELLAR, KITCHEN]                  # the last one it was put under is gone
    assert s["neighbour"] == [order, order, {"session": KITCHEN, "after": CELLAR, "pinned": False}], s["neighbour"]
    order.remove(PORCH)
    assert s["gone"] == [order, order, order, []], s["gone"]
    assert s["filter"] == s["collapse"] == [True, True, []], s


async def long_list(person, app) -> dict:
    """A window so low that the list scrolls: a row to the very end and one to the top; the wheel under a held row."""
    page, hand = await ready(person)
    await page.viewport(1280, 430); await settle(0.5)
    out, box = {}, await page.eval(LIST)
    out["room"] = box["end"]                                                 # it scrolls
    for name, key, edge, there in (("down", KITCHEN, box["bottom"] - 4, "end"), ("up", KITCHEN, box["top"] + 3, "0")):
        rest = await seen(page); x, y, _tall = await hand.take(key)          # where the first place is, unscrolled
        top = rest["boxes"][rest["order"][0]][1] + rest["scroll"]
        await hand.move(x, edge, 8); steps = []                              # near the edge, and still
        for _ in range(60):                                                  # the list comes
            s = await seen(page); steps.append([s["scroll"], s["boxes"][key][1]])
            if abs(s["scroll"] - (box["end"] if there == "end" else 0)) < 0.6:
                break
            await asyncio.sleep(0.05)
        await settle(0.25); held = await seen(page); after = await drop(hand)
        out[name] = [steps, held, after, await page.eval(KEYS), box["top"], top]
    await hand.take(ATTIC); await hand.move(hand.x, hand.y + 12, 4); one = await seen(page)  # held, far from an edge
    await page.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": hand.x, "y": hand.y, "deltaX": 0,
                                                 "deltaY": 60, "buttons": 1, "button": "left"})
    await settle(0.5); two = await seen(page); await drop(hand)
    out["wheel"] = [one["scroll"], two["scroll"], one["boxes"][ATTIC][1], two["boxes"][ATTIC][1]]
    return out


def test_near_an_edge_the_list_scrolls_and_the_row_lands_at_the_very_end(tmp_path, request):
    # Catches: a list that stands still at its edge, a row that scrolls away from the pointer, a last place that cannot be
    # reached, a row that jumps as it is dropped.
    s = run_pair(tmp_path, request, SCENES, long_list)
    assert s["room"] > 60, s["room"]                                         # the case holds: rows out of view
    for way, first in (("down", False), ("up", True)):
        steps, held, after, pushed, edge, top = s[way]
        moved = [a for a, b in zip(steps, steps[1:]) if a[0] != b[0]]        # it took several frames
        assert len(moved) >= 3 and abs(steps[-1][0] - (0 if first else s["room"])) < 0.6, (way, steps)
        here = [at - max(edge, top - scroll) if first else at - steps[-1][1] for scroll, at in steps]  # beside the
        assert all(-29 < d < 1.5 for d in here), (way, here)                 # edge: `… n more` (28 px, as at the
                                                                             # window's foot) at the lower one
        order = [KITCHEN, *ORDER[1:]] if first else [*ORDER[1:], KITCHEN]
        assert held["order"] == after["order"] == pushed == order, (way, held["order"], after["order"], pushed)
        assert abs(after["scroll"] - held["scroll"]) < 0.6 and after["boxes"][KITCHEN] == [
            held["boxes"][KITCHEN][0], after["boxes"][KITCHEN][1], *held["boxes"][KITCHEN][2:]], (way, held, after)
    one, two, at, then = s["wheel"]
    assert two - one > 20 and abs(at - then) < 1.1, s["wheel"]               # the rows went, the held one stayed


async def around(person, app) -> dict:
    """A narrowed list, less motion, the labels' colours, a refused and an unanswered move, a second window."""
    page, hand = await ready(person)
    out = {}
    await command(page, "filter", {"text": "sh"}); await until(page, f"{DRAWN} === 2"); await settle(0.4)  # two of six
    rows = (await seen(page))["order"]; x, y, tall = await hand.take(rows[1]); await hand.move(x, y - tall)
    out["narrowed"] = [rows, (await seen(page))["ordering"]]; await hand.let_go(); await settle(0.4)
    out["narrowed"] += [(await seen(page))["order"], await sent(page, "move")]
    await command(page, "filter", {"text": "made-up"}); await until(page, f"{DRAWN} === 6"); await settle(0.4)  # all six
    x, y, tall = await hand.take(SHED); await hand.move(x, y - tall); every = await seen(page)
    await hand.let_go(); await settle(0.4)
    out["every row drawn"] = [len(every["order"]), every["ordering"], await sent(page, "move")]
    await command(page, "filter", {}); await until(page, f"window.__ade.state().view.filter === null && {DRAWN} === 6")
    await settle(0.4)
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    x, y, tall = await hand.take(SHED); await hand.move(x, y - 2.4 * tall, 3); await page.eval(FRAME)
    out["calm"] = [(await seen(page))["order"], await page.eval("document.getAnimations().filter((a) => a.playState "
                   "=== 'running' && a.effect.target.closest('#sessions .row') && ['transform', 'scale'].includes(a.transitionProperty)).length")]
    out["calm"].append((await drop(hand))["order"])                          # at once, nothing runs
    await page.send("Emulation.setEmulatedMedia", {"features": []})
    await command(page, "select", {"session": ATTIC}); await settle(0.6)
    held = await carry(hand, KITCHEN, 3)                                     # the selected one steps up to the first
    out["selected"] = [held["order"], held["numbers"], (await drop(hand))["order"]]
    order = await page.eval(KEYS); await page.eval(ANSWER % json.dumps("refused")); await carry(hand, ROOF, 0)
    after = await drop(hand); out["refused"] = [after["order"] == order, await page.eval(KEYS) == order, await page.eval(SAID)]
    await page.eval(ANSWER % json.dumps("never")); await carry(hand, ROOF, 0); await hand.let_go(); await settle(1.0)
    out["never"] = [await page.eval(REST)]; await settle(2.6); out["never"] += [await page.eval(REST), (await seen(page))["order"] == order]
    await page.eval(ANSWER % json.dumps("late")); await carry(hand, ROOF, 0); await hand.let_go(); await settle(0.3)
    await watch(page); x, y, tall = await hand.take(SHED); await hand.move(x, y - 12, 4); await hand.let_go()  # too soon
    await settle(0.2); out["soon"] = [c["name"] for c in await sent(page) if c["name"] != "move"]  # on its own row still
    await hand.take(SHED); await hand.move(x, y - 12, 4); await until(page, REST); await settle(0.1)  # pressed; then drawn
    await hand.move(x, y - 2.4 * tall); await settle(0.25); out["then"] = [(await seen(page))["held"], (await drop(hand))["order"]]
    out["then"].append(await page.eval(KEYS))                                # both moves stand
    return out


def test_a_narrowed_list_less_motion_and_a_move_that_is_refused_or_lost(tmp_path, request):
    # Catches: a row put beside one it only seems to be next to, a slide for a person who asked for none, a selected
    # row that stays where it was, a refused move drawn as done, a list held for ever by an answer that never came,
    # a session opened by a drag begun right after another.
    s = run_pair(tmp_path, request, SCENES, around)
    rows, lifted, after, moves = s["narrowed"]
    assert rows == [CELLAR, SHED] == after and lifted is False and moves == [], s["narrowed"]
    assert s["every row drawn"] == [6, False, []], s["every row drawn"]      # by a word all the same: narrowed
    assert s["calm"] == [[KITCHEN, ATTIC, CELLAR, SHED, PORCH, ROOF], 0, [KITCHEN, ATTIC, CELLAR, SHED, PORCH, ROOF]], s["calm"]
    held, numbers, order = s["selected"]
    assert held[0] == ATTIC and held == order and numbers == [], s["selected"]
    assert s["refused"] == [True, True, "move: made-up refusal"], s["refused"]
    assert s["never"] == [False, True, True], s["never"]
    order = [ROOF, SHED, ATTIC, CELLAR, KITCHEN, PORCH]                      # the first drag, then the second
    assert s["soon"] == [] and s["then"] == [[SHED], order, order], (s["soon"], s["then"])


async def two(person, app) -> dict:
    """The same list in two windows: one holds a row while the other moves one."""
    page, hand = await ready(person)
    other = await person.chrome.new_page(await page.eval("location.href"), 1280, 800)  # a second window
    assert await person.wait_ready(page=other)                               # booted
    await person.front(); out = {}
    await carry(hand, SHED, 0); await drop(hand)                             # moved in the first
    await until(other, f"{KEYS}[0] === {SHED!r}"); await settle(0.4)
    out["one order"] = [(await seen(page))["order"], (await seen(other))["order"]]
    held = await carry(hand, PORCH, 1)                                       # held in the first
    await command(other, "move", {"session": ROOF, "before": SHED}); await until(page, f"{KEYS}[0] === {ROOF!r}")
    await settle(0.4); out["still"] = [held["order"], (await seen(page))["order"], (await seen(other))["order"]]
    out["after"] = [(await drop(hand))["order"], await page.eval(KEYS)]; await settle(0.4)
    out["other"] = (await seen(other))["order"]
    await person.chrome.close_page(other)
    return out


def test_two_windows_show_one_order_and_neither_moves_the_other_s_held_row(tmp_path, request):
    # Catches: an order kept in the page, a held row moved by another window's drop, a drop that undoes the other's.
    s = run_pair(tmp_path, request, SCENES, two)
    order = [SHED, KITCHEN, ATTIC, CELLAR, PORCH, ROOF]
    assert s["one order"] == [order, order], s["one order"]
    held = [SHED, PORCH, KITCHEN, ATTIC, CELLAR, ROOF]
    assert s["still"] == [held, held, [ROOF, SHED, KITCHEN, ATTIC, CELLAR, PORCH]], s["still"]
    order = [ROOF, SHED, PORCH, KITCHEN, ATTIC, CELLAR]                      # both moves stand
    assert s["after"] == [order, order] and s["other"] == order, s


async def nothing(person, app) -> dict:
    """A row known by its process only: held by nothing, its arrows idle, a neighbour as any other; and a finger."""
    page = person.page
    await unfolded(person); hand = Hand(page); await watch(page)
    order = await page.eval(KEYS); at = order.index(PID_ONLY); out = {"order": order}
    x, y, tall = await hand.take(PID_ONLY); await hand.move(x, y - 1.5 * tall)  # pressed and carried up
    out["process"] = (await seen(page))["ordering"]; await hand.let_go(); await settle(0.4)
    await page.eval(PENCIL); await settle(0.3); out["arrows"] = await page.eval(IDLE % json.dumps(PID_ONLY)); await page.eval(PENCIL)
    await carry(hand, order[at + 1], at); out["beside"] = [(await drop(hand))["order"], await page.eval(KEYS)]  # over it
    out["sent"] = [c["args"] for c in await sent(page, "move")]
    (x, y, tall), lifted = await middle(page, BUSY), []                      # a finger on another row, drawn down
    async def finger(kind: str, *points) -> None:
        """One event of a finger."""
        await page.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": p} for p in points]})
    await finger("touchStart", y)
    for i in range(1, 9):                                                    # two rows down
        await finger("touchMove", y + tall * i / 4); lifted.append((await seen(page))["ordering"])
    await finger("touchEnd"); await settle(0.4)
    out["finger"] = [any(lifted), await page.eval(KEYS) == out["beside"][1], len(await sent(page, "move"))]
    return out


def test_a_row_with_no_conversation_and_a_finger_lift_nothing(tmp_path, request):
    # Catches: a row lifted that the backend must refuse, one that cannot stand beside such a row, a list that no finger
    # can scroll.
    s = run_pair(tmp_path, request, ("bring",), nothing)
    order = s["order"]; at = order.index(PID_ONLY); below = order[at + 1]
    assert s["process"] is False and s["arrows"] == [True, True], s
    assert s["beside"] == [[*order[:at], below, PID_ONLY, *order[at + 2:]]] * 2, s["beside"]
    assert s["sent"] == [{"session": below, "after": order[at - 1], "pinned": False}] and s["finger"] == [False, True, 1], s
