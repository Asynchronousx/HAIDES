"""How the groups look, measured, at the bar's usual width and at 240 px with the zoom at 140, in both palettes:
what gives way on a line is the name alone; the chevron, the names and the numbers stand in the rows' columns; the
selected session's ground spans the bar; the words stay readable where a row waits to be joined.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_groups_look.py --shots DIR     # the six states as pictures too
"""
import asyncio                                                               # how long a row is held
import base64                                                                # a picture, as the browser gives it
from pathlib import Path                                                     # where the pictures go

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import SCENES, group, press, pushed              # groups made; a press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.sessions_menu_page import MENU                                # the menu's entries
from tests.e2e.test_groups_hold import LIT, onto                             # a row held over another
from tests.e2e.test_groups_line import FIELD                                 # the name's field
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LONG = "a made-up name of a group that is longer than any bar the person draws"  # cut wherever it stands
BOXES = """(() => { const list = document.querySelector('#sessions .list-body').getBoundingClientRect();
  const x = (e) => (b => [b.left - list.left, b.right - list.left].map((v) => Math.round(v * 10) / 10))(e.getBoundingClientRect());
  const text = (e) => { const r = document.createRange(); r.selectNodeContents(e); return x(r); };
  const row = (s) => { const e = document.querySelector(`#sessions .row${s}`); return {all: x(e), sign: x(e.querySelector('.cli-sign')),
    name: text(e.querySelector('.name')), dot: x(e.querySelector('.dot'))}; };
  const zoom = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--s14')) / 14;
  return {wide: list.width, zoom, loose: row(':not(.in-group)'), inside: row('.in-group'),
    lines: [...document.querySelectorAll('.group-line')].map((e) => { const p = (s) => e.querySelector(s); return {
      mark: x(p('.group-mark .icon')), name: x(p('.group-name')), cut: p('.group-name').scrollWidth > p('.group-name').clientWidth,
      many: p('.group-count').textContent, count: text(p('.group-count')), need: p('.group-need').getClientRects().length,
      dot: p('.dot').textContent ? x(p('.dot')) : null, tall: e.getBoundingClientRect().height}; })}; })()"""


async def picture(person, name: str, clip: "tuple[int, int] | None" = None) -> None:
    """A picture at twice the size, of the bar alone (it stands 24 px in) when a size is given."""
    where = {} if clip is None else {"clip": {"x": 24, "y": 0, "width": clip[0], "height": clip[1], "scale": 2}}
    got = await person.page.send("Page.captureScreenshot", {"format": "png", **where}, timeout=60)
    (Path(person.dir) / f"{name}.png").write_bytes(base64.b64decode(got["data"]))


def whole(look: dict) -> None:
    """What holds at every width: each part inside the bar, the columns the rows', the name alone cut."""
    zoom, loose, inside = look["zoom"], look["loose"], look["inside"]
    assert abs(inside["sign"][0] - loose["sign"][0] - 14 * zoom) < 1.5 and inside["all"] == loose["all"] == [0, look["wide"]]
    assert abs(inside["name"][0] - loose["name"][0] - 14 * zoom) < 1.5       # a step to the right, the ground whole
    assert inside["dot"] == loose["dot"]                                     # the dots in one column
    second, first = look["lines"][:2]                                        # a folded one that waits; an open one
    assert all(abs(line["name"][0] - loose["name"][0]) < 1.5 for line in (first, second))  # over the loose rows' names
    assert first["many"] == "" and second["many"] == "4 sessions"            # how many, in words, on the folded one alone
    assert second["count"][0] >= second["name"][1] and second["name"][1] - second["name"][0] > 40 * zoom, second  # a word
    assert second["cut"] and not second["need"] and second["dot"][0] > second["count"][1]  # the dot says «needs you»
    assert abs(second["dot"][1] - loose["dot"][1]) < 1                       # in the rows' column of dots


