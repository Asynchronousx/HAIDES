"""The page and the host window's four calls (`js/shell_bridge`, `js/window_frame`), in headless Chrome on the fake
app with the scene `whole` at 1440×900, with a stand-in `adeHost` put on the page before its scripts (`topbar_page`),
each kind in a page of its own. No session is started.

- All seven calls (the host offers the toggle), the state `own`: the root carries `data-frame="own"` and no
  `data-fullscreen`; the bar holds no fullscreen control (no `.tb-full`, no control named «Fullscreen» or «Leave
  fullscreen»: fullscreen is the window's key, F11) and the page never calls `toggleFullscreen`; the shell telling
  `fullscreen: true` sets `data-fullscreen` and the bar's right end stands 12 px from the window's edge; `false`
  again, back. The bar is the window's handle: `#topbar` computes `-webkit-app-region: drag` (what it holds inherits
  it), and the mark, each control and the notice's line `no-drag`; nothing outside the bar drags.
- All seven calls, the state `system`: `data-frame="system"`, no fullscreen control, no element drags.
- Today's three calls only, and no `adeHost` at all: no fullscreen control, no attribute, no element drags, and
  nothing thrown or logged as an error.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_topbar_bridge.py [--shots DIR]
"""
import asyncio                                                               # the run
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.peek_page import attach_guide, window                         # the guide attached; the app and page
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.topbar_page import bar, host, manager, with_host              # the stand-in; the bar as drawn

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FULL = """(() => { const bar = document.getElementById('topbar');
  return {element: !!bar.querySelector('.tb-full'), named: [...bar.querySelectorAll('.ctl')].map((c) => c.getAttribute('aria-label'))
    .filter((w) => w === 'Fullscreen' || w === 'Leave fullscreen'), pad: getComputedStyle(bar).paddingRight}; })()"""  # none
ROOT = "({frame: document.documentElement.dataset.frame || null, full: document.documentElement.hasAttribute('data-fullscreen')})"
REGION = """(() => { const r = (e) => e ? getComputedStyle(e).webkitAppRegion || getComputedStyle(e).getPropertyValue('-webkit-app-region') || 'none' : null;
  const line = document.createElement('div'); line.className = 'notice-line';           // a line, read then removed
  document.getElementById('notice').append(line); const notice = r(line); line.remove();
  return {bar: r(document.getElementById('topbar')), mark: r(document.querySelector('#topbar .mark-ctl')),
    controls: [...document.querySelectorAll('#topbar .ctl')].map(r), notice,
    drags: [...new Set([...document.querySelectorAll('*')].filter((e) => r(e) === 'drag')
      .map((e) => (e.closest('#topbar') ? 'bar' : e.id || e.tagName)))]}; })()"""  # where anything drags


async def own(person) -> dict:
    """The seven calls, `own`: no control, the shell's two tellings, the regions."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_host(page, "all", {"frame": "own", "fullscreen": False})      # every call, the app's own frame
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the guide's terminal
    await manager(page)                                                      # the list shown
    seen["root"] = await until(page, f"(r => r.frame && r)({ROOT})")         # the state written
    seen["full"], seen["regions"] = await page.eval(FULL), await page.eval(REGION)  # drawn; the drag regions
    await page.eval("window.__host.say({frame: 'own', fullscreen: true})")   # the shell tells: in fullscreen
    seen["in"] = {"root": await until(page, f"(r => r.full && r)({ROOT})"), "full": await page.eval(FULL)}
    await person.shot("topbar-bridge-fullscreen")
    await page.eval("window.__host.say({frame: 'own', fullscreen: false})")  # and out again
    seen["out"] = {"root": await until(page, f"(r => !r.full && r)({ROOT})"), "full": await page.eval(FULL)}
    seen["host"] = await host(page)                                          # its calls; nothing thrown
    return seen                                                              # for the assertions


async def plain(person, kind: str, state: "dict | None" = None) -> dict:
    """A stand-in of `kind` (with `state`): the root, the control, the regions, the errors, the bar."""
    page = person.page                                                       # the page
    await with_host(page, kind, state)                                       # this kind
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the guide's terminal
    await manager(page)                                                      # the list shown
    if state:                                                                # a state to be written
        await until(page, f"(r => r.frame && r)({ROOT})")                    # written
    await asyncio.sleep(0.5)                                                 # anything late, done
    return {"root": await page.eval(ROOT), "full": await page.eval(FULL), "regions": await page.eval(REGION),
            "errors": (await host(page))["errors"], "controls": [c["label"] for c in (await bar(page))["controls"]]}


def run(check, *args) -> dict:
    """One page of its own for `check`."""
    async def body(tmp):
        async with window(tmp) as person:                                    # every wing hidden as it starts
            return await check(person, *args)
    return body


def test_the_app_frame_and_fullscreen_follow_the_shell(tmp_path):
    """All seven calls, `own`: every value read, then judged."""
    seen = asyncio.run(run(own)(tmp_path))                                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the frame not written, or a fullscreen control drawn again although the host offers the toggle.
    assert seen["root"] == {"frame": "own", "full": False}
    assert {k: seen["full"][k] for k in ("element", "named")} == {"element": False, "named": []}
    # Catches: the shell's telling not heard, a control drawn in fullscreen, or the bar's end not 12 px from the edge.
    assert seen["in"]["root"] == {"frame": "own", "full": True} and seen["in"]["full"] == {"element": False,
                                                                                         "named": [], "pad": "12px"}
    assert seen["out"]["root"] == {"frame": "own", "full": False} and seen["out"]["full"]["named"] == []
    # Catches: the page asking the shell for fullscreen by itself.
    assert seen["host"]["toggles"] == 0 and "toggleFullscreen" not in seen["host"]["calls"]
    # Catches: a bar that does not move the window, or a control, the mark or the notice's line that a press would
    # drag instead of pressing.
    r = seen["regions"]                                                      # the computed regions
    assert (r["bar"], r["mark"], r["notice"]) == ("drag", "no-drag", "no-drag"), r
    assert r["controls"] and all(v == "no-drag" for v in r["controls"]), r
    assert r["drags"] == ["bar"], r                                          # the bar alone drags
    assert seen["host"]["errors"] == []                                      # nothing thrown or logged


def test_the_desktop_frame_shows_no_window_control_and_drags_nothing(tmp_path):
    """All seven calls, `system`."""
    seen = asyncio.run(run(plain, "all", {"frame": "system", "fullscreen": False})(tmp_path))  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a desktop title bar AND a dragging bar (two handles), or a fullscreen control drawn with it.
    assert seen["root"] == {"frame": "system", "full": False} and not seen["full"]["element"] and seen["full"]["named"] == []
    assert seen["regions"]["drags"] == [] and seen["errors"] == []


@pytest.mark.parametrize("kind", ["three", "none"])
def test_an_older_shell_or_a_plain_tab_shows_no_window_control(tmp_path, kind):
    """Today's three calls only, or no `adeHost`."""
    seen = asyncio.run(run(plain, kind)(tmp_path))                           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a control that calls what the shell does not have, an attribute guessed, a drag region in a tab, or a
    # page that throws on a missing call.
    assert seen["root"] == {"frame": None, "full": False} and not seen["full"]["element"]
    assert seen["controls"] == ["Settings", "CLIs and accounts (c)"]         # these two alone: no window control
    assert seen["regions"]["drags"] == [] and seen["errors"] == []
