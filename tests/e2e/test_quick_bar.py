"""The key menu that Ctrl+Q opens (the setting `quick_commands` at `asked`), in headless Chrome on the fake app with the
scene `whole`, the guide's row attached, in the manager. No session is started.

1. Closed, nothing of it is left: the list, the session (and a file, the shells) run to the window's lower edge. Open,
   all of them end on one line, over the menu. To the pixel, in each layout: the list and the session, no list, a file
   beside it, the drawer's shell, the Shell tab, at 100 and 140 %, 900 and 700 px high.
2. The session changes its size once for each opening and each closing, after the motion: the heights it has frame by
   frame are two, and each terminal is told one size. Turned back halfway: none. The last line stays in sight, of a
   session with more lines than rows.
3. Ctrl+Q opens it with the keys in the list, whose arrows work; Ctrl+Q again, Esc or a press in the session closes it
   and the session has the keys. From the session alone the manager comes back with it. With `shown` it always stands.
4. With less motion asked for it is there, and gone, with no motion.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_quick_bar.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.peek_page import attach_guide                                 # the guide attached
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHUT = "document.getElementById('keymenu').hidden"                           # nothing of it in the window
STANDS = "(k => !k.hidden && !k.classList.contains('laid') && !k.getAnimations().length)(document.getElementById('keymenu'))"
BOTTOMS = """(() => { const b = (id) => { const e = document.getElementById(id), r = e.getBoundingClientRect();
  return r.height && r.width ? r.bottom : null; };
  return {bar: b('bar'), pane: b('pane'), term: b('term'), strip: b('strip'), file: b('filepane'), menu: b('keymenu'), window: innerHeight,
    scrolls: document.documentElement.scrollHeight > innerHeight}; })()"""   # where each ends; null: not drawn
KEYS = "document.getElementById('app').dataset.keys"                         # who has the keys
WATCH = """(() => { window.__told = []; const real = WebSocket.prototype.send;
  WebSocket.prototype.send = function (d) { if (typeof d === 'string' && d.includes('"resize"'))
    window.__told.push(this.url.replace(/[?].*/, '') + ' ' + d); return real.call(this, d); };
  window.__heights = []; window.__moving = []; const menu = document.getElementById('keymenu');
  const note = (list, b) => { if (list.at(-1) !== b) list.push(b); };
  const tick = () => { const b = document.querySelector('#pane').getBoundingClientRect().height;
    note(window.__heights, b); if (menu.getAnimations().length) note(window.__moving, b); requestAnimationFrame(tick); };
  tick(); return 1; })()"""                                                 # sizes told; heights; those while it moves
TAKE = """(() => ({told: window.__told.splice(0), heights: window.__heights.splice(0),
  moving: window.__moving.splice(0)}))()"""                                  # what was seen since the last read
LAST = "window.__ade.screen().split('\\n').map((l) => l.trim()).filter(Boolean).at(-1)"  # the session's last line
CALM = {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}  # less motion


async def begin(person) -> object:
    """The guide in the manager, the menu closed until its chord, the keys in the session."""
    page = person.page
    await page.viewport(1440, 900); await attach_guide(page)
    await command(page, "setting", {"name": "quick_commands", "value": "asked"})
    await command(page, "unfold")
    await until(page, f"!document.getElementById('bar').hidden && {SHUT}")
    await page.eval("(window.__ade.focus(), 1)"); await until(page, f"{KEYS} === 'term'")
    return page


async def opened(person) -> None:
    """Ctrl+Q, until the menu stands in its row."""
    await person.key("q", CTRL); await until(person.page, STANDS)


async def closed(person) -> None:
    """Ctrl+Q again, until nothing of it is left."""
    await person.key("q", CTRL); await until(person.page, SHUT)


async def layouts(person, _app) -> dict:
    """Each layout's lower edges, closed and open."""
    page, seen = await begin(person), {}

    async def both(name: str) -> None:
        """One layout, closed then open then closed."""
        await asyncio.sleep(0.4); shut = await page.eval(BOTTOMS); await person.shot(f"quick-{name}-closed")
        await opened(person); stands = await page.eval(BOTTOMS); await person.shot(f"quick-{name}-open")
        await closed(person); seen[name] = [shut, stands]
    for percent in (100, 140):
        await command(page, "zoom", {"percent": percent})
        for height in (900, 700):
            await page.viewport(1440, height); await both(f"list-{percent}-{height}")
    await command(page, "zoom", {"percent": 100}); await page.viewport(1440, 900)
    guide = await page.eval("window.__ade.state().view.selected")
    plain = await page.eval("window.__ade.state().rows[3].key")              # a session with no subagent
    await command(page, "select", {"session": plain, "now": True})
    await until(page, f"(t => t.session === {json.dumps(plain)} && t.alive && !t.card)(window.__ade.state().terminal)")
    await page.eval("(window.__ade.focus(), 1)"); await both("no-helpers")
    await command(page, "select", {"session": guide, "now": True})
    await until(page, f"(t => t.session === {json.dumps(guide)} && t.alive && !t.card)(window.__ade.state().terminal)")
    await page.eval("(window.__ade.focus(), 1)"); await command(page, "wing", {"wing": "bar", "shown": False}); await both("no-list")
    await command(page, "wing", {"wing": "bar", "shown": True})
    await command(page, "open-file", {"path": "guide/build.py"}); await both("file")
    await command(page, "close-file"); await command(page, "shell", {"shown": True})
    await until(page, "!document.getElementById('shell').hidden"); await both("drawer")
    await command(page, "shell", {"shown": False}); await command(page, "tab", {"tab": "shell"}); await both("shell-tab")
    return seen


