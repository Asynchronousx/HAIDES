"""Which CLIs the list shows, in headless Chrome at 1440×900 on the fake app: the robot of the Sessions head and the row
of signs it opens (`js/cli_row`, `js/cli_signs`; the rule itself: `tests/usecases/test_filter_source.py`). No session
starts.

C1. Five coding CLIs (scene `five_accounts`), by the pointer. The robot pressed is lit and opens the row under the head:
    one sign for each CLI, whatever its accounts, in the text's colour, in their order, as large as the signs on the
    sessions' rows and the first one in their column, in boxes of 24 px, with no name. A sign pressed: its sessions leave the list, those of every account of its CLI, it is
    dim with a stroke, and wears the orange dot when one of them needs the person; the head says `25 of 30` and goes on
    counting everybody. Pressed again, back.
    Under the pointer the sign grows and nothing around it moves. The last one listed, pressed, leaves none: a line in
    the list's place says so, with the row closed too, and lists every one in one press. The robot pressed again closes
    the row and keeps what is left out. After the signs, always: a CLI that is not in the app, faint, whose press opens
    the form with that one first; at the row's right end the control of the list by CLI and «add».
C2. The keys: `a` opens the row and gives the first sign the keys, ← → move and stop at the ends, space and ↵ press once,
    another key does nothing to a session, Esc gives the keys back with the row open, `a` among the signs closes it.
C3. Beside the lens: its words, its folder and «Working» narrow what the signs leave. Its offer has no line of an
    account; `codex` typed still finds the sessions of Codex. A CLI with one account left out elsewhere reads as listed,
    and a press lists it whole.
C4. One CLI, of two accounts (scene `two_accounts`) or of one (`whole`): the same row, its one sign pressed too; every
    sign stays in sight while a session is carried.
C5. A CLI whose last session leaves the list keeps its sign, which says so and does nothing.
C6. In the four palettes: a listed sign in the text's colour, one left out in the grey,
    the stroke drawn; the control of the list by CLI the same way.
C7. Two CLIs that nobody drew a sign for (scene `two_unsigned`) share one, three dots after the others, that names both;
    a press leaves out both, or lists both while one is out, the dot when one of them needs the person. On the sessions' rows their letters stay.
C8. The row at 240, 291 and 360 px, zoom 100 and 140, with all it can hold (scene `six_signs`): six CLIs and «Others»,
    the control and «add». It begins in the column of the rows' signs and ends where their states end, to the pixel, on
    one line; in the narrowest bar the signs that have no room go on under the first ones, in the same columns, and the
    control and «add» stay at the first line's end.
C9. A CLI with a second account that has no session yet (scene `second_empty`): its sign says what its sessions are, left
    out or listed.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_cli_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from ade.model.palette import contrast                                       # the ratio the palettes are held to
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import KEYS, Hand, at_rest                      # a session carried by the hand
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_row_hover import PALETTES, VARS, channels, hexed         # the four palettes, their colours
from tests.e2e.test_edit_mode import SENT, TAKE, to_list                     # every command sent; the list's keys
from tests.e2e.test_filter_working import WHOLE                              # what a drag asks
from tests.e2e.test_filter_folders import LENS                               # the head's lens
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIX, TWO = ("whole", "tests.fakes.clis.five_accounts"), ("tests.fakes.clis.two_accounts",)  # the scenes
GUIDE, CODEX, WORK, YOURS = "0000000d", "codex", "claude@work", "your-cli"   # the first account's row; three accounts
SEVEN, MINE, OTHERS = ("whole", "tests.fakes.clis.two_unsigned"), "my-cli", ":others"  # one CLI more; the sign of both
FULL = ("whole", "tests.fakes.clis.six_signs")                               # every sign a row can hold
EMPTY = ("whole", "tests.fakes.clis.second_empty")                           # a second account of Codex, without a session
IDS = ["", CODEX, "opencode", "agy", YOURS]                                  # the CLIs, by their first account, in their order
ROBOT = ".robot-ctl"                                                         # the head's robot
DRAWN = """(() => { const at = (s) => document.querySelector(`#sessions ${s}`), seen = (e, p) => getComputedStyle(e, p);
  const row = at('.cli-row'), box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
  return { open: !row.hidden, lit: at('.robot-ctl').matches('.on, .out'), said: at('.robot-ctl').ariaExpanded,
    ink: seen(at('.robot-ctl .icon')).color, title: at('.robot-ctl').title,
    place: row.hidden ? null : (() => { const r = (e) => e.getBoundingClientRect(), y = (e) => Math.round((r(e).top + r(e).bottom) / 2), by = {};
      for (const e of row.querySelectorAll('.cli-tog .cli-sign')) (by[y(e)] ||= []).push(r(e).left);
      const lines = Object.values(by), listed = at('.row[data-key] .line');
      return { lines: lines.map((one) => one.length), apart: Math.max(...lines.flatMap((one) => one.map((x, i) => Math.abs(x - lines[0][i])))),
        start: lines[0][0] - r(at('.label-sessions')).left, end: listed ? r(at('.cli-more')).right - r(listed).right : 0,
        level: ['.cli-by', '.cli-more'].map((s) => y(at(s)) - Number(Object.keys(by)[0])) }; })(),
    own: ((e) => e && seen(e).width)(at('.row[data-key] .cli-sign')),
    faint: [...row.querySelectorAll('.cli-tog.away')].map((e) => [e.dataset.source, e.title, e.ariaPressed]),
    signs: [...row.querySelectorAll('.cli-tog:not(.away)')].map((e) => ({ id: e.dataset.source, name: e.querySelector('.cli-tog-name')?.textContent ?? '',
      sign: e.querySelector('path') ? 'line' : e.querySelector('.cli-sign').textContent, on: e.ariaPressed, hint: e.title,
      label: e.ariaLabel, does: e.ariaDescription, box: box(e), size: seen(e.querySelector('.cli-sign')).width, ink: seen(e).color,
      stroke: seen(e.querySelector('.cli-tog-mark'), '::before').content !== 'none',
      dot: seen(e.querySelector('.cli-tog-mark'), '::after').content !== 'none',
      grown: [...e.querySelectorAll('.cells-grown')].some((g) => seen(g).display !== 'none'),
      stop: e.tabIndex, off: e.disabled })),
    by: Boolean(row.querySelector('.cli-by')), more: row.querySelector('.cli-more')?.textContent ?? null, role: row.querySelector('.cli-signs').getAttribute('role'),
    rows: [...document.querySelectorAll('#sessions .row[data-key]')].map((r) => r.dataset.key),
    count: at('.section-head .dim').textContent, need: at('.need-n').textContent, needs: at('.label-need').title }; })()"""
KEYS_AT = "document.activeElement?.dataset.source ?? `else ${document.activeElement?.className}`"  # whose sign has the keys
OPEN, SHUT = "window.__ade.state().view.cli_row === true", "window.__ade.state().view.cli_row === false"  # as pushed
NONE = """((e) => e.getClientRects().length ? [...e.children].map((one) => one.textContent) : null)(
  document.querySelector('#sessions .cli-none'))"""                          # the line of a list with every CLI left out
OUT = "JSON.stringify(window.__ade.state().view.hidden_sources) === %s"      # who is left out, as pushed
TEXT, ACCENT, TOUCH = ("""(() => { const e = document.createElement('i'); e.style.color = 'var(--%s)'; document.body.append(e);
  const c = getComputedStyle(e).color; e.remove(); return c; })()""" % role for role in ("text", "accent-word", "touch"))


def stands(place: dict, *lines: int) -> bool:
    """The row begins in the list's column, its signs on lines of so many, and ends where the list's rows do, with the
    two controls on its first line."""
    return (place["lines"] == list(lines) and max(place["apart"], abs(place["start"]), abs(place["end"])) <= 0.6
            and max(map(abs, place["level"])) <= 1)


def sign(source: str) -> str:
    """The selector of a CLI's sign in the row."""
    return f'#sessions .cli-tog[data-source="{source}"]'


