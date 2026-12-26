"""A session can be pinned: it stays at the top of the list (the person: «Having a lot of session and having some of
them becoming more important would be useful to have a feature that take them on top»), and each pinned row shows a
small grey pin right before its dot (in the accent it would read as «working» there). In headless Chrome at 1440×900 on
the fake app: the scenes `agents_row` and `hide_all` (the agent view's row above six made-up rooms), then the scene
`alive` (rows at work).

- The rows' menu: «Pin» first on a session row; pressed once, the row is first and shows the mark; the menu then reads
  «Unpin», which puts it back at its place, the mark gone. The agent view's row has no «Pin».
- The key `p` on the selected row does the same, outside the edit mode and in it.
- The edit mode: a pin control before each session row's trash (its own class, never `row-act`), dim, then in `text`
  once pinned, never the accent; a press on it pins and selects nothing; a right press on it opens no menu.
- The mark: on exactly the pinned rows (one, two, every row, under a filter, at the narrowest bar), none after an unpin
  nor in the edit mode, whose control stands there, and no row draws a line at its edge. The family's pin, 12 px, 8 px
  before the dot, in the middle of the first line, the name giving way to it; no row grows and the second line's words
  keep their x. Grey, whole and still, selected or not, under the pointer too. Never a control: the pointer passes through it, a press on it selects its row, which stays
  pinned. The accent's count gains nothing.
- With rows at work (`alive`, under reduced motion): the mark is grey beside a working dot, in the four palettes (a
  working dot is the accent whole at every moment, its aura what breathes: reduced motion only stills it).
- The switcher lists the pinned row first; a pin changes neither the selection nor the pane's session; a pin of the
  selected row in a list longer than its room brings it into view.
- Pictures (with `--shots DIR`): `menu`, `edit`, `narrow`, `all`, `rest`, `hover`, `selected`; then
  `palette_<name>` for the four palettes and `working`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pin_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import ACCENT                                     # the accent's elements, by name
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.sessions_menu_page import VIEW_MENU, choose, esc, press, row, row_menu  # the rows' menu
from tests.e2e.switcher_page import BOX, chord                               # the switcher as drawn; its chord
from tests.e2e.test_accent_count import PALETTES                             # the four built in
from tests.e2e.test_edit_mode import PENCIL, SENT, TAKE, press_on, to_list   # the mode; the commands sent; the keys
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import GARDEN                             # the agent view's folder
from tests.fakes.scenes.alive import ONE                                     # a row at work, with subagents
from tests.fakes.scenes.hide_all import ATTIC, CELLAR, KITCHEN, PORCH, ROOF, SHED  # the six rooms, newest first

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW_MENU = row_menu("rooms")                                                 # a room's menu, its folder named
ORDER = [KITCHEN, ATTIC, CELLAR, PORCH, ROOF, SHED]                          # the list's order with no pin
KEYS = "window.__ade.state().rows.map((r) => r.key)"                         # the rows, as pushed
MARKS = """[...document.querySelectorAll('#sessions .row')].filter((r) => (m => !!m && m.getClientRects().length > 0)(
  r.querySelector('.pin-mark'))).map((r) => r.dataset.key)"""                # the rows that show the mark
EDGES = """[...document.querySelectorAll('#sessions .row')].filter((r) => ['::before', '::after'].some((p) =>
  !['none', 'normal'].includes(getComputedStyle(r, p).content)) || ['Top', 'Bottom', 'Left', 'Right'].some((e) =>
  parseFloat(getComputedStyle(r)[`border${e}Width`]) > 0)).map((r) => r.dataset.key)"""  # the rows with a line at an edge
MARK = """(k => { const r = document.querySelector(`#sessions .row[data-key="${k}"]`), m = r && r.querySelector('.pin-mark');
  if (!m || !m.getClientRects().length) return null; const s = getComputedStyle(m), line = r.querySelector('.line');
  const box = (e) => (b => [b.left, b.top, b.right, b.bottom])(e.getBoundingClientRect());
  return {colour: s.color, ink: s.fill, opacity: s.opacity, line_opacity:
    getComputedStyle(line).opacity, animation: s.animationName, pointer: s.pointerEvents, icon: m.dataset.icon,
    hidden: m.getAttribute('aria-hidden'), own: ['role', 'title', 'tabindex'].filter((a) => m.hasAttribute(a)),
    ctl: !!m.closest('.ctl'), mark: box(m), name: box(r.querySelector('.name')), dot: box(r.querySelector('.dot')),
    line: box(line)}; })(%s)"""                        # one row's mark as drawn, or null
CENTRE = """(k => { const m = document.querySelector(`#sessions .row[data-key="${k}"] .pin-mark`);
  if (!m || !m.getClientRects().length) return null; const b = m.getBoundingClientRect();
  const x = b.left + b.width / 2, y = b.top + b.height / 2, h = document.elementFromPoint(x, y);
  return [x, y, !!h && (h === m || m.contains(h)), h && h.closest('#sessions .row') ? h.closest('#sessions .row')
    .dataset.key : null]; })(%s)"""                                         # the mark's middle; what a press there hits
WORDS = """[...document.querySelectorAll('#sessions .row')].filter((r) => r.dataset.key !== 'agents').map((r) =>
  [r.dataset.key, r.classList.contains('pinned'), r.querySelector('.where').getBoundingClientRect().left])"""  # their x
SECOND = """[...document.querySelectorAll('#sessions .row')].map((r) => [r.dataset.key,
  r.querySelector('.counts').childElementCount > 0, (w => !!w && !w.hidden && w.textContent)(r.querySelector('.waited'))])"""
DOTS = """[...document.querySelectorAll('#sessions .row')].map((r) => (d => [r.dataset.key, d.className,
  getComputedStyle(d).color, getComputedStyle(d).opacity])(r.querySelector('.dot')))"""  # each row's dot as drawn
PINNED = "(k => window.__ade.state().rows.some((r) => r.key === k && r.pinned))(%s)"  # a row pinned, as pushed
HEIGHTS = "[...document.querySelectorAll('#sessions .row')].map((r) => r.getBoundingClientRect().height)"  # each box
PINS = """[...document.querySelectorAll('#sessions .row')].map((r) => (c => [r.dataset.key, c ? (c.getClientRects()
  .length ? getComputedStyle(c).color : 'none') : null, c ? c.title : null, c ? c.classList.contains('row-act') : null,
  c ? !!(c.nextElementSibling && c.nextElementSibling.classList.contains('row-act')) : null])(r.querySelector('.row-pin')))"""
WHERE = "(s => [s.view.selected, s.terminal.session])(window.__ade.state())"  # the selection; the pane's session
IN_ROOM = """(k => { const r = document.querySelector(`#sessions .row[data-key="${k}"]`).getBoundingClientRect();
  const b = document.querySelector('#sessions .list-body').getBoundingClientRect();
  return r.top >= b.top - 0.5 && r.bottom <= b.bottom + 0.5; })(%s)"""     # a row wholly in the list's room
OVER = "document.querySelector('#sessions .rows').classList.contains('list-overflow')"  # the rows overflow their room
AWAY = {"type": "mouseMoved", "x": 1100, "y": 450}                           # the pointer over the pane
REDUCED = {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}  # no breath: each read is drawn whole


def ctl(key: str) -> str:
    """The selector of row `key`'s pin control."""
    return f"{row(key)} .row-pin"                                            # in its first line


