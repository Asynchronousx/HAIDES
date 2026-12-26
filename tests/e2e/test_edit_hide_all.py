"""The edit mode's trash for every row (the person's words: «a delete button (maybe red in palette with HAIDES) after
the lens when pressing edit mode? So it's clear it's a nuke option»), in headless Chrome at 1440×900 on the fake app
with the scene `hide_all` (six made-up rooms; the first stop of the cellar refused; a `restart` makes a newcomer
arrive), over `agents_row` for the look (the agent view's row above them).

- The look: no control and no room outside the mode; in the mode a red trash right after the robot (the palette's
  `red` under each of the four shipped palettes), inside the head at the narrowest bar.
- A first press sends nothing: the control lit, every session row's trash red (the selected one's too, never the agent
  view's), the rest of the head drawn as it was, the armed words whole on a line of their own under it, the control
  where it was.
- It is cancelled by Esc (which does nothing else; a second Esc leaves the mode), the five seconds, a row's own trash
  (which then arms that row), a key typed in the filter's line, the lens closing the line, a row that arrives: each
  time the next press arms again and sends nothing.
- The second press sends `hide-all` once: the refused cellar said, the rest gone, the history listing them; again,
  and the list is empty, as an empty list is drawn today (its line, the start card, nothing selected); the mode stays
  and the control is not drawn while no session row is: with the list empty, or with a filter's text that keeps none
  (the letters typed, then taken back). A row restored from the history brings it back, and a press then arms it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_edit_hide_all.py [--shots DIR]
"""
import asyncio                                                               # the five seconds
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager; a head press
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import PENCIL, SENT, TAKE, to_list             # the mode; every command sent; the keys
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import GARDEN                             # the agent view's folder
from tests.fakes.scenes.hide_all import ATTIC, KITCHEN, NAMES, NEWCOMER, REFUSAL, STUCK  # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HEAD = """(() => { const h = document.querySelector('#sessions .section-head'), c = h.querySelector('.hide-all');
  const w = document.querySelector('#sessions .hide-all-line'), group = h.querySelector('.head-tools'), r2 = (v) => Math.round(v * 100) / 100;
  const box = (e) => (r => [r.left, r.top, r.width, r.height].map(r2))(e.getBoundingClientRect());
  const edge = h.getBoundingClientRect().right - parseFloat(getComputedStyle(h).paddingRight);
  const drawn = c.getClientRects().length > 0, kids = [...h.children], at = kids.indexOf(group);
  return {drawn, box: drawn ? box(c) : null, lens: box(h.querySelector('.filter-ctl')), robot: box(h.querySelector('.robot-ctl')), group: box(group),
    next: [...c.parentElement.children].filter((e) => e === c || e.getClientRects().length).at(-2) === h.querySelector('.robot-ctl'), title: c.title, on: c.classList.contains('on'),
    colour: getComputedStyle(c).color, icon: getComputedStyle(c.querySelector('svg.icon')).color,
    inside: drawn ? c.getBoundingClientRect().right <= edge + 0.5 : null,
    words: w.hidden ? '' : [...w.children].map((e) => e.textContent).join(' / '), under: w.hidden ? null : Math.round(w.getBoundingClientRect().top - h.getBoundingClientRect().bottom), words_colour: getComputedStyle(w).color,
    words_fit: w.hidden ? null : [...w.children].every((e) => e.getBoundingClientRect().right <= edge + 0.5 && e.scrollWidth <= e.clientWidth + 1),
    after: kids.slice(at + 1).filter((e) => e.getClientRects().length).map((e) => getComputedStyle(e).visibility),
    armed: document.getElementById('sessions').classList.contains('all-armed')}; })()"""  # the control as drawn
TRASHES = """[...document.querySelectorAll('#sessions .row')].map((r) => (c => [r.dataset.key, r.classList.contains('selected'),
  c && c.getClientRects().length ? getComputedStyle(c).color : null])(r.querySelector('.row-act')))"""  # each row's trash
LINE = """(k => { const e = document.querySelector(`#sessions .row[data-key="${k}"] .line + .line .where`);
  return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; })(%s)"""      # a row's second line, as drawn
ROW_CTL = """(k => { const c = document.querySelector(`#sessions .row[data-key="${k}"] .row-act`); const r =
  c.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })(%s)"""  # a row's trash
KEYS = "window.__ade.state().rows.map((r) => r.key)"                         # the rows, as pushed
MODE_ON = "document.getElementById('sessions').classList.contains('editing')"  # the edit mode
DRAWN_ROWS = "document.querySelectorAll('#sessions .row[data-key]').length"  # the session rows drawn
SAID = "(e => e ? e.textContent : '')(document.querySelector('#keymenu .said'))"  # the message line
EMPTY = """({line: (e => e && !e.hidden ? e.textContent : null)(document.querySelector('#sessions .empty-own')),
  selected: window.__ade.state().view.selected,
  card: (c => c && !c.hidden ? c.dataset.kind : null)(document.querySelector('#session-tab .pane-card')),
  rows: document.querySelectorAll('#sessions .row:not([data-key="agents"])').length})"""  # the empty list
PALETTES = ("haides", "haides-light", "dark", "light")                       # the four shipped


async def press(person) -> None:
    """A real press and release on the head's control, where it is drawn."""
    await press_head(person, ".hide-all")                                    # its place read at the press