def of(drawn: dict, source: str) -> dict:
    """A CLI's sign, as drawn."""
    return next(one for one in drawn["signs"] if one["id"] == source)


async def out(page, *sources: str) -> dict:
    """These accounts are left out, as pushed; what is then drawn."""
    await until(page, OUT % json.dumps(json.dumps(list(sources), separators=(",", ":"))), 5.0)
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 500}); await settle(0.4)  # off it
    return await page.eval(DRAWN)


async def opened(person) -> dict:
    """The robot pressed: the row, as drawn."""
    await press_head(person, ROBOT); await until(person.page, OPEN, 5.0); await settle(0.4)
    return await person.page.eval(DRAWN)


async def by_pointer(person, _app) -> dict:
    """C1."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await settle(0.4)
    await page.eval(SENT); await page.eval(TAKE)
    seen["need_ink"] = await page.eval("getComputedStyle(document.querySelector('#sessions .label-need')).color")
    seen["shut"], seen["accent"], seen["text"] = await page.eval(DRAWN), await page.eval(ACCENT), await page.eval(TEXT)
    seen["open"] = await opened(person); await person.shot("clis-01-open")
    await click(person, sign(CODEX)); seen["codex"] = await out(page, CODEX)
    seen["drag"], sent = await page.eval(WHOLE), await page.eval(TAKE)
    seen["sent"] = [one for one in sent if one[0] != "accounts"]             # the row asks what can be added too
    await person.shot("clis-02-codex-out")
    await click(person, sign("")); seen["two"] = await out(page, "", WORK, CODEX)
    seen["selected"] = await page.eval("window.__ade.state().view.selected")
    await click(person, sign("")); await out(page, CODEX); await click(person, sign(CODEX)); seen["back"] = await out(page)
    for source in IDS[:-1]:                                                  # all but the last
        await click(person, sign(source)); await settle(0.4)
    seen["alone"] = await page.eval(DRAWN)
    await click(person, sign(YOURS)); await until(page, "window.__ade.state().view.hidden_sources.length === 6", 5.0)  # it
    await settle(0.4); seen["none"] = [await page.eval(NONE), await page.eval(DRAWN)]; await person.shot("clis-02-none")
    await press_head(person, ROBOT); await until(page, SHUT, 5.0); await settle(0.4); seen["none shut"] = await page.eval(NONE)
    await press_head(person, ROBOT); await until(page, OPEN, 5.0); await settle(0.4)
    await click(person, "#sessions .cli-all"); seen["every"] = await out(page); seen["listed again"] = await page.eval(NONE)
    await click(person, sign(CODEX)); await out(page, CODEX)
    await press_head(person, ROBOT); await until(page, SHUT, 5.0); seen["closed"] = await out(page, CODEX)
    await person.shot("clis-02-closed-orange")
    await command(page, "filter-source", {}); await until(page, SHUT, 5.0); await settle(0.4); seen["listed"] = await page.eval(DRAWN)
    await command(page, "filter-source", {"source": "agy", "shown": False}); await until(page, OPEN, 5.0)
    await press_head(person, ROBOT); await until(page, SHUT, 5.0); seen["quiet"] = await out(page, "agy")
    await person.shot("clis-02-closed-teal")
    return seen


def test_the_robot_opens_a_row_of_signs_and_a_press_leaves_a_clis_sessions_out(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SIX, by_pointer)
    print(json.dumps(seen, ensure_ascii=False))
    shut, whole, codex = seen["shut"], seen["open"], seen["codex"]
    assert (shut["open"], shut["lit"], shut["said"], shut["title"]) == (False, False, "false", "Which CLIs are listed (a)")
    # Catches: a robot dim over an open row, a row that stands elsewhere or wraps, another order, a sign for each account,
    # a name after a sign, signs that look like the sessions at work.
    assert (whole["lit"], whole["said"], whole["ink"], whole["role"]) == (True, "true", seen["accent"], "toolbar")
    assert [one["id"] for one in whole["signs"]] == IDS and whole["more"] == "add"
    assert whole["faint"] == [[one, f"{name}: not on this computer, press to see how to get it", None]
                              for one, name in (("pi", "Pi"), ("dcode", "Deep Agents Code"))]
    assert stands(whole["place"], 7) and {one["ink"] for one in whole["signs"]} == {seen["text"]}, whole["place"]
    assert [one["name"] for one in whole["signs"]] == [""] * 5
    assert [one["sign"] for one in whole["signs"]] == ["line"] * 4 + ["Y"]
    # Catches: a filter whose signs are larger than those of the rows it filters.
    assert all(one["box"][2] == 24 and one["box"][3] == 28 and one["size"] == whole["own"] == "16px" and one["on"] == "true"
               and not one["stroke"] and not one["dot"] for one in whole["signs"])
    assert whole["rows"] == shut["rows"] and len(whole["rows"]) == 30 and whole["count"] == "30"
    # Catches: colour alone, a dot missed or worn by one listed, a count that follows the list, a drag that is refused.
    one = of(codex, CODEX)
    assert (one["on"], one["stroke"], one["dot"]) == ("false", True, True) and one["ink"] != of(codex, "agy")["ink"]
    assert one["hint"] == "Codex: 5 sessions, one needs you, press to list them"
    assert of(whole, CODEX)["hint"] == "Codex: 5 sessions, press to leave them out"
    assert of(whole, YOURS)["hint"] == "your-cli: 1 session, press to leave it out"
    assert (of(whole, "")["hint"], of(whole, "")["label"]) == ("Claude Code: 17 sessions, press to leave them out",
                                                               "Claude Code, 17 sessions")  # of both its accounts
    assert codex["rows"] == [key for key in whole["rows"] if not key.startswith("codex/")] and codex["count"] == "25 of 30"
    assert (codex["need"], codex["needs"]) == ("2", "2 need you · 12m · 1 outside this list") and seen["drag"]
    assert seen["sent"] == [["filter-clis", {"on": True}], ["filter-source", {"source": CODEX, "shown": False}]]
    assert [a["box"] for a in codex["signs"]] == [a["box"] for a in whole["signs"]]  # Catches: a row that moves by a press
    # Catches: a session taken out of the pane because its account left the list; an empty list.
    assert seen["two"]["count"] == "8 of 30" and seen["selected"] == GUIDE
    assert seen["back"]["rows"] == whole["rows"] and seen["alone"]["count"] == "1 of 30"
    # Catches: an empty list that does not say why, or whose way back goes with the row.
    assert seen["none"][0] == seen["none shut"] == ["every CLI is left out", "list all"] and seen["none"][1]["rows"] == []
    assert all(one["stroke"] for one in seen["none"][1]["signs"]) and seen["listed again"] is None
    assert seen["every"]["open"] and seen["every"]["rows"] == whole["rows"]
    # Catches: a choice that goes with its row, one that nothing says, a colour with no words, a colour that stays.
    closed, quiet = seen["closed"], seen["quiet"]
    assert (closed["open"], closed["lit"], closed["rows"]) == (False, True, codex["rows"]) and closed["count"] == "25 of 30"
    assert closed["title"] == "Which CLIs are listed (a) · left out: Codex · 1 needs you"
    assert (quiet["open"], quiet["lit"], quiet["title"]) == (False, True, "Which CLIs are listed (a) · left out: Antigravity")
    assert closed["ink"] == seen["need_ink"] and quiet["ink"] == seen["accent"] != closed["ink"]
    assert (seen["listed"]["lit"], seen["listed"]["title"], seen["listed"]["rows"]) == (
        False, "Which CLIs are listed (a)", whole["rows"])


async def by_keys(person, _app) -> dict:
    """C2, and the pointer over a sign."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await to_list(page); await page.eval(SENT); await page.eval(TAKE)
    await person.key("a"); await until(page, OPEN, 5.0); await settle(0.4)
    seen["first"], seen["still"] = await page.eval(KEYS_AT), await page.eval(DRAWN)
    await person.key("ArrowLeft"); seen["held"] = await page.eval(KEYS_AT)
    await person.key("ArrowRight"); seen["second"] = await page.eval(KEYS_AT)
    await person.shot("clis-03-keys")
    for key in ("d", "s", "n", "ArrowDown"):                                 # keys of the list, on a session
        await person.key(key)
    await settle(0.3); await page.eval(TAKE)
    await person.key(" "); seen["space"] = await out(page, CODEX); seen["kept"] = await page.eval(KEYS_AT)
    await person.key("Enter"); await out(page); seen["sent"] = await page.eval(TAKE)
    await person.key("Escape"); await settle(0.3)
    seen["esc"] = [await page.eval(KEYS_AT), (await page.eval(DRAWN))["open"]]
    await person.key("a"); await settle(0.3); seen["again"] = await page.eval(KEYS_AT)
    await person.key("a"); await until(page, SHUT, 5.0); await settle(0.3)
    seen["shut"] = [await page.eval(KEYS_AT), (await page.eval(DRAWN))["open"]]
    await opened(person); seen["pressed"] = await page.eval(KEYS_AT)         # by the pointer: the keys stay
    x, y, w, h = of(await page.eval(DRAWN), "agy")["box"]
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + w / 2, "y": y + h / 2}); await settle(0.4)
    seen["over"] = await page.eval(DRAWN); seen["touch"] = await page.eval(TOUCH)
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    await settle(0.3); seen["reduced"] = await page.eval(DRAWN)
    return seen


