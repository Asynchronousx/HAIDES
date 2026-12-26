"""The session list under one heading for each CLI (`by_cli`), in the real page over the fake app; every press, key and
drag is a real one of the browser.

- Off by default; the control after the row's signs, or Settings, turns it on and off; it is always there, and with one
  account it draws one heading. Each heading has its CLI's
  sign and one word: the CLI's name, or its account's own where the CLI has several, the same in every width; folded, how
  many. The rows under it begin under its sign and carry none; a group there has its arrow
  under the sign, and its own sessions alone stand a step in, under its name. The row of signs stays as it is.
- A press folds a heading, ← → too; folded it says who needs you, and that opens it; ↑ ↓ and the numbers go as drawn;
  a heading has no name to edit, and a menu of two entries.
- A look by CLI and back: groups, order and folds as they were (what is moved there: `test_by_cli_drag.py`).
- Two CLIs that nobody drew a sign for stand under «Others»; one of them alone under its own name.
"""
import json                                                                  # values, compared as text

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import SCENES, drawn, group, press, pushed        # the list, line by line
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.sessions_menu_page import MENU, TO_LIST                       # the menu's entries; the keys to the list
from tests.e2e.settings_page import click, into_view, unfold                 # a real press on an element; a row to press
from tests.e2e.test_groups_look import picture                               # a picture of the bar alone
from tests.e2e.test_cli_row import DRAWN, ROBOT, SEVEN, TWO, stands          # the row of signs, its place; other scenes
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
BY = "#sessions .cli-by"                                                     # the control
ON, OFF = (f"window.__ade.state().settings.values.by_cli === '{value}' && "
           f"{sign}document.querySelector('#sessions .group-sign')" for value, sign in (("on", "!!"), ("off", "!")))
HEADS = """[...document.querySelectorAll('#sessions .group-line')].map((e) => { const t = (s) => e.querySelector(s)?.textContent ?? '',
  b = (n) => n.getBoundingClientRect(), sign = e.querySelector('.group-sign .cli-sign');
  return { id: e.dataset.key, name: t('.group-name'), n: Number((e.ariaLabel || '').match(/, (\\d+) session/)?.[1]), need: t('.group-need'),
    drawn: Boolean(sign.querySelector('path')), wide: b(sign).width, left: Math.round(b(e.querySelector('.group-name')).left), ink: getComputedStyle(sign).color,
    step: e.previousElementSibling?.className ?? '', said: e.ariaLabel, title: e.title, open: e.ariaExpanded,
    whole: ((a) => a.scrollWidth <= a.clientWidth)(e.querySelector('.group-name')), arrows: e.querySelectorAll('.row-move, .pin-mark').length }; })"""
ROWS = """[...document.querySelectorAll('#sessions .row[data-key]')].map((e) => ({ in: e.classList.contains('in-group'),
  left: Math.round(e.querySelector('.name').getBoundingClientRect().left),
  sign: [...e.querySelectorAll('.cli-sign')].filter((s) => s.getClientRects().length).length }))"""
TEXT = """(() => { const e = document.createElement('i'); e.style.color = 'var(--text)'; document.body.append(e);
  const c = getComputedStyle(e).color; e.remove(); return c; })()"""
PLACES = """(() => { const list = document.querySelector('#sessions').getBoundingClientRect().left;
  const at = (e) => e && Math.round(e.getBoundingClientRect().left - list), all = (s) => [...new Set([...document.querySelectorAll('#sessions ' + s)].map(at))].sort();
  const pad = (e) => Math.round(parseFloat(getComputedStyle(e).paddingLeft)), group = [...document.querySelectorAll('#sessions .group-line')].find((e) => !e.querySelector('.group-sign .cli-sign'));
  return { sign: at(document.querySelector('#sessions .group-sign .cli-sign')), loose: all('.row[data-key]:not(.in-group) .name'),
    more: pad(document.querySelector('#sessions .list-more')), arrow: at(group.querySelector('.group-mark')), name: all('.group-line .group-name'),
    inside: all('.row.in-group .name'), line: Math.round(parseFloat(getComputedStyle(document.querySelector('#sessions .row.in-group'), '::after').left)) }; })()"""  # from the bar's left
