"""A session moved up or down in the list without dragging it (the person: «we could add an up/down button in the row to
make them go down or up in the list»), with real presses and keys in headless Chrome. The scenes `agents_row` and
`hide_all`: the agent view's row above six made-up rooms.

- In the edit mode each session row has two small arrows: up at the end of its first line, after the trash, down right
  under it at the end of the second; outside the mode, on the agent view's row and in a narrowed list there is none. No
  row grows. A press moves its row one place, selects and opens nothing and leaves the keys where they were.
- Alt+↑ and Alt+↓ move the selected session while the list has the keys, in the edit mode too; it stays selected and in
  view. In the terminal they are the program's.
- Both stop at the ends and at the border between the pinned rows and the others: an arrow that leads nowhere is drawn
  fainter. A key with nothing selected, or in a narrowed list, says why nothing moved.
- A screen reader hears where the row stands after each move; nothing of it is seen.
- The way back, «newest first», under the rows in the edit mode only once some row was moved by hand: one press, every
  session where its own start puts it, the pinned ones still on top.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_arrows.py [--shots DIR]
"""
import json                                                                  # keys written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import ALT                                                # the modifier's bit
from tests.e2e.pair_rig import run_pair                                      # the fake app and Chrome
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import KEYS, PINNED, seen, sent, watch          # the list as drawn; the commands sent
from tests.e2e.switcher_page import FOCUS, SELECTED                          # where the keys go; the selection
from tests.e2e.test_edit_mode import PENCIL, to_list                         # the mode's control; the keys in the list
from tests.e2e.test_row_drag import AGENTS, BYTES, ORDER, SCENES, ready      # the six rooms, the view's row above
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.hide_all import ATTIC, CELLAR, KITCHEN, PORCH, ROOF, SHED  # the six rooms, newest first

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ARROWS = """Object.fromEntries([...document.querySelectorAll('#sessions .row')].map((r) => { const one = (d) => {
  const a = r.querySelector(`.row-move[data-step="${d}"]`); if (!a || !a.getClientRects().length) return null;
  const b = a.getBoundingClientRect(), l = a.closest('.line'), around = [...l.children].filter((e) => e.getClientRects().length
    && !e.matches('.pin-mark, .cli-sign')); return {at: [b.left, b.top, b.width, b.height], idle: a.classList.contains('idle'),
    opacity: getComputedStyle(a).opacity, line: [...r.children].indexOf(l), last: around.at(-1) === a,
    before: around.at(-2).className, name: a.getAttribute('aria-label')}; };
  return [r.dataset.key, {up: one(-1), down: one(1), height: r.getBoundingClientRect().height}]; }))"""  # as drawn
BACK = """(b => b && b.getClientRects().length ? [b.textContent, b.getBoundingClientRect().top >=
  document.querySelector('#sessions .rows').getBoundingClientRect().bottom - 0.5] : null)(document.querySelector('.order-back'))"""
HEARD = """(e => [e.textContent, e.getAttribute('role'), e.getBoundingClientRect().width <= 1])
  (document.getElementById('told'))"""                                     # what a screen reader hears; not seen
SAID = "document.querySelector('#keymenu .said').textContent"                # the message line
IN_VIEW = """(k => { const r = document.querySelector(`#sessions .row[data-key="${k}"]`).getBoundingClientRect(),
  b = document.querySelector('#sessions .list-body').getBoundingClientRect(), m = document.querySelector('#sessions .list-more');
  return r.top >= b.top - 1 && r.bottom <= (m.hidden ? b.bottom : m.getBoundingClientRect().top) + 1; })(%s)"""


async def press_arrow(person, key: str, way: str) -> None:
    """A real press on one arrow of a row, where it is drawn now; the push drawn after it."""
    x, y, w, h = (await person.page.eval(ARROWS))[key][way]["at"]            # where it is
    await (await person.front()).mouse(x + w / 2, y + h / 2)                 # pressed and released
    await settle(0.4)                                                        # the move, and its push


