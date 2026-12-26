"""A session dragged out of the left bar into its own window, by the browser's own pointer events in headless Chrome on
the fake app with sessions of five CLIs and a parent that writes down what it was asked. No session is started.

- Right of the bar the list is as it was, the row dim in its place, a small window under the pointer with the session's
  name; let go there, `out` alone is sent, once, for that session: in every order of the list, for one that cannot be
  moved in it (under a filter) and for one pulled straight to the side.
- Back over the bar it is a row in the hand again, let go where it is shown; out again after that.
- Esc, a second button, a lost focus: nothing sent, the list as it was; and when a push takes the row away meanwhile.
- The end told by the lost pointer alone, as X11 tells it over another window of the app: sent out.
- A session of another terminal: the frame says why it cannot go, asked once a press; let go there, it goes back to its
  row and nothing opens. One that sleeps goes out as any other.
- A group's line, one that is out, and a browser: a drag as ever, no window under it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_drag_out.py [--shots DIR]
"""
import asyncio                                                               # a slide's time
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import loaded_with, on_row, windowed               # the app's window
from tests.e2e.groups_page import SCENES as FIVE, drawn, group, pushed  # the list, line by line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import Hand, at_rest, sent, watch               # a hand; nothing held; the commands sent
from tests.e2e.switcher_page import FOCUS, SELECTED                          # where the keys go; the selection
from tests.e2e.test_by_cli_page import by_cli                                # the setting, drawn
from tests.e2e.test_row_apart import OUT, RUNS                               # which are out; one session of each kind
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = (*FIVE, "asleep", "apart")                                          # five CLIs, some asleep, a parent of windows
FRAME = """(() => { const b = document.querySelector('.row-out'); if (!b || b.hidden) return null;
  const r = b.getBoundingClientRect(), dim = [...document.querySelectorAll('#sessions .row.outside')];
  return { words: b.innerText.split('\\n').map((t) => t.trim()).filter((t) => !['', '●', '○'].includes(t)),
    at: [r.left, r.top, r.right, r.bottom],
    dim: dim.map((e) => e.dataset.key), faint: dim.length > 0 && Number(getComputedStyle(dim[0].firstElementChild).opacity) < 1,
    inside: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight }; })()"""  # as drawn, or null
NAME = "window.__ade.state().rows.find((r) => r.key === %s).name"            # a session's
HELD = "document.querySelectorAll('#sessions .held').length"                 # rows in the hand
ELSEWHERE = """((e) => { document.body.append(e); e.focus(); return 1; })(document.querySelector('body > input')
  || document.createElement('input'))"""                                     # a field of the check's own has the keys
GROWS = "getComputedStyle(document.querySelector('.row-out')).animationName"   # its change of size
LEFT = """(async (k) => { const { getState, setState } = await import('./js/store.js'), s = getState();
  setState({ ...s, rows: s.rows.filter((r) => r.key !== k) }); return 1; })(%s)"""  # a push without that row
LOSES = """(() => { const real = Element.prototype.setPointerCapture; window.__ended = [];
  window.addEventListener('pointerup', (e) => { if (window.__x11) e.stopImmediatePropagation(); }, true);
  for (const kind of ['pointerup', 'lostpointercapture']) window.addEventListener(kind, () => window.__ended.push(kind), true);
})()"""                                                                      # over another window X11 says no `pointerup`


async def take(page, key: str, part: str = ".name, .group-name") -> Hand:
    """The hand on a row's name, or a line's, pressed."""
    hand, (x, y) = Hand(page), await on_row(page, key, part)
    await hand.move(x, y, 2)
    await hand.press()
    return hand


async def free(page, *keys: str) -> None:
    """Those sessions back in the main window."""
    for key in keys:
        assert (await command(page, "back", {"session": key}))["ok"]
        await until(page, f"!{OUT}.includes({json.dumps(key)})")


async def acts(page) -> list:
    """The commands sent, but the two that only ask: whether a session can go out, and what is in the history (the line
    after a hide asks it when one that was in its own window leaves the list)."""
    return [c for c in await sent(page) if not c["args"].get("ask") and c["name"] != "history"]


async def out(page, key: str) -> bool:
    """Whether the session is out, once it is."""
    return bool(await until(page, f"{OUT}.includes({json.dumps(key)}) && {FRAME} === null"))


