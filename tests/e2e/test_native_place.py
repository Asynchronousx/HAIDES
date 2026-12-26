"""The session list's place and room, the browser scrolling it,
on the fake app with the scene `crowd` (eleven rows; the row `many` selected, so that Files holds a long tree and the
two long lists share the bar equally, as the balanced bar gives them) in headless Chrome:
1. its place survives a hidden list: scrolled, then Sessions folded and unfolded, then the bar hidden and peeked at the
   left edge: the same `scrollTop`, the same first row in view, every row wholly in view before still so;
2. `list-overflow` is decided in one arrangement: at each window height where the rows overflow the list by less than
   the hint's line, the class and the list's height stay the same for a second;
3. `… n more` lets the pointer through: a press on the hint, over the row it covers, selects that row;
4. the sessions and the files, each scrolled: the first line in view leaves the list at a push, and every other line in
   view stays where it was.
Checks 1 (a list the browser's wheel never scrolls, `scrollTop` at 0), 3 (a hint standing under the list, over
no row) and 4 (a place held by the first line alone) catch the defects; 2 is a guard (a list measured with the class set
too). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_native_place.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.native_page import FILES, SESSIONS, read, turn                # a list as seen; the wheel
from tests.e2e.pair_rig import unfolded                                      # the manager unfolded
from tests.e2e.peek_page import move, peeked                                 # the pointer; a peek waited for
from tests.e2e.test_native_lists import COMMAND, MANY, run                   # the scene `crowd`, its long tree
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
CLASS = """(() => { const el = document.querySelector('#sessions .rows'); window.__flips = 0;
  window.__classWatch = new MutationObserver(() => { window.__flips += 1; });
  window.__classWatch.observe(el, {attributes: true, attributeFilter: ['class']}); return 1; })()"""  # every change
ROOM = """(() => { const b = document.querySelector('#sessions .rows > .list-body'), rows = [...b.children];
  const more = document.querySelector('#sessions .rows > .list-more');
  const line = parseFloat(getComputedStyle(more).minHeight) + parseFloat(getComputedStyle(more).paddingTop);
  const total = rows[rows.length - 1].getBoundingClientRect().bottom - rows[0].getBoundingClientRect().top;
  return {over: document.querySelector('#sessions .rows').classList.contains('list-overflow'),
          h: Math.round(b.getBoundingClientRect().height * 10) / 10, total, line}; })()"""  # the rows against the list
UNDER = """(() => { const m = document.querySelector('#sessions .rows > .list-more'); if (m.hidden) return null;
  const r = m.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
  const row = [...document.querySelectorAll('#sessions .row')].find((e) => { const q = e.getBoundingClientRect();
    return q.top <= y && q.bottom > y; });
  return row ? [x, y, row.dataset.key] : null; })()"""                      # the hint's middle, the row it covers


ENDING = ("Promise.all(document.getAnimations().filter((a) => Number.isFinite(a.effect.getComputedTiming().endTime))"
          ".map((a) => a.finished.catch(() => null))).then(() => 1)")      # every animation that ends, or is cut short
# (a working dot's aura breathes for ever; it paints every frame, so the pointer's hover is renewed during the slide and
# a divider's 120 ms hover change may be cut short by the next one: over, too)


LINES = """((sel) => { const b = document.querySelector(sel + ' > .list-body'), r = b.getBoundingClientRect();
  return [...b.children].map((e) => [e.dataset.key || e.dataset.path, e.getBoundingClientRect()])
    .filter(([, q]) => q.bottom > r.top + 0.5 && q.top < r.bottom).map(([name, q]) => [name, Math.round((q.top - r.top) * 10) / 10]); })"""
LESS = """((sel, name) => import('./js/store.js').then((m) => { const s = JSON.parse(JSON.stringify(window.__ade.state()));
  s.rows = s.rows.filter((r) => r.key !== name);
  for (const l of Object.values(s.panels.files.listings)) l.nodes = l.nodes.filter((n) => n.path !== name);
  m.setState(s); return LINES(sel); }))""".replace("LINES", LINES)           # one line gone at a push, read at once


async def one_gone(page, sel: str) -> list:
    """4: the list a turn from its top; its lines in view and where each stands, before and after the first one goes."""
    await turn(page, sel, -100000); await turn(page, sel, 100)               # its top, then a turn
    before = await page.eval(f"{LINES}({json.dumps(sel)})")                  # name, distance from the top edge
    after = await page.eval(f"{LESS}({json.dumps(sel)}, {json.dumps(before[0][0])})")  # the first one gone
    return [before, after]


async def scrolled(person) -> dict:
    """The session list one turn from its top at 1440×900, then folded and back, then the bar peeked."""
    page, seen = person.page, {}                                             # the page; what was found
    await turn(page, SESSIONS, -100000)                                      # its top
    seen["before"] = await turn(page, SESSIONS, 100)                         # one turn down (the peek's room is taller)
    for collapsed in ("true", "false"):                                      # folded, then back
        await page.eval(COMMAND.format("collapse", f'{{section: "sessions", collapsed: {collapsed}}}'))
        await until(page, f"document.querySelector('#sessions .rows').hidden === {collapsed}")
    seen["unfolded"] = await read(page, SESSIONS)                            # back
    await page.eval(COMMAND.format("wing", '{wing: "bar", shown: false}'))   # the bar hidden
    await until(page, "document.getElementById('bar').hidden")
    await move(page, 720, 450); await move(page, 0, 450)                     # rest at the left edge
    await peeked(page, "left")                                               # the bar over the centre
    await page.eval(ENDING)                                                  # the slide over; a breath never ends
    seen["peeked"] = await read(page, SESSIONS)                              # the list in the peek
    await person.shot("native-place-peeked")
    await move(page, 900, 450)                                               # out of the peek
    await until(page, "!document.getElementById('bar').classList.contains('peek')")
    await page.eval(COMMAND.format("wing", '{wing: "bar", shown: true}'))   # the bar back
    await until(page, "!document.getElementById('bar').hidden")
    return seen                                                              # for the assertions


async def heights(person) -> list:
    """The window heights (1440 wide) at which the rows overflow the list by less than the hint's line, and the class
    and the list's height over a second at each: [height, overflow, flips, heights seen]."""
    page, found, out = person.page, [], []                                   # the page; the heights; the record
    for h in range(1500, 900, -6):                                           # from roomy to tight
        await page.viewport(1440, h); room = await settled_room(page)        # laid out
        if 0 < room["total"] - room["h"] < room["line"]:                     # overflows by less than the hint's line
            found.append(h)
        if len(found) >= 4 or (found and room["total"] - room["h"] > 2 * room["line"]):
            break                                                            # past the window of interest
    for h in found:                                                          # each, watched for a second
        await page.viewport(1440, h); first = await settled_room(page)       # laid out
        await page.eval(CLASS)                                               # changes of the class from now
        seen = []                                                            # its height over the second
        for _ in range(5):
            await asyncio.sleep(0.2); seen.append((await page.eval(ROOM))["h"])
        flips = await page.eval("(window.__classWatch.disconnect(), window.__flips)")
        out.append([h, round(first["total"] - first["h"], 1), flips, sorted(set([first["h"], *seen]))])
    return out                                                               # for the assertions


