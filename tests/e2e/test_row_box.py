"""The box that a rest of the pointer on a row brings (`js/row_box`, `js/row_facts`, menu.css), in headless Chrome on the
fake app: the facts of a session in the window's own look, in the place of the browser's grey hint.

B1. It comes after 450 ms without a move on one row, not before, and a move there starts the wait again. It stands 6 px
    right of the list with its top at the row's, 300 to 420 px wide, on the window's ground in a line of `--line`: the
    whole name in bold, the CLI by its sign and its name, the state in words with how long it waits, the folder, the
    first signs of the id. The pointer goes through it. No row has a hint of the browser's.
B2. While it stands the next row changes it at once, and a push changes its words.
B3. It goes at once where the pointer leaves the rows, at a press, at a key, at a turn of the wheel; on that row it does
    not come again before the pointer has been elsewhere. While a menu is open none comes; nor on a control of a row,
    whose own hint says what it does.
B4. With the signs of the rows switched off it says whose the session is as before.
B5. In the switcher the same, beside its box and over the page. The agent view's row has one too.
B6. Low in the window it is pushed up whole; in a narrow window it takes the room there is, never past its edge, and
    where that is next to nothing it stands under the row.
B7. It comes in 120 ms; with less motion at once.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_box.py
"""
import json                                                                  # a selector as a string of the page's

import pytest                                                                # the `browser` marker

from tests.e2e import sessions_menu_page as menu                             # a right press, and the menu it opens
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, press, release, settle              # a command; a press; a pause
from tests.e2e.peek_page import move                                         # the pointer
from tests.e2e.switcher_page import BOX as OPEN, chord                       # the session switcher
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENE = "tests.fakes.clis.five_accounts"                                     # thirty sessions of five accounts
ASKS, USUAL, WORK, OWN = "codex/00000002", "0000000d", "claude@work/00000004", "your-cli/00000005"  # four of its rows
SEEN = """(() => { const b = document.querySelector('.row-facts'); if (b.hidden) return null; const r = b.getBoundingClientRect(),
  c = getComputedStyle(b), cells = [...b.children], own = (e) => getComputedStyle(e), sign = b.querySelector('.cli-sign');
  return {x: r.x, y: r.y, w: r.width, h: r.height, words: cells.map((e) => e.innerText), sign: sign && sign.innerHTML,
    bold: own(cells[0]).fontWeight, dim: own(cells[1]).color, bright: own(cells[2]).color, ground: c.backgroundColor,
    line: c.borderTopColor, edge: c.borderTopWidth, through: c.pointerEvents, opacity: c.opacity, over: c.zIndex,
    said: b.getAttribute('aria-hidden'), whole: b.scrollHeight <= b.clientHeight}; })()"""  # the box, as drawn
WATCH = """(() => { const b = document.querySelector('.row-facts'); window.log = []; let last = 0;
  document.addEventListener('pointermove', () => { last = performance.now(); }, true);
  new MutationObserver(() => window.log.push([b.hidden ? null : b.firstChild.textContent, performance.now() - last]))
    .observe(b, {attributes: true, attributeFilter: ['hidden'], childList: true}); return 1; })()"""  # when it comes
AT = """((s) => { const r = document.querySelector(s).getBoundingClientRect();
  return {x: r.left + 90, y: r.top + r.height / 2, top: r.top, bottom: r.bottom, right: r.right}; })"""  # a row's place
PLACE = """((s) => document.querySelector(s).getBoundingClientRect().right)"""  # where a list ends
HINTS = "[...document.querySelectorAll('#sessions .row, .switcher .switch-entry')].filter((r) => r.title).length"
LOWEST = """[...document.querySelectorAll('.switcher .switch-entry')].filter((e) => { const b = e.getBoundingClientRect();
  return document.elementFromPoint(b.left + 90, b.bottom - 4)?.closest('.row') === e; }).pop().dataset.key"""  # in view
COLOURS = """(() => { const at = getComputedStyle(document.documentElement), e = document.body.appendChild(
  document.createElement('i')), read = (n) => (e.style.color = `var(${n})`, getComputedStyle(e).color);
  const all = ['--ground', '--line', '--dim', '--text'].map(read); e.remove(); return all; })()"""  # as they are drawn
AWAY, ENTRY = (900, 700), ".switcher .switch-entry"                          # over the terminal: no row there


def row(key: str, where: str = "#sessions .row") -> str:
    """The selector of a session's row in the list, or of its entry in the switcher."""
    return f"{where}[data-key={json.dumps(key)}]"                            # quoted for the sheet