async def press_row(person, key: str) -> None:
    """A real press and release on row `key`'s trash."""
    x, y = await person.page.eval(ROW_CTL % json.dumps(key))                 # its middle
    await (await person.front()).mouse(x, y)                                 # pressed and released


async def armed(page) -> bool:
    """Whether a first press waits for its second."""
    return (await page.eval(HEAD))["armed"]                                  # the sheet's class


def sent(names: list) -> list:
    """The `hide-all` calls among the commands sent."""
    return [n for n, _a in names if n == "hide-all"]                         # what the presses sent


async def colours(page) -> dict:
    """The control's colour, and the `red` role, under each shipped palette; the first one back after."""
    first, out = await page.eval("window.__ade.state().settings.values.palette"), {}  # as the app started
    for name in PALETTES:                                                    # each in turn
        assert (await command(page, "palette", {"name": name}))["ok"]
        await settle(0.6)                                                    # drawn in it
        head = await page.eval(HEAD)                                         # the control as drawn
        out[name] = [head["colour"], head["icon"], await page.eval(f"{ROLE}('red')")]  # its, its drawing's, the role
    assert (await command(page, "palette", {"name": first}))["ok"]; await settle(0.6)
    return out


async def cancels(person) -> dict:
    """Each way a first press is cancelled; after each, nothing sent and the next press arms again."""
    page, seen = person.page, {}                                             # the page; per case
    await to_list(page)                                                      # the list has the keys
    await press(person); a = await armed(page)
    await person.key("Escape"); await settle(0.3)                            # cancelled, nothing else
    seen["esc"] = [a, await armed(page), await page.eval(MODE_ON)]
    await person.key("Escape"); await settle(0.3)                            # the mode left
    seen["esc2"] = await page.eval(MODE_ON)
    await page.eval(PENCIL); await settle(0.3)                               # the mode again
    await press(person); await asyncio.sleep(5.4)                            # the five seconds
    seen["time"] = await armed(page)
    await press(person); await press_row(person, ATTIC); await settle(0.3)   # a row's own trash
    seen["row"] = [await armed(page), await page.eval(LINE % json.dumps(ATTIC))]
    await person.key("Escape"); await settle(0.3)                            # that row's press cancelled
    await person.key("/"); await until(page, "document.activeElement === document.querySelector('#sessions .filter-field')", 5.0)
    await press(person); a = await armed(page)                               # the whole list red, the field focused
    await person.type("roof"); await settle(0.6)                             # typed in the filter's line
    seen["typed"] = [a, await armed(page), await page.eval("window.__ade.state().view.filter")]
    await press(person); seen["typed_again"] = await armed(page)             # a first press again, not a second
    await person.key("Escape"); await settle(0.3)                            # that press cancelled; the line stays
    await press(person); a = await armed(page)                               # armed under the filter
    lens = (await page.eval(HEAD))["lens"]                                   # the lens closes the line
    await (await person.front()).mouse(lens[0] + lens[2] / 2, lens[1] + lens[3] / 2); await settle(0.6)
    seen["lens"] = [a, await armed(page), await page.eval("window.__ade.state().view.filter")]
    await press(person); seen["lens_again"] = await armed(page)
    await person.key("Escape"); await settle(0.3)
    await to_list(page); await press(person); a = await armed(page)          # armed over the six rows
    assert (await command(page, "restart", {"session": KITCHEN}))["ok"]      # a row arrives, no key, no press
    await until(page, f"{KEYS}.includes({json.dumps(NEWCOMER)})", 10.0); await settle(0.4)
    seen["arrived"] = [a, await armed(page)]
    await press(person); seen["arrived_again"] = await armed(page)
    await person.key("Escape"); await settle(0.3)
    seen["sent"] = sent(await page.eval(TAKE))                               # never once
    return seen


