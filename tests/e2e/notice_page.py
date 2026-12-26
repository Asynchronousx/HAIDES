"""What the notice's browser checks share (`test_notice_page`, `test_notice_life`): the fake app with the scene
`notice_stack` in headless Chrome at 1440x900; the stand-in of `test_notify_page` installed before the page's scripts
(no desktop notification is ever made; the page is in front, hidden or behind as a check sets it; every command sent is
recorded with its arguments); the manager unfolded and the calm row attached by its key; the notice's lines as drawn.

Time is real: the page's own timer runs on the browser's clock. A watcher in the page stamps, at every animation
frame, each line drawn and gone (`performance.now()`), and a listener in the page stamps the pointer leaving a line,
so that a duration is read from the page's stamps, never from the test's clock, and bounded with a margin.
"""
from __future__ import annotations

import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

from tests.e2e.pair_rig import unfolded                                      # the manager, at 1440x900
from tests.e2e.pane_page import command                                      # a command as the page sends it
from tests.e2e.test_notify_page import install, restart                      # the stand-in; a row moved on
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.notice_stack import CALM                             # the row attached first

SCENE = ("notice_stack",)                                                    # the fake app's scene
LINES = """[...document.querySelectorAll('#notice .notice-line')].map((l) => { l.getAnimations().forEach((a) => a.finish());
  const r = l.getBoundingClientRect();  // where it stands, its way in (js/message_moves) over
  const [dot, name, words] = l.children; return {key: l.dataset.key, dot_cls: dot && dot.className,
  dot: dot && dot.textContent, name: name && name.textContent, words: words && words.textContent,
  words_cls: words && words.className, n: l.children.length, box: [r.left, r.top, r.width, r.height],
  cut: !!name && name.scrollWidth > name.clientWidth}; })"""                 # `cut`: the name ends in `…`
WATCH = """(() => { if (window.__frames) return 1; window.__frames = []; window.__left = [];
  const ids = new WeakMap(); let next = 0, last = null;
  const tick = () => { const now = [...document.querySelectorAll('#notice .notice-line')].map((l) => {
      if (!ids.has(l)) { ids.set(l, ++next); l.addEventListener('pointerleave', () => window.__left.push(
        [performance.now(), ids.get(l)])); } return [ids.get(l), l.dataset.key]; });
    const text = JSON.stringify(now); if (text !== last) { window.__frames.push([performance.now(), now]); last = text; }
    requestAnimationFrame(tick); };
  tick(); return 1; })()"""                                                  # each line's number, key; its leave
EVENT = """((key, kind, before) => window.__ade.state().events.find((e) => e.key === key && e.kind === kind
  && !before.includes(e.number)) || null)"""                                 # a new event of the row, of its kind
NUMBERS = "window.__ade.state().events.map((e) => e.number)"                 # the events the state carries now
ROW = """(key => { const r = document.querySelector(`#sessions .row[data-key="${key}"]`); if (!r) return null;
  const d = r.querySelector('.dot'); const b = r.getBoundingClientRect();
  return {name: r.querySelector('.name').textContent, dot_cls: d.className, dot: d.textContent,
          centre: [b.left + b.width / 2, b.top + b.height / 2]}; })"""   # a row of the list as drawn
SELECTED = "window.__ade.state().view.selected"                              # the pane's session
# The open panel's name (`#pane`'s `data-panel`), or None with no panel open.
PANEL = "(p => p.hidden ? null : document.getElementById('pane').dataset.panel || null)(document.getElementById('panel'))"
FOCUS = "(a => a ? (a.className || a.id || a.tagName) : null)(document.activeElement)"  # where the keys go
BOXES = """(() => { const b = (s) => { const e = document.querySelector(s); if (!e || e.closest('[hidden]')) return null;
  const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
  const app = document.getElementById('app');
  return {tabs: b('#tabs'), bar: b('#topbar'), mark: b('#topbar .mark-ctl'), help: b('#controls .help-ctl'),
    fold: b('#controls .fold-ctl'), bar_help: b('#topbar .tb-help'), bar_back: b('#topbar .tb-back'), width: window.innerWidth,
    height: window.innerHeight, alone: app.hasAttribute('data-alone'), folded: app.hasAttribute('data-folded')}; })()"""
HIT = """((x, y) => { const e = document.elementFromPoint(x, y); if (!e) return null;
  const c = (s) => !!e.closest(s); return {notice: c('#notice'), help: c('.help-ctl'), fold: c('#controls .fold-ctl'),
  bar_help: c('#topbar .tb-help'), bar_back: c('#topbar .tb-back'), term: c('#term'), pane: c('#pane'),
  tag: e.tagName, id: e.id, cls: typeof e.className === 'string' ? e.className : ''}; })"""  # what a press there hits


