"""A session's row and its own window: the sign, the menu, the press with Ctrl, in headless Chrome on the fake app with
sessions of five CLIs and a parent that writes down what it was asked. Every press is a real one; no session is started.

- Out by Ctrl and a press, and by the row's menu; the same again brings its window to the front; back by the menu, by a
  key given to it. Such a press opens, selects, renames and lifts nothing, and the keys stay where they were.
- The sign stands right before the dot, after the pin, while it is out, in the list and in the switcher; the row keeps its
  place, by hand, in a group and by CLI. A plain press selects it here; the switcher brings its window to the front.
- One of another terminal has no entry, and the press with Ctrl says why. In a browser there is nothing of it.
- On macOS it is Cmd: Ctrl and a press are a right press there.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_apart.py [--shots DIR]
"""
import asyncio                                                               # a rest of the pointer
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import asked, on_row, raised, windowed             # the app's window; what its parent was asked
from tests.e2e.cdp import CTRL, META                                         # modifier bits
from tests.e2e.clip_page import SAID, right_press                            # the message line; the right button
from tests.e2e.groups_page import SCENES as FIVE, drawn, group, press, pushed  # the list, line by line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.row_drag_page import REST, Hand, sent, watch                  # a hand; every command sent
from tests.e2e.sessions_menu_page import MENU, choose                        # the menu as drawn; an entry pressed
from tests.e2e.switcher_page import BLUR, FOCUS, SELECTED, chord, opened     # where the keys go; the switcher
from tests.e2e.test_by_cli_page import by_cli                                # the setting, drawn
from tests.e2e.test_edit_mode import FIELD_OPEN                              # a rename under way
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = (*FIVE, "apart")                                                    # five CLIs, a parent that has windows
OUT_WORDS, BACK_WORDS = "Open in its own window", "Bring it back"            # the menu's two
RUNS = """(() => { const of = (r) => r.source || '', rows = window.__ade.state().rows.filter((r) => r.attachable);
  return { pinned: rows.find((r) => r.pinned && !of(r)).key, claude: rows.find((r) => !r.pinned && !of(r)).key,
    other: rows.find((r) => !r.pinned && of(r) && !of(r).startsWith('claude')).key,
    elsewhere: window.__ade.state().rows.find((r) => r.kind === 'interactive').key }; })()"""  # one of each kind
OUT = "(window.__ade.state().apart || []).map((one) => one.key)"             # which are out, as pushed
SIGNS = """((root) => Object.fromEntries([...document.querySelectorAll(root)].map((r) => [r.dataset.key,
    [...r.querySelectorAll('.pin-mark, .out-mark, .dot')].filter((e) => e.getClientRects().length)
      .sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left)
      .map((e) => (e.matches('.dot') ? 'dot' : e.classList.contains('out-mark') ? 'window' : 'pin'))])
  .filter(([, one]) => one.includes('window'))))(%s)"""                      # each row that has one: its marks in order
LOOKS = """(k => { const e = document.querySelector(`#sessions .row[data-key="${k}"]`), at = (s, of = e) => of.querySelector(s);
  const mid = (one) => (b => b.left + b.width / 2)(one.getBoundingClientRect()), hue = (one) => getComputedStyle(one).color;
  const dot = [...document.querySelectorAll('#sessions .row:not(.out) .dot')][0];
  return [hue(at('.name')), hue(at('.out-mark')), hue(at('.words')), at('.words').textContent,
    Math.abs(mid(at('.out-mark')) - mid(dot))]; })(%s)"""                    # its name's, sign's and words' colours; how far
                                                                             # its sign stands from the dots' column
LIST, BOX = "'#sessions .row[data-key]'", "'.switcher .switch-entry'"        # the two lists
FACTS = "(b => b.hidden ? null : b.innerText.replace(/\\s+/g, ' '))(document.querySelector('.row-facts'))"  # the box
HEARD = "document.querySelector(`#sessions .row[data-key=${JSON.stringify(%s)}]`).getAttribute('aria-label')"  # a reader


async def pressed_with(page, key: str, modifiers: int, count: int = 1) -> None:
    """The main button pressed and released on the row's name with `modifiers` held; `count` 2: twice."""
    x, y = await on_row(page, key, ".name")                                   # on its name, which a double press renames
    for n in range(1, count + 1):                                            # each press
        for kind, down in (("mousePressed", 1), ("mouseReleased", 0)):
            await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": down,
                                                         "clickCount": n, "modifiers": modifiers})


async def out(page, key: str) -> None:
    """Wait until the row is out and drawn so."""
    await until(page, f"{OUT}.includes({json.dumps(key)}) && {json.dumps(key)} in {SIGNS % LIST}")


async def menu_of(person, key: str) -> list:
    """The row's menu, opened."""
    await right_press(person, *await on_row(person.page, key))
    return await until(person.page, MENU)