async def arrows(person, app) -> dict:
    """The arrows as drawn, outside the mode and in it, with a pin; presses; a narrowed list; the way back."""
    page, _hand = await ready(person)
    out = {"outside": await page.eval(ARROWS)}
    await page.eval(PENCIL); await until(page, "!!document.querySelector('#sessions.editing')"); await settle(0.3)
    out["mode"], out["no way back"] = await page.eval(ARROWS), await page.eval(BACK); await person.shot("arrows")
    await command(page, "pin", {"session": KITCHEN}); await until(page, f"{PINNED}.length === 1"); await settle(0.3)
    out["pinned"] = await page.eval(ARROWS)
    before = [await page.eval(SELECTED), await page.eval(FOCUS)]; await watch(page)
    for key, way in ((ATTIC, "up"), (SHED, "down"), (KITCHEN, "down")):      # each leads nowhere
        await press_arrow(person, key, way)
    out["nowhere"] = [await page.eval(KEYS), await sent(page)]
    await press_arrow(person, ROOF, "up"); await press_arrow(person, ATTIC, "down")
    out["pressed"] = [(await seen(page))["order"], await page.eval(KEYS), await sent(page), await page.eval(HEARD),
                      [await page.eval(SELECTED), await page.eval(FOCUS)] == before]
    out["way back"] = await page.eval(BACK); await person.shot("arrows-moved")
    await command(page, "filter", {"text": "sh"}); await settle(0.5)
    out["narrowed"] = [[v["up"], v["down"]] for v in (await page.eval(ARROWS)).values()] + [await page.eval(BACK)]
    await command(page, "filter", {}); await settle(0.5); await watch(page)
    x, y = await page.eval("(b => { const r = b.getBoundingClientRect(); return [r.left + 60, r.top + r.height / 2]; })"
                           "(document.querySelector('.order-back'))")
    await (await person.front()).mouse(x, y); await settle(0.5)              # one press
    out["back"] = [await page.eval(KEYS), await page.eval(PINNED), await page.eval(BACK), await sent(page)]
    await page.eval(PENCIL); await settle(0.3); out["left"] = [await page.eval(BACK), await page.eval(ARROWS)]
    return out


def test_the_edit_mode_s_arrows_move_a_row_one_place_and_the_way_back(tmp_path, request):
    # Catches: arrows at rest, on the agent view's row or in a narrowed list; a row that grows; an arrow that crosses the
    # pins or looks alive at an end; a press that selects, opens or takes the keys; a way back with nothing to undo, one
    # that unpins, or one drawn over the rows.
    s = run_pair(tmp_path, request, SCENES, arrows)
    assert all(v["up"] is None and v["down"] is None for v in s["outside"].values()) and s["no way back"] is None, s
    mode, heights = s["mode"], {k: v["height"] for k, v in s["outside"].items()}
    assert mode.pop("agents")["up"] is None and {k: v["height"] for k, v in mode.items()} == {
        k: h for k, h in heights.items() if k != "agents"}, mode             # each as tall as outside the mode
    for key, v in mode.items():                                              # each session row
        up, down = v["up"], v["down"]
        assert (up["line"], up["last"], down["line"], down["last"]) == (0, True, 1, True) and "row-act" in up["before"], v
        assert up["at"][2:] == down["at"][2:] == [18, 16] and up["at"][0] == down["at"][0], v  # one over the other
        assert [up["idle"], down["idle"]] == [key == KITCHEN, key == SHED], (key, v)  # the two ends
        assert up["opacity"] == ("0.55" if up["idle"] else "1") and "up (alt+↑)" in up["name"] and "down (alt+↓)" in down["name"]
    idle = {k: [v["up"]["idle"], v["down"]["idle"]] for k, v in s["pinned"].items() if k != "agents"}
    assert idle == {KITCHEN: [True, True], ATTIC: [True, False], CELLAR: [False, False], PORCH: [False, False],
                    ROOF: [False, False], SHED: [False, True]}, idle         # the pins' border
    assert s["nowhere"] == [ORDER, []], s["nowhere"]
    order = [KITCHEN, CELLAR, ATTIC, ROOF, PORCH, SHED]
    assert s["pressed"] == [order, order, [
        {"name": "move", "args": {"session": ROOF, "before": PORCH, "pinned": False}},
        {"name": "move", "args": {"session": ATTIC, "after": CELLAR, "pinned": False}}],
        ["made-up attic boxes, place 3 of 6", "status", True], True], s["pressed"]
    assert s["way back"] == ["newest first", True], s["way back"]            # under the rows
    assert s["narrowed"] == [[None, None]] * (len(s["narrowed"]) - 1) + [None], s["narrowed"]
    assert s["back"] == [ORDER, [KITCHEN], None, [{"name": "move", "args": {"newest": True}}]], s["back"]
    assert s["left"][0] is None and all(v["up"] is None for v in s["left"][1].values()), s["left"]