CONTROL = """(() => { const e = document.querySelector('#sessions .cli-by'); return e && { on: e.ariaPressed, hint: e.title,
  ink: getComputedStyle(e).color, wide: e.querySelector('svg').getBoundingClientRect().width,
  last: e.nextElementSibling.matches('.cli-more') && !e.nextElementSibling.nextElementSibling }; })()"""  # «add» comes after it
HAND = """JSON.stringify([window.__ade.state().rows.map((r) => [r.key, r.in_group, r.pinned, r.number]), window.__ade.state().groups])"""
ROW_OF_ONE = "[...document.querySelectorAll('#sessions .cli-signs > * > *')].map((e) => e.classList[0])"  # what stands in it
SHORT = """(() => { const text = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().width; };
  const drawn = (e) => e.getClientRects().length > 0, whole = (e) => !drawn(e) || text(e) <= e.getBoundingClientRect().width + 0.5;
  const robot = document.querySelector('#sessions .cli-tog-name');
  return [!robot || whole(robot), [...document.querySelectorAll('#sessions .group-line')].map((e) => { const n = e.querySelector('.group-name');
    return { name: drawn(n) && n.textContent, whole: whole(n), hint: e.title }; })]; })()"""
LONG = "the shared one of the shop"                                          # an account's long name
SIX = [("cli:", "personal", "Claude Code · personal"), ("cli:claude@work", "work", "Claude Code · work"),
       ("cli:codex", "Codex", ""), ("cli:opencode", "OpenCode", ""), ("cli:agy", "Antigravity", ""),
       ("cli:your-cli", "your-cli", "")]                                     # each one's word, and what its hint adds


async def by_cli(page, value: str = "on") -> None:
    """The setting changed as the page does, and drawn."""
    assert (await command(page, "setting", {"name": "by_cli", "value": value}))["ok"]
    await until(page, ON if value == "on" else OFF); await settle(0.4)


async def folded(page, id: str, shut: bool) -> None:
    """Wait until the heading is folded, or open."""
    await until(page, f"document.querySelector('.group-line[data-key={json.dumps(id)}]')"
                      f".classList.contains('folded') === {json.dumps(shut)}")


def test_the_last_control_of_the_row_puts_a_heading_over_each_clis_sessions(tmp_path, request):
    # Catches: headings nobody asked for; a sign on a row and on its heading; rows that do not begin under its sign; a row of signs off
    # its place by the switch.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        assert not [one for one in await drawn(page) if one[0] == "line"]    # off by default
        before = await page.eval(ROWS)
        await press_head(person, ROBOT); await until(page, f"!!document.querySelector('{BY}')"); await settle(0.4)
        off = await page.eval(CONTROL)
        await click(person, BY); await until(page, ON)
        await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 500}); await settle(0.5)
        heads, rows, on, text = [await page.eval(one) for one in (HEADS, ROWS, CONTROL, TEXT)]
        places = [(await page.eval(DRAWN))["place"]]
        await person.shot("by-cli-01")
        for bar, zoom in ((240, 100), (360, 100), (280, 140), (240, 140)):   # other widths of the bar, another zoom
            await command(page, "widths", {"bar": bar}); await command(page, "zoom", {"percent": zoom}); await settle(0.6)
            places.append((await page.eval(DRAWN))["place"])
        print(json.dumps([off, on, text, heads, places], ensure_ascii=False))
        assert (off["on"], off["hint"], off["last"], off["wide"]) == ("false", "Sessions: by CLI", True, 16)
        assert (on["on"], on["hint"], on["ink"]) == ("true", "Sessions: one list", text) and off["ink"] != text
        assert [(one["id"], one["name"], one["title"]) for one in heads] == SIX
        assert {(one["wide"], one["ink"], one["arrows"]) for one in heads} == {(16, text, 2)}
        assert [one["step"] for one in heads] == [""] + ["group-end"] * 5
        assert [one["drawn"] for one in heads] == [True] * 5 + [False]       # a letter: nobody drew it one
        assert len(rows) == len(before) == sum(one["n"] for one in heads)
        assert {(one["in"], one["sign"], one["left"]) for one in rows} == {(False, 0, before[0]["left"] - 8)}  # the sign's edge
        assert {one["left"] for one in heads} == {before[0]["left"] + 16}    # under the words of the headings
        assert all(stands(one, *one["lines"]) for one in places) and places[0]["lines"] == [7], places
        await command(page, "zoom", {"percent": 100}); await settle(0.4)
        await click(person, BY); await until(page, OFF)                      # and back
    run_pair(tmp_path, request, SCENES, checks)


