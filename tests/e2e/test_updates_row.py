"""The settings panel's row «Updates»: the person's setting `updates`, `on` `off`, drawn only in the
app's own window (`shell_bridge.has()`), in the box «More» opens, right before «Edge peek» (after «Quick commands»), drawn
as Edge peek's line is. On the fake app with the scene `whole` in headless Chrome: without a
host window the panel's lines are as before and the page's two update calls answer `off`; with a stand-in `adeHost` put
on the page before its scripts (`Page.addScriptToEvaluateOnNewDocument`, as `test_shell_bridge_page.py` does) the row is
there, in its place, `on` chosen at a first start, its measures those of the row above it; a press on its `off` sends
`setting`, the backend pushes `off`, the row draws it; nothing of the page calls the stand-in's update calls by itself.
Pictures at 1440×900 and 1280×800 (`--shots DIR`). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_updates_row.py [--shots DIR]
"""
import asyncio                                                               # pauses
import time                                                                  # a bounded wait

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.settings_page import unfold                                   # a folding row opened
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
STAND_IN = """window.__host = { checks: 0, installs: 0 };
window.adeHost = { chooseFolder: () => Promise.resolve({ path: null }),
  checkForUpdates: (onEvent) => { window.__host.checks += 1; return Promise.resolve(window.__host.answer
    || { state: 'available', version: '0.1.1', feed: 'not passed on' }); },
  installUpdate: () => { window.__host.installs += 1; return Promise.resolve({ state: 'page', url: 'https://x.example.org/' }); } };"""
LINES = """[...document.querySelectorAll('.panel-settings .settings-box-more .settings-line')].map((l) => [
  l.innerText.replace(/\\s+/g, ' ').trim(), [...l.querySelectorAll('.settings-btn.chosen')].map((b) => b.innerText)])"""
PEEK_NEXT = """(() => { const lines = [...document.querySelectorAll('.panel-settings .settings-box-more .settings-line')];
  const i = lines.findIndex((l) => l.innerText.startsWith('Updates'));
  return i >= 0 && lines[i].nextElementSibling === lines[i + 1] && lines[i + 1].innerText.startsWith('Edge peek'); })()"""
MEASURES = """(() => { const row = (w) => [...document.querySelectorAll('.panel-settings .settings-line')].find((l) =>
  l.querySelector('.settings-word').innerText === w);
  const box = (e) => (r => [Math.round(r.left), Math.round(r.width), Math.round(r.height)])(e.getBoundingClientRect());
  const look = (w) => { const r = row(w); const word = getComputedStyle(r.querySelector('.settings-word'));
    return { line: box(r), word: [word.fontSize, word.fontWeight, word.color],
      buttons: [...r.querySelectorAll('.settings-btn')].map((b) => [box(b)[1], box(b)[2], getComputedStyle(b).fontSize]),
      top: Math.round(r.getBoundingClientRect().top) }; };
  return { quick: look('Quick commands'), updates: look('Updates'), peek: look('Edge peek') }; })()"""
PRESS_OFF = """(() => { const r = [...document.querySelectorAll('.settings-line')].find((l) =>
  l.querySelector('.settings-word').innerText === 'Updates');
  const b = [...r.querySelectorAll('.settings-btn')].find((e) => e.innerText.trim() === 'off');
  b.scrollIntoView({block: 'center'}); const x = b.getBoundingClientRect();
  return [x.left + x.width / 2, x.top + x.height / 2]; })()"""                # the row's `off`, where it is drawn
CALLS = """Promise.all([import('./js/shell_bridge.js').then((m) => m.checkForUpdates(() => {})),
  import('./js/shell_bridge.js').then((m) => m.installUpdate())])"""      # the page module's two calls
OPEN = "(() => { document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})); return 1; })()"


async def with_host(person) -> None:
    """The stand-in before the page's scripts, then a reload; back once the new document has drawn a state."""
    page = person.page                                                       # the page
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": STAND_IN})  # every new document
    await page.send("Page.reload")                                           # the page again
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:                                            # until it is back
        try:
            if await page.eval("window.__host !== undefined && document.documentElement?.dataset.state === 'ready'"):
                return                                                       # back, with the stand-in
        except RuntimeError:                                                 # the old document is going
            pass                                                             # asked again
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError("the page did not come back with the stand-in")     # a failure, not a hang


async def opened(person) -> list:
    """The settings panel opened as its key opens it, then «More»; its box's lines once drawn."""
    page = person.page                                                       # the page
    await page.eval(OPEN)                                                    # `,`
    await until(page, "document.querySelectorAll('.panel-settings .settings-box-more .settings-line').length >= 3")
    await unfold(person, "More")                                             # the rows set once
    await asyncio.sleep(0.5)                                                 # the reads' answers drawn
    return await page.eval(LINES)                                            # each line, its chosen value