async def by_press(person, one: dict, seen: dict, tmp) -> None:
    """Ctrl and a press: out, the front, twice, on one of another terminal; nothing else happens."""
    page = person.page
    await page.eval(BLUR)                                                    # the keys not in the list
    before = [await page.eval(SELECTED), await page.eval(FOCUS)]             # who is selected; who has the keys
    await watch(page)
    await pressed_with(page, one["claude"], CTRL)
    await out(page, one["claude"])
    seen["sent"] = [(c["name"], c["args"]["session"]) for c in await sent(page)]
    await pressed_with(page, one["claude"], CTRL)                            # out already
    seen["front"] = [await raised(tmp, one["claude"]), len(asked(tmp)["apart"])]
    await pressed_with(page, one["claude"], CTRL, count=2)                   # on its name
    await settle(0.4)
    hand, (x, y) = Hand(page), await on_row(page, one["claude"], ".name")     # pressed with Ctrl, and moved
    await hand.move(x, y, 2)
    hand.down = True
    await hand._event("mousePressed", button="left", clickCount=1, modifiers=CTRL)
    await hand.move(x, y + 60, 6)
    seen["held"] = not await page.eval(REST)
    await hand.let_go()
    await settle(0.3)
    seen["names"] = sorted({c["name"] for c in await sent(page)})
    seen["still"] = [await page.eval(FIELD_OPEN), [await page.eval(SELECTED), await page.eval(FOCUS)] == before]
    await pressed_with(page, one["elsewhere"], CTRL)
    seen["elsewhere"] = [await until(page, SAID), one["elsewhere"] in await page.eval(OUT)]


async def by_menu(person, one: dict, seen: dict) -> None:
    """The menu's entry for a session of another CLI, out and back; the key given to each; one of another terminal."""
    page, key = person.page, one["other"]
    seen["menu"] = await menu_of(person, key)
    seen["keys"] = await page.eval("[...document.querySelectorAll('.popup-menu .popup-key')].map((e) => e.textContent)")
    await choose(person, OUT_WORDS)
    await out(page, key)
    seen["menu out"] = await menu_of(person, key)
    await person.shot("row-apart-01-menu")
    await choose(person, BACK_WORDS)
    await until(page, f"!{OUT}.includes({json.dumps(key)})")
    seen["back"] = key in await page.eval(SIGNS % LIST)
    seen["menu elsewhere"] = await menu_of(person, one["elsewhere"])
    await person.key("Escape")
    await on_row(page, key)
    await on_row(page, key)
    await press(page, key)                                                   # selected here
    await until(page, f"{SELECTED} === {json.dumps(key)}")
    await page.eval("document.getElementById('sessions').focus()")
    await person.key("o")                                                    # the key given to `out`
    await out(page, key)
    await person.key("y")                                                    # and to `back`
    await until(page, f"!{OUT}.includes({json.dumps(key)})")


async def its_place(person, one: dict, seen: dict) -> None:
    """The row's place through out and back, by hand, in a group and by CLI; the sign after the pin."""
    page, keys = person.page, [one["pinned"], one["other"]]
    order = await pushed(page)
    await group(page, one["other"], next(k for k in order if k not in one.values()), name="Two")
    await command(page, "select", {"session": [k for k in order if k not in one.values()][2]})  # neither is in front
    for look in ("by hand", "by cli"):
        if look == "by cli":
            await by_cli(page)
        before, stood = await drawn(page), []
        for key in keys:
            await pressed_with(page, key, CTRL)
            await out(page, key)
        stood.append(await drawn(page) == before)
        seen[f"signs {look}"] = {k: v for k, v in (await page.eval(SIGNS % LIST)).items() if k in keys}
        await Hand(page).move(900, 300, 1)                                   # on no row: a name lights up under the pointer
        await settle(0.3)
        seen[f"looks {look}"] = [await page.eval(LOOKS % json.dumps(key)) for key in keys]
        await person.shot(f"row-apart-02-{look.replace(' ', '-')}")
        for key in keys:
            await menu_of(person, key)
            await choose(person, BACK_WORDS)
            await until(page, f"!{OUT}.includes({json.dumps(key)})")
        seen[look] = [*stood, await drawn(page) == before]