def pins_sent(sent: list) -> list:
    """The `pin` and `select` commands among those sent, with their arguments."""
    return [[n, a] for n, a in sent if n in ("pin", "select")]               # what a press sent


def xs(snapshot: dict) -> list:
    """The x at which the rows' second lines' words start, each value once: one value, every row's at the same x."""
    return sorted({round(x, 2) for _key, _pinned, x in snapshot["words"]})   # pinned or not


def mark_faults(look: "dict | None", colour: str) -> list:
    """What is wrong with a row's mark, in words: [] for the family's pin in `colour`, whole and still, a mark and no
    control, 8 px before the dot and 8 px or more after the name, in the middle of the first line, 12 px."""
    if look is None:                                                         # not drawn
        return ["no mark"]                                                   # all of it
    m, name, dot, line = (look[part] for part in ("mark", "name", "dot", "line"))  # the boxes: left, top, right, bottom
    checks = {"colour": look["colour"] == colour and look["ink"] == colour,  # the tone, its drawing too
              "whole and still": (look["opacity"], look["line_opacity"], look["animation"]) == ("1", "1", "none"),
              "a mark": (look["pointer"], look["hidden"], look["own"], look["ctl"]) == ("none", "true", [], False),
              "the pin": look["icon"] == "pin",                              # the edit control's own drawing
              "before the dot": abs(dot[0] - m[2] - 8) <= 0.6,               # right before it
              "after the name": m[0] - name[2] >= 7.4,                       # which gives way to it
              "centred": abs((m[1] + m[3]) / 2 - (line[1] + line[3]) / 2) <= 1,  # on the line's height
              "its size": 11.4 <= m[3] - m[1] <= 12.6 and 11.4 <= m[2] - m[0] <= 12.6}
    return [name for name, ok in checks.items() if not ok]                   # each one that fails


