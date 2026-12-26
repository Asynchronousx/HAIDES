"""What the top bar's browser checks share: a stand-in host window put on the page before its scripts
(`Page.addScriptToEvaluateOnNewDocument`, as `update_page.py` does), of three kinds: `all` (today's three calls and
the window's four, as the shell offers them: `windowState`, `toggleFullscreen`, `look`, `onWindow`; the page never
calls the toggle, counted in `toggles`), `three` (today's three only) and `none` (no `adeHost` at all). It records
every call, every `look` value, every error the page throws or logs, and lets a check tell the page of a change of the
window as the shell does (`window.__host.say({frame, fullscreen})`). Then the bar,
its brand, its right group, the pane's line and the boxes around them, as drawn; the four layouts of the scene
`whole` (the manager, folded, the session alone, the file alone) reached by the commands a click sends.
"""
from __future__ import annotations

import asyncio                                                               # pauses
import json                                                                  # values written into page scripts
import time                                                                  # a bounded wait across a reload

from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_window import until                                      # a page condition

STAND_IN = """(() => {
  const host = { kind: KIND, calls: [], looks: [], toggles: 0, listener: null, errors: [], state: STATE };
  window.__host = host;
  window.addEventListener('error', (e) => host.errors.push(String(e.message)));
  window.addEventListener('unhandledrejection', (e) => host.errors.push(String(e.reason)));
  const said = console.error.bind(console);
  console.error = (...args) => { host.errors.push(args.map(String).join(' ')); said(...args); };
  host.say = (state) => { host.state = state; if (host.listener) host.listener({ ...state }); return 1; };
  if (host.kind === 'none') return;
  const bridge = { chooseFolder: () => Promise.resolve({ path: null }),
    checkForUpdates: () => Promise.resolve({ state: 'off' }), installUpdate: () => Promise.resolve({ state: 'off' }) };
  if (host.kind === 'all') Object.assign(bridge, {
    windowState: () => { host.calls.push('windowState'); return Promise.resolve({ ...host.state }); },
    toggleFullscreen: () => { host.toggles += 1; host.calls.push('toggleFullscreen');
      return Promise.resolve(!host.state.fullscreen); },
    look: (value) => { host.looks.push(JSON.parse(JSON.stringify(value))); return Promise.resolve(true); },
    onWindow: (callback) => { host.calls.push('onWindow'); host.listener = callback; } });
  window.adeHost = bridge;
})()"""                                                                      # KIND and STATE written in by `with_host`
BOX = """const box = (e) => { if (!e || e.closest('[hidden]') || !e.getClientRects().length) return null;
  const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
const topmost = (e) => { const b = box(e); if (!b) return false;
  const h = document.elementFromPoint(b[0] + b[2] / 2, b[1] + b[3] / 2); return !!h && e.contains(h); };
const ctl = (c) => ({ cls: c.className, label: c.getAttribute('aria-label'), box: box(c),
  icon: box(c.querySelector('svg')), on: c.classList.contains('on'), top: topmost(c),
  seen: getComputedStyle(c).visibility === 'visible' && !!box(c),
  inside: (b => !!b && b[0] >= 0 && b[1] >= 0 && b[0] + b[2] <= innerWidth && b[1] + b[3] <= innerHeight)(box(c)) });"""
BAR = f"""(() => {{ {BOX}
  const bar = document.getElementById('topbar'), app = document.getElementById('app');
  const q = (s) => bar ? bar.querySelector(s) : null;
  const right = q('.tb-right'), mark = q('.tb-brand .mark-ctl');
  return {{ bar: box(bar), mark: box(mark && mark.querySelector('svg')), mark_ctl: mark && ctl(mark),
    name: box(q('.tb-name')), right: box(right), sessions: box(document.querySelector('#sessions .label-sessions')),
    controls: right ? [...right.querySelectorAll('.ctl')].filter((c) => !!box(c)).map(ctl) : [],
    line: [...document.querySelectorAll('#controls .ctl')].filter((c) => !!box(c)).map(ctl),
    marks: box(document.getElementById('marks')), marks_in_bar: !!document.getElementById('marks').closest('#topbar'),
    marks_cut: [...document.querySelectorAll('#marks .mark-part')].some((m) => m.scrollHeight > m.clientHeight + 4)
      || [...document.querySelectorAll('#marks .mark-caller')].some((m) => m.scrollWidth > m.clientWidth),
    term: box(document.getElementById('term')), tabs: box(document.getElementById('tabs')),
    pane: box(document.getElementById('pane')), file: box(document.getElementById('filepane')),
    bar_list: box(document.getElementById('bar')), corner: !!document.getElementById('corner'),
    alone: app.hasAttribute('data-alone'), folded: app.hasAttribute('data-folded'),
    file_only: app.hasAttribute('data-file-only'), width: innerWidth, height: innerHeight,
    frame: document.documentElement.dataset.frame || null,
    fullscreen: document.documentElement.hasAttribute('data-fullscreen') }}; }})()"""
