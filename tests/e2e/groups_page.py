"""What the checks of the groups in the session list share (`test_groups_*.py`): the list as the person reads it, line
by line, groups and rows made and put as a caller of the app would, and points on a line to press."""
from __future__ import annotations

import json                                                                  # values written into page scripts

from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_window import until                                      # a page condition

SCENES = ("whole", "tests.fakes.clis.five_accounts")                         # sessions of five CLIs on six accounts
LIST = """((many) => [...document.querySelectorAll('#sessions .list-body > *')].filter((e) => e.getClientRects().length).map((e) => {
  const has = (s) => e.querySelector(s), text = (s) => (has(s) && getComputedStyle(has(s)).display !== 'none'
    && getComputedStyle(has(s)).visibility !== 'hidden' ? has(s).textContent : '');
  if (e.matches('.group-end')) return 'end';
  if (e.matches('.group-line')) return ['line', text('.group-name'), many(e, text('.group-count')), text('.group-need'),
    e.classList.contains('plain') ? 'word' : e.classList.contains('folded') ? 'folded' : 'open'];
  return [e.classList.contains('in-group') ? 'in' : 'row', Number(e.getAttribute('aria-posinset')), e.dataset.key]; }))((e, shown) => {
  const n = Number((e.ariaLabel || '').match(/, (\\d+) session/)?.[1] ?? 0), said = `${n} session${n === 1 ? '' : 's'}`;
  return shown === (e.classList.contains('folded') ? said : '') ? n : `drawn: «${shown}»`; })"""
AT = """(([k, s]) => { const e = document.querySelector(`#sessions [data-key="${k}"]`), on = s ? e.querySelector(s) : e;
  const b = on.getBoundingClientRect(); return [b.left + Math.min(20, b.width / 2), b.top + b.height / 2]; })(%s)"""
TOLD = "document.getElementById('told').textContent"  # heard last


async def drawn(page) -> list:
    """The list from the top: `["row", place, key]`, `["in", place, key]`, `["line", name, count, need, look]`, `"end"`;
    a place is the row's among those drawn, as a reader is told it; the count as heard, and drawn, with its word, on a
    folded line alone (another drawing is told in its place); 0: a plain word, which has none."""
    return await page.eval(LIST)                                             # in one step


async def keys(page) -> "list[str]":
    """The rows drawn, by their keys."""
    return [one[2] for one in await drawn(page) if one[0] in ("row", "in")]  # loose or in a group


async def pushed(page) -> "list[str]":
    """The order as pushed, drawn or not."""
    return await page.eval("window.__ade.state().rows.map((r) => r.key)")    # every one


async def group(page, first: str, *more: str, name: "str | None" = None, **fields) -> str:
    """A group of these sessions, in this order, as a caller makes it; its id, once its line is drawn."""
    args = {"session": first, **({"name": name} if name else {})}            # a group of the first alone
    answer = await command(page, "group", args)                              # where it stood
    assert answer["ok"], answer                                              # made
    id, last = answer["result"]["group"], first                              # its id; the one to stand under
    for key in more:                                                         # each other
        assert (await command(page, "move", {"session": key, "after": last}))["ok"]  # right under the one before
        last = key
    if fields:                                                               # folded, pinned
        assert (await command(page, "group-set", {"group": id, **fields}))["ok"]
    await until(page, f"!!document.querySelector('#sessions .group-line[data-key={json.dumps(id)}]')")  # drawn
    await until(page, f"window.__ade.state().rows.filter((r) => (r.in_group || '').split('@')[0] === {json.dumps(id)}).length"
                      f" === {1 + len(more)}")                               # every one in it, as pushed
    return id


async def point(page, key: str, part: str = "") -> "tuple[float, float]":
    """A point on a row or a line, or on a part of it."""
    return tuple(await page.eval(AT % json.dumps([key, part])))              # where it is drawn now


async def press(page, key: str, part: str = "", count: int = 1, button: str = "left") -> None:
    """A real press and release there; `count` 2: the second of a double press."""
    x, y = await point(page, key, part)                                      # as laid out now
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # onto it
    for kind in ("mousePressed", "mouseReleased"):                           # down, up
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": button, "clickCount": count})


async def told(page) -> "str | None":
    """What a screen reader was told last."""
    return await page.eval(TOLD)                                             # the page's one line for it