async def first(page, key: str) -> None:
    """Wait until `key` is the first row pushed, then a pause for the draw."""
    await until(page, f"{KEYS}[0] === {json.dumps(key)}", 5.0); await settle(0.4)


async def order(page, keys: list) -> None:
    """Wait until the rows are pushed in `keys`' order, then a pause for the draw."""
    await until(page, f"JSON.stringify({KEYS}) === {json.dumps(json.dumps(keys, separators=(',', ':')))}", 5.0)
    await settle(0.4)                                                        # drawn


async def now(page) -> dict:
    """The list as drawn: its keys, the rows with the mark, the rows with a line at an edge, the boxes' heights, the
    words' x, the accent, the selection and the pane."""
    return {"keys": await page.eval(KEYS), "marks": await page.eval(MARKS), "edges": await page.eval(EDGES),
            "heights": await page.eval(HEIGHTS), "words": await page.eval(WORDS),
            "accent": sorted(await page.eval(ACCENT)), "where": await page.eval(WHERE)}  # what a pin may change


async def looks(page, keys: tuple) -> list:
    """The marks of the rows `keys`, as drawn (null where none is)."""
    return [await page.eval(MARK % json.dumps(key)) for key in keys]        # in that order


async def menu_and_key(person) -> dict:
    """The menu's «Pin» and «Unpin» on ROOF; the key `p` on ATTIC; the agent view's row's menu."""
    page, seen = person.page, {}                                             # the page; per step
    await command(page, "select", {"session": ATTIC}); await settle(0.6)     # a session row selected
    await person.page.send("Input.dispatchMouseEvent", AWAY)                 # no band
    seen["start"] = await now(page); await page.eval(TAKE)                   # with no pin
    seen["menu"] = await press(person, row(ROOF))                            # ROOF's menu
    await choose(person, "Pin"); await first(page, ROOF)                     # pressed once
    await person.page.send("Input.dispatchMouseEvent", AWAY)
    seen["pinned"] = {**await now(page), "sent": pins_sent(await page.eval(TAKE))}
    seen["unpin_menu"] = await press(person, row(ROOF)); await person.shot("menu")  # «Unpin» on the pinned row
    await choose(person, "Unpin"); await order(page, ORDER)                  # back at its place
    await person.page.send("Input.dispatchMouseEvent", AWAY)                 # what the pointer is on is lit
    seen["unpinned"] = {**await now(page), "sent": pins_sent(await page.eval(TAKE))}
    await to_list(page); await person.key("p"); await first(page, ATTIC)     # the selected row, by its key
    seen["key"] = {**await now(page), "sent": pins_sent(await page.eval(TAKE))}
    await person.key("p"); await order(page, ORDER)                          # again: back
    seen["key_back"] = {**await now(page), "sent": pins_sent(await page.eval(TAKE))}
    seen["view_menu"] = await press(person, row("agents")); await esc(person)  # the agent view's row
    return seen