def test_the_lower_edges_are_one_line_open_and_closed(tmp_path, request):
    """To the pixel, in every layout."""
    seen = run_pair(tmp_path, request, ("whole",), layouts)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    # Catches: the empty strip of the subagents left between the terminal's own edge and the window's.
    assert [(e["strip"], e["term"]) for e in seen["no-helpers"]] == [(None, 900), (None, seen["no-helpers"][1]["bar"])]
    for name, (shut, stands) in seen.items():
        for e in (shut, stands):                                             # with no strip and no drawer: to the edge
            assert name == "drawer" or e["strip"] or e["term"] in (None, e["pane"]), (name, e)
        # Catches: a strip left where the menu was, under the list or under the session.
        assert shut["menu"] is None and {shut[k] for k in ("bar", "pane", "file")} - {None} == {shut["window"]}, (name, shut)
        # Catches: the list running deeper than the session while the menu stands, or the menu cut by the window.
        assert len({stands[k] for k in ("bar", "pane", "file")} - {None}) == 1 and stands["menu"] == stands["window"], (name, stands)
        assert stands["pane"] < stands["window"] and not shut["scrolls"] and not stands["scrolls"], (name, stands)


async def sizes(person, _app) -> dict:
    """What the session is told over an opening, a closing, one turned back, and with less motion."""
    page, seen = await begin(person), {}
    await person.click_cell(5, 5)                                            # the first press: the size is this page's
    for n in range(60):                                                      # more lines than the session has rows
        await person.type(f"line {n}"); await person.key("Enter")
    await person.type("the last"); await until(page, f"({LAST} || '').endsWith('the last')")
    await asyncio.sleep(0.5); await page.eval(WATCH); last = await page.eval(LAST)

    async def after(name: str) -> None:
        """What was seen since the last read, once everything is told."""
        await asyncio.sleep(0.6); seen[name] = {**await page.eval(TAKE), "last": await page.eval(LAST) == last}
    await opened(person); await after("open")
    await closed(person); await after("close")
    await person.key("q", CTRL); await person.key("q", CTRL); await until(page, SHUT); await after("turned back")
    await page.send("Emulation.setEmulatedMedia", CALM)
    await person.key("q", CTRL); seen["calm at once"] = await page.eval(STANDS); await after("calm open")
    await person.key("q", CTRL); seen["calm gone"] = await page.eval(SHUT); await after("calm close")
    await command(page, "fold"); await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    await page.eval("(window.__ade.focus(), 1)"); await after("alone"); await opened(person); await after("from alone")
    seen["list"] = await page.eval("!document.getElementById('bar').hidden")
    return seen


def test_the_session_changes_its_size_once(tmp_path, request):
    """One for each opening, one for each closing, none for one turned back."""
    seen = run_pair(tmp_path, request, ("whole",), sizes)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    for name in ("open", "close", "calm open", "calm close", "from alone"):
        # Catches: a session that follows the menu's motion (each size makes its program draw itself again).
        assert len(seen[name]["told"]) == 1 and len(seen[name]["heights"]) <= 2, (name, seen[name])
    for name in ("open", "close"):
        # Catches: a session that gives way before the menu stands, or grows while it still goes; the last line lost.
        assert seen[name]["moving"] == seen[name]["heights"][:1] and seen[name]["last"], (name, seen[name])
    assert seen["turned back"]["told"] == [] and len(seen["turned back"]["heights"]) <= 1, seen["turned back"]
    assert seen["calm at once"] and seen["calm gone"] and seen["list"]       # no motion where none is wanted


async def keys(person, _app) -> dict:
    """Where the keys are after each way in and out."""
    page, seen = await begin(person), {}
    selected = "window.__ade.state().view.selected"
    await opened(person); seen["open"] = await page.eval(KEYS); was = await page.eval(selected)
    await person.key("ArrowDown"); await until(page, f"{selected} !== {json.dumps(was)}")
    seen["arrows keep it"] = await page.eval(f"!{SHUT}")
    await person.key("ArrowUp"); await until(page, f"{selected} === {json.dumps(was)}"); await asyncio.sleep(0.6)
    await closed(person); seen["chord"] = await page.eval(KEYS)
    await opened(person); await person.key("Escape"); await until(page, SHUT); seen["esc"] = await page.eval(KEYS)
    await opened(person); await person.click_cell(5, 5); await until(page, SHUT); seen["press"] = await page.eval(KEYS)
    await opened(person); await person.key("Enter"); await until(page, SHUT); seen["enter"] = await page.eval(KEYS)
    await opened(person); await person.key("?"); await until(page, "!document.getElementById('panel').hidden")
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    seen["after help"] = [await page.eval(KEYS), await page.eval(f"!{SHUT}")]
    await closed(person); await command(page, "setting", {"name": "quick_commands", "value": "always"})
    await until(page, f"!{SHUT}"); await person.key("q", CTRL); seen["shown"] = [await page.eval(KEYS)]
    await person.key("q", CTRL); await asyncio.sleep(0.4); seen["shown"] += [await page.eval(KEYS), await page.eval(STANDS)]
    return seen


def test_the_keys_go_to_the_list_and_back(tmp_path, request):
    """In by Ctrl+Q; out by Ctrl+Q, Esc, a press in the session, ↵."""
    seen = run_pair(tmp_path, request, ("whole",), keys)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    assert seen["open"] == "list" and seen["arrows keep it"]                 # Catches: letters still going to the session
    # Catches: a menu closed with the keys left nowhere, or one that stays when they are the session's again.
    assert [seen[way] for way in ("chord", "esc", "press", "enter")] == ["term"] * 4
    assert seen["after help"] == ["list", True]                              # Help's Esc closes Help alone
    assert seen["shown"] == ["list", "list", True]                           # always there: as before
