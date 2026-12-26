"""What the session list does under the hand, on forty sessions of six accounts (`tests.fakes.clis.forty_rows`), by real
presses in headless Chrome.

- A double press on a group's name opens its field, the fold as it was before, wherever the first press moved the line;
  a CLI's heading has none, and its fold ends as it was.
- After a word, a folder, an account or the other way to stand the list is at its first row; a push that changes something
  by itself leaves it where it was, and so does any of them while a name is typed.
- A session opened from elsewhere while its line is folded unfolds nothing: that line comes into sight and says it.
- Only a folded line has a dot.
- ↑ and ↓ stop at headings and groups as at rows: nothing is selected there, → opens, ← folds, ↵ does the other of the
  two, a reader hears the line; a press on a row, or the keys gone elsewhere, leaves it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_list_hands.py
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import drawn, group, press, pushed                # the list, line by line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import sent, watch                              # what the page sends
from tests.e2e.sessions_menu_page import TO_LIST                            # the keys to the list
from tests.e2e.test_by_cli_page import by_cli                                # the list by CLI, and back
from tests.e2e.test_groups_line import FIELD                                 # the name's field
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.forty_rows")                            # the scenes, in this order
BODY = "document.querySelector('#sessions .list-body')"                      # what scrolls
TOP = f"{BODY}.scrollTop"                                                    # where it stands
FOLDS = "JSON.stringify(window.__ade.state().groups.map((g) => [g.id, g.folded]))"  # every line's, as pushed
FRONT = "window.__ade.state().view.selected"                                 # who is in front
DOTS = """[...document.querySelectorAll('#sessions .group-line')].map((e) => [e.classList.contains('folded'),
  [...e.querySelectorAll('.dot')].filter((d) => d.getClientRects().length).length])"""  # folded or not; its dots
SIGHT = """((k) => { const e = document.querySelector(`#sessions [data-key="${k}"]`), b = document.querySelector(
  '#sessions .list-body').getBoundingClientRect(), r = e.getBoundingClientRect();
  return r.top >= b.top - 1 && r.bottom <= b.bottom + 1; })(%s)"""           # an element wholly in sight
AT = """((k) => document.querySelector(`#sessions [data-key="${k}"]`).getBoundingClientRect().top)(%s)"""  # where one is


HEARD = """(() => { const e = document.getElementById(document.getElementById('sessions').getAttribute('aria-activedescendant'));
  return e && [e.dataset.key, e.ariaLabel, e.ariaExpanded, e.classList.contains('stop'),
    document.querySelectorAll('#sessions .stop').length]; })()"""               # what the keys are on, as a reader is told


async def twice(page, key: str) -> None:
    """A double press where the name of a line stands at the first: the hand does not follow what moves."""
    x, y = await page.eval("""((k) => { const b = document.querySelector(`#sessions [data-key="${k}"] .group-name`)
      .getBoundingClientRect(); return [b.left + 12, b.top + b.height / 2]; })(%s)""" % json.dumps(key))
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    for count in (1, 2):                                                     # the desktop counts them
        for kind in ("mousePressed", "mouseReleased"):                       # down, up
            await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "clickCount": count})
        await settle(0.15)                                                   # the first one's fold is drawn


def test_a_double_press_on_a_groups_name_renames_it(tmp_path, request):
    # Catches: a field that opens for one press; a fold left the other way; the row that came under the pointer opened by
    # the second press; a heading with a field.
    async def checks(person, _app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        first = await group(page, order[4], order[5], name="Release")
        last = await group(page, *order[-6:], name="Last")                   # six at the end of a list that scrolls
        shut = await group(page, order[8], order[9], name="Shut", folded=True)
        await page.eval(f"{BODY}.scrollTop = 1e6"); await settle(0.4)        # its end: the fold moves the line
        await watch(page)
        before, front = await page.eval(FOLDS), await page.eval(FRONT)
        for id, name in ((last, "Last"), (first, "Release"), (shut, "Shut")):
            await page.eval(f"document.querySelector('[data-key={json.dumps(id)}]').scrollIntoView({{block: 'nearest'}})")
            await settle(0.7)                                                # another press than the one before
            await twice(page, id)
            await until(page, f"({FIELD} || [])[0] === {json.dumps(name)}")  # its name, to be typed
            assert await page.eval(FIELD) == [name, 0, len(name), True]      # all of it selected, the keys in it
            await until(page, f"{FOLDS} === {json.dumps(before)}")           # folded or open as it was
            await page.send("Input.insertText", {"text": f"{name} two"})
            await person.key("Enter")
            await until(page, f"window.__ade.state().groups.some((g) => g.name === {json.dumps(name + ' two')})")
        assert await page.eval(FRONT) == front and await sent(page, "select") == []  # nobody was opened
        await by_cli(page)
        await page.eval(f"{BODY}.scrollTop = 0"); await settle(0.4)
        before = await page.eval(FOLDS)
        await twice(page, "cli:")
        await until(page, f"{FOLDS} === {json.dumps(before)}")               # folded, and open again
        assert await page.eval(FIELD) is None                                # it is the CLI's own name
    run_pair(tmp_path, request, SCENES, checks)


def test_a_change_of_what_is_shown_begins_at_the_first_row_and_a_push_moves_nothing(tmp_path, request):
    # Catches: a list left in its middle after a filter or a change of grouping; one that jumps by itself, or under a
    # name that is typed.
    async def checks(person, _app):
        page, wrong = person.page, []
        await unfolded(person)
        order = await pushed(page)
        id = await group(page, order[4], order[5], name="Release")
        assert len(await pushed(page)) >= 40

        async def far() -> None:
            """The list scrolled down by the person."""
            await page.eval(f"{BODY}.scrollTop = 150"); await settle(0.15)
        for name, args in (("filter", {"text": "the"}), ("filter", {"text": ""}), ("filter-working", {"on": True}),
                           ("filter-working", {"on": False}), ("filter-folder", {"folder": "~/guide"}),
                           ("filter-folder", {}), ("filter", {}),
                           ("filter-source", {"source": "codex", "shown": False}), ("filter-source", {"source": "codex", "shown": True}),
                           ("setting", {"name": "by_cli", "value": "on"}), ("setting", {"name": "by_cli", "value": "off"})):
            await far()
            answer = await command(page, name, args); await settle(0.3)
            if not answer["ok"] or await page.eval(TOP) > 0.5:
                wrong.append((name, args, answer, await page.eval(TOP)))
        assert not wrong, wrong
        await page.eval(f"{BODY}.scrollTop = 400"); await settle(0.3)
        seen = order[16]                                                     # one in the middle of what is in sight
        assert await page.eval(SIGHT % json.dumps(seen))
        at = await page.eval(AT % json.dumps(seen))
        for name, args in (("group-set", {"group": id, "name": "Another"}), ("group-set", {"group": id, "folded": True}),
                           ("move", {"session": order[-1], "after": order[3]}), ("group-set", {"group": id, "folded": False})):
            assert (await command(page, name, args))["ok"]; await settle(0.3)
            assert abs(await page.eval(AT % json.dumps(seen)) - at) < 1, (name, args)  # the rows in sight stand still
        await page.eval(f"{BODY}.scrollTop = 400"); await settle(0.7)
        await page.eval(f"document.querySelector('[data-key={json.dumps(id)}]').scrollIntoView()"); await settle(0.7)
        await twice(page, id); await until(page, FIELD)                      # a name is typed
        there = await page.eval(TOP)
        assert there > 1 and (await command(page, "filter-source", {"source": "agy", "shown": False}))["ok"]; await settle(0.3)
        assert await page.eval(TOP) > 1 and await page.eval(FIELD)           # as it is
    run_pair(tmp_path, request, SCENES, checks)


def test_a_folded_line_has_the_dot_and_says_who_is_opened_under_it(tmp_path, request):
    # Catches: a dot on an open line beside its rows' own; a line unfolded by a session that is opened from elsewhere, or
    # left out of sight.
    async def checks(person, _app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        id = await group(page, *order[-3:], name="Last", folded=True)        # at the end of a list that scrolls
        await by_cli(page)
        lines = [one for one in await drawn(page) if one[0] == "line"]
        dots = await page.eval(DOTS)
        assert len(dots) == len(lines) > 5 and all(n == int(shut) for shut, n in dots), dots  # one each, folded alone
        assert [shut for shut, _ in dots].count(True) == 1
        await by_cli(page, "off")
        await command(page, "select", {"session": order[0]}); await until(page, f"{FRONT} === {json.dumps(order[0])}")
        await settle(0.3)
        assert not await page.eval(SIGHT % json.dumps(id))                   # far below
        await command(page, "select", {"session": order[-2], "open": True})  # as a notice, or the box, opens it
        await until(page, "!!document.querySelector('.group-line.folded.front')")
        await settle(0.4)
        assert await page.eval(SIGHT % json.dumps(id))                       # its line in sight, and folded
        assert await page.eval("document.querySelectorAll('#sessions .row.selected').length") == 0
    run_pair(tmp_path, request, SCENES, checks)


def test_the_arrows_stop_at_headings_and_groups(tmp_path, request):
    # Catches: a line that no arrow reaches or that a reader is not told; a session opened by passing over a line; → or ←
    # that folds another; a line that stays lit once a row is pressed or the keys are gone; a stop out of sight.
    async def checks(person, _app):
        page = person.page
        await unfolded(person)
        mine = await page.eval("window.__ade.state().rows.filter((r) => !r.source).map((r) => r.key)")  # one account's
        await group(page, mine[1], mine[2], name="Release"); await by_cli(page)
        lines = [one["id"] for one in await page.eval("window.__ade.state().groups.map((g) => ({id: g.id, under: g.under}))")
                 if one["id"].startswith("group:")]
        part = lines[0]                                                      # the group under its heading
        await command(page, "select", {"session": mine[1]}); await until(page, f"{FRONT} === {json.dumps(mine[1])}")
        await page.eval(TO_LIST); await settle(0.3); await watch(page)
        await person.key("ArrowUp"); await settle(0.3)
        on = await page.eval(HEARD)
        assert [on[0], *on[2:]] == [part, "true", True, 1] and on[1].startswith("Release, 2 sessions"), on
        assert await page.eval(FRONT) == mine[1] and await sent(page, "select") == []  # nothing opened by it
        await person.key("ArrowLeft"); await until(page, f"({HEARD} || [])[2] === 'false'")  # folded, still there
        await person.key("ArrowRight"); await until(page, f"({HEARD} || [])[2] === 'true'")
        await person.key("Enter"); await until(page, f"({HEARD} || [])[2] === 'false'")  # the other way
        await person.key("ArrowLeft"); await until(page, f"{FOLDS}.includes('[\"cli:\",true]')")  # the heading over it
        await settle(0.3)
        assert (await page.eval(HEARD))[0::2] == ["cli:", "false", 1]        # and on it now: the group's line is gone
        await page.eval(f"{BODY}.scrollTop = 1e6"); await settle(0.3)
        await person.key("ArrowDown"); await settle(0.4)                     # from the folded heading: the next one
        there = (await page.eval(HEARD))[0]
        assert there.startswith("cli:") and there != "cli:" and await page.eval(SIGHT % json.dumps(there))  # in sight
        await person.key("ArrowDown"); await until(page, f"{FRONT} !== {json.dumps(mine[1])}"); await settle(0.3)
        assert await page.eval("document.querySelector('#sessions .stop')") is None  # on a row now
        await person.key("ArrowUp"); await settle(0.3); assert (await page.eval(HEARD))[0] == there
        await page.eval("window.__ade.focus()"); await settle(0.3)           # the keys to the terminal
        assert await page.eval("document.querySelector('#sessions .stop')") is None
    run_pair(tmp_path, request, SCENES, checks)