async def edit_mode(person) -> dict:
    """The controls in the edit mode; a press on PORCH's; a right press on it; `p` on ATTIC in the mode; 240 px."""
    page, seen = person.page, {}                                             # the page; per step
    await person.page.send("Input.dispatchMouseEvent", AWAY)                 # what the pointer is on is lit
    await page.eval(PENCIL); await settle(0.5)                               # the mode
    seen["roles"] = {r: await page.eval(f"{ROLE}({r!r})") for r in ("dim", "text", "accent", "ground", "line")}
    seen["controls"] = await page.eval(PINS); before = await now(page); await page.eval(TAKE)
    await press_on(person, ctl(PORCH)); await first(page, PORCH)             # one press on the control
    await person.page.send("Input.dispatchMouseEvent", AWAY); await settle(0.3)  # the hover's 120 ms fade over
    seen["pressed"] = {**await now(page), "sent": pins_sent(await page.eval(TAKE)), "controls": await page.eval(PINS)}
    seen["accent"] = [before["accent"], seen["pressed"]["accent"]]           # the mode's count, before and after
    seen["right"] = await press(person, ctl(PORCH))                          # a right press on the control
    await to_list(page); await person.key("p"); await first(page, ATTIC)     # `p` in the mode
    seen["key"] = {**await now(page), "sent": pins_sent(await page.eval(TAKE))}
    await person.page.send("Input.dispatchMouseEvent", AWAY); await settle(0.3)  # the controls at rest, no hover
    seen["looks"] = await looks(page, (ATTIC, PORCH)); await person.shot("edit")  # the controls, the trashes; no mark
    for width in (240,):                                                     # the narrowest bar
        assert (await command(page, "widths", {"bar": width}))["ok"]; await settle(0.8)
        seen["narrow"] = {"controls": await page.eval(PINS), "marks": await page.eval(MARKS),
                          "looks": await looks(page, (ATTIC, PORCH)), "words": await page.eval(WORDS)}
        await page.eval(PENCIL); await settle(0.5)                           # the mode left
        seen["left"] = {"marks": await page.eval(MARKS), "looks": await looks(page, (ATTIC, PORCH))}
        await person.shot("narrow")                                          # the marks' place at 240 px
    assert (await command(page, "widths", {"bar": 360}))["ok"]; await settle(0.6)
    for key in (ATTIC, PORCH):                                               # both unpinned
        assert (await command(page, "pin", {"session": key, "pinned": False}))["ok"]
    await order(page, ORDER)
    return seen


async def all_and_filter(person) -> dict:
    """Every row pinned; one pinned under two filters; the switcher."""
    page, seen = person.page, {}                                             # the page; per step
    for key in ORDER:                                                        # every session row
        assert (await command(page, "pin", {"session": key, "pinned": True}))["ok"]
    await first(page, SHED); seen["all"] = await now(page)                   # the last pinned first, every mark
    await person.page.send("Input.dispatchMouseEvent", AWAY); await settle(0.3); await person.shot("all")
    for key in ORDER:                                                        # all back
        assert (await command(page, "pin", {"session": key, "pinned": False}))["ok"]
    await order(page, ORDER)
    assert (await command(page, "pin", {"session": ROOF, "pinned": True}))["ok"]; await first(page, ROOF)
    for text in ("ti", "roof"):                                              # two rows drawn; one
        assert (await command(page, "filter", {"text": text}))["ok"]; await settle(0.6)
        seen[text] = {"search": await page.eval("window.__ade.state().search.keys"), "marks": await page.eval(MARKS),
                      "edges": await page.eval(EDGES)}                       # the mark on the pinned row drawn
    assert (await command(page, "filter", {}))["ok"]; await settle(0.6)     # the line closed
    await to_list(page); await chord(page); await until(page, f"!!{BOX}", 5.0)  # the switcher
    seen["switcher"] = (await page.eval(BOX))["keys"]
    seen["switcher_marks"] = await page.eval("document.querySelectorAll('.switcher .pin-mark').length")  # none there
    await person.key("Escape"); await settle(0.4)
    return seen


async def reveal(person) -> dict:
    """A list longer than its room: the bottom row selected, then pinned by `p`; then unpinned."""
    page, seen = person.page, {}                                             # the page; per step
    await page.viewport(1440, 430); await settle(0.8)                        # a short window
    await command(page, "select", {"session": SHED}); await settle(0.8)      # the oldest row, brought into view
    seen["before"] = [await page.eval(OVER), await page.eval(IN_ROOM % json.dumps(SHED))]
    await to_list(page); await person.key("p"); await first(page, SHED); await settle(0.4)  # on top now
    seen["pinned"] = await page.eval(IN_ROOM % json.dumps(SHED))
    await person.key("p"); await until(page, f"{KEYS}.at(-1) === {json.dumps(SHED)}", 5.0); await settle(0.6)
    seen["unpinned"] = await page.eval(IN_ROOM % json.dumps(SHED))           # back at the bottom, in view
    await page.viewport(1440, 900); await settle(0.8)                        # the drawn window again
    return seen