async def settled_room(page) -> dict:
    """The rows against the list once two frames have passed and the place is still."""
    await read(page, SESSIONS)                                               # laid out, settled
    return await page.eval(ROOM)                                             # measured


async def press_hint(person) -> dict:
    """At 1440×900, the list at its top: a press and release on the hint's middle, over the row it covers."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the session list overflows
    await turn(page, SESSIONS, -100000)                                      # its top: the hint shown
    under = await page.eval(UNDER)                                           # where, and the row under it
    if under is None:                                                        # no hint, or no row under it
        return {"under": None}
    x, y, key = under                                                        # the point and its row
    await (await person.front()).mouse(x, y)                                 # pressed and released there
    try:
        got = await until(page, f"window.__ade.state().view.selected === {json.dumps(key)} && 'selected'", 5.0)
    except AssertionError:                                                   # never selected: said below
        got = await page.eval("window.__ade.state().view.selected")          # what is selected instead
    return {"under": key, "got": got}                                        # for the assertions


async def checks(person) -> dict:
    """The manager unfolded, `many` selected; the place; the heights; the press."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager at 1440×900
    await page.eval(COMMAND.format("select", f'{{session: "{MANY}", now: true}}'))  # its long tree
    await until(page, "document.querySelectorAll('#files .tree > .list-body > *').length === 501", 30)
    await person.front()                                                     # in front: frames run
    seen.update(await scrolled(person))                                      # 1
    seen["heights"] = await heights(person)                                  # 2
    seen["press"] = await press_hint(person)                                 # 3
    await page.eval(COMMAND.format("select", f'{{session: "{MANY}", now: true}}'))  # its long tree again
    await until(page, "document.querySelectorAll('#files .tree > .list-body > *').length === 501", 30)
    seen["gone"] = {sel: await one_gone(page, sel) for sel in (SESSIONS, FILES)}  # 4
    return seen                                                              # for the assertions


def test_the_session_list_keeps_its_place_and_its_room(tmp_path, request):
    """A hidden list keeps its place; the class never feeds the room; the hint lets a press through."""
    seen = run(tmp_path, request, checks)                                    # one run
    b, u, p = seen["before"], seen["unfolded"], seen["peeked"]               # the three places
    # Catches: a list the wheel does not scroll; a place lost by a fold or by the bar hidden and peeked.
    assert b["top"] == 100 and (u["top"], u["first"]) == (100, b["first"]) and u["whole"] == b["whole"], (b, u)
    assert (p["top"], p["first"]) == (100, b["first"]) and set(b["whole"]) <= set(p["whole"]), (b, p)
    # Guard: the class decided in one arrangement: nothing flips while the window stands still.
    assert seen["heights"] and all(f == 0 and len(hs) == 1 for _h, _o, f, hs in seen["heights"]), seen["heights"]
    # Catches: a hint that takes the press meant for the row it covers.
    assert seen["press"]["under"] and seen["press"]["got"] == "selected", seen["press"]
    for sel, (before, after) in seen["gone"].items():
        # Catches: a place held by the first line in view alone: with it gone, every other line jumps up by its height.
        (gone, _at), *others = before                                        # the one that leaves; the ones that stay
        now = dict(after)                                                    # where each stands after
        assert gone not in now and len(others) > 2, (sel, before, after)
        assert all(abs(now.get(name, 1e9) - at) <= 1 for name, at in others), (sel, before, after)