def test_the_row_of_signs_is_used_by_the_keys(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SIX, by_keys)
    print(json.dumps(seen, ensure_ascii=False))
    assert (seen["first"], seen["held"], seen["second"]) == ("", "", CODEX)   # Catches: keys that wrap, or start elsewhere
    assert [one["stop"] for one in seen["still"]["signs"]] == [0, -1, -1, -1, -1]
    # Catches: a key that reaches a session, a press counted twice, the keys lost by the push that answers it.
    assert seen["sent"] == [["filter-source", {"source": CODEX, "shown": shown}] for shown in (False, True)]
    assert seen["kept"] == CODEX and seen["space"]["count"] == "25 of 30" and len(seen["space"]["rows"]) == 25
    assert seen["esc"][1] is True and seen["esc"][0] not in IDS and seen["again"] == ""
    assert seen["shut"][1] is False and seen["shut"][0] not in IDS and seen["pressed"] not in IDS
    over, still = of(seen["over"], "agy"), of(seen["still"], "agy")
    # Catches: neighbours moved by the one that grows, a growth under reduced motion.
    assert over["grown"] and over["ink"] == seen["touch"]                    # its larger drawing in place of the first
    assert not still["grown"] and not of(seen["reduced"], "agy")["grown"]
    assert [one["box"] for one in seen["over"]["signs"]] == [one["box"] for one in seen["still"]["signs"]]


