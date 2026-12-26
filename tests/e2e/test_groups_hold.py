"""A session let go on another: a group (the person: «it needs to be the entire box and need to be smoother»), by the
browser's own pointer events in headless Chrome, on the sessions of five CLIs and six accounts.

- The whole box of another session is the target: it lights up at once, the held one says «group with «…»», the others keep
  still; let go: one `group`, its line where the second stood, its name's field open with the keys, which then go back.
- The order changes at a gap: on the edge of a row the rows make way, and letting go there is a move.
- At three speeds of a hand, let go anywhere on another's box makes the group and at a gap the move, each time.
- A group, open or folded, takes a session in by its line; a folded one keeps it out of sight. Esc puts it back.
- The message line says it is possible, only while a row is held that can be grouped.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_groups_hold.py
"""
import asyncio                                                               # the pace of a hand
import json                                                                  # what went wrong
import random                                                                # rows and places, by a fixed seed

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import SCENES, drawn, group, point, press, pushed  # the list, line by line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.row_drag_page import Hand, at_rest, sent, watch               # a hand; what the page sends
from tests.e2e.test_groups_line import FIELD, HOLDS                          # the name's field; who has the keys
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LIT = """(() => { const e = document.querySelector('#sessions .to-group'), w = document.querySelector('.held .goes-words');
  return e ? [e.dataset.key, w && w.textContent] : null; })()"""             # the target, and what the held one says
SAID = "document.querySelector('#keymenu .said').textContent"                # the message line
HINT = "drop it on a session to group them, between two to move it · esc puts it back"  # its words while a row is held
BOX = "(k => (b => [b.left, b.top, b.width, b.height])(document.querySelector(`#sessions [data-key='${k}']`)" \
      ".getBoundingClientRect()))(%s)"                                       # where a row or a line is drawn now
LOOSE = """[...document.querySelectorAll('#sessions .row[data-key]:not(.in-group)')].filter((e) => {
  const b = e.getBoundingClientRect(), l = document.querySelector('#sessions .list-body').getBoundingClientRect();
  return b.top >= l.top + 36 && b.bottom <= l.bottom - 60; }).map((e) => e.dataset.key)"""  # sessions in no group, in sight
JOINED = "window.joined = 0, new MutationObserver((all) => all.forEach(({ target }) => { window.joined += target.classList" \
         ".contains('joining'); })).observe(document.getElementById('sessions'), { subtree: true, attributeFilter: ['class'] })," \
         " true"                                                             # whether one was seen to go in


async def box(page, key: str) -> "list[float]":
    """Where a row or a group's line is drawn: left, top, width, height."""
    return await page.eval(BOX % json.dumps(key))                            # now


async def onto(page, key: str, target: str, share: float = 0.5) -> Hand:
    """Take a row and bring the pointer onto another, `share` of the way down its box; still held."""
    hand, (x, y) = Hand(page), await point(page, key)                        # on its middle
    await hand.move(x, y, 2)
    await hand.press()
    _left, top, _wide, tall = await box(page, target)                        # the other's
    await hand.move(x, top + tall * share, 6)                                # there
    return hand


def test_let_go_on_another_makes_a_group_whose_name_can_be_typed(tmp_path, request):
    # Catches: a group nobody asked for, or none; a target that waits; a list that moves under the hand; a name that needs
    # another press; the keys lost to the list.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await press(page, order[2])                                          # opened: its terminal has the keys
        await until(page, f"{HOLDS} === 'pane'")
        name = await page.eval(f"window.__ade.state().rows.find((r) => r.key === {order[4]!r}).name")
        await watch(page)
        others = [order[3], order[4], order[6]]                              # the target, and who stands around
        rest = [await box(page, key) for key in others]                      # as they stand
        hand = await onto(page, order[5], order[4], 0.7)                     # from under it, just onto its box
        assert await page.eval(SAID) == HINT                                 # how a person finds it out
        assert await page.eval(LIT) == [order[4], f"group with «{name}»"]    # at once: nothing waited for
        await hand.move(hand.x, hand.y - rest[1][3] * 0.4, 4)                # to the other end of it
        assert await page.eval(LIT) == [order[4], f"group with «{name}»"] and [await box(page, key) for key in others] == rest
        await hand.let_go()
        value, start, end, typing = await until(page, FIELD)                 # its name, whole
        assert typing and (start, end) == (0, len(value)) and await page.eval(SAID) == ""
        assert [c["args"] for c in await sent(page, "group")] == [{"session": order[5], "with": order[4]}]
        assert await sent(page, "move") == [] and await sent(page, "select") == []  # nothing else
        look = (await drawn(page))[4:8]
        assert [one[0] for one in look[:3]] == ["line", "in", "in"] and look[3] == "end" and [look[1][2], look[2][2]] == order[4:6]
        await page.send("Input.insertText", {"text": "Release"})
        await person.key("Enter")
        await until(page, "window.__ade.state().groups[0].name === 'Release'")
        assert await page.eval(HOLDS) == "pane"                              # the session has the keys again
    run_pair(tmp_path, request, SCENES, checks)


