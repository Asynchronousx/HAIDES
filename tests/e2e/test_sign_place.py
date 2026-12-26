"""The place of the CLIs' signs on the sessions' rows, and when a row has one (`js/row_marks`, `js/sources` `signed`,
clis.css): at the row's left, in the middle of its two lines; «Sessions» in Settings, `sessions`, says when. The pin of a
pinned row has its one place, right before the dot (bar.css). On the fake app with thirty sessions on six accounts of five
CLIs, the session `codex/00000007` pinned: another CLI, a name cut short, a pin, and the selected row, all on one.

1. «Sessions» stands in Settings' group of that name, the first of its two lines, with its four choices;
   «logo» is chosen until the person says otherwise, a press
   on «off» applies at once. At 1280 and at 820 px a sign is a box of 16 px, 12 px into the row, in the
   middle of its height; both lines begin 28 px after it, or with no sign 12 px into the row, with no empty place. The
   name goes on to 8 px before its dot, or before the pin, 12 px, that stands 8 px before the dot. The signs move no row,
   no dot and no pin, and a name ends where it ended.
2. A sign and a pin are grey, dark and light, on the selected row too.
3. In the edit mode, on a held row and in the switcher the sign stands where it stood; the switcher has no pin, and the
   edit mode has the pin's control in its place.
4. With one CLI on every row, on one account or on two, a row has no sign. A list whose
   sessions of a second CLI go loses its signs, and one the filter narrows to one CLI keeps them.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sign_place.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.peek_page import move                                         # the pointer
from tests.e2e.row_drag_page import Hand, at_rest                            # a row held by hand
from tests.e2e.switcher_page import BOX, chord                               # the session switcher
from tests.e2e.test_cli_signs import SIX, TWO, shown                         # the scenes; a window's size
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_row_hover import VARS, channels, hexed                   # the palette as pushed; a colour's bytes
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = """((all) => [...document.querySelectorAll(all)].map((row) => { const two = (v) => Math.round(v * 100) / 100;
  const box = (e) => (e && e.getClientRects().length ? (r => [r.left, r.top, r.right, r.bottom].map(two))
    (e.getBoundingClientRect()) : null), ink = (e) => (e ? getComputedStyle(e).color : null);
  const part = (s) => row.querySelector(s), lines = row.querySelectorAll('.line'), css = getComputedStyle(part('.dot'));
  const [sign, pin] = [part('.cli-sign'), part('.pin-mark')], name = part('.name');
  return {key: row.dataset.key, pinned: row.classList.contains('pinned'), cut: name.scrollWidth > name.clientWidth,
    box: Object.fromEntries(Object.entries({row, first: lines[0], second: lines[1], name, sign, pin,
      where: part('.where'), dot: part('.dot'), control: part('.row-pin')}).map(([k, e]) => [k, box(e)])),
    dot: [part('.dot').textContent, css.color, css.fontSize, css.textShadow], ink: [ink(sign), ink(pin)]}; }))"""
CHOICE = """((end) => end && {group: end.closest('.settings-box').className,
  lines: [...end.closest('.settings-box').querySelectorAll('.settings-line')].map((e) => [e.contains(end), e.textContent]),
  words: [...end.children].map((b) => [b.textContent, b.getAttribute('aria-checked')]),
  at: [...end.children].map((b) => (r => [r.left + r.width / 2, r.top + r.height / 2])(b.getBoundingClientRect()))})(
  document.querySelector('.panel-settings .settings-end[aria-label="Sessions"]'))"""  # the setting's row, as drawn
LIST, ENTRIES, PANEL = "#sessions .row", ".switcher .switch-entry", "!!document.querySelector('.panel-settings')"
TOP = "codex/00000007"                                                       # pinned here
WIDE, NARROW = (1280, 860), (820, 700)                                       # the drawing's window; a small one
CHOICES = ("logo", "off")                                                    # as the panel sends them
FOUR = ["logo", "by CLI", "numbers", "off"]                                  # as it says them
WHEN = "window.__ade.state().settings.values.sessions"                       # and as pushed


async def rows(page, all_: str = LIST) -> dict:
    """Each row by its key, as drawn now."""
    return {one["key"]: one for one in await page.eval(f"{ROWS}({json.dumps(all_)})")}


async def pinned_first(person) -> None:
    """The thirty rows, the long one of another CLI pinned and selected."""
    page = person.page
    await unfolded(person); await until(page, "document.querySelectorAll('#sessions .row').length === 30", 15)
    await command(page, "pin", {"session": TOP, "pinned": True})
    await until(page, f"window.__ade.state().rows[0].key === {json.dumps(TOP)}")
    await command(page, "select", {"session": TOP}); await shown(person, WIDE); await settle(0.6)


async def settings(person) -> "dict | None":
    """The panel opened by its key, the keys in the list; the row «Sessions» in it."""
    await to_list(person.page); await person.key(","); await until(person.page, PANEL); await settle(0.3)
    return await person.page.eval(CHOICE)


async def press(page, x: float, y: float) -> None:
    """A press of the mouse's button."""
    for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
        extra = {} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **extra})