async def with_the_lens(person, _app) -> dict:
    """C3 and C5."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await opened(person)
    assert (await command(page, "filter-source", {"source": WORK, "shown": False}))["ok"]  # one of two, elsewhere
    seen["part"] = await out(page, WORK)
    await press_head(person, LENS); await until(page, "!!document.querySelector('#sessions .filter-folder')", 5.0)
    await settle(0.4); await person.shot("clis-04-with-the-lens")
    seen["offer"] = await page.eval("[...document.querySelectorAll('#sessions .filter-folder .name')].map((e) => e.textContent)")
    seen["says"] = await page.eval("document.querySelector('#sessions .filter-field').placeholder")
    await person.type("codex"); await settle(0.8); seen["words"] = await page.eval(DRAWN)
    for _ in "codex":
        await person.key("Backspace")
    await settle(0.8)
    assert (await command(page, "filter-working", {"on": True}))["ok"]; await settle(0.5)
    seen["working"] = await page.eval(DRAWN)
    assert (await command(page, "filter-folder", {"folder": "~/shop"}))["ok"]; await settle(0.5)
    seen["folder"] = await page.eval(DRAWN)
    await press_head(person, LENS); await settle(0.6); seen["lens_shut"] = await page.eval(DRAWN)
    assert (await command(page, "hide", {"session": f"{YOURS}/00000005"}))["ok"]
    await until(page, "window.__ade.state().rows.length === 29", 8.0); await settle(0.4)
    seen["left"] = (await page.eval(DRAWN))["signs"]; await click(person, sign(YOURS)); await settle(0.4)
    seen["still"] = await page.eval("[document.querySelector('#keymenu .said').textContent, window.__ade.state().view.hidden_sources]")
    await click(person, sign("")); seen["whole"] = await out(page)           # its other account back beside it
    return seen


def test_the_signs_and_the_lens_narrow_together(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SIX, with_the_lens)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["offer"][0].endswith("Working") and not {"personal", "work", "codex", "your-cli"} & set(seen["offer"])
    assert seen["says"] == "Filter by name, folder, CLI or state"
    assert sum(key.startswith("codex/") for key in seen["words"]["rows"]) == 5  # Catches: words that find no CLI
    for case in ("words", "working", "folder", "lens_shut"):                 # Catches: the lens listing them again
        assert not [key for key in seen[case]["rows"] if key.startswith(WORK)] and seen[case]["open"], case
    assert 0 < len(seen["folder"]["rows"]) <= len(seen["working"]["rows"]) < 21 == len(seen["lens_shut"]["rows"])
    assert seen["lens_shut"]["count"] == "21 of 30" and [one["id"] for one in seen["left"]] == IDS
    # Catches: a row that changes as a session ends; a press that leaves out what has nothing in the list.
    assert seen["left"][-1]["hint"] == "your-cli: no session" and seen["still"] == ["your-cli has no session in the list", [WORK]]
    # Catches: a CLI left out for a part of it, a press that leaves out the rest of it.
    part = of(seen["part"], "")
    assert (part["on"], part["stroke"], part["hint"]) == ("true", False, "Claude Code: 17 sessions, press to list them all")
    assert seen["whole"]["count"] == "29"


async def one_cli(person, _app) -> dict:
    """C4: the row as opened by its key; its one sign pressed, a faint one, the last word."""
    page, seen = person.page, {}
    await unfolded(person); await to_list(page); await page.eval(SENT)
    await person.key("a"); await until(page, OPEN, 5.0); await settle(0.4)
    seen["open"], seen["keys"] = await page.eval(DRAWN), await page.eval(KEYS_AT)
    await person.shot(f"clis-05-of-one-cli-{len(seen['open']['signs'])}")
    hand = Hand(page); await hand.drag((await page.eval(KEYS))[2], 1.5)      # a session carried, not let go
    await until(page, "!!document.querySelector('#sessions.ordering')", 5.0); await settle(0.3)
    seen["carried"] = await page.eval("[...document.querySelectorAll('#sessions .cli-tog.away')].map((e) => getComputedStyle(e).visibility)")
    await person.key("Escape"); await hand.let_go(); await at_rest(page)
    await click(person, sign("")); await until(page, "!document.querySelector('#sessions .cli-none').hidden", 5.0)
    seen["none"] = await page.eval(NONE)
    seen["heard"] = await until(page, "document.getElementById('told').textContent", 2.0); await click(person, "#sessions .cli-all"); await out(page)
    await person.key("Tab")                                                  # from the signs' one stop to its own
    seen["tab"] = await page.eval("document.activeElement.className"); await person.key("ArrowLeft")
    seen["left"] = await page.eval("document.activeElement.className"); await person.key("Tab"); await person.key("Enter")
    seen["by_keys"] = await until(page, FORM, 5.0); await person.key("Escape"); await until(page, f"!({FORM})", 5.0)
    for name, which in (("faint", ".cli-tog.away[data-source=opencode]"), ("add", ".cli-more")):  # the form, by both
        await click(person, f"#sessions {which}"); await until(page, FORM, 5.0); await settle(0.4)
        seen[name] = await page.eval("document.querySelector('#tb-menu .chosen')?.textContent ?? null")
        await person.key("Escape"); await until(page, f"!({FORM})", 5.0)
    return seen


@pytest.mark.parametrize("scenes", [("whole", "tests.fakes.clis.one_account"), TWO], ids=["one account", "two accounts"])
def test_one_cli_alone_has_the_same_row(tmp_path, request, scenes):
    """Catches: a sign that cannot be pressed, two signs of one CLI, a switch that goes with the second account, a word
    or a faint sign that opens nothing, a name in the row."""
    seen = run_pair(tmp_path, request, scenes, one_cli)
    print(json.dumps(seen, ensure_ascii=False))
    [only] = seen["open"]["signs"]
    assert (only["name"], only["off"], only["on"]) == ("", False, "true") and seen["keys"] == ""
    assert seen["open"]["by"] and seen["open"]["more"] == "add" and [one[0] for one in seen["open"]["faint"]][:3] == ["codex", "opencode", "agy"]
    # Catches: «add» out of Tab's way, or out of the arrows'; a list left empty that a screen reader is not told of.
    assert (seen["tab"], seen["left"], bool(seen["by_keys"])) == ("cli-more", "cli-by", True), seen
    assert seen["heard"] == "every CLI is left out"
    assert seen["none"] == ["every CLI is left out", "list all"] and len(seen["open"]["place"]["lines"]) == 1
    assert (seen["faint"], seen["add"]) == ("OpenCode", "Codex")             # the one pressed; else the first there is
    # Catches: the faint signs gone for as long as a session is carried, as the sessions of a held group are.
    assert len(seen["carried"]) >= 3 and set(seen["carried"]) == {"visible"}


async def in_looks(person, _app) -> dict:
    """C6: one left out, in each palette."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await opened(person); await click(person, sign(CODEX)); await out(page, CODEX)
    for palette in PALETTES:
        assert (await command(page, "palette", {"name": palette}))["ok"]; await settle(0.6)
        seen[palette] = {**await page.eval(DRAWN), "vars": await page.eval(VARS)}
        await person.shot(f"clis-06-{palette}")
    return seen


