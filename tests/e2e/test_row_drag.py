"""A session dragged up or down in the list (the person: «dragging the session up and down to change their position in
the session list … it needs its animation, the number swap»), by the browser's own pointer events in headless Chrome.
The scenes `agents_row` and `hide_all`: the agent view's row above six made-up rooms.

- A press opens its session as it always did, a slip of a few pixels or a sideways one too. A drag opens, wakes and
  selects nothing: one `move` leaves the page, the keys stay where they were, and there and back sends nothing.
- A row lands where it is shown, whatever row and place (a plain list handled by hand is the expectation, fixed seed);
  no number is drawn at any moment, and a reader hears the places from the top; at another zoom too.
- The pinned rows: above one of them the held row takes the pin's mark before it is let go, under the last it loses it,
  and so it is after; at its own place nothing changes.
- Esc, a second button, a pointer that leaves the window, a lost focus, a taken pointer, a new window size: the row goes
  back, nothing is sent, and what that key or button does elsewhere is not done.
- The agent view's row, a control of the edit mode and a list of one kind's border hold nothing; in the edit mode a row
  is dragged as outside it. A second press right after a drag is no double press.
- At rest nothing says that a row can be dragged; the switcher follows the new order.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_drag.py [--shots DIR]
"""
import json                                                                  # keys written into page scripts
import random                                                                # rows and places, by a fixed seed

import pytest                                                                # the `browser` marker, cases

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import KEYS, PINNED, REST, Hand, at_rest, middle, seen, sent, watch  # the hand, the list
from tests.e2e.switcher_page import BLUR, BOX, FOCUS, SELECTED, chord        # the switcher as drawn; where the keys go
from tests.e2e.test_edit_mode import FIELD_OPEN, PENCIL                      # the rename field; the mode's control
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import GARDEN                             # the agent view's folder
from tests.fakes.scenes.hide_all import ATTIC, CELLAR, KITCHEN, PORCH, ROOF, SHED  # the six rooms, newest first

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("agents_row", "hide_all")                                          # the list of every check here
ORDER = [KITCHEN, ATTIC, CELLAR, PORCH, ROOF, SHED]                          # its order, nothing moved
AGENTS = '#sessions .row[data-key="agents"]'                                 # the agent view's row, over them
BYTES = """(() => { window.__bytes = []; const real = WebSocket.prototype.send; WebSocket.prototype.send = function (d) {
  if (typeof d !== 'string') window.__bytes.push(new TextDecoder().decode(d)); return real.call(this, d); };
  return true; })()"""                                                       # each byte the page sends a program
NAME = """(k => { const b = document.querySelector(`#sessions .row[data-key="${k}"] .name`).getBoundingClientRect();
  return [b.left + 20, b.top + b.height / 2]; })(%s)"""                      # a point on the name's own line
CONTROL = """(s => { const b = document.querySelector(s).getBoundingClientRect();
  return [b.left + b.width / 2, b.top + b.height / 2]; })(%s)"""             # the middle of a control, or of a row
LOOK = """[...document.querySelectorAll('#sessions .row[data-key]')].map((r) => (s => [s.cursor, s.outlineStyle,
  s.transform, s.transitionDuration, r.querySelectorAll('.ctl, button').length])(getComputedStyle(r)))"""  # at rest


class Plain:
    """The list as a person handles it: the keys in order, and which are pinned."""

    def __init__(self, order: list, pinned: "tuple[str, ...]" = ()):
        self.order, self.pinned = list(order), set(pinned)                   # as at the start

    def put(self, key: str, slot: int) -> None:
        """`key` taken out and put back at place `slot`, from 0: pinned with a pinned one under it, else not; at its
        own place, as it was."""
        if self.order.index(key) == slot:                                    # there already
            return
        self.order.remove(key)                                               # taken out
        self.order.insert(slot, key)                                         # put back
        under = any(k in self.pinned for k in self.order[slot + 1:])         # a pinned one under it
        (self.pinned.add if under else self.pinned.discard)(key)             # among them, or not

    def pin(self, key: str) -> None:
        """`key` pinned by the command: first of all."""
        self.order.remove(key)
        self.order.insert(0, key)
        self.pinned.add(key)


async def ready(person) -> "tuple[object, Hand]":
    """The manager unfolded, the agent view's row above the rooms, the page's commands kept; (the page, a hand)."""
    await unfolded(person)                                                   # the list, the focus in it
    assert (await command(person.page, "agent-view", {"folder": GARDEN}))["ok"]  # its row: first, never moved
    await until(person.page, f"!!document.querySelector({json.dumps(AGENTS)})")  # drawn
    await watch(person.page)                                                 # every command from here
    return person.page, Hand(person.page)