async def look(person, _app) -> dict:
    """Outside the mode, in it, the colours, the first press, the narrowest bar, the cancels."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, 1440×900
    await page.eval(SENT)                                                    # every command and its arguments
    assert (await command(page, "agent-view", {"folder": GARDEN}))["ok"]     # the view's row above the rooms
    await until(page, "!!document.querySelector('#sessions .row[data-key=\"agents\"]')", 10.0)
    await command(page, "select", {"session": ATTIC}); await settle(0.6)     # a session row selected
    seen["outside"] = await page.eval(HEAD)                                  # not drawn, no room
    await page.eval(PENCIL); await settle(0.5)                               # the mode
    seen["mode"] = await page.eval(HEAD)
    seen["colours"] = await colours(page)
    seen["roles"] = {r: await page.eval(f"{ROLE}({r!r})") for r in ("red", "yellow", "ground", "dim", "text")}
    await press(person); await settle(0.3)                                   # a first press
    seen["armed"] = [await page.eval(HEAD), await page.eval(TRASHES), sent(await page.eval(TAKE))]
    await person.key("Escape"); await settle(0.3)
    await page.viewport(1920, 1000)                                          # a window whose third is over 500 px
    for width in (240, 500):                                                 # the narrowest bar, a wide one
        assert (await command(page, "widths", {"bar": width}))["ok"]
        await until(page, f"Math.round(document.getElementById('bar').getBoundingClientRect().width) === {width}", 5.0)
        await settle(0.6); before = await page.eval(HEAD)
        await press(person); await settle(0.3)
        seen[f"w{width}"] = [before, await page.eval(HEAD)]
        await person.key("Escape"); await settle(0.3)
    assert (await command(page, "widths", {"bar": 360}))["ok"]; await settle(0.6)  # the sheet's width
    await page.viewport(1440, 900); await settle(0.4)                        # the drawn window's size again
    await page.eval(TAKE)                                                    # what was sent so far: apart
    seen.update(await cancels(person))
    return seen


def test_the_trash_for_every_row_is_red_in_the_mode_and_a_first_press_only_arms_it(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row", "hide_all"), look)     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    out, mode, roles = seen["outside"], seen["mode"], seen["roles"]
    hint = ("Hide every session listed: each goes to the history, where it can be restored; running ones are stopped "
            "(pressed twice)")
    # Catches: a control drawn outside the mode, or one that takes room there (`hidden` beaten by `.ctl`).
    assert out["drawn"] is False and out["group"][2] == round(out["robot"][0] + out["robot"][2] - out["group"][0], 2)
    # Catches: no control in the mode, one before the robot or apart from it, a hint that promises a stop for every row.
    assert mode["drawn"] and mode["next"] and abs(mode["box"][0] - (mode["robot"][0] + mode["robot"][2])) < 0.5
    assert mode["title"] == hint and mode["inside"] is True and mode["words"] == "" and mode["armed"] is False
    # Catches: a control in another colour than the palette's red (a new colour, the dim of the other controls).
    assert all(c[0] == c[1] == c[2] for c in seen["colours"].values()) and len(seen["colours"]) == 4, seen["colours"]
    # Catches: a first press that sends; rows not red (the selected one, edit.css's more specific rule); the agent
    # view's trash red; a head that loses something; words cut, wrapped or in another colour; a moved control.
    head, trashes, once = seen["armed"]
    sessions = [t for t in trashes if t[0] != "agents"]                      # the session rows
    assert once == [] and head["armed"] and head["on"] and head["box"] == mode["box"]
    assert len(sessions) == 6 and all(t[2] == roles["red"] for t in sessions) and any(t[1] for t in sessions)
    assert [t[2] for t in trashes if t[0] == "agents"] == [roles["dim"]]     # the view's trash as at rest
    assert head["after"] == mode["after"] and "visible" in head["after"] and head["words_colour"] == roles["yellow"]  # taste 2
    assert head["words"] == "press again: hide all 6" and head["words_fit"] is True and head["under"] == 0
    # Catches: at the narrowest bar a control out of the head, or one moved by the press; words that do not fit.
    for width in ("w240", "w500"):
        before, after = seen[width]
        assert before["inside"] is True and after["box"] == before["box"] and after["armed"], (width, seen[width])
        assert after["words"] in ("press again: hide all 6", "again: hide all 6") and after["words_fit"] is True, (width, after)
    assert seen["w500"][1]["words"] == "press again: hide all 6"             # the long words where they fit
    # Catches: Esc that leaves the mode with a press pending; a press that outlives five seconds, a row's own press,
    # which must reach that row though the line leaves over it, a key typed in the filter, the lens closing the line, or a row that arrived (more would go than was red).
    assert seen["esc"] == [True, False, True] and seen["esc2"] is False and seen["time"] is False
    assert seen["row"] == [False, "rooms again to hide · esc cancel"]
    assert seen["typed"] == [True, False, "roof"] and seen["typed_again"] is True
    assert seen["lens"] == [True, False, None] and seen["lens_again"] is True
    assert seen["arrived"] == [True, False] and seen["arrived_again"] is True and seen["sent"] == []


async def sends(person, _app) -> dict:
    """A filter that keeps no row; two presses (the cellar refused), two more (the list empty), the empty list; a row
    restored."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, 1440×900
    await page.eval(SENT)
    await command(page, "select", {"session": ATTIC}); await settle(0.6)
    await page.eval(PENCIL); await settle(0.5)                               # the mode
    seen["filtered"] = []                                                    # drawn with a text that keeps none, and none
    for text in ("made-up nowhere", ""):                                     # typed, then taken back
        await command(page, "filter", {"text": text}); await settle(0.5)
        seen["filtered"].append([await page.eval(DRAWN_ROWS), (await page.eval(HEAD))["drawn"]])
    await command(page, "filter", {}); await settle(0.3)                     # the line closed
    await page.eval(TAKE)
    await press(person); await press(person)                                 # twice
    await until(page, f"JSON.stringify({KEYS}) === {json.dumps(json.dumps([STUCK]))}", 15.0)  # the cellar left
    await until(page, f"{SAID} !== ''", 5.0)
    seen["first"] = [sent(await page.eval(TAKE)), await page.eval(KEYS), await page.eval(SAID)]
    await press(person); await press(person)                                 # twice again
    await until(page, f"{KEYS}.length === 0", 15.0); await settle(0.8)
    seen["second"] = [sent(await page.eval(TAKE)), await page.eval(EMPTY), await page.eval(HEAD)]
    history = await command(page, "history")                                 # the panel's list
    seen["history"] = sorted(h["name"] for h in history["result"])
    await page.eval(TAKE)                                                    # the check's own commands apart
    back = next(h for h in history["result"] if h["name"] == f"made-up {NAMES[ATTIC]}")  # one of them
    assert (await command(page, "restore", {"session_id": back["session_id"]}))["ok"]  # in the list again
    await until(page, f"{KEYS}.length === 1", 15.0); await settle(0.5)
    await press(person); await settle(0.3)                                   # drawn: pressed once
    seen["back"] = [(await page.eval(HEAD))["drawn"], await armed(page), await page.eval(MODE_ON)]
    return seen


def test_the_second_press_hides_every_drawn_row_once_and_says_the_one_refused(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("hide_all",), sends)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a second press that sends nothing or twice, a refusal not said, or the refused row hidden anyway.
    assert seen["first"] == [["hide-all"], [STUCK], f"hide-all: {REFUSAL}"]
    # Catches: the control drawn while a filter keeps no row, or gone for good once one did.
    assert seen["filtered"] == [[0, False], [6, True]]
    # Catches: rows left, a first screen other than an empty list's, the control drawn with nothing to hide.
    keys_sent, empty, head = seen["second"]
    assert keys_sent == ["hide-all"] and empty["rows"] == 0 and empty["selected"] is None and empty["card"] == "none"
    assert empty["line"] and empty["line"].startswith("no session here yet") and head["drawn"] is False
    # Catches: a hidden row the history does not list.
    assert seen["history"] == sorted(f"made-up {NAMES[k]}" for k in NAMES if k != "0000e007")
    # Catches: a control that does not come back with a row, or that no longer arms.
    assert seen["back"] == [True, True, True]