def test_only_the_sessions_of_a_group_stand_a_step_in(tmp_path, request):
    # Catches: a loose session a step in from its CLI's sign; a group whose arrow is not under it; its sessions not under
    # its name; the thin line off the arrow; the one list moved with it.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        mine = await page.eval("window.__ade.state().rows.filter((r) => !r.source).map((r) => r.key)")
        await group(page, mine[1], mine[2], name="Release")
        one = await page.eval(PLACES)
        await by_cli(page)
        for zoom in (100, 140):                                              # the usual one, and a large one
            await command(page, "zoom", {"percent": zoom}); await settle(0.5)
            await picture(person, f"by-cli-places-{zoom}", (390 * zoom // 100, 640))
        await command(page, "zoom", {"percent": 100}); await settle(0.5)
        there = await page.eval(PLACES)
        print(json.dumps([one, there]))
        assert one == {"sign": None, "loose": [40], "more": 40, "arrow": 12, "name": [40], "inside": [54], "line": 15}
        assert there == {"sign": 32, "loose": [32], "more": 32, "arrow": 32, "name": [52, 56], "inside": [52], "line": 35}
    run_pair(tmp_path, request, SCENES, checks)


def test_a_heading_folds_says_who_waits_and_the_keys_go_as_drawn(tmp_path, request):
    # Catches: a folded heading that hides who waits; ↓ onto a session nobody sees; a name to edit; the hand-made groups'
    # menu on a CLI's heading; places that are not the drawn ones.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await by_cli(page)
        rows = [one for one in await drawn(page) if one[0] == "row"]
        assert [one[1] for one in rows] == list(range(1, len(rows) + 1)) and [one[2] for one in rows] == await pushed(page)
        mine = await page.eval("window.__ade.state().rows.filter((r) => r.in_group === 'cli:').map((r) => r.key)")
        codex = await page.eval("window.__ade.state().rows.filter((r) => r.in_group === 'cli:codex').map((r) => r.key)")
        after = rows[rows.index(["row", len(mine), mine[-1]]) + 1][2]        # the next heading's first
        await command(page, "select", {"session": after}); await until(page, f"window.__ade.state().view.selected === {after!r}")
        await press(page, "cli:", ".group-name"); await folded(page, "cli:", True)  # by a press, on the name too
        line = (await drawn(page))[0]
        await command(page, "select", {"session": mine[1]}); await settle(0.4)
        under = await drawn(page)                                            # the one in front is hidden with the others
        inside = await page.eval("document.querySelector('#sessions .group-line').classList.contains('front')")
        await page.eval(TO_LIST); await person.key("ArrowDown"); await person.key("ArrowDown")  # the next heading; its row
        await until(page, f"window.__ade.state().view.selected === {after!r}")  # over the folded ones
        await person.key("ArrowLeft"); await folded(page, "cli:claude@work", True)  # its own heading
        await person.key("ArrowRight"); await folded(page, "cli:claude@work", False)
        await command(page, "widths", {"bar": 280}); await settle(0.6)       # no room for all of the line
        head = await page.eval(HEADS + "[0]")
        words = await page.eval("[...document.querySelectorAll('#sessions .group-line')].map((e) => ['.group-name', '.group-need']"
                                ".map((s) => e.querySelector(s).getClientRects().length > 0))[0]")  # the CLI's; «needs you»
        await press(page, "cli:", ".dot"); await settle(0.5)                 # who waits: the dot has the words' place
        chosen = await page.eval("window.__ade.state().view.selected")
        await into_view(page, "#sessions .group-line[data-key='cli:codex']")  # further down the list
        await press(page, "cli:codex", button="right"); await until(page, f"{MENU} !== null")
        menu = await page.eval(MENU); await person.key("Escape")
        await press(page, codex[0], button="right"); await until(page, f"{MENU} !== null")
        rows_menu = await page.eval(MENU); await person.key("Escape")
        print(json.dumps([line, under[:3], head, chosen, menu, rows_menu], ensure_ascii=False))
        assert line == ["line", "personal", len(mine), "needs you", "folded"]
        assert under[1] == "end" and under[2][0] == "line" and inside        # its line says that it is there
        assert head["said"] == f"Claude Code personal, {len(mine)} sessions, 1 needs you" and head["open"] == "false"
        assert head["whole"] and chosen == mine[0]                           # its account not cut by who waits
        assert words == [True, False]                                        # the dot says it alone
        assert menu == ["New session with Codex", "Sessions: one list"]
        assert rows_menu[0] == "Unpin" and [one for one in rows_menu if "group" in one] == ["Add to a group"]
        await command(page, "widths", {"bar": 360}); await settle(0.6)       # the pencil stands in the line again
        await press_head(person, ".pencil"); await until(page, "!!document.querySelector('#sessions.editing')"); await settle(0.4)
        await into_view(page, "#sessions .group-line[data-key='cli:codex']")
        await press(page, "cli:codex", ".group-name"); await folded(page, "cli:codex", True)  # in the edit mode: a fold
        assert await page.eval("document.querySelector('.group-field')") is None
    run_pair(tmp_path, request, SCENES, checks)


def test_a_look_by_cli_and_back_changes_nothing(tmp_path, request):
    # Catches: a group unfolded, a number or a pin changed by a look at the list by CLI.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await group(page, order[4], order[5], name="Release", folded=True)
        await command(page, "move", {"session": order[9], "after": order[2]}); await settle(0.4)
        was, seen = await page.eval(HAND), await drawn(page)
        await by_cli(page); there = await drawn(page)
        await by_cli(page, "off")
        assert there != seen and await page.eval(HAND) == was and await drawn(page) == seen  # as before
    run_pair(tmp_path, request, SCENES, checks)


def test_settings_turns_it_and_the_filters_words_leave_the_names_plain(tmp_path, request):
    # Catches: a row of Settings that says nothing or sends another value; a heading that folds over a narrowed list.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await page.eval(TO_LIST); await person.key(","); await until(page, "!!document.querySelector('#panel [role=radiogroup]')")
        await unfold(person, "More"); await settle(0.5)                      # every row drawn
        await into_view(page, "#panel [aria-label='Sessions'] [role=radio]", "by CLI")
        await click(person, "#panel [aria-label='Sessions'] [role=radio]", "by CLI")
        await until(page, "window.__ade.state().settings.values.by_cli === 'on'"); await person.key("Escape")
        await until(page, ON)
        name = await page.eval("window.__ade.state().rows.find((r) => r.in_group === 'cli:codex').name")
        await command(page, "filter", {"text": name}); await settle(0.6)
        lines = [one for one in await drawn(page) if one[0] == "line"]
        heads = await page.eval(HEADS)
        assert ["line", "Codex", 0, "", "word"] in lines and {one[4] for one in lines} == {"word"}
        assert {one["ink"] for one in heads} == {await page.eval("getComputedStyle(document.querySelector('.group-line.plain .group-name')).color")}
    run_pair(tmp_path, request, SCENES, checks)


def test_several_clis_without_a_sign_stand_under_others(tmp_path, request):
    # Catches: a heading with a letter for each; «Others» that does not say who; a waiting one of them not told.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await by_cli(page)
        last = (await page.eval(HEADS))[-1]
        await into_view(page, "#sessions .group-line[data-key='cli::others']")  # at the end of a list that scrolls
        await press(page, last["id"]); await folded(page, last["id"], True)
        shut = (await page.eval(HEADS))[-1]
        await press(page, last["id"], button="right"); await until(page, f"{MENU} !== null")
        menu = await page.eval(MENU)
        print(json.dumps([last, shut, menu], ensure_ascii=False))
        assert (last["id"], last["name"], last["n"], last["drawn"], last["title"]) == (
            "cli::others", "Others", 3, True, "your-cli, my-cli")
        assert shut["need"] == "needs you" and shut["said"] == "Others your-cli, my-cli, 3 sessions, 1 needs you"
        assert menu == ["New session with your-cli", "New session with my-cli", "Sessions: one list"]
    run_pair(tmp_path, request, SEVEN, checks)


def test_two_accounts_of_one_cli_have_a_heading_each_and_one_left_keeps_its_own(tmp_path, request):
    # Catches: one heading for both; no heading, or no control, over a list that is all of one account.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await by_cli(page)
        assert [one["name"] for one in await page.eval(HEADS)] == ["personal", "work"]
        await command(page, "filter-source", {"source": ""}); await until(page, "document.querySelectorAll('.group-sign').length === 1")
        assert (await page.eval(CONTROL))["on"] == "true"                    # still asked for, and still there
    run_pair(tmp_path, request, TWO, checks)


def test_two_accounts_of_one_cli_have_a_heading_each_in_every_width(tmp_path, request):
    # Catches: a row that changes with the number of CLIs; a name cut; two headings of one CLI in two forms, open or
    # folded, wide or narrow; a row that wraps or leaves the bar's middle.
    async def checks(person, app):
        page = person.page
        await unfolded(person); await command(page, "widths", {"bar": 336}); await settle(0.6)  # the head at rest: its robot moved
        await press_head(person, ROBOT); await until(page, f"!!document.querySelector('{BY}')"); await settle(0.4)
        parts = [(await page.eval(CONTROL))["on"], await page.eval(ROW_OF_ONE)]
        await click(person, BY); await until(page, ON)
        await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 500}); await settle(0.4)
        heads, places = await page.eval(HEADS), [(await page.eval(DRAWN))["place"]]
        looks = {"336 100": await page.eval(SHORT)}
        await picture(person, "3d-one-cli-two-accounts", (390, 560))
        for bar, zoom in ((240, 100), (240, 140), (336, 100)):               # the narrowest, and back
            await command(page, "widths", {"bar": bar}); await command(page, "zoom", {"percent": zoom}); await settle(0.6)
            places.append((await page.eval(DRAWN))["place"]); await picture(person, f"by-cli-of-one-{bar}-{zoom}", (390, 560))
            looks[f"{bar} {zoom}{' again' if bar == 336 else ''}"] = await page.eval(SHORT)
        await command(page, "group-set", {"group": "cli:", "folded": True}); await folded(page, "cli:", True); await settle(0.4)
        shut, need = (await page.eval(SHORT))[1], (await page.eval(HEADS))[0]["need"]
        await command(page, "group-set", {"group": "cli:", "folded": False}); await folded(page, "cli:", False); await settle(0.4)
        print(json.dumps([parts, heads, places, looks, shut, need], ensure_ascii=False))
        assert parts[0] == "false" and set(parts[1][:-2]) == {"cli-tog"} and parts[1][-2:] == ["cli-by", "cli-more"]
        for size, (robot, lines) in looks.items():
            assert robot is True and lines == looks["336 100"][1], (size, lines)  # the same in every one
        assert looks["336 100"][1] == [{"name": word, "whole": True, "hint": f"Claude Code · {word}"} for word in ("personal", "work")]
        assert need and shut == looks["336 100"][1], (shut, need)            # and with the first one folded, who waits said
        assert all(stands(one, *one["lines"]) for one in places) and places[0]["lines"] == [7], places  # as with five
    run_pair(tmp_path, request, TWO, checks)