async def carry(hand: Hand, key: str, slot: int, off: float = 0.0) -> dict:
    """Take the row `key` and carry it to place `slot` (from 0): past the row that stands there, onto its far edge (its
    middle would group the two), or, to its own place, `off` of a row beside it; the list as drawn there, the others
    arrived."""
    rest = await seen(hand.page)                                             # where each place is
    boxes = [rest["boxes"][k] for k in rest["order"]]                        # from the top
    x, y, tall = await hand.take(key)                                        # pressed on it
    own = rest["order"].index(key)                                           # where it stands
    off = off if slot == own else 0.4 if slot > own else -0.4                # the last or the first tenth of that row
    await hand.move(x, y + boxes[slot][1] - rest["boxes"][key][1] + off * tall, 10)  # over the place
    await settle(0.25)                                                       # the others' 160 ms
    return await seen(hand.page)                                             # still held


async def drop(hand: Hand) -> dict:
    """Let go; the list as drawn once it is at rest."""
    await hand.let_go()                                                      # here
    await at_rest(hand.page)                                                 # the real order drawn
    return await seen(hand.page)


async def presses(person, app) -> dict:
    """The presses that open and the drags that do not."""
    page, hand = await ready(person)
    out = {"look": await page.eval(LOOK)}                                    # at rest
    await hand.take(ROOF); await hand.let_go()                               # a plain press
    await until(page, f"{SELECTED} === {ROOF!r}"); out["press"] = [c["name"] for c in await sent(page)]
    for key, dx, dy in ((PORCH, 3, 4), (CELLAR, 60, -3)):                    # a hand that slips a little; sideways
        x, y, _tall = await hand.take(key)
        await hand.move(x + dx, y + dy, 4); out[f"slip {key}"] = (await seen(page))["ordering"]
        await hand.let_go(); await until(page, f"{SELECTED} === {key!r}")    # opened as by a press
    await page.eval("window.__ade.focus()"); await until(page, f"{FOCUS} === 'term'")  # the program has the keys
    await watch(page)                                                        # from here
    held = await carry(hand, SHED, 1); out["held"] = [held["held"], held["hand"], await page.eval(FOCUS)]
    rest = await drop(hand); await settle(0.6)                               # and time for a wrong opening
    out["drag"] = [rest["order"], await page.eval(SELECTED), await page.eval(FOCUS), await sent(page)]
    x, y, tall = await hand.take(KITCHEN)                                    # there and back
    await hand.move(x, y + 2 * tall); await hand.move(x, y - 0.4 * tall, 6)
    await drop(hand); await settle(0.4); out["back"] = [await page.eval(KEYS), await sent(page)]
    return out


def test_a_press_opens_its_session_and_a_drag_opens_wakes_and_selects_nothing(tmp_path, request):
    # Catches: a click lost to the drag (a slip of a few pixels, a sideways one), a session opened, woken or selected by
    # a drag, the keys taken from the program, a `move` for a row put back by hand, a handle or a cursor drawn at rest.
    s = run_pair(tmp_path, request, SCENES, presses)
    assert s["press"] and s[f"slip {PORCH}"] is False and s[f"slip {CELLAR}"] is False, s
    assert s["held"] == [[SHED], True, "term"], s["held"]                    # lifted, the keys where they were
    order = [KITCHEN, SHED, ATTIC, CELLAR, PORCH, ROOF]
    assert s["drag"] == [order, CELLAR, "term", [{"name": "move", "args": {"session": SHED, "after": KITCHEN,
                                                                         "pinned": False}}]], s["drag"]
    assert s["back"] == [order, s["drag"][3]], s["back"]                     # nothing more was sent
    assert len({json.dumps(row[:4]) for row in s["look"]}) == 1 and s["look"][1][:3] == ["pointer", "none", "none"], s


async def at_random(person, app) -> list:
    """Twenty-four drags of a row to a place, a pin now and then; what was seen each time, beside the plain list."""
    page, hand = await ready(person)
    rng, plain, out = random.Random(20261222), Plain(ORDER), []
    for n in range(24):                                                      # each drag
        if n in (6, 15):                                                     # a row pinned by the command
            key = rng.choice([k for k in plain.order if k not in plain.pinned]); plain.pin(key)
            assert (await command(page, "pin", {"session": key}))["ok"]; await until(page, f"{KEYS}[0] === {key!r}")
        key, slot, rest = rng.choice(plain.order), rng.randrange(6), await seen(page)
        beside = rng.choice((-1, 1)) * rng.uniform(0.15, 0.3)                # nearest to that place, and 8 px or more
        held = await carry(hand, key, slot, beside); plain.put(key, slot)    # from its own: less would be a press
        after = await drop(hand)
        out.append([n, key, slot, list(plain.order), sorted(plain.pinned), rest, held, after, await page.eval(KEYS),
                    sorted(await page.eval(PINNED))])
    return out