async def keys(person, app) -> dict:
    """Alt+↑ and Alt+↓ from the list, at the ends and the border, in the edit mode, narrowed, in the terminal."""
    page, _hand = await ready(person)
    out = {}

    async def alt(key: str, times: int = 1) -> list:
        """The key with Alt held; the order after it, the selection, what was heard, what was said, what was sent."""
        await watch(page)
        for _ in range(times):
            await person.key(key, ALT); await settle(0.35)                   # each press, and its push
        return [await page.eval(KEYS), await page.eval(SELECTED), (await page.eval(HEARD))[0], await page.eval(SAID),
                len(await sent(page, "move"))]

    await to_list(page); out["view lit"] = await alt("ArrowDown")            # the agent view's row is the lit one
    await command(page, "select", {"session": PORCH}); await until(page, f"{SELECTED} === {PORCH!r}"); await to_list(page)
    out["up"] = await alt("ArrowUp", 2); out["top"] = await alt("ArrowUp", 2)  # the second has nowhere to go
    await command(page, "pin", {"session": KITCHEN}); await until(page, f"{PINNED}.length === 1"); await settle(0.3)
    out["border"] = await alt("ArrowUp"); out["down"] = await alt("ArrowDown")
    await page.eval(PENCIL); await until(page, "!!document.querySelector('#sessions.editing')"); await to_list(page)
    out["mode"] = await alt("ArrowDown"); await page.eval(PENCIL); await settle(0.3)
    await command(page, "filter", {"text": "o"}); await settle(0.4); await to_list(page)
    out["narrowed"] = await alt("ArrowDown"); await command(page, "filter", {}); await settle(0.4)
    await page.eval("window.__ade.focus()"); await until(page, f"{FOCUS} === 'term'"); await page.eval(BYTES)
    out["terminal"] = [(await alt("ArrowUp"))[4], await page.eval("window.__bytes.splice(0)")]
    await page.viewport(1280, 460); await settle(0.5); await to_list(page)   # a list longer than its room
    for key, times in (("ArrowDown", 4), ("ArrowUp", 4)):                    # to the end, and up again
        out[f"view {key}"] = [await alt(key, times), await page.eval(IN_VIEW % json.dumps(PORCH))]
    return out


def test_alt_and_an_arrow_move_the_selected_session_and_say_where_it_stands(tmp_path, request):
    # Catches: a key that moves the hidden selection, crosses the pins, moves in a narrowed list or in silence, that is
    # taken from the program in the terminal, that the edit mode swallows; a row moved out of view; nothing heard.
    s = run_pair(tmp_path, request, SCENES, keys)
    porch = "made-up porch paint, place {} of 6".format
    assert s["view lit"][0] == ORDER and s["view lit"][4] == 0, s["view lit"]
    assert s["up"] == [[KITCHEN, PORCH, ATTIC, CELLAR, ROOF, SHED], PORCH, porch(2), "", 2], s["up"]
    assert s["top"] == [[PORCH, KITCHEN, ATTIC, CELLAR, ROOF, SHED], PORCH, porch(1), "", 1], s["top"]
    assert s["border"][0] == [KITCHEN, PORCH, ATTIC, CELLAR, ROOF, SHED] and s["border"][4] == 0, s["border"]
    assert s["down"] == [[KITCHEN, ATTIC, PORCH, CELLAR, ROOF, SHED], PORCH, porch(3), "", 1], s["down"]
    order = [KITCHEN, ATTIC, CELLAR, PORCH, ROOF, SHED]
    assert s["mode"] == [order, PORCH, porch(4), "", 1], s["mode"]
    assert s["narrowed"][0] == order and s["narrowed"][3:] == [
        "move: the list shows only some of the sessions: show them all first", 0], s["narrowed"]
    assert s["terminal"] == [0, ["\x1b[1;3A"]], s["terminal"]                # the program's own key
    assert s["view ArrowDown"][0][0][-1] == PORCH and s["view ArrowDown"][1] is True, s["view ArrowDown"]
    assert s["view ArrowUp"][0][0][:2] == [KITCHEN, PORCH] and s["view ArrowUp"][1] is True, s["view ArrowUp"]