async def row_checks(person, app) -> dict:
    """Without a host window, then with the stand-in: the lines, the place, the measures, a press, the pictures."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    seen["no-host"] = await opened(person)                                   # as before
    seen["no-host-calls"] = await page.eval(CALLS)                           # off, nothing asked
    await with_host(person)                                                  # the stand-in, then the page again
    await page.viewport(1440, 900)                                           # the board again
    seen["lines"] = await opened(person)                                     # with the row
    seen["peek-next"] = await page.eval(PEEK_NEXT)                           # Edge peek right after it
    seen["measures"] = await page.eval(MEASURES)                             # the row against the one above
    seen["asked-by-page"] = await page.eval("[window.__host.checks, window.__host.installs]")  # no page module calls
    await person.shot("up-00-settings-updates-on-1440x900")                  # the picture
    x, y = await page.eval(PRESS_OFF)                                        # the row's `off`
    await asyncio.sleep(0.3)                                                 # the scroll settles before the press
    await (await person.front()).mouse(x, y)                                 # pressed and released
    seen["pushed"] = await until(page, "window.__ade.state().settings.values.updates === 'off' && 'off'")
    seen["after"] = await until(page, f"(l => l.some((x) => x[0] === 'Updates on off' && x[1][0] === 'off') && l)({LINES})")
    await person.shot("up-01-settings-updates-off-1440x900")                 # the picture
    await page.viewport(1280, 800)                                           # the smaller size
    await asyncio.sleep(0.5)                                                 # laid out again
    seen["measures-1280"] = await page.eval(MEASURES)                        # the row there
    await person.shot("up-02-settings-updates-off-1280x800")                 # the picture
    seen["calls"] = await page.eval(CALLS)                                   # the module's two calls, with the host
    await page.eval("window.__host.answer = { state: 'available' }")         # a version missing
    seen["bad-shape"] = await page.eval(CALLS)                               # kept to the shapes
    await page.eval("window.__host.answer = { state: 'installed', version: '0.1.1', extra: 'x' }")  # the state `installed`
    seen["installed"] = await page.eval(CALLS)                               # passed on as the others
    seen["page"] = []                                                        # what a press would do, as the host says it
    for said in ("true", "'yes'", "false"):                                  # told, another shape, not so
        await page.eval(f"window.__host.answer = {{ state: 'available', version: '0.1.1', page: {said} }}")  # its answer
        seen["page"].append((await page.eval(CALLS))[0])                     # what the page is given
    return seen                                                              # for the assertions


def test_the_updates_row_with_a_host_window_only(tmp_path, request):
    """The row «Updates»: absent in a browser; with a host window in «More» before «Edge peek», pressed."""
    seen = run_pair(tmp_path, request, ("whole",), row_checks)               # the scene `whole`
    # Catches: a row drawn in a plain browser (the run from source has no shell to ask), or the panel's lines moved.
    assert [line for line, _ in seen["no-host"]] == ["Open on start screen as I left it session alone",
        "Corners square round", "Quick commands when asked always", "Edge peek on off"]
    # Catches: a page call that asks something without a host window instead of answering `off`.
    assert seen["no-host-calls"] == [{"state": "off"}, {"state": "off"}]
    # Catches: the row missing with a host window, out of its place, or `off` at a first start.
    assert seen["lines"][2:5] == [["Quick commands when asked always", ["always"]], ["Updates on off", ["on"]],
                                  ["Edge peek on off", ["on"]]] and seen["peek-next"] is True
    # Catches: a row of a new size or type (no state of it is drawn: the classes of the row above serve).
    m = seen["measures"]                                                     # at 1440×900
    assert (m["updates"]["line"], m["updates"]["word"], m["updates"]["buttons"]) == (
        m["peek"]["line"], m["peek"]["word"], m["peek"]["buttons"])          # the row below has the same two words
    assert m["updates"]["top"] - m["quick"]["top"] == 40 and m["peek"]["top"] - m["updates"]["top"] == 40  # 40 px lines
    # Catches: an install called unasked, or more than one check (the update line checks once, at its start).
    assert seen["asked-by-page"] == [1, 0]
    # Catches: a press not sent as the person's setting, or sent and not drawn back from the pushed state.
    assert seen["pushed"] == "off" and ["Updates on off", ["off"]] in seen["after"]
    assert ["Edge peek on off", ["on"]] in seen["after"] and ["Quick commands when asked always", ["always"]] in seen["after"]
    # Catches: the row at the smaller size drawn otherwise than the row below it.
    m2 = seen["measures-1280"]                                               # at 1280×800
    assert (m2["updates"]["line"][2], m2["updates"]["buttons"]) == (m2["peek"]["line"][2], m2["peek"]["buttons"])
    # Catches: the host's extra fields passed on to the page, or a shape the shell never answers taken as it is.
    assert seen["calls"] == [{"state": "available", "version": "0.1.1"}, {"state": "page", "url": "https://x.example.org/"}]
    assert seen["bad-shape"][0] == {"state": "error", "error": "the update could not be asked"}
    # Catches: the state `installed` (the new version runs from the next start) refused as unknown.
    assert seen["installed"][0] == {"state": "installed", "version": "0.1.1"}
    # Catches: a package that only opens the release's page offered as an install, or one taken for such by another shape.
    offered = {"state": "available", "version": "0.1.1"}                     # without a word more: an install
    assert seen["page"] == [{**offered, "page": True}, offered, offered]     # only the true one