async def press_mark(person, key: str) -> dict:
    """A press at the middle of row `key`'s mark: what is under the pointer there, the selection, the row's pin."""
    page = person.page                                                       # page 1
    hit = await page.eval(CENTRE % json.dumps(key))                          # the mark's middle; what it hits
    if hit is None:                                                          # no mark drawn: the row selected by
        await command(page, "select", {"session": key})                      # command, so that the rest is still read
    else:                                                                    # a real press, as a person's
        await (await person.front()).mouse(hit[0], hit[1])                   # pressed and released
    await until(page, f"window.__ade.state().view.selected === {json.dumps(key)}", 5.0)
    await page.send("Input.dispatchMouseEvent", AWAY); await settle(0.6)     # no band
    return {"hit": hit[2:] if hit else None, "pinned": await page.eval(PINNED % json.dumps(key)),
            "keys": await page.eval(KEYS)}                                   # the row's place and pin after it


async def pictures(person) -> dict:
    """Two rows pinned: the list; the pointer on the last pinned; a press on its mark."""
    page, seen = person.page, {}                                             # the page; per step
    assert (await command(page, "pin", {"session": PORCH, "pinned": True}))["ok"]; await first(page, PORCH)  # and ROOF
    await command(page, "select", {"session": KITCHEN}); await settle(0.6)   # a row that is not pinned
    await person.page.send("Input.dispatchMouseEvent", AWAY); await settle(0.3)
    seen["rest"] = {**await now(page), "looks": await looks(page, (PORCH, ROOF))}
    await person.shot("rest")                                                # two pinned, the selection under them
    x, y = await page.eval(f"(r => [r.left + r.width / 2, r.top + r.height / 2])("
                           f"document.querySelector({json.dumps(row(ROOF))}).getBoundingClientRect())")
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y}); await settle(0.4)
    seen["hover"] = [await page.eval(EDGES), await page.eval(MARK % json.dumps(ROOF))]; await person.shot("hover")
    seen["press"] = await press_mark(person, ROOF)                           # the last pinned row selected by it
    seen["selected"] = [await page.eval(EDGES), await page.eval(MARK % json.dumps(ROOF))]; await person.shot("selected")
    return seen


async def checks(person, _app) -> dict:
    """The manager at 1440×900 with the agent view's row above the rooms; every part in turn."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the manager
    await page.eval(SENT)                                                    # every command and its arguments
    assert (await command(page, "agent-view", {"folder": GARDEN}))["ok"]     # the view's row above the rooms
    await until(page, "!!document.querySelector('#sessions .row[data-key=\"agents\"]')", 10.0)
    seen = {"menu": await menu_and_key(person), "edit": await edit_mode(person)}  # in this order
    seen.update({"all": await all_and_filter(person), "reveal": await reveal(person), "look": await pictures(person)})
    return seen


def judge_menu(m: dict) -> None:
    """The menu's «Pin» and «Unpin», the key `p`, the agent view's row's menu."""
    start = m["start"]                                                       # no pin
    # Catches: «Pin» missing or not first; a pin that leaves the row in place, draws no mark or a mark elsewhere,
    # draws a line, grows a row, moves the words, the selection or the pane, or lights more than the mark.
    assert m["menu"] == ROW_MENU and start["keys"] == ORDER and start["marks"] == [] and start["edges"] == []
    assert m["pinned"]["keys"] == [ROOF, KITCHEN, ATTIC, CELLAR, PORCH, SHED] and m["pinned"]["marks"] == [ROOF]
    assert m["pinned"]["sent"] == [["pin", {"session": ROOF, "pinned": True}]] and m["pinned"]["edges"] == []
    assert all(m["pinned"][n] == start[n] for n in ("heights", "where")), m["pinned"]
    assert m["pinned"]["accent"] == start["accent"], m["pinned"]["accent"]    # grey: the accent there means «working»
    assert len(xs(start)) == 1 and xs(m["pinned"]) == xs(start), m["pinned"]["words"]
    # Catches: «Unpin» not offered on a pinned row, a row that does not go back to its place, a mark left on it.
    assert m["unpin_menu"] == ["Unpin", *ROW_MENU[1:]] and m["unpinned"]["keys"] == ORDER
    assert m["unpinned"]["marks"] == [] and m["unpinned"]["sent"] == [["pin", {"session": ROOF, "pinned": False}]]
    assert m["unpinned"]["accent"] == start["accent"]
    # Catches: `p` that does nothing, needs a second press, or moves the selection; «Pin» on the agent view's row.
    assert m["key"]["keys"][0] == ATTIC and m["key"]["marks"] == [ATTIC] and m["key"]["where"] == start["where"]
    assert m["key"]["sent"] == [["pin", {"session": ATTIC}]] and m["key_back"]["keys"] == ORDER
    assert m["key_back"]["marks"] == [] and m["view_menu"] == VIEW_MENU