def test_the_line_and_its_sessions_at_two_sizes_and_in_every_look(tmp_path, request):
    # Catches: «needs you» or a count cut by a long name; a chevron, a sign or a dot out of its column; a sheet that
    # holds at one zoom only.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await group(page, order[3], order[4], order[5], name="Release 1.2")
        await group(page, order[0], order[6], order[7], order[8], name=LONG, folded=True)
        await command(page, "select", {"session": order[2]})
        await command(page, "widths", {"bar": 320})
        await settle(0.5)
        whole(await page.eval(BOXES))
        await picture(person, "1-groups-in-the-bar", (320, 900))
        await command(page, "select", {"session": order[4]})                 # selected, in a group
        await settle(0.5)
        whole(await page.eval(BOXES))
        await picture(person, "8-selected-in-a-group", (320, 900))
        await command(page, "palette", {"name": "haides-light"})
        await settle(0.5)
        whole(await page.eval(BOXES))
        await picture(person, "7-light")
        await command(page, "palette", {"name": "haides"})
        await command(page, "zoom", {"percent": 140})
        await command(page, "widths", {"bar": 240})
        await settle(0.6)
        whole(await page.eval(BOXES))
        await picture(person, "4-bar-240-zoom-140", (336, 900))
    run_pair(tmp_path, request, SCENES, checks)


def test_the_row_held_over_the_name_and_the_menu(tmp_path, request):
    # Catches: a row that waits to be joined with nothing to see; a field that moves the name's first letter; words under
    # the held row's edge.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await command(page, "widths", {"bar": 320})
        await settle(0.5)
        hand = await onto(page, order[6], order[4])
        await until(page, LIT, 1.5)
        await asyncio.sleep(0.2)
        ground = await page.eval("""(([t, h]) => [getComputedStyle(t).backgroundColor !== getComputedStyle(document.body)
          .backgroundColor, getComputedStyle(t).boxShadow.includes('inset'),
          [...h.querySelectorAll('*')].every((e) => e.getBoundingClientRect().bottom <= h.getBoundingClientRect().bottom)])(
          ['.to-group', '.held'].map((s) => document.querySelector(`#sessions ${s}`)))""")
        assert ground == [True, True, True]                                  # its ground, its edge; no taller row
        await picture(person, "2-held-over-a-session", (320, 900))
        await hand.let_go()
        await until(page, FIELD)
        await settle(0.4)
        left = "((e) => Math.round(e.getBoundingClientRect().left + parseFloat(getComputedStyle(e).paddingLeft)))"
        at = await page.eval(f"{left}(document.querySelector('.group-field'))")  # where the typed text begins
        await picture(person, "3-just-made-named", (320, 900))
        await person.key("Escape")
        assert await page.eval(f"{left}(document.querySelector('.group-name'))") == at  # where the name does
        await press(page, order[4], button="right")
        await until(page, MENU)
        await picture(person, "6-menu-of-a-grouped-session")
        await person.key("Escape")
    run_pair(tmp_path, request, SCENES, checks)


def test_with_an_account_left_out_a_group_counts_the_sessions_that_are_listed(tmp_path, request):
    # Catches: a count or a «needs you» of sessions nobody sees; an empty line for a group with none listed; a menu
    # without the groups while one is left out.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        rows = await page.eval("((s) => s.rows.map((r) => [r.key, r.source ?? s.sources[0].id, r.orange]))"
                               "(window.__ade.state())")
        other = rows[0][1]                                                   # the account to leave out
        gone, stay = [[r[0] for r in rows if (r[1] == other) is out and not r[2]] for out in (True, False)]
        waits = rows[0][0]                                                   # it needs the person, and is left out
        await group(page, stay[1], stay[2], gone[1], waits, name="Release 1.2", folded=True)
        await group(page, gone[2], gone[3], name="Left out")
        await command(page, "select", {"session": stay[0]})
        await command(page, "widths", {"bar": 320})
        await command(page, "filter-clis", {"on": True})
        lines = "[...document.querySelectorAll('.group-line')].map((e) => ['name', 'count', 'need']"\
            ".map((s) => e.querySelector(`.group-${s}`).textContent))"
        await until(page, f"{lines}.length === 2")
        assert ["Release 1.2", "4 sessions", "needs you"] in await page.eval(lines)
        await command(page, "filter-source", {"source": other, "shown": False})
        await until(page, f"{lines}.length === 1")                           # one has nobody listed
        assert await page.eval(lines) == [["Release 1.2", "2 sessions", ""]]
        await settle(0.4)
        await picture(person, "9-one-account-left-out", (320, 900))
        await press(page, stay[0], button="right")
        await until(page, MENU)
        assert "Take out of the group" in await page.eval(MENU) or "Add to a group" in await page.eval(MENU)
        await person.key("Escape")
        await command(page, "filter-source")
        await until(page, f"{lines}.length === 2")                           # as it was
    run_pair(tmp_path, request, SCENES, checks)