async def rest(page, selector: str, dx: float = 0) -> dict:
    """The pointer put on a row and left there: where the row is, and the box a second later."""
    at = await page.eval(f"{AT}({json.dumps(selector)})")                    # now
    await move(page, at["x"] + dx, at["y"]); await settle(1.0)               # more than the wait and the fade
    return {"at": at, "box": await page.eval(SEEN)}


async def comes(person, _app) -> dict:
    """The first rest; the rows after it; a push; the ways it goes."""
    page, seen = person.page, {}
    await unfolded(person, USUAL); await until(page, "document.querySelectorAll('#sessions .row').length === 30", 15)
    await move(page, *AWAY); await settle(0.4); await page.eval(WATCH)       # the pointer elsewhere
    seen["colours"], seen["list"] = await page.eval(COLOURS), await page.eval(f"{PLACE}('#sessions')")
    at = await page.eval(f"{AT}({json.dumps(row(ASKS))})")
    for dx in (0, 6, 12): await move(page, at["x"] + dx, at["y"]); await settle(0.3)  # three moves on one row
    seen["first"], seen["hints"] = (await rest(page, row(ASKS), 14)), await page.eval(HINTS)
    seen["came"] = await page.eval("window.log.splice(0)")
    seen["next"] = await rest(page, row(WORK)); seen["changed"] = await page.eval("window.log.splice(0)")
    await rest(page, row(WORK), 8); seen["same"] = await page.eval("window.log.splice(0)")  # a move on the same row
    await command(page, "rename", {"session": WORK, "label": "my own name"}); await settle(0.6)
    seen["pushed"] = await page.eval(SEEN)
    await move(page, *AWAY); await settle(0.1); seen["left"] = await page.eval(SEEN)
    return seen


async def goes(person, _app) -> dict:
    """A press, a key and the wheel over it, each on a row of its own; a menu; a control; the signs switched off."""
    page, seen = person.page, {}
    await unfolded(person, USUAL); await until(page, "document.querySelectorAll('#sessions .row').length === 30", 15)

    async def by(name: str, key: str, act) -> None:
        """The box on a row before and after an act there; after a move there; after a way round."""
        box = [(await rest(page, row(key)))["box"] is not None]
        await act(await page.eval(f"{AT}({json.dumps(row(key))})")); await settle(0.1)
        box += [await page.eval(SEEN) is not None, (await rest(page, row(key), 9))["box"] is not None]
        await move(page, *AWAY); await settle(0.1); seen[name] = [*box, (await rest(page, row(key)))["box"] is not None]
        await move(page, *AWAY); await settle(0.1)

    async def pressed(at: dict) -> None:
        await press(page, at["x"], at["y"]); await release(page, at["x"], at["y"]); await settle(0.6)

    async def turned(at: dict) -> None:
        await page.wheel(at["x"], at["y"], -40)                              # up, at the top already: no row moves

    await by("press", WORK, pressed); await by("key", ASKS, lambda at: person.key("Shift")); await by("wheel", OWN, turned)
    seen["menu"] = [await menu.press(person, row(ASKS)), (await rest(page, row(OWN)))["box"]]
    await menu.esc(person); await move(page, *AWAY); await settle(0.3)
    await page.eval(menu.PENCIL); await until(page, menu.MODE_ON); await settle(0.3)
    seen["control"] = (await rest(page, f"{row(ASKS)} .row-act", -84))["box"]  # on the control itself
    await page.eval(menu.PENCIL); await settle(0.3)
    assert (await command(page, "setting", {"name": "cli_icon", "value": "off"}))["ok"]; await settle(0.6)
    seen["off"] = [await page.eval("document.querySelectorAll('#sessions .cli-sign').length"), (await rest(page, row(OWN)))["box"]]
    return seen


async def places(person, _app) -> dict:
    """On the agent view's row; in the switcher, in windows less and less wide, then in a low one; its fade."""
    page, seen = person.page, {}
    await unfolded(person, USUAL); await until(page, "document.querySelectorAll('#sessions .row').length === 30", 15)
    await command(page, "agent-view", {"folder": "/home/user/garden"}); await settle(1.0)
    seen["view"] = await rest(page, row("agents")); await move(page, *AWAY)
    await chord(page); await until(page, OPEN); await settle(0.4)
    for width in (1280, 1000, 700):
        await page.viewport(width, 860); await settle(0.5); await move(page, 5, 850); await settle(0.1)
        seen[width] = {**await rest(page, row(ASKS, ENTRY)), "ends": await page.eval(f"{PLACE}('.switcher')")}
    await page.viewport(1280, 420); await settle(0.5); await move(page, 5, 410); await settle(0.1)
    seen["low"] = await rest(page, row(await page.eval(LOWEST), ENTRY))
    seen["fade"] = [await page.eval("getComputedStyle(document.querySelector('.row-facts')).transition")]
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    seen["fade"].append(await page.eval("getComputedStyle(document.querySelector('.row-facts')).transitionDuration"))
    return seen