async def ready(person) -> None:
    """The stand-in, the page reloaded, the manager unfolded at 1440x900, the calm row attached, the watcher on."""
    await install(person, "granted")                                         # no desktop notification ever made
    await unfolded(person)                                                   # the manager, the focus in the list
    await attach(person.page, CALM)                                          # the calm row in the pane
    await person.page.eval(WATCH)                                            # the frame stamps from now


async def attach(page, key: str) -> None:
    """Select the row `key` as a click does (`select … now`); wait until its terminal is attached and drawn."""
    await command(page, "select", {"session": key, "now": True})             # a click's command
    await until(page, f"(() => {{ const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive "
                      f"&& t.session === {json.dumps(key)} && !t.card; }})()")  # attached, the loader gone
    await until(page, "getComputedStyle(document.getElementById('term')).display !== 'none' "
                      "&& window.__ade.size().cols > 0")                     # the widget drawn and sized
    await asyncio.sleep(0.5)                                                 # the size told to the pty settles


async def moved(page, key: str, kind: str) -> dict:
    """Restart the row `key` (the scene moves it on) and wait for its new event of `kind` in the state; the event."""
    before = await page.eval(NUMBERS)                                        # the events already there
    await restart(page, key)                                                 # its next state
    return await until(page, f"{EVENT}({json.dumps(key)}, {json.dumps(kind)}, {json.dumps(before)})")  # as pushed


async def words(page, key: str, text: str) -> None:
    """Restart the row `key` and wait until the state gives it the words `text` (a move that raises no event)."""
    await restart(page, key)                                                 # its next state
    await until(page, f"window.__ade.state().rows.some((r) => r.key === {json.dumps(key)} && r.words === "
                      f"{json.dumps(text)})")                                # as pushed


async def lines(page) -> list:
    """The notice's lines as drawn now, from the top: key, dot, name, words and box."""
    return await page.eval(LINES)                                            # plain values


async def lines_until(page, keys: "list[str]", timeout: float = 10.0) -> list:
    """Wait until the drawn lines' keys are exactly `keys`, from the top; the lines then."""
    want = json.dumps(json.dumps(keys, separators=(",", ":")))              # as the page's JSON.stringify writes it
    return await until(page, f"(l => JSON.stringify(l.map((x) => x.key)) === {want} && "
                             f"(l.length ? l : 'none'))({LINES})", timeout)  # 'none' for no line at all


async def row(page, key: str) -> dict:
    """The row `key` of the session list as drawn: its name, its dot and its middle."""
    return await page.eval(f"{ROW}({json.dumps(key)})")                      # plain values


async def frames(page) -> list:
    """Every change of the drawn lines, stamped: `[t, [[number, key], …]]`, from the watcher's start."""
    return await page.eval("window.__frames")                                # as recorded in the page


def life(stamps: list, key: str) -> "list[tuple[float, float | None]]":
    """For each line of `key` the watcher saw (a replaced line is a new one): the frame it was first drawn and the
    first frame without it (None while it is still drawn)."""
    seen: dict = {}                                                          # line number → [drawn, gone]
    for t, now in stamps:                                                    # each change, in order
        drawn = {n for n, k in now if k == key}                              # the lines of `key` in this frame
        for n in drawn:                                                      # each one drawn
            seen.setdefault(n, [t, None])                                    # its first frame
        for n, span in seen.items():                                         # each one seen before
            if n not in drawn and span[1] is None:                           # gone in this frame
                span[1] = t                                                  # its first frame without it
    return [tuple(span) for _n, span in sorted(seen.items())]                # in the order they came


async def boxes(page) -> dict:
    """The line over the session, the corner and the controls as laid out, the window's size, the layout."""
    return await page.eval(BOXES)                                            # plain values


async def hit(page, x: float, y: float) -> dict:
    """What `elementFromPoint` finds at (x, y): in the notice, a control, the terminal or the pane."""
    return await page.eval(f"{HIT}({x}, {y})")                               # plain values


def middle(box: "list[float]") -> "tuple[float, float]":
    """The middle of a box `[left, top, width, height]`."""
    return box[0] + box[2] / 2, box[1] + box[3] / 2                          # x, y


async def selected(page, key: str) -> str:
    """Wait until the pane's session is `key`; it."""
    return await until(page, f"({SELECTED} === {json.dumps(key)}) && {SELECTED}")  # as pushed