async def here(person, one: dict, seen: dict, tmp) -> None:
    """A plain press on one that is out; its box, its words; the switcher."""
    page, key = person.page, one["claude"]                                   # out since the first part
    await on_row(page, key)
    await press(page, key)
    await until(page, f"{SELECTED} === {json.dumps(key)}")
    seen["card"] = await until(page, "(t => t.card && t.card.kind)(window.__ade.state().terminal)")
    seen["said"] = "in its own window" in await page.eval(HEARD % json.dumps(key))
    hand, (x, y) = Hand(page), await on_row(page, one["other"])
    await hand.move(x, y, 2)                                                 # elsewhere, then on it
    await hand.move(*await on_row(page, key), 4)
    seen["box"] = "in its own window" in await until(page, FACTS)
    await on_row(page, one["other"])
    await press(page, one["other"])                                          # another one selected
    await until(page, f"{SELECTED} === {json.dumps(one['other'])}")
    await chord(page)
    await opened(page)
    seen["switcher"] = list(await page.eval(SIGNS % BOX))
    x, y = await page.eval("""(e => { e.scrollIntoView({block: 'nearest'}); const b = e.getBoundingClientRect();
      return [b.left + 30, b.top + b.height / 2]; })([...document.querySelectorAll('.switcher .switch-entry')]
      .find((e) => e.dataset.key === %s))""" % json.dumps(key))
    count = len(asked(tmp)["raised"])                                        # the front, once more
    await Hand(page).move(x, y, 1)
    for kind in ("mousePressed", "mouseReleased"):
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "clickCount": 1})
    await settle(0.5)
    seen["chosen"] = [asked(tmp)["raised"][count:], await page.eval(SELECTED) == one["other"]]


def test_a_row_sends_its_session_out_says_so_and_keeps_its_place(tmp_path, request):
    # Catches: a press with Ctrl that opens here, renames or lifts; a sign that moves the row, or stands before the pin; an
    # entry missing from a menu; a switcher that opens in the main window what is shown elsewhere.
    tmp = tmp_path / "app-tmp"
    tmp.mkdir()

    async def checks(person, app):
        seen = {}
        await unfolded(person)
        seen["browser"] = OUT_WORDS in await menu_of(person, (await person.page.eval(RUNS))["claude"])
        await person.key("Escape")
        await watch(person.page)
        await pressed_with(person.page, (await person.page.eval(RUNS))["claude"], CTRL)
        seen["browser press"] = [c["name"] for c in await sent(person.page)]
        await windowed(person.page, keys={"o": "out", "y": "back"})
        await unfolded(person)
        one = seen["one"] = await person.page.eval(RUNS)
        await by_press(person, one, seen, tmp)
        await by_menu(person, one, seen)
        await its_place(person, one, seen)
        await here(person, one, seen, tmp)
        return seen

    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    one = seen["one"]
    assert seen["browser press"] == ["select"]                               # a press as any other
    assert seen["browser"] is False                                          # no windows there
    assert seen["sent"] == [["out", one["claude"]]] or seen["sent"] == [("out", one["claude"])]
    assert seen["front"] == [[one["claude"]], 1] and seen["names"] == ["out"]  # never a second window
    assert seen["held"] is False and seen["still"] == [False, True]
    assert "open in another terminal" in seen["elsewhere"][0] and seen["elsewhere"][1] is False
    at = seen["menu"].index("Rename")
    assert seen["menu"][at + 1] == OUT_WORDS and BACK_WORDS not in seen["menu"] and "o" in seen["keys"]
    assert seen["menu out"][at + 1] == BACK_WORDS and OUT_WORDS not in seen["menu out"] and seen["back"] is False
    assert {OUT_WORDS, BACK_WORDS} & set(seen["menu elsewhere"]) == {OUT_WORDS}  # it says why when it is asked
    for look in ("by hand", "by cli"):
        assert seen[look] == [True, True], look                              # its place, out and back
        waits, rests = seen[f"looks {look}"]                                 # one that needs the person; another
        assert rests[0] == rests[1] == rests[2] and rests[3] == "in its own window" and rests[4] < 1, rests  # grey, its place
        assert waits[0] == rests[0] and waits[1] == waits[2] != rests[1] and waits[3] != rests[3] and waits[4] < 1, waits
        assert seen[f"signs {look}"] == {one["pinned"]: ["pin", "window"], one["other"]: ["window"]}  # in the dot's place
    assert seen["card"] == "apart" and seen["said"] and seen["box"]
    assert seen["switcher"] == [one["claude"]] and seen["chosen"] == [[one["claude"]], True]


def test_on_macos_it_is_cmd_and_ctrl_stays_a_right_press(tmp_path, request):
    # Catches: Ctrl and a press that sends out there, where it opens the row's menu.
    async def checks(person, app):
        page = person.page
        await windowed(page, host="macos")
        await unfolded(person)
        one, seen = await page.eval(RUNS), {}
        await watch(page)
        await right_press(person, *await on_row(page, one["claude"]), CTRL)   # as macOS tells that press
        seen["menu"] = OUT_WORDS in await until(page, MENU)
        await person.key("Escape")
        await pressed_with(page, one["claude"], CTRL)
        await settle(0.5)
        seen["ctrl"] = [c["name"] for c in await sent(page) if c["name"] == "out"]
        await pressed_with(page, one["other"], META)
        await out(page, one["other"])
        seen["cmd"] = [c["args"]["session"] for c in await sent(page) if c["name"] == "out"] == [one["other"]]
        return seen

    assert run_pair(tmp_path, request, SCENES, checks) == {"menu": True, "ctrl": [], "cmd": True}