def test_a_row_lands_where_it_is_shown_and_no_number_is_drawn(tmp_path, request):
    # Catches: a row that lands elsewhere than shown (one place off, the wrong side of a neighbour, across the pins), a
    # mark shown that is not kept, a number drawn on a row or beside it, a place said wrong, a row that jumps.
    for n, key, slot, order, pinned, rest, held, after, pushed, pins in run_pair(tmp_path, request, SCENES, at_random):
        case = f"drag {n}: {key} to place {slot + 1}"
        assert held["order"] == order == after["order"] == pushed, (case, held["order"], order, pushed)
        assert sorted(held["pinned"]) == pinned == sorted(after["pinned"]) == pins, (case, held["pinned"], pinned, pins)
        assert held["numbers"] == rest["numbers"] == after["numbers"] == [], (case, held["numbers"])
        assert rest["places"] == after["places"] == [1, 2, 3, 4, 5, 6], (case, after["places"])
        assert (held["held"], after["held"]) == ([key], []), case
        places = [rest["boxes"][k] for k in rest["order"]]                   # each place, before
        assert [after["boxes"][k] for k in order] == places, case            # the same places after
        assert [held["boxes"][k] for k in order if k != key] == [p for i, p in enumerate(places) if i != slot], case
        assert held["boxes"][key][0] == places[slot][0], case                # up and down only


async def larger(person, app) -> dict:
    """The first row carried two places down and let go, the window at half as much again."""
    page, hand = await ready(person)
    small = (await seen(page))["boxes"][KITCHEN][3]                          # a row's height at 100 %
    assert (await command(page, "zoom", {"percent": 150}))["ok"]; await settle(0.8)  # every measure larger, drawn
    rest = await seen(page); held = await carry(hand, KITCHEN, 2); after = await drop(hand)
    return {"way": rest["boxes"][ORDER[2]][1] - rest["boxes"][KITCHEN][1], "tall": [small, rest["boxes"][KITCHEN][3]], "rest": rest, "held": held, "after": after,
            "pushed": await page.eval(KEYS)}


def test_at_another_zoom_a_row_lands_where_it_is_shown(tmp_path, request):
    # Catches: a place, the carried row or the rows that make way for it reckoned at 100 % (the row would run
    # ahead of the pointer, the others stand half over one another).
    s = run_pair(tmp_path, request, SCENES, larger)
    rest, held, after = s["rest"], s["held"], s["after"]
    assert s["tall"][1] > 1.4 * s["tall"][0], s["tall"]                      # it is larger
    order = [ATTIC, CELLAR, KITCHEN, PORCH, ROOF, SHED]
    assert held["order"] == after["order"] == s["pushed"] == order, s
    assert rest["places"] == after["places"] == [1, 2, 3, 4, 5, 6], s        # from the top
    places = [rest["boxes"][k] for k in rest["order"]]                       # each place, before
    assert [after["boxes"][k] for k in order] == places, s                   # the same after
    assert abs(held["boxes"][KITCHEN][1] - places[0][1] - s["way"] - 0.4 * places[0][3]) < 1, s  # as far as the pointer went
    others = zip([k for k in order if k != KITCHEN], places[:2] + places[3:])  # each other row, the place it has now
    assert all(abs(held["boxes"][k][1] - at[1]) < 1 for k, at in others), s  # they made way by a row as it is drawn there


WAYS = ("escape", "right button", "out of the window", "blur", "cancel", "resize")  # what puts a row back


