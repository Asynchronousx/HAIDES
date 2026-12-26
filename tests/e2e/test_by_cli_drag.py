"""The session list by CLI moved by hand, in the real page over the fake app; every press, key and drag is a real one.

- A session is carried under its own heading, over loose ones and into a group there, and stops at the heading's two
  ends however far the hand goes; nothing of another heading makes way for it, and none of them is lit under it.
- Held over another of its heading it makes a group there. A group with sessions of two CLIs has a part under each: a
  part is carried, and the whole group with it; a hold over it takes its line alone.
- A heading is carried by its line, over whole headings; it opens again as it was, and the row of signs has its order.
- The edit mode's arrows and the keys do the same, one place at a time. Back in one list: every session once.
"""
import asyncio                                                               # a slide's time
import json                                                                  # values, compared as text

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import ALT                                                # a modifier
from tests.e2e.groups_page import SCENES, drawn, group, keys, point, press, pushed  # the list, line by line
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import at_rest, sent, watch                     # nothing held; the commands sent
from tests.e2e.sessions_menu_page import TO_LIST                             # the keys to the list
from tests.e2e.settings_page import into_view                                # a line to press, in sight
from tests.e2e.test_by_cli_page import by_cli                                # the setting, drawn
from tests.e2e.test_cli_row import ROBOT                                     # the row of signs
from tests.e2e.test_groups_drag import HELD, PLACED, carry, near             # a hand that carries; where all stands
from tests.e2e.test_groups_look import picture                               # a picture of the bar alone
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LIT = "!!document.querySelector('.to-group')"                      # a row the held one may go with
LINES = "[...document.querySelectorAll('#sessions .group-line')].map((e) => e.dataset.key)"  # from the top
SIGNS = "[...document.querySelectorAll('#sessions .cli-signs .cli-tog')].map((e) => e.ariaLabel || e.title)"  # in the row
OF = "window.__ade.state().rows.filter((r) => r.in_group === %s).map((r) => r.key)"  # who stands loose under one
LIFTED = """((e) => { const c = getComputedStyle(e), b = getComputedStyle(e, '::before');
  return [b.backgroundColor, b.outline, c.zIndex, c.clipPath, c.boxShadow, b.filter, b.opacity]; })(
  document.querySelector('#sessions .held'))"""                              # the held one's ground, line and shadow
FIRST = "cli:"                                                               # the first heading


def under(order: list, account: str) -> list:
    """The rows of an account, in an order pushed."""
    return [key for key in order if key.rpartition("/")[0] == account]       # the usual one's have no name


async def lift(page, key: str, to: float) -> tuple:
    """Take one, carry it to the height `to`, and let it go: how it stood, the held one's look, whether one was lit."""
    hand = await carry(page, key, to)
    seen = await page.eval(PLACED), await page.eval(HELD), await page.eval(LIT)
    await hand.let_go(); await at_rest(page); await asyncio.sleep(0.2)
    return seen


def test_a_session_moves_under_its_own_heading_and_stops_at_its_ends(tmp_path, request):
    # Catches: a session under another CLI's heading; a heading that makes way; a hold armed over another CLI's row; a gap
    # that is not where it lands.
    async def checks(person, app):
        page = person.page
        await unfolded(person); await by_cli(page)
        order = await pushed(page); mine, work = under(order, ""), under(order, "claude@work")
        await watch(page)
        _x, y = await point(page, mine[4])
        before, held, _lit = await lift(page, mine[2], y + 20)               # past two of its own
        after = await page.eval(PLACED); now = await pushed(page)
        assert not near(before, after, (mine[2],)) and held[0] == mine[2]
        assert under(now, "") == [*mine[:2], *mine[3:5], mine[2], *mine[5:]] and under(now, "claude@work") == work
        asked = await sent(page, "move")
        assert len(asked) == 1 and set(asked[0]["args"].values()) & set(mine)  # beside one of its own
        await command(page, "group-set", {"group": FIRST, "folded": False})
        x, far = await point(page, work[2]); hand = await carry(page, mine[3], far)  # far over the next heading's rows
        await asyncio.sleep(0.8)                                             # longer than a hold needs
        stop, lit = await page.eval(PLACED), await page.eval(LIT)
        end = await page.eval("document.querySelector('.group-line[data-key=\"cli:claude@work\"]').getBoundingClientRect().top")
        foot = await page.eval("document.querySelector('#sessions .held').getBoundingClientRect().bottom")
        await picture(person, "by-cli-row-held", (390, 560))
        await hand.let_go(); await at_rest(page)
        assert not lit and foot <= end + 1, (foot, end)
        assert under(await pushed(page), "")[-1] == mine[3] and under(await pushed(page), "claude@work") == work
        assert not near(stop, await page.eval(PLACED), (mine[3],))
    run_pair(tmp_path, request, SCENES, checks)


