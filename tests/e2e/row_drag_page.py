"""What the checks of a session row moved by hand share (`test_row_drag*.py`): a hand that presses, moves and lets go
with real pointer events of the browser, the list as the person sees it (each row where it is drawn, its place, its
mark), the order as pushed, and every command the page sends."""
from __future__ import annotations

import asyncio                                                               # the pace of a hand
import json                                                                  # values written into page scripts

from tests.e2e.test_window import until                                      # a page condition

KEYS = "window.__ade.state().rows.map((r) => r.key)"                         # the order, as pushed
PINNED = "window.__ade.state().rows.filter((r) => r.pinned).map((r) => r.key)"  # the pinned ones, as pushed
SENT = """(() => { if (window.__sent) return true; window.__sent = []; const real = window.fetch; window.fetch =
  (...a) => { if (String(a[0]).endsWith('command')) window.__sent.push(JSON.parse(a[1].body)); return real(...a); };
  return true; })()"""                                                       # every command the page sends, kept
SEEN = """(() => { const rows = [...document.querySelectorAll('#sessions .row[data-key]')]
    .filter((r) => r.dataset.key !== 'agents');
  const at = (e) => (b => [b.left, b.top, b.width, b.height].map((v) => Math.round(v * 100) / 100))(e.getBoundingClientRect());
  const shown = (e) => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility === 'visible';
  const top = (a, b) => at(a)[1] - at(b)[1];
  return {order: rows.map((r) => [r.dataset.key, at(r)]).sort((a, b) => a[1][1] - b[1][1]).map((r) => r[0]),
    boxes: Object.fromEntries(rows.map((r) => [r.dataset.key, at(r)])),
    places: [...rows].sort(top).map((r) => Number(r.getAttribute('aria-posinset'))),
    numbers: [...document.querySelectorAll('#sessions .list-body *')].map((e) => e.textContent.trim())
      .filter((t) => /^\\d+\\.$/.test(t)),
    pinned: rows.filter((r) => shown(r.querySelector('.pin-mark'))).map((r) => r.dataset.key),
    held: rows.filter((r) => r.classList.contains('held')).map((r) => r.dataset.key),
    ordering: document.getElementById('sessions').classList.contains('ordering'),
    hand: document.documentElement.classList.contains('row-held'),
    scroll: document.querySelector('#sessions .list-body').scrollTop}; })()"""  # the list as drawn, from the top
REST = "!document.querySelector('#sessions.ordering, html.row-held, #sessions .held')"  # nothing held
STILL = """!document.getAnimations().some((a) => a.playState === 'running' && !(a instanceof CSSTransition)
  && !(a instanceof CSSAnimation) && a.effect.target && a.effect.target.closest('#sessions .list-body'))"""  # none glides
MIDDLE = """(k => { const r = document.querySelector(`#sessions .row[data-key="${k}"]`);
  const b = r.getBoundingClientRect(); return [b.left + b.width * 0.4, b.top + b.height / 2, b.height]; })(%s)"""


async def seen(page) -> dict:
    """The list as the person sees it: `order` by where each row is drawn, `boxes`, `places` (as a reader is told
    them, from the top), `numbers` (any text of the list that is a row's number: none), `pinned` (rows with the mark),
    `held`, `ordering`, `hand`, `scroll`."""
    return await page.eval(SEEN)                                             # read in one step


async def middle(page, key: str) -> "tuple[float, float, float]":
    """A point on the row's name, and the row's height."""
    return tuple(await page.eval(MIDDLE % json.dumps(key)))                  # where it is drawn now


async def sent(page, name: "str | None" = None) -> list:
    """The commands the page sent since `watch`, in order (those named `name` when given). Without a name, all but the
    question that the row of signs asks by itself after a start: on a slow machine it comes in the middle of a test."""
    every = await page.eval("window.__sent")                                 # as sent
    return [c for c in every if (c["name"] == name if name else c["name"] != "accounts")]  # one kind, or all others


async def watch(page) -> None:
    """Keep every command the page sends from now on."""
    await page.eval(SENT)                                                    # once per page
    await page.eval("(window.__sent.length = 0, true)")                      # from here


class Hand:
    """The person's hand on the mouse: one pointer, real events, a pace a hand has."""

    def __init__(self, page):
        self.page, self.x, self.y, self.down = page, 0.0, 0.0, False         # where it is; the button

    async def _event(self, kind: str, **more) -> None:
        """One event of the browser's own at the hand's place."""
        await self.page.send("Input.dispatchMouseEvent", {
            "type": kind, "x": self.x, "y": self.y, "buttons": int(self.down), **more})  # the button as it is

    async def move(self, x: float, y: float, steps: int = 8, pause: float = 0.012) -> None:
        """Go to (x, y) in `steps` equal parts."""
        from_x, from_y = self.x, self.y                                      # where it starts
        for i in range(1, steps + 1):                                        # each part
            self.x = from_x + (x - from_x) * i / steps                       # across
            self.y = from_y + (y - from_y) * i / steps                       # down
            await self._event("mouseMoved", button="left" if self.down else "none")  # the button named while down
            await asyncio.sleep(pause)                                       # a hand's pace

    async def take(self, key: str) -> "tuple[float, float, float]":
        """Go onto the row `key` and press; the point pressed and the row's height."""
        x, y, tall = await middle(self.page, key)                            # its name
        await self.move(x, y, 2)                                             # over it
        await self.press()                                                   # and down
        return x, y, tall                                                    # for the moves that follow

    async def press(self, count: int = 1) -> None:
        """The main button goes down here."""
        self.down = True                                                     # from now on
        await self._event("mousePressed", button="left", clickCount=count)   # pressed

    async def let_go(self, count: int = 1) -> None:
        """The main button goes up here."""
        self.down = False                                                    # from now on
        await self._event("mouseReleased", button="left", clickCount=count)  # released

    async def drag(self, key: str, rows: float, steps: int = 10) -> None:
        """Take the row `key` and carry it `rows` rows down (up when negative); still held."""
        x, y, tall = await self.take(key)                                    # pressed on its name
        await self.move(x, y + rows * tall, steps)                           # carried


async def at_rest(page) -> None:
    """Wait until nothing is held and nothing slides."""
    await until(page, f"{REST} && {STILL}")                                  # the real order is drawn, each row in its place
