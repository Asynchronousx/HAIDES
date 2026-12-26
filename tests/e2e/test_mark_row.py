"""H3 (task p9c2e1, corrections C-1 and C-2): the top-right row as one group, bigger (the person, 9 December: «the icon on
top right are too small: enlarge, help and most importantly the H logo is too small; the help and the enlarge are
within each other while the H is distant»; awake: «Let's put the H where it belongs»; «make the logo big enough to
always be there and visible»), in headless Chrome on the fake app with the scene `whole`. No session is started.

In the line over the session (`#controls`, the manager) the row is help, then the fold (enlarge); with the session
alone, in the window's top bar's right group (at rest: no pointer move first), help, then the way back. The HAIDES
mark has left both rows for the top bar's left end (`test_topbar.py` checks it there). 8 px (±1) between the
controls' boxes (`getBoundingClientRect`); help and the fold draw their icons at 16 px; in the line each box is
centred on the tab row's height (±1) and ends inside the line; every box is inside the window, and at its middle the
topmost thing is the control itself (nothing covers it). Checked at 1920×1154 and 1440×900, and at 680×800, the
narrowest window a check uses (the shell sets no minimum size; below 700 px the bar starts hidden).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_mark_row.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.lead_page import allows                                       # the leading sign, off until allowed
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.peek_page import attach_guide                                 # the guide attached
from tests.e2e.sign_sizes import BAR, LEAD_BOX, WIDE                         # how large a sign is, by its place; the lead's box
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ALONE = "document.getElementById('app').hasAttribute('data-alone')"           # the session alone
MANAGER = "!document.getElementById('app').hasAttribute('data-alone')"        # the manager (the bar may be narrow-hidden)
ROW = """((sel, line) => { const row = document.querySelector(sel), r2 = (v) => Math.round(v * 100) / 100;
  const tabs = document.getElementById('tabs').getBoundingClientRect(), mid = tabs.top + (tabs.height - 1) / 2;
  return [...row.querySelectorAll(':scope > .ctl:not([hidden])')].map((c) => {
    const b = c.getBoundingClientRect(), d = c.querySelector('svg'), s = d.getBoundingClientRect();
    const top = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
    return {name: c.getAttribute('aria-label'), left: r2(b.left), right: r2(b.right), box: [r2(b.width), r2(b.height)],
      drawing: [r2(s.width), r2(s.height)], centred: line ? Math.abs(b.top + b.height / 2 - mid) <= 1 : null,
      inLine: line ? b.right <= tabs.right + 0.5 : null, inWindow: b.left >= 0 && b.right <= innerWidth && b.top >= 0,
      topmost: !!top && c.contains(top)}; }); })"""                       # each control of the row, as drawn
LINE = ["Let this session lead the others", "Help: what each part does", "Session alone"]  # the mark: the top bar
ALONE_ROW = ["Help: what each part does", "Back", "Settings", "CLIs and accounts (c)"]     # the top bar, the session alone


async def both(person, size: "tuple[int, int]") -> dict:
    """At `size`: the line (the manager), then the top bar's group (the session alone, at rest)."""
    page, seen = person.page, {}                                             # the page; per place
    await page.viewport(*size); await asyncio.sleep(0.6)                     # the window
    await person.key("q", CTRL); await until(page, MANAGER, 5.0); await asyncio.sleep(0.6)  # the manager
    seen["line"] = await page.eval(f"{ROW}('#controls', true)")              # the line's row
    await person.shot(f"mark-row-line-{size[0]}")
    assert (await command(page, "fold", {}))["ok"]                           # the session alone again
    await until(page, ALONE, 5.0); await asyncio.sleep(0.4)                  # no pointer move: at rest
    seen["alone"] = await page.eval(f"{ROW}('#topbar .tb-right', false)")    # the top bar's group
    await person.shot(f"mark-row-alone-{size[0]}")
    return seen                                                              # for the assertions


async def three_sizes(person, _app) -> dict:
    """The guide attached (the session alone), then each size."""
    await person.page.viewport(1920, 1154)                                   # the person's window
    await allows(person.page)                                                # the line with all it can hold
    await attach_guide(person.page); await until(person.page, ALONE, 10.0)   # every wing hidden
    return {str(w): await both(person, (w, h)) for w, h in ((1920, 1154), (1440, 900), (680, 800))}


def judge(row: list, names: list, size: str, place: str) -> None:
    """The order, the gaps, the sizes, the place in the line, nothing over a control."""
    where = f"{size} {place}"                                                # for the messages
    # Catches: the mark back in a row (it has one place, the top bar's left end), or another control in the row.
    assert [c["name"] for c in row] == names, (where, row)
    gaps = [round(b["left"] - a["right"], 2) for a, b in zip(row, row[1:])]  # between the boxes
    # Catches: help and the fold touching or standing apart (the person's 26 vs 35 px), or uneven gaps.
    assert all(abs(g - 8) <= 1 for g in gaps), (where, gaps)
    # Catches: a box grown, or help or the fold drawn larger than every other control's.
    # The leading session's sign alone is wider than high (20 by 12 at a 12 px sign), in a 24 px box as the others.
    wide = [WIDE if c["name"].startswith("Let this session lead") else 0 for c in row]  # its width, by its words
    assert all(c["box"] == [LEAD_BOX if w else 24, 24] and c["drawing"] == [w or BAR, BAR] for c, w in zip(row, wide)), (where, row)
    # Catches: a control off the tab row's middle, clipped by the line or the window, or covered (C-2).
    assert all(c["inWindow"] and c["topmost"] and c["centred"] is not False and c["inLine"] is not False
               for c in row), (where, row)


def test_the_line_and_the_alone_group_hold_their_controls_at_16_px(tmp_path, request):
    """H3: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), three_sizes)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for size, places in seen.items():                                        # 1920, 1440, 680
        judge(places["line"], LINE, size, "line")                            # the line over the session
        judge(places["alone"], ALONE_ROW, size, "alone")                     # the top bar, the session alone