def test_a_group_is_made_under_a_heading_and_one_of_two_clis_moves_as_one(tmp_path, request):
    # Catches: every drag stopped by an id drawn twice; a part carried without the rest; a line's fold, name or pin that is
    # one part's; a group of two CLIs by a hold.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page); mine, work = under(order, ""), under(order, "claude@work")
        await group(page, mine[2], work[2], name="Release")                  # of two CLIs
        await by_cli(page)
        here, there = "group:1@cli:", "group:1@cli:claude@work"
        assert [one for one in await page.eval(LINES) if one.startswith("group:")] == [here, there]
        await picture(person, "by-cli-mixed-group", (390, 700))
        rows = await page.eval(OF % json.dumps(FIRST)); _x, y = await point(page, rows[-1])
        hand = await carry(page, here, y + 4); shown = await page.eval(PLACED)  # its part, to the end of its heading
        await hand.let_go(); await at_rest(page); await asyncio.sleep(0.2)
        now = await pushed(page)
        assert under(now, "")[-1] == mine[2] and sorted(now) == sorted(order) and shown["els"][FIRST]
        await into_view(page, f"#sessions .group-line[data-key='{there}']")
        await press(page, there, ".group-name"); await until(page, "document.querySelectorAll('#sessions .group-line.folded').length === 2")
        await into_view(page, f"#sessions .group-line[data-key='{here}']")
        await press(page, here, ".group-name"); await until(page, "!document.querySelector('#sessions .group-line.folded')")
        rows = await page.eval(OF % json.dumps(FIRST)); await into_view(page, f"#sessions .group-line[data-key='{FIRST}']")
        _x, y = await point(page, rows[2])
        hand = await carry(page, rows[3], y); await until(page, "!!document.querySelector('.to-group')")
        await hand.let_go(); await at_rest(page)                             # held over another of its heading
        await until(page, "!!document.querySelector('.group-field')"); await person.key("Escape")
        made = await page.eval("window.__ade.state().groups.find((g) => g.id.startsWith('group:2')).id")
        assert made == "group:2@cli:" and await page.eval(OF % json.dumps(made)) == rows[2:4]
        await by_cli(page, "off")
        last = await pushed(page)
        assert sorted(last) == sorted(order) and len(await keys(page)) == len(order)  # nothing lost, nothing doubled
        assert [one[1] for one in await drawn(page) if one[0] == "line"].count("Release") == 1  # one line again
    run_pair(tmp_path, request, SCENES, checks)


def test_a_heading_is_carried_whole_and_the_signs_follow(tmp_path, request):
    # Catches: a heading that takes a session along or loses one, stays closed, is dropped in another, or snaps back,
    # or cannot be told from one at rest while it is carried.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await press_head(person, ROBOT); await by_cli(page); await settle(0.4)
        lines, order, signs = await page.eval(LINES), await pushed(page), await page.eval(SIGNS)
        await command(page, "group-set", {"group": FIRST, "folded": True}); await settle(0.4)
        await watch(page)
        rows = under(order, "claude@work"); _x, low = await point(page, rows[-1])
        hand = await carry(page, FIRST, low + 30); await asyncio.sleep(0.3)  # under all of the next one's
        await picture(person, "by-cli-heading-held", (390, 700))
        look = await page.eval(LIFTED)
        await hand.let_go(); await at_rest(page); await asyncio.sleep(0.2)   # it is carried as its line, and opens again
        _x, y = await point(page, rows[1]); hand = await carry(page, rows[1], y + 30); await asyncio.sleep(0.3)
        row = await page.eval(LIFTED); await person.key("Escape"); await hand.let_go(); await at_rest(page)
        assert look == row and look[0] != "rgba(0, 0, 0, 0)" and "solid" in look[1], (look, row)  # lifted as a row is
        now = await page.eval(LINES)
        assert now == ["cli:claude@work", FIRST, *lines[2:]] and len(await sent(page, "group-move")) == 1
        await command(page, "group-set", {"group": FIRST, "folded": False}); await settle(0.4)
        assert sorted(await pushed(page)) == sorted(order) and under(await pushed(page), "") == under(order, "")
        hand = await carry(page, "cli:claude@work", 690); await person.key("Escape"); await hand.let_go(); await at_rest(page)
        assert await page.eval(LINES) == now                                 # put back
        await press_head(person, ".pencil"); await until(page, "!!document.querySelector('#sessions.editing')"); await settle(0.4)
        await press(page, "cli:claude@work", ".row-move:last-child"); await settle(0.5)
        assert (await page.eval(LINES))[:2] == [FIRST, "cli:claude@work"]    # an arrow: one heading down
        await command(page, "group-move", {"group": "cli:codex", "before": under(order, "")[0]}); await settle(0.5)
        first = (await page.eval(SIGNS))[0]
        assert signs[0].startswith("Claude Code") and first.startswith("Codex"), (signs, first)
        await picture(person, "by-cli-headings-moved", (390, 700))
    run_pair(tmp_path, request, SCENES, checks)


def test_the_keys_stop_at_the_headings_ends(tmp_path, request):
    # Catches: a key that takes a session to another heading, or says nothing was in sight.
    async def checks(person, app):
        page = person.page
        await unfolded(person); await by_cli(page)
        mine = under(await pushed(page), "")
        await command(page, "select", {"session": mine[-2]}); await settle(0.4)
        await watch(page); await page.eval(TO_LIST)
        for _ in range(3):
            await person.key("ArrowDown", ALT); await settle(0.4)
        assert under(await pushed(page), "") == [*mine[:-2], mine[-1], mine[-2]] and len(await sent(page, "move")) == 1
    run_pair(tmp_path, request, SCENES, checks)