def test_a_sign_left_out_reads_so_in_every_palette(tmp_path, request):
    """Catches: a palette where listed and left out are told by nothing, or by the colour alone; a sign that reads as «working»."""
    seen = run_pair(tmp_path, request, SIX, in_looks)
    for name, one in seen.items():
        codex, agy, ground = of(one, CODEX), of(one, "agy"), one["vars"]["--ground"]
        assert codex["stroke"] and codex["dot"] and not agy["stroke"], name
        assert hexed(channels(agy["ink"])) == one["vars"]["--text"] and hexed(channels(codex["ink"])) == one["vars"]["--dim"], name
        assert contrast(hexed(channels(agy["ink"])), ground) >= 3, name


async def with_others(person, _app) -> dict:
    """C7, by the pointer and by the keys."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await settle(0.4); await page.eval(SENT); await page.eval(TAKE)
    seen["open"] = await opened(person); await person.shot("clis-07-others")
    seen["letters"] = await page.eval("""['your-cli', 'my-cli'].map((who) =>
      document.querySelector(`#sessions .row[data-key^="${who}/"] .cli-sign`).textContent)""")
    await click(person, sign(OTHERS)); seen["left"] = await out(page, MINE, YOURS)
    await click(person, sign(OTHERS)); seen["back"] = await out(page)
    assert (await command(page, "filter-source", {"source": MINE, "shown": False}))["ok"]  # one of the two, elsewhere
    seen["half"] = await out(page, MINE)
    await click(person, sign(OTHERS)); seen["both"] = await out(page)
    seen["sent"] = await page.eval(TAKE)
    return seen


def test_two_clis_with_no_drawing_share_one_sign(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SEVEN, with_others)
    print(json.dumps(seen, ensure_ascii=False))
    whole, left = seen["open"], of(seen["left"], OTHERS)
    # Catches: letters in the row for two of them, a sign in their place among the others, a hint that names nobody.
    assert [one["id"] for one in whole["signs"]] == [*IDS[:-1], OTHERS] and whole["signs"][-1]["sign"] == "line"
    assert of(whole, OTHERS)["hint"] == "Others: your-cli, my-cli: 3 sessions, press to leave them out"
    assert of(whole, OTHERS)["label"] == "Others: your-cli, my-cli, 3 sessions" and seen["letters"] == ["Y", "M"]
    # Catches: a press that turns one of the two, a dot missed.
    assert (left["on"], left["stroke"], left["dot"]) == ("false", True, True) and seen["left"]["count"] == "29 of 32"
    assert left["hint"] == "Others: your-cli, my-cli: 3 sessions, one needs you, press to list them"
    assert seen["back"]["count"] == "32" and of(seen["half"], OTHERS)["on"] == "true" and seen["both"]["count"] == "32"
    assert seen["sent"][-1] == ["filter-source", {"source": MINE, "shown": True}]  # the one left out alone


async def with_an_empty_one(person, _app) -> dict:
    """C9: Codex left out, and listed again."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); seen["open"] = await opened(person)
    await click(person, sign(CODEX)); seen["left"] = await out(page, CODEX)
    await person.shot("clis-09-second-empty")
    await click(person, sign(CODEX)); seen["back"] = await out(page)
    return seen