def test_a_rest_of_the_pointer_brings_a_sessions_facts(tmp_path, request):
    """B1, B2 and the first of B3."""
    seen = run_pair(tmp_path, request, ("whole", SCENE), comes)              # one run
    at, box, (ground, line, dim, text) = seen["first"]["at"], seen["first"]["box"], seen["colours"]
    # Catches: a box at the first touch, or one that a moving pointer brings; one drawn twice for one rest.
    assert [name for name, _ in seen["came"]] == ["move the settings file"] and 445 <= seen["came"][0][1] < 900
    assert box["words"] == ["move the settings file", "cli", "Codex", "state", "needs you: it asks a question (3m)",
                            "folder", "~/shop", "id", "00000002"]
    assert "<path" in box["sign"] and seen["hints"] == 0                     # Catches: the browser's grey hint beside it
    assert (box["x"], box["y"]) == (seen["list"] + 6, at["top"]) and 300 <= box["w"] <= 420
    assert (box["ground"], box["line"], box["edge"], box["dim"], box["bright"]) == (ground, line, "1px", dim, text)
    assert (box["bold"], box["through"], box["said"], box["opacity"]) == ("700", "none", "true", "0.999")
    # Catches: a new wait at each row; a box that stays at the row it came for; one built again at each move.
    assert seen["next"]["box"]["y"] == seen["next"]["at"]["top"] and seen["next"]["box"]["words"][2] == "Claude Code · work"
    assert len(seen["changed"]) == 1 and seen["changed"][0][1] < 60 and seen["same"] == []
    assert seen["pushed"]["words"][:3] == ["my own name", "also", "round the invoice totals and the tax lines"]
    assert seen["left"] is None                                              # Catches: a box left over the terminal


def test_the_box_is_out_of_the_way_of_whatever_the_person_does(tmp_path, request):
    """The rest of B3, and B4."""
    seen = run_pair(tmp_path, request, ("whole", SCENE), goes)               # one run
    for act in ("press", "key", "wheel"):                                    # Catches: a box over what the act shows; one
        assert seen[act] == [True, False, False, True], (act, seen[act])     # that comes back under a still hand; none ever
    assert seen["menu"][0] and seen["menu"][1] is None                       # Catches: a box beside an open menu
    assert seen["control"] is None                                           # Catches: two hints for one control
    signs, box = seen["off"]                                                 # Catches: the setting heeded in the box too
    assert signs == 0 and box["words"][1:3] == ["cli", "Y\nyour-cli"] and box["sign"] == "Y"


def test_the_box_stands_whole_wherever_the_row_is(tmp_path, request):
    """B5 to B7."""
    seen = run_pair(tmp_path, request, ("whole", SCENE), places)             # one run
    assert seen["view"]["box"]["words"] == ["Agent view", "cli", "Claude Code · personal", "folder", "garden"]
    print({w: seen[w]["ends"] for w in (1280, 1000, 700)})                   # where the switcher ends
    low = seen["low"]                                                        # Catches: its foot cut by the window's end
    assert low["box"]["y"] < low["at"]["top"] and low["box"]["y"] + low["box"]["h"] <= 420 - 6 and low["box"]["whole"]
    for width in (1280, 1000, 700):                                          # Catches: a box past the window's edge, over
        at, box = seen[width]["at"], seen[width]["box"]                      # the entry it tells of, or a finger wide
        assert box["words"][0] == "move the settings file" and box["over"] == "41"
        assert seen[width]["ends"] <= width - 12, (width, seen[width]["ends"])  # Catches: the switcher at the edge
        assert 6 <= box["x"] and box["x"] + box["w"] <= width - 6 + 0.01, (width, box)
        beside = box["x"] == seen[width]["ends"] + 6 and box["y"] == at["top"]
        roomy = width - seen[width]["ends"] - 12 >= 160                      # the switcher stands in the window's middle
        assert roomy == (width > 700), (width, seen[width]["ends"])          # both ways are seen here
        assert beside if roomy else (box["y"] == at["bottom"] + 6 and box["w"] >= 300), (width, box, at)
    assert seen["fade"] == ["opacity 0.12s", "0s"]
