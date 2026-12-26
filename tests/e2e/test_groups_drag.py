"""A session dragged through a list that has groups, and a group dragged by its line (`js/row_drag`, `js/row_slide`,
`js/row_places`), by the browser's own pointer events in headless Chrome, on the sessions of five CLIs.

- What is shown is what is sent: wherever a row is let go, the others and every number already stand where the list then
  draws them, in a group and out of it, over an open one, a folded one and a pinned one (fixed seed).
- A slip never takes a session out of its group, nor ends a group: the hand must leave the session's own row.
- A group is carried as its line, passes loose rows and whole groups, enters none, and opens again; a press that does not
  move folds it.
- Esc, a push and a session that leaves meanwhile, as for a row.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_groups_drag.py
"""
import asyncio                                                               # a slide's time
import random                                                                # rows and places, by a fixed seed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import ALT                                                # a modifier
from tests.e2e.groups_page import SCENES, drawn, group, point, press, pushed  # the list, line by line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import Hand, at_rest, sent, watch               # a hand; what the page sends
from tests.e2e.sessions_menu_page import TO_LIST                             # the keys to the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PLACED = """(() => { const at = (e) => (b => [Math.round(b.left), Math.round(b.top * 10) / 10])(e.getBoundingClientRect());
  const body = document.querySelector('#sessions .list-body'), box = body.getBoundingClientRect();
  const seen = (e) => { const b = e.getBoundingClientRect(); return b.bottom > box.top && b.top < box.bottom; };
  return {els: Object.fromEntries([...body.children].filter((e) => e.dataset.key && seen(e)).map((e) => [e.dataset.key,
    [at(e)[1], e.classList.contains('in-group'), e.classList.contains('pinned')]])),
    signs: Object.fromEntries([...body.querySelectorAll('.row .cli-sign')].filter(seen).map((e) => [e.closest('.row').dataset.key,
      at(e)]))}; })()"""                                                    # where all is, and each session's sign
HELD = "(e => e && [e.dataset.key, e.classList.contains('in-group'), e.classList.contains('pinned')])" \
       "(document.querySelector('#sessions .held'))"                         # the held one's look


async def carry(page, key: str, to: float) -> Hand:
    """Take a row or a line by its name and bring the hand to the height `to`; still held, the slides over."""
    hand, (x, y) = Hand(page), await point(page, key, ".name, .group-name")  # on its name
    await hand.move(x, y, 2)
    await hand.press()
    await hand.move(x, to, 12)                                               # there
    await asyncio.sleep(0.2)                                                 # the others have made way
    return hand


def near(a: dict, b: dict, skip: "tuple[str, ...]") -> list:
    """What stands elsewhere in the second look, but for `skip`."""
    return [(key, a["els"][key], b["els"][key]) for key in a["els"].keys() & b["els"].keys()
            if key not in skip and (abs(a["els"][key][0] - b["els"][key][0]) > 1 or a["els"][key][1:] != b["els"][key][1:])]


def test_what_is_shown_is_what_is_sent_wherever_a_row_is_let_go(tmp_path, request):
    # Catches: a gap that is not the one asked for, a sign that stays behind or jumps at the drop, a pin or a step to the right that
    # is not the one that comes.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)                                           # the first two are pinned
        await group(page, order[1], order[2], name="On top")        # with the pin of its first
        await group(page, order[4], order[5], order[6], name="Shut", folded=True)
        await group(page, order[7], order[8], order[9], name="Open")
        chance, wrong, seen = random.Random(23), [], 0                             # the same hand each time
        for turn in range(24):
            rows = [one[2] for one in (await drawn(page))[:10] if one[0] in ("row", "in")]  # in sight
            key = chance.choice(rows)
            low, high = await page.eval("(b => [b.top + 40, Math.min(b.bottom, 700) - 40])(document.querySelector('#sessions .list-body')"
                                        ".getBoundingClientRect())")            # nearer an edge the list scrolls
            own, to = (await point(page, key))[1], chance.uniform(low, high)
            hand = await carry(page, key, to if abs(to - own) > 12 else to + 40)  # never a press, which opens it
            before, look = await page.eval(PLACED), await page.eval(HELD)
            ready = await page.eval("!!document.querySelector('.to-group')")  # another check's
            if ready:                                                        # held over one: put back
                await person.key("Escape")
            await hand.let_go()
            await at_rest(page)
            after = await page.eval(PLACED)
            lines = [{k for k in one["els"] if k.startswith("group:")} for one in (before, after)]
            if ready or lines[0] - lines[1]:                                 # its last session left a group: it closed up
                continue
            seen += 1
            moved = near(before, after, (key,))
            jumped = [k for k in before["signs"].keys() & after["signs"].keys() if k != key and any(
                abs(a - b) > 1 for a, b in zip(before["signs"][k], after["signs"][k]))]  # the held one's is on it
            if moved or jumped or not after["signs"] or look[1:] != after["els"][key][1:]:
                wrong.append((turn, key, moved, jumped[:3], look, after["els"][key]))
        assert not wrong and seen >= 12, (seen, wrong[:3])
    run_pair(tmp_path, request, SCENES, checks)


def test_a_slip_keeps_a_session_in_its_group_and_leaving_its_row_takes_it_out(tmp_path, request):
    # Catches: a click with a shaking hand that ends a group and its name; a group's last session that cannot get out.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        id = await group(page, order[4], name="Alone")                       # its only session
        await watch(page)
        _x, y = await point(page, order[4], ".name")
        top, foot = await page.eval(f"(b => [b.top, b.bottom])(document.querySelector('[data-key=\"{order[4]}\"]').getBoundingClientRect())")
        for by in (6, -9, 17):                                               # slips
            hand = await carry(page, order[4], y + by)
            assert top < y + by < foot and (await page.eval(HELD))[1] is True  # still in
            await hand.let_go()
            await at_rest(page)
        assert await sent(page, "move") == []                                # nothing asked
        hand = await carry(page, order[4], foot + 12)                        # past its own row and the group's end
        assert (await page.eval(HELD))[1] is False                           # out, right under it
        await hand.move(hand.x, (await point(page, id))[1] + 7, 4)           # and in again: right under its line
        assert (await page.eval(HELD))[1] is True
        await hand.move(hand.x, foot + 12, 4)
        await hand.let_go()
        await until(page, "!document.querySelector('.group-line')")          # its last one left: it is gone
        assert (await sent(page, "move"))[0]["args"]["into"] == "none" and id
        assert await pushed(page) == order                                   # where it stood
        await group(page, order[6], order[7], order[8], name="Shut", folded=True)
        await command(page, "select", {"session": order[7]})                 # hidden under the folded line, in front or not
        await until(page, "!!document.querySelector('.group-line.folded.front')")
        assert await page.eval("document.querySelectorAll('.row.in-group').length") == 0  # none to take in the hand
        asked = len(await sent(page, "move"))
        await page.eval(TO_LIST)
        await person.key("ArrowDown", ALT)                                   # a step of one nobody sees
        await at_rest(page)
        assert len(await sent(page, "move")) == asked                        # nothing sent
    run_pair(tmp_path, request, SCENES, checks)


def test_a_group_is_carried_by_its_line_over_rows_and_whole_groups(tmp_path, request):
    # Catches: a group dropped into another; one that loses a session, or stays closed; a drag that folds it; a wait of
    # three seconds after each drop; a push meanwhile that puts it back.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        id = await group(page, order[3], order[4], name="Mine")
        other = await group(page, order[6], order[7], order[8], name="Other")
        await watch(page)
        _x, over = await point(page, other)
        hand = await carry(page, id, over + 10)                              # onto the other's line
        look = [one for one in await drawn(page) if one[0] == "line"]
        assert [one[1] for one in look] == ["Mine", "Other"]
        assert await page.eval(f"getComputedStyle(document.querySelector('[data-key=\"{order[3]}\"]')).visibility") == "hidden"
        await command(page, "rename", {"session": order[10], "label": "renamed"})  # a push
        await settle()
        assert (await page.eval(HELD))[0] == id                              # held on
        _x, last = await point(page, order[8])
        await hand.move(hand.x, last + 30, 8)                                # past the middle of the whole of it
        await asyncio.sleep(0.2)
        await hand.let_go()
        await until(page, "document.querySelector('#sessions.ordering') === null", 1.5)  # at once, no wait
        rows = await page.eval("window.__ade.state().rows.map((r) => [r.key, r.in_group || null])")
        assert rows[3:9] == [[order[5], None], *([k, other] for k in order[6:9]), [order[3], id], [order[4], id]]
        moves = await sent(page)
        assert [c["name"] for c in moves if c["name"].startswith("group")] == ["group-move"]  # and not folded
        assert [one[4] for one in await drawn(page) if one[0] == "line"] == ["open", "open"]
        hand = await carry(page, id, over)                                   # and put back by Esc
        await person.key("Escape")
        await hand.let_go()
        await at_rest(page)
        assert len(await sent(page, "group-move")) == 1
        await press(page, id)                                                # a press alone folds
        await until(page, "!!document.querySelector('.group-line.folded')")
    run_pair(tmp_path, request, SCENES, checks)
