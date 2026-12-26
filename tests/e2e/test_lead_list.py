"""What the list says of the session that leads the others, in headless Chrome on the fake app with sessions of five CLIs:
who leads by the real commands, how the orders stand told by the scene `leading`. No session is started.

- The sign on the row, after the pin, before the dot or the window's sign in its place: by hand, in a group (a folded one hides it), by CLI, in
  the switcher; in the accent, its eyes red, asked something or not; the dot stays where every dot is, in a narrow
  list at zoom 140 too. A screen reader has it in words, a second window draws the same.
- The box at a rest of the pointer: who leads, by whom one is led, and once that the app's end stopped a leading.
- The lens: «Leading» beside «Working» while one leads, the one that leads first; the words that find the same; gone with
  the leading.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_lead_list.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import on_row, windowed                            # a point on a row; a page that has windows
from tests.e2e.cdp import CTRL                                               # a modifier's bit
from tests.e2e.facts_page import row_facts                                   # a row's box, in words
from tests.e2e.groups_page import drawn as listed, group                     # the list, line by line
from tests.e2e.lead_page import LEAD, ROLE, ROWS, SCENES, in_front, leads, tells
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command; a pause
from tests.e2e.row_drag_page import sent, watch                              # every command sent
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.switcher_page import chord, opened                            # the switcher
from tests.e2e.test_by_cli_page import by_cli                                # the setting, drawn
from tests.e2e.test_row_apart import FACTS, HEARD, pressed_with              # the box; a reader's words; Ctrl and a press
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW, ENTRY = "#sessions .row[data-key]", ".switcher .switch-entry"           # the two lists
SIGNS = """((root) => Object.fromEntries([...document.querySelectorAll(root)].map((r) => [r.dataset.key,
    [...r.querySelectorAll('.pin-mark, .out-mark, .lead-mark, .dot')].filter((e) => e.getClientRects().length)
      .sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left)
      .map((e) => (e.matches('.dot') ? 'dot' : e.matches('.out-mark') ? 'window' : e.matches('.lead-mark') ? 'lead' : 'pin'))])
  .filter(([, one]) => one.includes('lead'))))(%s)"""                        # each row that has the sign: its marks in order
LOOK = """((k) => { const r = document.querySelector(`#sessions .row[data-key="${k}"]`), m = r.querySelector('.lead-mark'),
  box = m.getBoundingClientRect(), n = r.querySelector('.name'); return { colour: getComputedStyle(m).color, eyes: getComputedStyle(m.querySelector(".cells-e")).fill,
    size: [box.width, box.height], cut: n.scrollWidth > n.clientWidth, over: n.getBoundingClientRect().right > box.left }; })(%s)"""
DOTS = "[...new Set([...document.querySelectorAll('#sessions .row[data-key] .dot')].filter((e) => e.getClientRects().length).map((e) => Math.round(e.getBoundingClientRect().left)))]"
OFFER = """[...document.querySelectorAll('#sessions .filter-folder')].slice(0, 2).map((e) => [e.textContent,
  e.querySelector('.icon').dataset.icon, e.querySelector('.icon').getBoundingClientRect().width])"""
CHIP = "(e => e.hidden ? null : [e.textContent, e.querySelector('.icon').dataset.icon, e.title])(document.querySelector('.filter-chip'))"
ONLY = "window.__ade.state().view.only_leading"
COLOURS = """[...document.querySelectorAll('.filter-chip .icon, .filter-folder .icon, .row-facts .icon')].filter((e) =>
  e.getClientRects().length && e.dataset.icon === 'lead').map((e) => getComputedStyle(e).color)"""  # beside the words
STILL = "getComputedStyle(document.querySelector('.lead-ctl .icon')).transitionProperty"


def signs(root: str) -> str:
    """The marks of the rows that have the sign, as a page script."""
    return SIGNS % json.dumps(root)


async def row_sign(person, one: dict, seen: dict, tmp) -> None:
    """The row in each order the list has, in the switcher, and in the edit of a push."""
    page, lead = person.page, one["lead"]
    await leads(page, lead)
    await settle(0.3)
    seen["by hand"], seen["look"] = await page.eval(signs(ROW)), await page.eval(LOOK % json.dumps(lead))
    seen["dots"] = await page.eval(DOTS)
    await pressed_with(page, lead, CTRL)                                     # in a window of its own
    await until(page, f"({signs(ROW)})[{json.dumps(lead)}].includes('window')")
    seen["with a window"] = await page.eval(signs(ROW))
    await person.shot("lead-11-row")
    tells(tmp, orders=3, given={one["next"]: "working", one["led"][0]: "asks_you", one["led"][1]: "read"},
          needs=["account", one["next"]])
    await until(page, f"{LEAD}.needs")
    await settle(0.2)
    seen["asks"] = [(await page.eval(LOOK % json.dumps(lead)))["colour"], await page.eval(
        f"window.__ade.state().rows.find((r) => r.key === {json.dumps(lead)}).orange")]
    seen["heard"] = [await page.eval(HEARD % json.dumps(key)) for key in (lead, one["next"], one["led"][1])]
    tells(tmp, orders=3, given={one["next"]: "working", one["led"][0]: "asks_you", one["led"][1]: "read"})
    await until(page, f"{LEAD}.needs === null")
    seen["heard then"] = await page.eval(HEARD % json.dumps(lead))
    await by_cli(page)
    seen["by cli"] = await page.eval(signs(ROW))
    await by_cli(page, "off")
    await chord(page)
    await opened(page)
    seen["switcher"] = await page.eval(signs(ENTRY))
    await person.shot("lead-12-switcher")
    await person.key("Escape")


async def box(person, one: dict, seen: dict) -> None:
    """What the box says, of each and as drawn."""
    page = person.page
    facts = await row_facts(page)
    seen["facts"] = [facts[one["lead"]].get("leads"), facts[one["next"]].get("led by"), facts[one["led"][0]].get("led by"),
                     facts[one["led"][1]].get("led by"), facts[one["next"]].get("leads")]
    x, y = await on_row(page, one["next"])
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + 3, "y": y})
    seen["box"] = await until(page, FACTS)
    await person.shot("lead-13-box")
    x, y = await on_row(page, one["lead"])
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + 3, "y": y})
    await until(page, f"({FACTS} || '').includes('at work')")
    seen["colours"] = [await page.eval(COLOURS)]
    await person.shot("lead-13-box-lead")
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 700})


async def lens(person, one: dict, seen: dict, tmp) -> None:
    """The offer; the line pressed; let go; typed; the leading's end."""
    page = person.page
    await press_head(person, ".filter-ctl")
    await until(page, "!!document.querySelector('#sessions .filter-folder')")
    await settle(0.4)
    seen["offer"] = await page.eval(OFFER)
    seen["colours"].append(await page.eval(COLOURS))
    await click(person, "#sessions .filter-folder", "Leading")
    await until(page, f"{ONLY} === true")
    await settle(0.4)
    seen["alone"], seen["chip"] = await listed(page), await page.eval(CHIP)
    seen["colours"].append(await page.eval(COLOURS))
    await person.shot("lead-14-lens")
    assert (await command(page, "setting", {"name": "by_cli", "value": "on"}))["ok"]   # no CLI is named over a flat list
    await until(page, "window.__ade.state().settings.values.by_cli === 'on'"); await settle(0.4)
    seen["alone by cli"] = await listed(page)
    await by_cli(page, "off")
    await click(person, "#sessions .filter-chip")
    await until(page, f"{ONLY} === false")
    for word in ("leading", "leads", "led"):
        await person.type(word)
        await settle(0.6)
        seen[word] = sorted([one[2] for one in await listed(page) if one[0] in ("row", "in")])
        for _ in word:
            await person.key("Backspace")
        await settle(0.4)
    await person.key("ArrowDown")                                            # «Working», then «Leading»
    await person.key("ArrowDown")
    await person.key("Enter")
    await until(page, f"{ONLY} === true")
    tells(tmp, orders=2, given={one["next"]: "answered", one["led"][0]: "working"})
    await until(page, "window.__ade.state().search.keys.length === 2")
    await settle(0.2)
    seen["followed"] = await listed(page)
    assert (await command(page, "lead-off"))["ok"]
    await until(page, f"{ONLY} === false")
    await settle(0.4)
    seen["ended"] = [await page.eval(CHIP), [line[0] for line in await page.eval(OFFER)],
                     await page.eval("window.__ade.state().search.keys.length === window.__ade.state().rows.length")]
    await person.key("Escape")