def test_an_account_without_a_session_does_not_keep_its_clis_sign_lit(tmp_path, request):
    """Catches: Codex left out, its sessions gone from the list, and its sign as if they were there (finding A13)."""
    seen = run_pair(tmp_path, request, EMPTY, with_an_empty_one)
    print(json.dumps(seen, ensure_ascii=False))
    whole, left, back = (of(seen[one], CODEX) for one in ("open", "left", "back"))
    assert whole["hint"] == back["hint"] == "Codex: 5 sessions, press to leave them out" and whole["on"] == back["on"] == "true"
    assert (left["on"], left["stroke"], left["dot"]) == ("false", True, True) and seen["left"]["count"] == "25 of 30"
    assert left["hint"] == "Codex: 5 sessions, one needs you, press to list them"


FORM = """((e) => Boolean(e?.getClientRects().length) && e.getAttribute('aria-label') === 'Add a CLI or an account')(
  document.querySelector('#tb-menu'))"""                                     # the box, on it
BOXES = """[...document.querySelectorAll('#sessions .cli-signs :is(.cli-tog, .cli-by)')].map((e) => {
  const r = e.getBoundingClientRect(); return [r.left, r.right]; })"""       # what can be pressed in the row


async def in_widths(person, _app) -> dict:
    """C8."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await opened(person)
    for zoom in (100, 140):
        assert (await command(page, "zoom", {"percent": zoom}))["ok"]
        for wide in (240, 291, 360):
            assert (await command(page, "widths", {"bar": wide}))["ok"]; await settle(0.5)
            seen[f"{wide} at {zoom}"] = [(await page.eval(DRAWN))["place"], await page.eval(BOXES)]
            await person.shot(f"clis-08-{wide}-{zoom}")
    return seen


def test_the_row_begins_and_ends_with_the_list(tmp_path, request):
    """Its signs go on under the first ones in the narrowest bar alone; «add» never leaves the first line's end."""
    seen = run_pair(tmp_path, request, FULL, in_widths)
    print(json.dumps(seen))
    for case, (place, boxes) in seen.items():
        zoom = int(case.split()[-1]) / 100
        # Catches: a row in the middle of the bar, «add» under the signs, a second line with room for all on the first.
        assert stands(place, *((5, 2) if case.startswith("240") else (7,))), (case, place)
        # Catches: a box too small to press.
        assert len(boxes) == 8 and all(23.9 <= (b - a) / zoom <= 24.6 for a, b in boxes), (case, boxes)