async def in_every_order(person, one: dict, seen: dict) -> None:
    """By hand, in a group and by CLI: the list as it was while it is outside, and after; what is sent."""
    page = person.page
    await group(page, one["other"], next(k for k in await pushed(page) if k not in one.values()), name="Two")
    for look in ("by hand", "by cli"):
        if look == "by cli":
            await by_cli(page)
        for kind in ("claude", "other"):
            key, before = one[kind], await drawn(page)
            await page.eval(ELSEWHERE)                                       # the keys not in the list
            keys_at = [await page.eval(SELECTED), await page.eval(FOCUS)]
            await watch(page)
            hand = await take(page, key)
            await hand.move(hand.x, hand.y + 40, 6)                          # carried as a row
            held = await page.eval(HELD)
            await hand.move(700, 300, 10)                                    # and out of the bar
            frame = await until(page, FRAME)
            await asyncio.sleep(0.4)                                         # the rows have closed up
            stood = await drawn(page) == before
            await person.shot(f"row-out-{look.replace(' ', '-')}-{kind}")
            await hand.let_go()
            went = await out(page, key)
            await at_rest(page)
            seen[f"{look} {kind}"] = [held, frame["words"] == [await page.eval(NAME % json.dumps(key)), "its own window"],
                                      frame["dim"] == [key] and frame["faint"], stood, went, await drawn(page) == before,
                                      [(c["name"], c["args"]["session"] == key) for c in await acts(page)],
                                      keys_at, [await page.eval(SELECTED), await page.eval(FOCUS)]]
            await free(page, key)
    await by_cli(page, "off")


async def there_and_back(person, one: dict, seen: dict) -> None:
    """Straight to the side; back over the bar, a row again; out once more; Esc."""
    page, key = person.page, one["claude"]
    before = await drawn(page)
    await watch(page)
    await page.eval(ELSEWHERE)
    hand = await take(page, key)
    x, y = hand.x, hand.y
    await hand.move(700, y, 10)                                              # never up or down
    seen["aside"] = (await until(page, FRAME))["dim"] == [key] and await page.eval(FOCUS) == "INPUT"
    seen["grows"] = [await page.eval(GROWS)]
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    seen["grows"].append(await page.eval(GROWS))
    await page.send("Emulation.setEmulatedMedia", {"features": []})
    await hand.move(x, y + 60, 10)                                           # back, a row lower
    await asyncio.sleep(0.3)
    await hand.move(x, y + 64, 2)
    seen["again"] = [await page.eval(FRAME), await page.eval(HELD)]
    await hand.move(700, 300, 8)                                             # and out once more
    seen["twice"] = (await until(page, FRAME))["dim"] == [key]
    await hand.move(-30, 300, 8)                                             # beyond the window, at the left
    seen["edge"] = (await page.eval(FRAME))["inside"]
    await hand.move(700, 300, 4)
    await person.key("Escape")
    frame = await page.eval(FRAME)                                           # gone at once
    await at_rest(page)
    seen["esc"] = [frame, await page.eval(HELD), await drawn(page) == before]
    await hand.let_go()


async def taken_away(person, one: dict, seen: dict) -> None:
    """A second button, a lost focus, a push without the row: nothing sent; then a drag in the list as ever."""
    page, key = person.page, one["claude"]
    await watch(page)
    for end in ("button", "blur", "gone"):
        hand = await take(page, key)
        await hand.move(700, hand.y, 8)                                      # straight: the list never held it
        await until(page, FRAME)
        if end == "button":
            await hand._event("mousePressed", button="right", clickCount=1)
            await page.eval("(document.body.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true})), 1)")
        elif end == "blur":
            await page.eval("(window.dispatchEvent(new Event('blur')), 1)")
        else:
            await page.eval(LEFT % json.dumps(key))
        seen[end] = [await page.eval(FRAME), await page.eval("document.querySelectorAll('#sessions .outside').length")]
        await hand.let_go()
        await settle(0.4)
    for value in ("on", "off"):                                              # two pushes: every row is there again
        await by_cli(page, value)
    await until(page, f"!!document.querySelector('#sessions .row[data-key={json.dumps(key)}]')")
    seen["nothing"] = [c["name"] for c in await acts(page) if c["name"] != "setting"]
    hand = await take(page, key)
    x, y = hand.x, hand.y
    await hand.move(x + 4, y + 132, 6)                                       # a drag in the list, after all of that
    await hand.move(700, 300, 6)
    await hand.move(x, y + 132, 6)
    await asyncio.sleep(0.3)
    await hand.move(x, y + 134, 2)
    await hand.let_go()
    await at_rest(page)
    seen["moved"] = [c["name"] for c in await acts(page) if c["name"] != "setting"]