async def in_groups(person, one: dict, seen: dict) -> None:
    """The one that leads in a group: open, folded with another in front, folded and in front; the list narrow."""
    page, lead = person.page, one["led"][2]
    id = await group(page, lead, one["led"][1], name="Two")
    await leads(page, lead)
    seen["in a group"] = await page.eval(signs(ROW))
    await in_front(page, one["next"])
    assert (await command(page, "group-set", {"group": id, "folded": True}))["ok"]
    await settle(0.4)
    seen["folded"] = await page.eval(signs(ROW))
    await in_front(page, lead)
    await settle(0.3)
    seen["folded, in front"] = await page.eval(signs(ROW))
    assert (await command(page, "group-set", {"group": id, "folded": False}))["ok"]
    assert (await command(page, "widths", {"bar": 240}))["ok"]
    assert (await command(page, "zoom", {"percent": 140}))["ok"]
    await settle(0.6)
    seen["narrow"] = [await page.eval(LOOK % json.dumps(lead)), await page.eval(DOTS)]
    await person.shot("lead-15-narrow")
    assert (await command(page, "zoom", {"percent": 100}))["ok"]
    assert (await command(page, "lead-off"))["ok"]


async def stopped(person, one: dict, seen: dict, tmp) -> None:
    """A leading that the app's end stopped, said once; less motion."""
    page = person.page
    tells(tmp, stopped=one["next"])
    await until(page, f"({LEAD} || {{}}).stopped === true")
    await settle(0.2)
    seen["no sign"] = await page.eval(signs(ROW))
    x, y = await on_row(page, one["next"])
    await watch(page)
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + 3, "y": y})
    seen["stopped"] = await until(page, FACTS)
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 700})
    await until(page, f"{LEAD} === null")
    seen["once"] = [[c["name"] for c in await sent(page)], (await row_facts(page))[one["next"]].get("stopped")]
    moves = await page.eval(STILL)
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    seen["motion"] = [moves, await page.eval(STILL)]