def test_an_account_with_a_long_name_ends_in_dots_and_is_heard_whole(tmp_path, request):
    # Catches: the CLI's name beside an account's; a name that stays cut once there is room; a reader told a part.
    async def checks(person, app):
        page, seen = person.page, []
        await unfolded(person); await by_cli(page)
        for bar in (240, 336, 480, 240):
            await page.viewport(1920, 1000); await command(page, "widths", {"bar": bar}); await settle(0.6)
            seen.append([bar, (await page.eval(SHORT))[1], [one["said"] for one in await page.eval(HEADS)]])
        print(json.dumps(seen, ensure_ascii=False))
        for bar, lines, said in seen:
            assert lines[1]["name"] == LONG and lines[1]["hint"] == f"Claude Code · {LONG}", (bar, lines)
            assert any(f"Claude Code {LONG}" in one for one in said), said   # a reader hears both, whatever is drawn
            assert all(one["whole"] for one in lines if one["name"] != LONG), (bar, lines)
        assert not seen[0][1][1]["whole"] and seen[2][1][1]["whole"] and seen[3][1] == seen[0][1]
    run_pair(tmp_path, request, ("whole", "tests.fakes.clis.long_account"), checks)


def test_one_account_has_the_control_and_its_heading(tmp_path, request):
    # Catches: a row that looks another way for a person of one CLI, a choice that changes nothing.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await command(page, "setting", {"name": "by_cli", "value": "on"}); await press_head(person, ROBOT); await settle(0.6)
        assert (await page.eval(CONTROL))["on"] == "true" and [one[:2] for one in await drawn(page) if one[0] == "line"] == [["line", "Claude Code"]]
    run_pair(tmp_path, request, ("whole",), checks)