async def the_others(person, one: dict, seen: dict) -> None:
    """Under a filter; the lost pointer; what never changes its frame."""
    page = person.page
    assert (await command(page, "filter", {"text": (await page.eval(NAME % json.dumps(one["other"])))[:6]}))["ok"]
    await settle(0.4)
    hand = await take(page, one["other"])
    await hand.move(700, 300, 8)
    await until(page, FRAME)
    await hand.let_go()
    seen["filtered"] = await out(page, one["other"])
    await person.shot("row-out-filtered")
    assert (await command(page, "filter", {}))["ok"]
    await settle(0.4)
    await page.eval("(window.__x11 = true)")                                 # as X11 over another window
    hand = await take(page, one["claude"])
    await hand.move(700, 300, 8)
    await hand.let_go()
    seen["lost"] = [await out(page, one["claude"]), await page.eval("window.__ended.at(-1)")]
    await page.eval("(window.__x11 = false)")
    line = await group(page, one["pinned"], name="Line")
    await watch(page)
    for kind, key in (("line", line), ("out", one["claude"])):
        hand = await take(page, key)
        await hand.move(700, hand.y, 8)
        seen[f"never {kind}"] = await page.eval(FRAME)
        await hand.let_go()
        await at_rest(page)
    seen["never sent"] = [c["name"] for c in await sent(page)]
    hand = await take(page, one["elsewhere"])                                # open in another terminal
    for _ in range(2):                                                       # out, back over the bar, out again
        await hand.move(700, hand.y, 8)
        seen["why"] = await until(page, 
                                    f"((f) => f && f.words.length === 2 && f.words[1] !== 'its own window' && f)({FRAME})")
        await person.shot("row-out-refused")
        await hand.move(120, hand.y, 4)
    await hand.move(700, 300, 8)
    await hand.let_go()
    seen["back"] = [await until(page, f"{FRAME} === null"), await page.eval(HELD),
                    one["elsewhere"] in await page.eval(OUT)]
    seen["asked"] = [(c["name"], c["args"].get("ask")) for c in await sent(page)]
    asleep = "000000e1"                                                      # listed with no process
    hand = await take(page, asleep)
    await hand.move(700, 300, 8)
    await until(page, FRAME)
    await hand.let_go()
    seen["asleep"] = await out(page, asleep)


def test_a_row_let_go_outside_the_bar_is_a_window_of_its_own(tmp_path, request):
    # Catches: a list that keeps the gap, a row that moves by it, a drop that is not told, two of them, a drag nobody can
    # take back, a frame over what cannot go; an opaque frame, which wipes the terminal under it on some Windows (apart.css).
    tmp = tmp_path / "app-tmp"
    tmp.mkdir()

    async def checks(person, app):
        page, seen = person.page, {}
        await loaded_with(page, LOSES)
        await windowed(page)
        await unfolded(person)
        one = await page.eval(RUNS)
        seen["opacity"] = float(await page.eval("getComputedStyle(document.querySelector('.row-out')).opacity"))
        await in_every_order(person, one, seen)
        await there_and_back(person, one, seen)
        seen["esc sent"] = [c["name"] for c in await acts(page)]
        await taken_away(person, one, seen)
        await the_others(person, one, seen)
        return seen

    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    for look in ("by hand", "by cli"):
        for kind in ("claude", "other"):
            assert seen[f"{look} {kind}"] == [1, True, True, True, True, True, [("out", True)], *[[None, "INPUT"]] * 2], (look, kind)
    assert 0.98 <= seen["opacity"] < 1                                       # not seen, and not opaque
    assert seen["aside"] and seen["twice"] and seen["edge"] and seen["again"] == [None, 1]
    assert seen["grows"] == ["row-out-grows", "none"]                        # less motion: its size at once
    assert seen["esc"] == [None, 0, True] and [seen[k] for k in ("button", "blur", "gone")] == [[None, 0]] * 3
    assert seen["esc sent"] == [] and seen["nothing"] == [] and seen["moved"] == ["move"]
    assert seen["filtered"] is True and seen["lost"] == [True, "lostpointercapture"]
    assert [seen[f"never {k}"] for k in ("line", "out")] == [None] * 2 and seen["never sent"] == []
    assert "is open in another terminal" in seen["why"]["words"][1] and seen["why"]["inside"]
    assert seen["back"] == [True, 0, False] and seen["asked"] == [("out", True)] and seen["asleep"]


def test_in_a_browser_a_row_is_carried_inside_the_bar_alone(tmp_path, request):
    # Catches: a window promised where there is none.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        hand = await take(page, (await page.eval(RUNS))["claude"])
        await hand.move(700, hand.y + 60, 8)
        seen = [await page.eval(FRAME), await page.eval(HELD)]
        await person.key("Escape")
        await hand.let_go()
        return seen

    assert run_pair(tmp_path, request, SCENES, checks) == [None, 1]
