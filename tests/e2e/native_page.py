"""What the checks of the bar's two lists share, the browser scrolling them:
a list read as the person sees it, a turn of the browser's own wheel (`Input.dispatchMouseEvent`,
`mouseWheel`) followed in the page until the place is the same over two frames (never after a fixed sleep), and a row's
place against the rows' room (the list's box less the line of `… n more` while it is shown over the last line).
"""
from __future__ import annotations

import json                                                                  # values written into page scripts

SESSIONS, FILES = "#sessions .rows", "#files .tree"                          # the bar's two lists' regions
READ = """((sel) => { const el = document.querySelector(sel), body = el.querySelector(':scope > .list-body');
  const more = el.querySelector(':scope > .list-more'), b = body.getBoundingClientRect(), rows = [...body.children];
  const r1 = (v) => Math.round(v * 10) / 10, q = rows.map((r) => r.getBoundingClientRect());
  const shown = !more.hidden && getComputedStyle(more).display !== 'none', edge = shown ? more.getBoundingClientRect().top : b.bottom;
  const last = q.length ? q[q.length - 1] : b;
  return { top: r1(body.scrollTop), h: r1(b.height), rows: rows.length, hint: shown ? more.textContent : null,
    below: q.filter((r) => r.bottom > edge + 0.5).length, cut: q.filter((r) => r.bottom > b.bottom + 1).length,
    gap: r1(b.bottom - last.bottom), over: el.classList.contains('list-overflow'), edge: r1(edge),
    first: q.findIndex((r) => r.bottom > b.top + 0.5),
    whole: rows.filter((r, i) => q[i].top >= b.top - 0.5 && q[i].bottom <= edge + 0.5).map((r) => r.dataset.key || r.dataset.path || r.textContent),
    boxes: q.map((r) => [r.left, r.top, r.width, r.height].map(r1)) }; })"""   # what the person sees of one list
STABLE = """((sel) => new Promise((done) => { const body = document.querySelector(sel + ' > .list-body');
  const seen = [body.scrollTop]; let n = 0; setTimeout(() => done(body.scrollTop), 5000);
  const tick = () => { seen.push(body.scrollTop); n += 1; const k = seen.length;
    if ((k > 3 && seen[k - 1] === seen[k - 2] && seen[k - 2] === seen[k - 3]) || n > 240) return done(seen[k - 1]);
    requestAnimationFrame(tick); };
  requestAnimationFrame(tick); }))"""                                        # the place, once the same over two frames
CENTRE = ("((sel) => { const r = document.querySelector(sel + ' > .list-body').getBoundingClientRect();"
          " return [r.left + r.width / 2, r.top + r.height / 2]; })")        # where the wheel turns
IN_ROOM = """((sel, key) => { const el = document.querySelector(sel), body = el.querySelector(':scope > .list-body');
  const more = el.querySelector(':scope > .list-more'), b = body.getBoundingClientRect();
  const row = [...body.children].find((r) => (r.dataset.key || r.dataset.path) === key);
  if (!row) return 'gone'; const r = row.getBoundingClientRect();
  const edge = !more.hidden ? more.getBoundingClientRect().top : b.bottom;
  if (r.top >= b.top - 0.5 && r.bottom <= edge + 0.5) return 'in';
  return r.top < b.top - 0.5 ? 'up' : 'down'; })"""                          # a row against the rows' room
NOT_ABOVE = ("((r) => { const b = r.closest('.list-body').getBoundingClientRect(); "
             "return r.getBoundingClientRect().bottom > b.top + 0.5; })")    # not scrolled out above the list's top


async def read(page, sel: str) -> dict:
    """One list as drawn now, once its place is the same over two frames."""
    await page.eval(f"{STABLE}({json.dumps(sel)})")                          # settled in the page
    return await page.eval(f"{READ}({json.dumps(sel)})")                     # what the person sees


async def turn(page, sel: str, delta: float) -> dict:
    """One turn of the browser's own wheel over the list's middle; the list once settled."""
    x, y = await page.eval(f"{CENTRE}({json.dumps(sel)})")                   # over the rows
    await page.wheel(x, y, delta)                                            # as a mouse sends it
    return await read(page, sel)                                             # settled


async def bring(page, sel: str, key: str, turns: int = 40) -> None:
    """Turn the list by the wheel until the row `key` is wholly in the rows' room; an assertion error when it never
    comes into view (a list that does not scroll, a row that is not listed)."""
    for _ in range(turns):                                                   # bounded
        where = await page.eval(f"{IN_ROOM}({json.dumps(sel)}, {json.dumps(key)})")  # in, above, below, gone
        if where == "in":                                                    # clickable where the person sees it
            return                                                           # as it is
        assert where != "gone", f"{key} is not listed in {sel}"              # nothing to bring
        await turn(page, sel, -60 if where == "up" else 60)                  # toward it, by less than a row
    raise AssertionError(f"{key} never came into view in {sel}")             # the list did not move