async def put_back(person, app) -> dict:
    """The third row carried above the pinned one, then each way back."""
    page, hand = await ready(person)
    assert (await command(page, "pin", {"session": KITCHEN}))["ok"]; await until(page, f"{PINNED}.length === 1")
    await page.eval("window.__ade.focus()"); await page.eval(BYTES)          # the program has the keys; its bytes
    out = {}
    for way in WAYS:
        await watch(page)
        held = await carry(hand, CELLAR, 0)                                  # shown first, pinned
        if way == "escape":
            await person.key("Escape")
        elif way == "right button":
            for kind, held_down in (("mousePressed", 3), ("mouseReleased", 1)):  # beside the main one
                await page.send("Input.dispatchMouseEvent", {"type": kind, "x": hand.x, "y": hand.y, "button": "right",
                                                             "buttons": held_down, "clickCount": 1})
        elif way == "out of the window":
            await hand.move(-6, hand.y, 4)
        elif way == "resize":
            await page.viewport(1440, 880)
        else:                                                                # the page's own word for them
            made = "new Event('blur')" if way == "blur" else "new PointerEvent('pointercancel', {pointerId: 1})"
            await page.eval(f"(window.dispatchEvent({made}), true)")
        await at_rest(page); back = await seen(page)                         # home, the button still down
        await hand.move(max(hand.x, 60), hand.y + 40, 3); again = (await seen(page))["ordering"]  # it lifts no more
        await hand.let_go(); await settle(0.3)
        menu = await page.eval("[...document.querySelectorAll('.popup-menu')].some((m) => m.getClientRects().length > 0)")
        out[way] = [held["order"], sorted(held["pinned"]), back["order"], back["pinned"], again, await page.eval(KEYS),
                    [c["name"] for c in await sent(page)], menu]
    out["bytes"] = await page.eval("window.__bytes.splice(0)")               # none of the six
    await person.key("Escape"); await settle(0.3); out["esc after"] = await page.eval("window.__bytes.splice(0)")
    return out


def test_a_held_row_is_put_back_and_nothing_is_sent(tmp_path, request):
    # Catches: a drop where the person took it back, a pin kept, a row lifted again by the same press, Esc that also
    # reaches the program (it interrupts it), a menu opened by the second button.
    s = run_pair(tmp_path, request, SCENES, put_back)
    for way in WAYS:
        shown = [[CELLAR, KITCHEN, ATTIC, PORCH, ROOF, SHED], sorted([CELLAR, KITCHEN])]  # first, and pinned
        assert s[way] == [*shown, ORDER, [KITCHEN], False, ORDER, [], False], (way, s[way])
    assert s["bytes"] == [] and s["esc after"] == ["\x1b"], (s["bytes"], s["esc after"])  # Esc is the program's again


async def not_held(person, app) -> dict:
    """What lifts nothing, the edit mode, a double press after a drag, the switcher."""
    page, hand = await ready(person)
    out = {}
    await page.eval(PENCIL); await until(page, "!!document.querySelector('#sessions.editing')")  # its controls drawn
    row = f'#sessions .row[data-key="{PORCH}"] '
    for name, at in (("agents", AGENTS), ("pin", row + ".row-pin"), ("trash", row + ".row-act")):
        x, y = await page.eval(CONTROL % json.dumps(at))                     # pressed there and carried up
        await hand.move(x, y, 2); await hand.press(); await hand.move(x, y + (90 if name == "agents" else -90), 8)
        out[name] = (await seen(page))["ordering"]; await hand.let_go(); await settle(0.2)
    out["still"] = [await page.eval(KEYS), await page.eval(PINNED), [c["name"] for c in await sent(page)]]
    held = await carry(hand, PORCH, 0); out["edit"] = [held["order"][0], (await drop(hand))["order"]]  # a row, there
    await page.eval(PENCIL); await until(page, "!document.querySelector('#sessions.editing')")
    x, y = await page.eval(NAME % json.dumps(ROOF)); tall = (await middle(page, ROOF))[2]  # on its name's line
    await hand.move(x, y, 2); await hand.press(); await hand.move(x, y - 2 * tall); await hand.move(x, y + 0.5 * tall, 8)
    await hand.let_go(); await at_rest(page); await hand.move(x, y, 1)       # there and back
    await hand.press(2); await hand.let_go(2); await settle(0.3); out["after a drag"] = await page.eval(FIELD_OPEN)
    await hand.press(1); await hand.let_go(1); await hand.press(2); await hand.let_go(2)  # two presses, no drag
    out["double"] = await until(page, FIELD_OPEN); await person.key("Escape"); await until(page, f"!({FIELD_OPEN})")
    await settle(1.0)                                                        # the first press's open, answered: no box before
    await page.eval(BLUR); await chord(page); out["switcher"] = (await until(page, BOX))["keys"]
    out["order"] = await page.eval(KEYS); await person.key("Escape")
    return out


def test_what_holds_nothing_the_edit_mode_a_double_press_and_the_switcher(tmp_path, request):
    # Catches: the agent view's row moved, a pin or a trash pressed that drags its row, a rename field opened by the
    # press after a drag, a switcher left in the old order.
    s = run_pair(tmp_path, request, SCENES, not_held)
    assert [s[k] for k in ("agents", "pin", "trash")] == [False] * 3 and s["still"] == [ORDER, [], []], s
    order = [PORCH, KITCHEN, ATTIC, CELLAR, ROOF, SHED]
    assert s["edit"] == [PORCH, order] and s["after a drag"] is False and s["double"] is True, s
    assert s["order"] == order and s["switcher"] == ["agents", *order], s    # the switcher too, the view's row first