def judge_edit(e: dict) -> None:
    """The edit mode's controls, their press, `p` in the mode, the narrowest bar."""
    roles, controls = e["roles"], {c[0]: c[1:] for c in e["controls"]}       # the palette's roles; each control
    # Catches: a control of the trash's class, after the trash, on the agent view's row, lit at rest or in the accent.
    assert controls.pop("agents") == [None, None, None, None]
    assert all(c == [roles["dim"], "Pin this session: it stays at the top of the list (p)", False, True]
               for c in controls.values()), controls
    # Catches: a press on the control that selects its row, sends `select`, leaves it dim, or lights
    # anything; a mark beside the control, that says the same twice; a right press's menu.
    pressed = {c[0]: c[1:] for c in e["pressed"]["controls"]}                 # each control after the press
    assert e["pressed"]["sent"] == [["pin", {"session": PORCH, "pinned": True}]] and e["right"] is None
    assert e["pressed"]["marks"] == [] and e["pressed"]["edges"] == []
    assert pressed[PORCH][:2] == [roles["text"], "Unpin this session: it goes back to its place (p)"]
    assert roles["accent"] not in [c[0] for c in pressed.values()]
    assert e["accent"][1] == e["accent"][0], e["accent"]
    # Catches: `p` that the edit mode swallows; two pins in the wrong order, a mark or a line drawn.
    assert e["key"]["keys"][:2] == [ATTIC, PORCH] and e["key"]["marks"] == []
    assert e["key"]["sent"] == [["pin", {"session": ATTIC}]] and e["key"]["edges"] == []
    assert e["looks"] == [None, None], e["looks"]
    # Catches: a control not drawn at the narrowest bar, words moved; a mark that does not come back after the mode, or
    # is out of its place there.
    narrow = e["narrow"]                                                     # at 240 px
    assert all(c[1] is not None for c in narrow["controls"] if c[0] != "agents")
    assert narrow["marks"] == [] and narrow["looks"] == [None, None] and len(xs(narrow)) == 1
    assert e["left"]["marks"] == [ATTIC, PORCH]
    assert [mark_faults(look, roles["dim"]) for look in e["left"]["looks"]] == [[], []], e["left"]["looks"]


def judge_all(a: dict, r: dict) -> None:
    """Every row pinned, the filter, the switcher, the reveal."""
    # Catches: a mark missing when every row is pinned or under a filter, one on a row that is not pinned, a line
    # drawn; the switcher in its own order, or a mark in it.
    assert a["all"]["keys"] == list(reversed(ORDER)) and a["all"]["marks"] == list(reversed(ORDER))
    assert a["all"]["edges"] == [] and len(xs(a["all"])) == 1
    assert a["ti"] == {"search": [ROOF, ATTIC], "marks": [ROOF], "edges": []}
    assert a["roof"] == {"search": [ROOF], "marks": [ROOF], "edges": []}
    assert a["switcher"][:2] == ["agents", ROOF] and a["switcher_marks"] == 0, a["switcher"]
    # Catches: a pin of the selected row that leaves it out of sight.
    assert r == {"before": [True, True], "pinned": True, "unpinned": True}, r


def judge_look(k: dict, roles: dict) -> None:
    """Two rows pinned at rest, under the pointer, selected by a press on the mark."""
    rest = k["rest"]                                                         # PORCH and ROOF pinned, KITCHEN selected
    # Catches: a mark missing, out of its place, not grey, faded or moving; a line drawn; words moved.
    assert rest["keys"][:3] == [PORCH, ROOF, KITCHEN] and rest["marks"] == [PORCH, ROOF] and rest["edges"] == []
    assert [mark_faults(look, roles["dim"]) for look in rest["looks"]] == [[], []], rest["looks"]
    assert len(xs(rest)) == 1, rest["words"]
    # Catches: a touch or hover rule that reaches the mark.
    assert k["hover"][0] == [] and mark_faults(k["hover"][1], roles["dim"]) == [], k["hover"]
    # Catches: a mark that takes the press (a control), a press that does not select its row, or unpins it.
    assert k["press"]["hit"] == [False, ROOF] and k["press"]["pinned"] and k["press"]["keys"][:2] == [PORCH, ROOF]
    # Catches: the mark lost on the selected ground.
    assert k["selected"][0] == [] and mark_faults(k["selected"][1], roles["dim"]) == [], k["selected"]


