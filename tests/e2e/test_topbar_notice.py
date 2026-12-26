"""The notice in the top bar's row, in headless Chrome on the fake app with the scene `notice_stack` (the stand-in of
`test_notify_page`: no desktop notification is ever made) and a stand-in host window with every call (`topbar_page`):
the fullscreen control stands in the bar. No session is started.

In the manager, folded, the session alone and the file alone, at 1920×1154, 1440×900 and 680×800, one line stands in
the bar's row: 28 px high, 4 px from the top, its middle within 1 px of the window's middle; at 680 px its box meets
neither the mark nor any control. Three events in a row leave ONE line, the last, in the manager and in the session
alone (one line in every layout: a second would stand over the tabs or the terminal). The boxes of the tabs, the
terminal and the list are the same before, during and after a line. At 900 and 1000 px, with the sixty-character name,
the line meets neither the bar's name nor any control, nor, with the session alone, the words that say how to reach the
others. A click on a line opens its row.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_topbar_notice.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import LINES, SCENE, attach, lines_until, moved, selected  # the notice's probes
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_notify_page import install, restart                      # the notify stand-in; a row moved on
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.topbar_page import BAR, alone, bar, file_only, folded, leave, manager, meets, with_host  # the bar
from tests.fakes.scenes.notice_stack import CALM, FIRST, FOURTH, SECOND, THIRD  # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = ((1920, 1154), (1440, 900), (680, 800))                              # the window's three sizes
LAYOUTS = {"manager": manager, "folded": folded, "alone": alone, "file": file_only}  # how each is reached
ROTATION = (FIRST, SECOND, THIRD)                                            # the rows that raise «needs you»
WORDS = "(key => window.__ade.state().rows.find((r) => r.key === key).words)"  # a row's state words
REGIONS = """(() => { const b = (id) => { const e = document.getElementById(id); if (!e || e.closest('[hidden]'))
  return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
  return {tabs: b('tabs'), term: b('term'), sessions: b('sessions')}; })()"""  # the regions a line must not move


async def event(page, key: str) -> None:
    """One «needs you» of the row `key`: its event, then the row back to work (no event), ready for the next."""
    await moved(page, key, "needs")                                          # working → needs approval: an event
    before = await page.eval(f"{WORDS}({json.dumps(key)})")                  # «needs approval»
    await restart(page, key)                                                 # back to working: no event
    await until(page, f"{WORDS}({json.dumps(key)}) !== {json.dumps(before)}")  # as pushed


async def shown(page, key: str) -> dict:
    """An event of `key` and its line, alone in the layer; the line and the bar then."""
    await event(page, key)                                                   # the event
    line = (await lines_until(page, [key]))[0]                               # its one line
    return {"line": line, "bar": await bar(page)}                            # read together


async def combos(person, seen: dict) -> None:
    """Every layout at every size: one line each, read with the bar."""
    page, n = person.page, 0                                                 # the page; the rows' rotation
    for width, height in SIZES:                                              # each size
        await page.viewport(width, height)                                   # the window
        for name, reach in LAYOUTS.items():                                  # each layout
            await reach(page)                                                # drawn
            seen[f"{name}@{width}"] = await shown(page, ROTATION[n % 3])     # one line
            n += 1                                                           # the next row
            await leave(person)                                              # no panel, no file
            if width == 680:                                                 # the narrow window, pictured
                await person.shot(f"topbar-notice-{name}-680")


async def three(page, seen: dict, name: str) -> None:
    """Three events in a row: one line, the last."""
    for key in ROTATION:                                                     # three rows
        await moved(page, key, "needs")                                      # each an event
    seen[f"three@{name}"] = await page.eval(LINES)                           # the lines then
    for key in ROTATION:                                                     # each back to work
        await restart(page, key)                                             # no event
    await until(page, f"[{', '.join(json.dumps(k) for k in ROTATION)}].every((k) => !{WORDS}(k).includes('approval'))")


async def checks(person, _app) -> dict:
    """The stand-ins, the manager with the calm row; every combination; three in a row; the regions; the long name;
    a click."""
    page, seen = person.page, {}                                             # the page; what was found
    await install(person, "granted")                                         # no desktop notification ever made
    await with_host(page, "all")                                             # the fullscreen control in the bar
    await unfolded(person)                                                   # the manager
    await attach(page, CALM)                                                 # the calm row in the pane
    await combos(person, seen)                                               # twelve lines
    await page.viewport(1440, 900)                                           # the drawn window's size
    await manager(page)                                                      # the manager
    seen["before"] = await page.eval(REGIONS)                                # before a line
    await three(page, seen, "manager")                                       # three in a row
    seen["during"] = await page.eval(REGIONS)                                # with a line
    await lines_until(page, [], 15.0)                                        # gone
    seen["after"] = await page.eval(REGIONS)                                 # after it
    await alone(page)                                                        # the session alone
    await three(page, seen, "alone")                                         # three in a row
    await lines_until(page, [], 15.0)                                        # gone
    await manager(page)                                                      # the manager
    for width in (900, 1000):                                                # the name shown, the room narrow
        await page.viewport(width, 900)                                      # the window
        await until(page, f"(b => b.width === {width})({BAR})")              # drawn
        seen[f"long@{width}"] = await shown(page, FOURTH)                    # the sixty characters
        await person.shot(f"topbar-notice-long-{width}")
        await alone(page); seen[f"words@{width}"] = await shown(page, FOURTH)  # beside the bar's group
        await person.shot(f"topbar-notice-long-alone-{width}")
        await manager(page)                                                  # the manager again
    await page.viewport(1440, 900)                                           # back
    await event(page, FIRST)                                                 # a line to click
    line = (await lines_until(page, [FIRST]))[0]                             # where it is
    await (await person.front()).mouse(line["box"][0] + line["box"][2] / 2, line["box"][1] + line["box"][3] / 2)
    seen["opened"] = await selected(page, FIRST)                             # its row in the pane
    return seen                                                              # for the assertions


def test_one_line_in_the_bar_row_in_every_layout(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, checks)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for (width, _h) in SIZES:                                                # each size
        for name in LAYOUTS:                                                 # each layout
            got = seen[f"{name}@{width}"]                                    # its line and bar
            left, top, w, h = got["line"]["box"]                             # the line's box
            # Catches: a line under the bar (the old places), off its row, or off the window's middle.
            assert (top, h) == (4, 28) and abs(left + w / 2 - width / 2) <= 1, (name, width, got["line"])
            # Catches: a line over the brand or a control of the bar.
            bar = got["bar"]                                                 # the bar then
            hits = [c["label"] for c in bar["controls"] if meets(got["line"]["box"], c["box"])]
            assert not meets(got["line"]["box"], bar["mark"]) and hits == [], (name, width, hits)
            assert not meets(got["line"]["box"], bar["right"]), (name, width, bar["right"])  # nor over the group
    # Catches: a second or third line stacked under the bar, over the tabs or the terminal.
    assert [line["key"] for line in seen["three@manager"]] == [THIRD]
    assert [line["key"] for line in seen["three@alone"]] == [THIRD]
    # Catches: a line that moves the tabs, the terminal or the list when it comes or goes.
    assert seen["before"] == seen["during"] == seen["after"], (seen["before"], seen["during"], seen["after"])
    for width in (900, 1000):                                                # the name shown, the room narrow
        got = seen[f"long@{width}"]                                          # the long name's line
        bar = got["bar"]                                                     # the bar then
        # Catches: a line measured from the mark only, standing over the bar's name, or over a control.
        assert bar["name"] is not None and not meets(got["line"]["box"], bar["name"]), (width, got)
        assert [c for c in bar["controls"] if meets(got["line"]["box"], c["box"])] == [], (width, got)
        got = seen[f"words@{width}"]                                         # the session alone
        # Catches: a line that stands over the group with the session alone.
        assert got["bar"]["right"] is not None and not meets(got["line"]["box"], got["bar"]["right"]), (width, got)
    # Catches: a click on a line that no longer opens its row.
    assert seen["opened"] == FIRST