async def hand_at(page, chance, speed: float, on_it: bool) -> "tuple[bool, list]":
    """One drag of a session onto another's box, or onto the gap beyond it, at `speed` px a second; whether it did what
    it should, and how it went."""
    rows = await page.eval(LOOSE)                                            # who can be taken, and who can be met
    key, other = chance.sample(rows, 2)                                      # two of them
    (left, top, wide, tall), (_l, there, _w, high) = await box(page, key), await box(page, other)
    down, order = there > top, await pushed(page)                            # which way; before
    share = chance.uniform(0.27, 0.73) if on_it else chance.uniform(0.77, 0.97) if down else chance.uniform(0.03, 0.23)
    hand, y, to = Hand(page), top + chance.uniform(4, tall - 4), there + high * share
    await hand.move(left + chance.uniform(0.15, 0.7) * wide, y, 1)
    await hand.press()
    await hand.move(hand.x, to, max(1, round(abs(to - y) / (speed / 60))), 0.013)  # some 60 moves a second
    await hand.let_go()                                                      # with no rest
    await at_rest(page)
    if await page.eval(f"!!({FIELD})"):                                      # the name of a new group
        await page.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
        await until(page, f"!({FIELD})")
    now = await pushed(page)
    made = await page.eval("Object.fromEntries(window.__ade.state().rows.map((r) => [r.key, r.in_group || null]))")
    good = bool(made[key]) and made[key] == made[other] if on_it else (
        not made[key] and now != order and now.index(key) - now.index(other) == (1 if down else -1))
    if made[key]:                                                            # apart again, for the next one
        assert (await command(page, "ungroup", {"group": made[key]}))["ok"]
        await until(page, "!document.querySelector('.group-line')")
        await at_rest(page)
    return good, [speed, on_it, key, other, y, to, share, made[key], made[other]]


def test_at_three_speeds_the_box_groups_and_the_gap_moves_each_time(tmp_path, request):
    # Catches: a target that a quick hand misses, one that a slow hand loses; a gap that groups; a place one off.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        chance, tally = random.Random(7), {}                                 # the same hand each time
        for on_it in (True, False):
            for turn in range(40):
                good, how = await hand_at(page, chance, (300, 900, 1800)[turn % 3], on_it)
                tally.setdefault(on_it, []).append(None if good else how)
        wrong = {kind: [one for one in all if one] for kind, all in tally.items()}
        print("OF 40", {kind: 40 - len(one) for kind, one in wrong.items()})  # said, with -s
        assert not any(wrong.values()), wrong
    run_pair(tmp_path, request, SCENES, checks)


def test_a_gap_is_a_move_however_long_the_hand_rests_there(tmp_path, request):
    # Catches: a list full of groups made by moving sessions; a person who waits for the gap and gets a group.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await watch(page)
        hand = await onto(page, order[3], order[6], 0.9)                     # over three rows, no rest
        await hand.let_go()
        await at_rest(page)
        assert (await pushed(page))[3:7] == [*order[4:7], order[3]] and await sent(page, "group") == []
        now = await pushed(page)
        hand = await onto(page, now[3], now[4], 0.9)                         # the next one makes way
        await asyncio.sleep(0.9)                                             # and the hand rests
        assert await page.eval(LIT) is None
        await hand.let_go()
        await at_rest(page)
        assert (await pushed(page))[3:5] == [now[4], now[3]] and await sent(page, "group") == []  # a move
    run_pair(tmp_path, request, SCENES, checks)


def test_into_a_group_by_its_line_and_esc_puts_it_back(tmp_path, request):
    # Catches: a folded group that nothing can be put in; Esc that leaves a line lit, or a group made; a name's field for
    # a group that has one.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        id = await group(page, order[4], order[5], name="Release", folded=True)
        await command(page, "select", {"session": order[2]})
        await watch(page)
        hand = await onto(page, order[6], id)
        assert await page.eval(LIT) == [id, "into «Release»"]
        await person.key("Escape")
        await hand.let_go()
        await at_rest(page)
        assert await page.eval(f"[{LIT}, {SAID}, document.querySelectorAll('.goes, .goes-words').length]") == [None, "", 0]
        assert await sent(page) == [] and await pushed(page) == order        # nothing asked
        await page.eval(JOINED)
        hand = await onto(page, order[6], id)
        await hand.let_go()
        await until(page, f"window.__ade.state().rows.find((r) => r.key === {order[6]!r}).in_group === {id!r}")
        await at_rest(page)
        assert (await drawn(page))[4:6] == [["line", "Release", 3, "", "folded"], ["row", 5, order[7]]]  # out of sight
        assert await page.eval(FIELD) is None and len(await sent(page, "group")) == 1
        assert await page.eval("window.joined") > 0                          # it went in, not to a place of its own
        await command(page, "group-set", {"group": id, "folded": False})     # an open one: by its line too
        await until(page, "!document.querySelector('.group-line.folded')")
        hand = await onto(page, order[7], id)
        assert await page.eval(LIT) == [id, "into «Release»"]
        await hand.let_go()
        await at_rest(page)
        assert await page.eval(f"window.__ade.state().rows.find((r) => r.key === {order[7]!r}).in_group") == id
        hand = Hand(page)                                                    # a group's line: no message, no target
        await hand.move(*await point(page, id), 2)
        await hand.press()
        await hand.move(hand.x, hand.y + 40, 4)
        await asyncio.sleep(0.3)
        assert await page.eval(f"[{LIT}, {SAID}]") == [None, ""]
        await person.key("Escape")
        await hand.let_go()
        await at_rest(page)
    run_pair(tmp_path, request, SCENES, checks)