async def choose(page, value: str) -> None:
    """The setting, as the panel sends it."""
    assert (await command(page, "setting", {"name": "sessions", "value": value}))["ok"]; await settle(0.5)


async def chosen(person, _app) -> dict:
    """The list with the signs and without, by presses in the panel; narrow too; the switcher."""
    page, seen = person.page, {}
    await pinned_first(person); seen["logo"] = await rows(page)
    seen["panel"] = [await settings(person)]
    for at in (1, 0, 1):                                                     # off, on, off
        await press(page, *seen["panel"][0]["at"][FOUR.index(CHOICES[at])]); await until(page, f"{WHEN} === {CHOICES[at]!r}"); await settle(0.3)
        seen[f"pressed {CHOICES[at]}"] = await rows(page); seen["panel"].append(await page.eval(CHOICE))
    seen["off"] = seen["pressed off"]
    await person.shot("sign-place-settings"); await person.key("Escape"); await chord(page); await until(page, BOX)
    await settle(); seen["entries off"] = await rows(page, ENTRIES); await person.key("Escape")
    await shown(person, NARROW); seen["narrow off"] = await rows(page)
    await choose(page, "logo"); seen["narrow"] = await rows(page)
    return seen


def faults(drawn: dict, signs: bool = True) -> list:
    """What is out of its place, in words: a sign on every row, or on none; a pin on the pinned rows alone; both lines
    of a row at one edge, after the sign or, with none, where a sign would stand."""
    wrong = []
    for key, one in drawn.items():
        box = one["box"]; sign, pin, row, dot = (box[part] for part in ("sign", "pin", "row", "dot"))
        edge, end = row[0] + (40 if signs else 12), pin[0] if pin else dot[0]  # where the words begin; what ends the name
        if bool(sign) != signs or bool(pin) != one["pinned"]:
            wrong.append([key, "which marks it has"])
        if sign and not (abs(sign[0] - row[0] - 12) < 0.1 and sign[2] - sign[0] == sign[3] - sign[1] == 16
                         and abs((sign[1] + sign[3] - row[1] - row[3]) / 2) <= 0.5):  # in the middle of the two lines
            wrong.append([key, "the sign", sign])
        if any(abs(box[part][0] - edge) >= 0.1 for part in ("name", "where")):  # no hole where a sign would stand
            wrong.append([key, "where the words begin", box["name"], box["where"]])
        if pin and not (abs(dot[0] - pin[2] - 8) < 0.1 and abs(pin[2] - pin[0] - 12) < 0.1
                        and abs((pin[1] + pin[3] - box["first"][1] - box["first"][3]) / 2) <= 0.5):
            wrong.append([key, "the pin", pin])
        if abs(end - box["name"][2] - 8) >= 0.1:                             # the rest of the first line is the name's
            wrong.append([key, "the name", box["name"]])
    return wrong


def still(one: dict, other: dict) -> list:
    """The rows whose box, dot, pin or name's end differ between two drawings of the list."""
    kept = lambda drawn: {key: ([row["box"][part] for part in ("row", "dot", "pin")], row["box"]["name"][2], row["dot"])  # noqa: E731
                          for key, row in drawn.items()}
    return [key for key, was in kept(one).items() if kept(other)[key] != was]


def test_the_sign_stands_at_the_left_of_both_lines_and_the_person_says_when(tmp_path, request):
    """The panel's row, its presses, and every row measured with its sign and without, wide and narrow."""
    seen = run_pair(tmp_path, request, (SIX,), chosen)
    panel, words = seen["panel"], [one["words"] for one in seen["panel"]]    # at the opening, then after each press
    # Catches: the row in «More» or in another group, a choice that says another one, or one that waits for a restart.
    lines = panel[0]["lines"]                                                # the group's
    assert "settings-box-sessions" in panel[0]["group"] and [mine for mine, _ in lines] == [True], lines
    assert [[word for word, _ in one] for one in words] == [FOUR] * 4
    assert [[word for word, on in one if on == "true"] for one in words] == [["logo"], ["off"]] * 2
    # Catches: a sign in a line of the row, an empty place without one, a pin anywhere else, a row that moves.
    assert [faults(seen[one]) for one in ("logo", "narrow")] == [[], []]
    assert [faults(seen[one], signs=False) for one in ("off", "narrow off")] == [[], []]
    assert seen["pressed logo"] == seen["logo"] and not still(seen["logo"], seen["off"])
    assert not still(seen["narrow"], seen["narrow off"]) and len(seen["entries off"]) == 30
    assert not any(one["box"]["sign"] for one in seen["entries off"].values())
    assert seen["logo"][TOP]["cut"] and seen["logo"][TOP]["box"]["pin"]  # the hard one: cut short, with a pin


async def greys(person, _app) -> dict:
    """The colours of the marks, at rest and on the selected row."""
    page, seen = person.page, {}
    await pinned_first(person); await move(page, 900, 600)
    for palette in ("haides", "haides-light"):
        await command(page, "palette", {"name": palette})
        await until(page, f"window.__ade.state().settings.values.palette === {palette!r}"); await settle(0.4)
        drawn, vars_ = await rows(page), await page.eval(VARS)
        seen[palette] = [vars_, drawn[TOP]["ink"], drawn["codex/00000002"]["ink"]]
        await person.shot(f"sign-place-{palette}")
    return seen