def test_a_pinned_session_stays_on_top_with_a_pin_before_its_dot(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row", "hide_all"), checks)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    judge_menu(seen["menu"]); judge_edit(seen["edit"])                       # the acts, the edit mode
    judge_all(seen["all"], seen["reveal"]); judge_look(seen["look"], seen["edit"]["roles"])  # the rest, the look


async def pin_now(page, key: str) -> dict:
    """`pin` of `key`, sent again while the record has no entry for it yet (its conversation listed a moment ago)."""
    for _ in range(20):                                                      # ten seconds at most
        answer = await command(page, "pin", {"session": key, "pinned": True})  # on top
        if answer["ok"] or "no entry" not in str(answer.get("error")):       # done, or another refusal
            return answer                                                    # judged by the caller
        await settle(0.5)                                                    # the next read merges it
    return answer                                                            # the last refusal


async def at_work(person, _app) -> dict:
    """The scene `alive` under reduced motion: `ONE` (at work) pinned above the others, two more at work; the accent's
    count before and after; the mark, the dots and the accent in each palette; the words' x and the second lines."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.send("Emulation.setEmulatedMedia", REDUCED)                   # the dots still and whole
    await unfolded(person)                                                   # the manager, nothing selected
    await until(page, "document.querySelectorAll('#sessions .dot.alive').length === 3", 15.0)  # three at work
    await until(page, "!!document.querySelector('.start-act')"); await settle(0.4)  # the start card drawn
    seen["before"] = sorted(await page.eval(ACCENT))                         # the count with no pin
    seen["pin"] = await pin_now(page, ONE); await first(page, ONE)           # on top
    await page.send("Input.dispatchMouseEvent", AWAY); await settle(0.4)     # no band
    seen["after"], seen["marks"] = sorted(await page.eval(ACCENT)), await page.eval(MARKS)  # the count with one
    for name in PALETTES:                                                    # each built-in palette
        assert (await command(page, "palette", {"name": name}))["ok"]       # set
        await until(page, f"window.__ade.state().settings.values.palette === {name!r}"); await settle(0.4)
        seen[name] = {"accent": await page.eval(f"{ROLE}('accent')"), "dim": await page.eval(f"{ROLE}('dim')"),
                      "dots": await page.eval(DOTS),
                      "mark": await page.eval(MARK % json.dumps(ONE))}       # the three side by side
        await person.shot(f"palette_{name}")                                 # for a person to judge
    assert (await command(page, "palette", {"name": "haides"}))["ok"]; await settle(0.6)  # as it was
    seen["words"], seen["second"] = await page.eval(WORDS), await page.eval(SECOND)  # the words' x; counts, waits
    await person.shot("working")                                             # the pin grey beside the dot
    return seen


def test_the_pin_is_grey_beside_a_working_dot_in_every_palette(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("alive",), at_work)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a pin refused in this scene, the mark not drawn on the row at work, the count changed otherwise.
    assert seen["pin"]["ok"] and seen["marks"] == [ONE], (seen["pin"], seen["marks"])
    assert seen["after"] == seen["before"], seen["after"]
    # Catches: a mark that takes the working dots' tone, or one of its own, in any palette. The dots'
    # opacity 1 holds at every moment now (their aura breathes, never their opacity), not only under reduced motion.
    for name in PALETTES:                                                    # each built-in palette
        p = seen[name]                                                       # its reads
        alive = [(colour, opacity) for _key, cls, colour, opacity in p["dots"] if "alive" in cls.split()]
        assert len(alive) == 3 and set(alive) == {(p["accent"], "1")}, (name, p["dots"])
        assert mark_faults(p["mark"], p["dim"]) == [] and p["dim"] != p["accent"], (name, p["mark"])
    # Catches: words moved on the pinned row.
    assert len(xs(seen)) == 1, seen["words"]