def test_the_list_the_box_and_the_lens_say_who_leads(tmp_path, request):
    """One run."""
    tmp = tmp_path / "app-tmp"
    tmp.mkdir()

    async def checks(person, app):
        await windowed(person.page)
        await unfolded(person)
        page, seen = person.page, {}
        one = seen["one"] = await page.eval(ROWS)
        seen["roles"] = {name: await page.eval(f"{ROLE}({json.dumps(name)})") for name in ("accent", "red")}
        seen["name"] = await page.eval(f"window.__ade.state().rows.find((r) => r.key === {json.dumps(one['lead'])}).name")
        await row_sign(person, one, seen, tmp)
        await box(person, one, seen)
        await lens(person, one, seen, tmp)
        await in_groups(person, one, seen)
        await stopped(person, one, seen, tmp)
        return seen
    seen = run_pair(tmp_path, request, (*SCENES, "apart"), checks, tmp=tmp)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    in_the_list(seen)
    by_the_lens(seen)
    at_the_end(seen)


def in_the_list(seen):
    """The row's sign, the reader's words, the box."""
    one, role, lead, led = seen["one"], seen["roles"], seen["one"]["lead"], seen["one"]["led"]
    # Catches: a sign out of its place, on another row, not as high as an icon, under the name, or that moves the dot.
    assert seen["by hand"] == {lead: ["pin", "lead", "dot"]}
    assert seen["look"] == {"colour": role["accent"], "eyes": role["red"], "size": [27, 16], "cut": False, "over": False}
    assert seen["with a window"] == seen["by cli"] == {lead: ["pin", "lead", "window"]}
    assert seen["switcher"] == {lead: ["lead", "window"]} and len(seen["dots"]) == 1
    # Catches: a question told by a colour alone, or a sign that is lit for something else than leading.
    assert seen["asks"] == [role["accent"], True] and "leads the others and needs you" in seen["heard"][0]
    assert f"led by {seen['name']}" in seen["heard"][1] and "led by" not in seen["heard"][2]
    assert "leads the others," in seen["heard then"] and "needs you" not in seen["heard then"]
    # Catches: a box that says it of a session whose order is over, or counts one that is.
    by = f"«{seen['name']}»"
    assert seen["facts"] == ["2 at work", by, by, None, None] and f"led by {by}" in seen["box"]


def by_the_lens(seen):
    """The offer, the list it leaves, the words typed."""
    one, lead, led = seen["one"], seen["one"]["lead"], seen["one"]["led"]
    # Catches: the sign in another colour in the box, in the lens's line, in the line it leaves.
    assert seen["colours"] == [[seen["roles"]["accent"]]] * 3
    # Catches: a line that is not beside «Working»; the one that leads not first; a group's or a CLI's name over it.
    assert [line[1:] for line in seen["offer"]] == [["activity", 16], ["lead", 27]]
    assert seen["offer"][1][0] == "Leading · 3 sessions" and seen["chip"] == ["Leading", "lead", "Show every session"]
    three = [["row", 1, lead], ["row", 2, one["next"]], ["row", 3, led[0]]]
    assert seen["alone"] == three == seen["alone by cli"]
    trio = sorted([lead, one["next"], led[0]])
    assert seen["leading"] == seen["leads"] == trio and set(trio) <= set(seen["led"])  # «led» stands in other words too
    assert [line[2] for line in seen["followed"]] == [lead, led[0]]
    # Catches: a filter that outlives the leading, or a list left empty.
    assert seen["ended"][0] is None and seen["ended"][2] is True and not any("Leading" in line for line in seen["ended"][1])


def at_the_end(seen):
    """Groups, a narrow list, a leading that ended with the app."""
    led = seen["one"]["led"]
    # Catches: a sign lost in a group, one drawn for a row that a fold hides, a dot moved in a narrow list.
    alone = {led[2]: ["lead", "dot"]}
    assert seen["in a group"] == alone and seen["folded"] == seen["folded, in front"] == {}  # hidden, in front or not
    narrow, dots = seen["narrow"]
    assert (narrow["cut"], narrow["over"], len(dots)) == (True, False, 1)
    # Catches: an old leading drawn as one that goes on; its words said again and again.
    assert seen["no sign"] == {} and "stopped leading when HAIDES closed" in seen["stopped"]
    assert seen["once"] == [["lead-off"], None]
    assert seen["motion"][0] == "color, transform" and seen["motion"][1] in ("none", "all")