def test_a_sign_and_a_pin_are_grey(tmp_path, request):
    """Two palettes; the selected row and one at rest, each with a sign and a pin."""
    # Catches: a sign or a pin that reads as «working».
    seen = run_pair(tmp_path, request, (SIX,), greys)
    assert len(seen) == 2
    for case, (vars_, selected, rest) in seen.items():
        want = [vars_["--dim"]] * 2                                          # the sign's, the pin's
        assert [hexed(channels(one)) for one in rest] == want, (case, rest)
        assert [hexed(channels(one)) for one in selected] == want, (case, selected)


async def moved(person, _app) -> dict:
    """The edit mode, a row held below the pinned ones, the switcher."""
    page, seen, held = person.page, {}, "codex/00000002"
    await pinned_first(person); seen["rest"] = await rows(page)
    await to_list(page); await person.key("m"); await until(page, "!!document.querySelector('#sessions.editing')")
    await settle(0.4); seen["edit"] = await rows(page); await person.shot("sign-place-edit"); await person.key("Escape")
    await settle(0.4); hand = Hand(page); await hand.drag(held, 2.4); await settle(0.4)
    seen["held"] = (await rows(page))[held]; await person.shot("sign-place-held")
    await hand.let_go(); await at_rest(page); await settle(0.4)
    await chord(page); await until(page, BOX); await settle(); seen["entries"] = await rows(page, ENTRIES)
    await person.shot("sign-place-switcher"); await person.key("Escape")
    return seen


def test_the_edit_mode_a_held_row_and_the_switcher(tmp_path, request):
    """The same place wherever a row is drawn."""
    seen = run_pair(tmp_path, request, (SIX,), moved)
    # Catches: a sign that the edit mode hides or moves, a row that grows, a sign left where the held row stood.
    assert all(one["box"]["control"] and not one["box"]["pin"] for one in seen["edit"].values())  # never both
    for key, one in seen["edit"].items():
        now, was = one["box"], seen["rest"][key]["box"]
        assert (now["sign"], now["row"][3] - now["row"][1]) == (was["sign"], was["row"][3] - was["row"][1]), key
    assert not faults({"held": seen["held"]})
    entries = seen["entries"]                                                # Catches: other places there
    assert len(entries) == 30 and not any(one["box"]["pin"] for one in entries.values())
    assert not faults({key: {**one, "pinned": False} for key, one in entries.items()})


async def one_cli(person, _app) -> dict:
    """The rows by each of the two choices, a pinned one among them, and what Settings says of it."""
    page = person.page
    await unfolded(person); await until(page, "document.querySelectorAll('#sessions .row').length > 2", 15)
    await settle(1); key = await page.eval("window.__ade.state().rows[1].key")
    await command(page, "pin", {"session": key, "pinned": True}); await settle(0.6)
    seen = {}
    for value in CHOICES:
        await choose(page, value); seen[value] = await rows(page)
    return {**seen, "panel": await settings(person)}


@pytest.mark.parametrize("scenes", [("hide_all",), (TWO,)], ids=["one account", "two of one CLI"])
def test_one_cli_has_its_sign_on_every_row_and_none_once_off(tmp_path, request, scenes):
    """The list looks the same with one CLI as with five, whatever its accounts."""
    # Catches: a sign that waits for a second CLI, a hole where a sign would stand.
    seen = run_pair(tmp_path, request, scenes, one_cli)
    assert [faults(seen["logo"]), faults(seen["off"], signs=False)] == [[], []]
    assert any(one["pinned"] for one in seen["logo"].values()) and not still(seen["logo"], seen["off"])
    assert seen["panel"]["words"] == [[word, str(word == "off").lower()] for word in FOUR]


async def fewer(person, _app) -> dict:
    """The list narrowed to one account, then left with the sessions of Claude Code's two accounts alone."""
    page = person.page
    await unfolded(person); await until(page, "document.querySelectorAll('#sessions .row').length === 30", 15)
    assert (await command(page, "filter-source", {"source": "codex"}))["ok"]; await settle(0.5)
    seen = {"narrowed": await rows(page)}
    assert (await command(page, "filter-source"))["ok"]
    for key in await page.eval("window.__ade.state().rows.filter((r) => r.source && r.source !== 'claude@work').map((r) => r.key)"):
        assert (await command(page, "hide", {"session": key}))["ok"]
    await until(page, "document.querySelectorAll('#sessions .row').length === 17", 15); await settle(0.4)
    return {**seen, "left": await rows(page)}


def test_the_signs_stay_whatever_the_list_has(tmp_path, request):
    """Five of Codex drawn alone keep their signs; so do seventeen of one CLI, the last that is left."""
    # Catches: signs that come and go as the filter narrows, or with the last session of a second CLI.
    seen = run_pair(tmp_path, request, (SIX,), fewer)
    assert len(seen["narrowed"]) == 5 and not faults(seen["narrowed"])
    assert len(seen["left"]) == 17 and not faults(seen["left"])
