"""The way back of a session just hidden (`js/hidden_said`, centre.css), in headless Chrome on the fake app with the
scene `hide_work` among the sessions of five CLIs, the quick commands closed, at 1440×900.

W1. `d` twice hides a session: one line over the window's foot, as tall as the top bar, says its name and how it comes
    back, in the accent's hue on a faint ground of it, never orange; the session's terminal and the list keep their boxes. A
    press on «undo» brings it back at its place, selected; the line goes.
W2. Several hidden while it stands are counted in the one line; «undo the last» brings back the newest, then the line
    names the one that is left. One brought back elsewhere (the history) leaves the line.
W3. It stays 8 s, waits while the pointer is on it, then goes by itself. A key does not end it.
W4. No key is named while the keys go to a session, and no way back where the CLI cannot open a session again.
W6. A session in a window of its own that its person closes: hidden by the backend, not by this page; the line says it too.
W5. A session of another CLI, the same: hidden, said, brought back.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_hidden_line.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import to_list                                 # the list's keys
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.hide_work import PORCH, ROOF, SHED                   # rows with nothing at work

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.five_accounts", "hide_work")            # five CLIs, and the rooms
LINE = """(() => { const l = document.querySelector('.hidden-line'), u = l.querySelector('.hidden-undo'), c = getComputedStyle(l);
  const box = (e) => (r => [r.left, r.top, r.width, r.height].map((v) => Math.round(v * 10) / 10))(e.getBoundingClientRect());
  const drawn = (e) => e.getClientRects().length > 0;
  return !drawn(l) ? null : { words: l.querySelector('.hidden-words').textContent, undo: drawn(u) ? u.textContent : null,
    at: box(l), press: drawn(u) ? box(u) : null, colour: c.color, ground: c.backgroundColor,
    icon: getComputedStyle(l.querySelector('svg')).color }; })()"""          # the line as drawn, or null
BOXES = """['#term', '#sessions', '#bar'].map((s) => (r => [r.left, r.top, r.width, r.height])(
  document.querySelector(s).getBoundingClientRect()))"""                     # what must not move
READS = """(() => { const c = getComputedStyle(document.querySelector('.hidden-line')), x = document.createElement('canvas').getContext('2d');
  const light = (colour) => { x.fillStyle = colour; x.fillRect(0, 0, 1, 1); const [r, g, b] = [...x.getImageData(0, 0, 1, 1).data]
    .map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const [a, b] = [light(c.color), light(c.backgroundColor)].sort((m, n) => n - m); return (a + 0.05) / (b + 0.05); })()"""  # n:1
ROWS = "window.__ade.state().rows.map((r) => r.key)"                        # the list, in its order
SENT = "import('./js/api.js').then((m) => m.sendCommand(%s, %s)).then((a) => a.ok)"  # as the page sends it
AGAIN = "import('./js/store.js').then((m) => { const s = JSON.parse(JSON.stringify(m.getState())); %s; m.setState(s); return 1; })"


async def sent(page, name: str, **args) -> None:
    """A command by the page's own way out: what `js/api` tells the page of is told."""
    assert await page.eval(SENT % (json.dumps(name), json.dumps(args))) is True, (name, args)


async def by_key(person, key: str) -> None:
    """`key` selected, the list's keys, `d` pressed twice, the row gone."""
    page = person.page
    await command(page, "select", {"session": key}); await settle(0.5); await to_list(page)
    await person.key("d"); await settle(0.2); await person.key("d")
    await until(page, f"!{ROWS}.includes({json.dumps(key)})", 10.0)


async def undone(person, key: str) -> list:
    """A press on the undo: [the row is back, it is selected, the list's order]."""
    page = person.page; x, y, wide, high = (await page.eval(LINE))["press"]
    await (await person.front()).mouse(x + wide / 2, y + high / 2)
    there = bool(await until(page, f"{ROWS}.includes({json.dumps(key)})", 10.0))
    return [there, bool(await until(page, f"window.__ade.state().view.selected === {json.dumps(key)}", 10.0)), await page.eval(ROWS)]


async def one_and_more(person, seen: dict) -> None:
    """W1 and W2."""
    page = person.page
    seen["colours"] = {name: await page.eval(f"{ROLE}('{name}')") for name in ("dim", "text", "ground", "orange")}
    await command(page, "select", {"session": PORCH}); await settle(0.8)
    seen["order"], seen["boxes"] = await page.eval(ROWS), await page.eval(BOXES); await by_key(person, PORCH); await settle(0.4)
    seen["one"], seen["one boxes"] = await page.eval(LINE), await page.eval(BOXES); await person.shot("hidden-line-one")
    await person.key("ArrowDown"); await settle(0.2); seen["after a key"] = await page.eval(LINE)
    seen["back"] = await undone(person, PORCH); await settle(0.5); seen["gone"] = await page.eval(LINE)
    for key in (PORCH, ROOF, SHED):
        await sent(page, "hide", session=key)
    await settle(0.5); seen["three"] = await page.eval(LINE); await person.shot("hidden-line-three")
    seen["last back"] = await undone(person, SHED); await settle(0.4); await to_list(page); seen["two"] = await page.eval(LINE)
    sid = await page.eval("document.querySelector('.hidden-line') && 1") and seen["ids"][ROOF]
    await sent(page, "restore", session_id=sid); await settle(1.4); await to_list(page); seen["left"] = await page.eval(LINE)
    await undone(person, PORCH); await settle(0.5)


async def its_time(person, seen: dict) -> None:
    """W3 and W4."""
    page = person.page; mouse = lambda x, y: page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    await by_key(person, PORCH); await settle(6.5); seen["at 6.5 s"] = bool(await page.eval(LINE))
    await mouse(300, 885); await settle(4.0); seen["held"] = bool(await page.eval(LINE))
    await mouse(300, 400); await settle(6.5); seen["after it"] = bool(await page.eval(LINE)); await settle(2.5)
    seen["over"] = await page.eval(LINE)
    await sent(page, "restore", session_id=seen["ids"][PORCH]); await settle(1.0)
    await sent(page, "hide", session=ROOF); await settle(0.3); await page.eval("document.querySelector('#term textarea').focus()")
    await settle(0.2); seen["typing"] = await page.eval(LINE)
    await page.eval(AGAIN % f"delete s.rows.find((r) => r.key === {json.dumps(SHED)}).resume_line")
    await page.eval(f"(document.dispatchEvent(new CustomEvent('ade:hidden', {{detail: [{json.dumps(SHED)}]}})), 1)")
    seen["no way back"] = await page.eval(LINE); seen["reads"] = {}
    for name in ("haides", "haides-light", "dark", "light"):                 # the four built in
        assert (await command(page, "palette", {"name": name}))["ok"]; await settle(0.6); seen["reads"][name] = await page.eval(READS)
        await person.shot(f"hidden-line-{name}")


async def its_own_window(person, seen: dict) -> None:
    """W6: the row pushed as one in a window of its own, then hidden past the page's own way out, as the backend does."""
    page = person.page; await until(page, f"{LINE} === null", 12.0)
    await command(page, "hide", {"session": SHED}); await settle(1.5); seen["not told"] = await page.eval(LINE)
    await page.eval(AGAIN % f"s.apart = [{{ key: {json.dumps(ROOF)} }}]"); await command(page, "hide", {"session": ROOF})
    seen["its window closed"] = await until(page, LINE, 6.0)
    await sent(page, "restore", session_id=seen["ids"][ROOF]); await sent(page, "restore", session_id=seen["ids"][SHED]); await settle(0.8)


async def the_line(person, _app) -> dict:
    """All of it, one run."""
    page, seen = person.page, {}
    await unfolded(person); await until(page, f"{ROWS}.length > 9", 15.0)
    assert (await command(page, "setting", {"name": "quick_commands", "value": "asked"}))["ok"]; await settle(0.6)
    seen["ids"] = await page.eval("Object.fromEntries(window.__ade.state().rows.map((r) => [r.key, r.source ? `${r.source}/${r.session_id}` : r.session_id]))")
    seen["names"] = await page.eval("Object.fromEntries(window.__ade.state().rows.map((r) => [r.key, r.name]))")
    other = await page.eval("(window.__ade.state().rows.find((r) => (r.source || '').startsWith('codex') && r.actions.includes('hide')) || {}).key")
    await one_and_more(person, seen); seen["other"] = other
    await sent(page, "hide", session=other); await until(page, f"!{ROWS}.includes({json.dumps(other)})", 10.0)
    await settle(0.3); seen["other line"] = await page.eval(LINE); seen["other back"] = await undone(person, other)
    await its_own_window(person, seen); await settle(0.5); await its_time(person, seen)
    return seen


def test_a_hidden_session_says_how_it_comes_back_and_a_press_brings_it(tmp_path, request):
    """W1 to W5; every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENES, the_line)
    print(json.dumps(seen, ensure_ascii=False)); one, names, colours = seen["one"], seen["names"], seen["colours"]
    # Catches: no line, other words, one without the press; drawn grey or orange, on the plain ground; not at the foot.
    assert (one["words"], one["undo"]) == (f"{names[PORCH]} is hidden: h, then ↵, brings it back", "undo")
    assert one["colour"] == one["icon"] not in [colours[name] for name in ("dim", "text", "orange")] and one["ground"] != colours["ground"]
    assert one["at"] == [0, 864, 1440, 36] and one["press"][3] == 24
    assert min(seen["reads"].values()) >= 4.5, seen["reads"]                 # Catches: words that do not read in a look
    # Catches: a line that takes room: a terminal that changes its size at each hide.
    assert seen["one boxes"] == seen["boxes"] and seen["after a key"]["words"] == one["words"]
    # Catches: an undo that does nothing, puts the row elsewhere, or leaves the line there.
    assert seen["back"] == [True, True, seen["order"]] and seen["gone"] is None
    assert (seen["three"]["words"], seen["three"]["undo"]) == ("3 sessions are hidden: h lists them", "undo the last")
    # Catches: a count that stays as it was, by the press or by the history's own way back.
    assert seen["last back"][:2] == [True, True] and seen["two"]["words"].startswith("2 sessions are hidden")
    assert seen["left"]["words"].startswith(f"{names[PORCH]} is hidden") and seen["left"]["undo"] == "undo"
    # Catches: a line that goes under the pointer, before its time, or never.
    assert (seen["at 6.5 s"], seen["held"], seen["after it"], seen["over"]) == (True, True, True, None)
    # Catches: `h` named where it would be typed into the session; a way back promised that its CLI has not.
    assert (seen["typing"]["words"], seen["typing"]["undo"]) == (f"{names[ROOF]} is hidden", "undo")
    assert (seen["no way back"]["words"], seen["no way back"]["undo"]) == ("2 sessions are hidden", None)
    # Catches: a closed window whose session is nowhere, and nothing says where.
    assert seen["not told"] is None and seen["its window closed"]["words"].startswith(f"{names[ROOF]} is hidden")
    assert seen["other"] and names[seen["other"]] in seen["other line"]["words"] and seen["other back"][:2] == [True, True]