VIEW = "window.__ade.state().view"                                           # the shared view as pushed
GUIDE = "0000000d"                                                           # the guide's row: a checkout with files
OWN = {"frame": "own", "fullscreen": False}                                  # the shell's own frame, not fullscreen


async def with_host(page, kind: str = "all", state: "dict | None" = None) -> None:
    """The stand-in of `kind` before the page's scripts from now on, then a new page life, back once drawn."""
    source = STAND_IN.replace("KIND", json.dumps(kind)).replace("STATE", json.dumps(state or OWN))  # this kind
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": source})  # every new document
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


async def bar(page) -> dict:
    """The bar, its brand, its group, the pane's line and the boxes around them, as drawn now."""
    return await page.eval(BAR)                                              # plain values


async def host(page) -> dict:
    """What the stand-in recorded: its calls, its `look` values, the toggles and the errors."""
    return await page.eval("(h => ({calls: h.calls, looks: h.looks, toggles: h.toggles, errors: h.errors}))"
                           "(window.__host)")                                # plain values


async def manager(page) -> dict:
    """The manager: both wings shown, no panel, no file, the guide selected and attached; the bar then."""
    await command(page, "wing", {"wing": "bar", "shown": True})              # the list
    await command(page, "wing", {"wing": "menu", "shown": True})             # the key menu
    await until(page, f"{VIEW}.wings.length === 2 && {VIEW}.file === null && "
                      "!document.getElementById('app').hasAttribute('data-alone')")
    return await settled(page, "!b.alone && !b.folded && !b.file_only")      # drawn


async def folded(page) -> dict:
    """Folded: no wing, the help panel open over the guide (the manager kept, the narrow margin); the bar then."""
    await command(page, "wing", {"wing": "bar", "shown": False})             # no list
    await command(page, "wing", {"wing": "menu", "shown": False})            # no key menu's wing
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # a panel
    return await settled(page, "b.folded && !b.alone")                       # drawn


async def alone(page) -> dict:
    """The session alone: no wing, no panel, no file, the guide selected; the bar then."""
    await command(page, "wing", {"wing": "bar", "shown": False})             # no list
    await command(page, "wing", {"wing": "menu", "shown": False})            # no key menu's wing
    return await settled(page, "b.alone")                                    # drawn


async def file_only(page) -> dict:
    """The file alone: the list shown, README.md open in the centre's place; the bar then."""
    await command(page, "wing", {"wing": "bar", "shown": True})              # the list
    await command(page, "open-file", {"path": "README.md"})                  # a file
    if await page.eval(f"{VIEW}.centre !== false"):                          # beside the session
        await command(page, "centre", {})                                    # in the centre's place
    return await settled(page, "b.file_only")                                # drawn


async def leave(person) -> None:
    """Back from a layout: any panel closed by its Esc, the file closed."""
    page = person.page                                                       # the page
    if await page.eval("!document.getElementById('panel').hidden"):          # a panel is open
        await person.key("Escape")                                           # its Esc
    await until(page, "document.getElementById('panel').hidden")             # closed
    if await page.eval(f"{VIEW}.file !== null"):                             # a file is open
        await command(page, "close-file")                                    # closed
    await until(page, f"{VIEW}.file === null")                               # as pushed


async def settled(page, condition: str) -> dict:
    """Wait until the bar's reading satisfies `condition` (on `b`), two frames later read again; that reading."""
    await until(page, f"(b => {condition})({BAR})")                          # the layout drawn
    await page.eval("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(1))))")
    return await bar(page)                                                   # read after the frames


def meets(a: "list[float] | None", b: "list[float] | None") -> bool:
    """Whether the boxes `a` and `b` (left, top, width, height) share any area; a missing box meets nothing."""
    if not a or not b:                                                       # nothing drawn
        return False                                                         # meets nothing
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]
