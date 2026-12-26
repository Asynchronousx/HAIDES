"""The peeking left bar ends above the bottom line (`js/bar_split`, peek.css), in headless Chrome on the fake app with the
scene `whole`, the guide's session alone in the window.

B1. At 1920×1080 with zoom 140 and a bar of 240 px, at 1280×800 and at 800×600; with the key menu shown and hidden; with
    the folders of Files shut and open, and Files folded: no section passes the end of the bar's own room, which ends its
    margin above the window's bottom line; the sections fill that room.
B2. Scrolled to its end, the last row of Sessions and of Files is whole above that end.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_bottom.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.peek_page import attach_guide, gone, move, peeked, settled    # the guide's session; the peek

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = {"owner": (1920, 1080, 140, 240), "usual": (1280, 800, 100, 336), "small": (800, 600, 100, 336)}  # zoom, bar
ENDS = """(() => { const bar = document.getElementById('bar'), b = bar.getBoundingClientRect(), pad = parseFloat(getComputedStyle(bar).paddingBottom);
  const out = { line: innerHeight, bar: b.bottom, room: b.bottom - pad, pad, sections: {} };
  for (const id of ['sessions', 'files']) { const el = document.getElementById(id), list = el.querySelector(':scope > .rows, :scope > .tree');
    const body = list && list.querySelector(':scope > .list-body'), open = !!body && list.getClientRects().length > 0;
    if (open) body.scrollTop = 1e6;
    const rows = open ? [...body.children].filter((e) => e.getClientRects().length) : [], last = rows.at(-1);
    out.sections[id] = { bottom: el.getBoundingClientRect().bottom, body: open ? body.getBoundingClientRect().bottom : null, n: rows.length,
      last: last ? last.getBoundingClientRect().bottom : null, over: open && body.scrollHeight > body.clientHeight }; }
  return out; })()"""                                                        # each section's end, its last row's scrolled there
FOLDERS = """[...document.querySelectorAll('#files .tree [aria-expanded="false"]')].map((e) => { e.click(); return 1; }).length"""


async def checks(person, _app) -> dict:
    """B1 and B2, each case's ends."""
    page, seen = person.page, {}
    await attach_guide(page)
    for size, (wide, high, zoom, bar) in SIZES.items():
        await page.viewport(wide, high); await command(page, "zoom", {"percent": zoom}); await command(page, "widths", {"bar": bar})
        for menu in ("always", "asked"):
            await command(page, "setting", {"name": "quick_commands", "value": menu}); await settle(0.4)
            for tree in ("folded", "shut", "open"):
                await command(page, "collapse", {"section": "files", "collapsed": tree == "folded"})
                await move(page, wide / 2, high / 2); await settle(0.3); await move(page, 0, high / 2)
                assert await peeked(page, "left"); await settled(page, "left"); await settle(0.4)
                for _ in range(3 if tree == "open" else 0):                  # folders in folders
                    await page.eval(FOLDERS); await settle(0.4)
                seen[f"{size} {menu} {tree}"] = await page.eval(ENDS)
                if (menu, tree) == ("shown", "open"):
                    await person.shot(f"peek-bottom-{size}")
                await move(page, wide / 2, high / 2); await gone(page, "left")
    return seen


def test_no_section_of_the_peeking_bar_passes_the_bottom_line(tmp_path, request):
    """Every value read, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), checks)
    print(json.dumps(seen))
    assert any(one["sections"]["files"]["over"] for one in seen.values())    # the case in hand: a tree longer than its room
    wrong = []
    for case, one in seen.items():
        end = one["room"] + 0.6                                              # where the bar's own room ends
        assert one["bar"] <= one["line"] + 0.1 and one["pad"] > 0, case
        for name, part in one["sections"].items():
            # Catches: a list whose end lies under the window's edge, a last row that no scroll brings up whole.
            if part["bottom"] > end or (part["body"] or 0) > end or (part["last"] or 0) > end:
                wrong.append([case, name, part, one["room"]])
        lowest = one["sections"]["files"]["bottom"]
        if not case.endswith("folded") and one["room"] - lowest > 2:         # Catches: room left unused
            wrong.append([case, "room left", one["room"] - lowest])
    assert wrong == [], json.dumps(wrong)
