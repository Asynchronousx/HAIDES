"""The bar's headings are one kind of word (the person: «They need to be equal otherwise the design is literally
broken»): SESSIONS and FILES, in headless Chrome on the fake app with thirty sessions of five CLIs, two that need the person
(scene `five_accounts`).

1. Same size, weight, colour, letter gap and left edge (on the rows' numbers), at 160, 240, 280 and 340 px, at 100 % and
   at 140 %.
2. The word is whole at each of them (but SESSIONS at 160 px, narrower than a drag allows, where its controls stay), with
   its 0.14 em gap at 280 px and wider, and at 240 px at 140 %; the arrow stays inside the head.
3. When even that has no room, as at 240 px at 100 % beside the three dots, the gap goes for every heading at once, never
   for one.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_heads_equal.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIX, GUIDE = ("whole", "tests.fakes.clis.five_accounts"), "0000000d"          # the scenes; a session with files
WIDTHS, ZOOMS = (160, 240, 280, 340), (100, 140)
HEADS = """(() => { const text = (e) => { const r = document.createRange(); r.selectNodeContents(e);
    return r.getBoundingClientRect(); };
  const one = (e) => { const c = getComputedStyle(e); return {text: e.textContent, size: c.fontSize, weight: c.fontWeight,
    colour: c.color, gap: c.letterSpacing, left: Math.round(text(e).left * 10) / 10, edge: Math.round(e.getBoundingClientRect().left * 10) / 10,
    whole: e.scrollWidth <= e.clientWidth}; };
  const head = document.querySelector('#sessions .section-head'), box = head.getBoundingClientRect();
  const last = [...head.querySelectorAll('.ctl')].filter((e) => e.getClientRects().length).at(-1).getBoundingClientRect();
  return {sessions: one(document.querySelector('.label-sessions')), files: one(document.querySelector('.label-files')),
    sign: Math.round(document.querySelector('#sessions .row .cli-sign').getBoundingClientRect().left * 10) / 10,
    tight: document.getElementById('bar').classList.contains('tight'), inside: last.right <= box.right + 0.5,
    lens: document.querySelector('.filter-ctl').getClientRects().length > 0,
    need: document.querySelector('.need-n').textContent}; })()"""            # both headings, a row's sign, the head's end


async def wide(page, width: int, zoom: int) -> None:
    """The bar at a kept width, the page at a zoom."""
    assert (await command(page, "widths", {"bar": width}))["ok"]
    assert (await command(page, "zoom", {"percent": zoom}))["ok"]
    await until(page, f"window.__ade.state().settings.values.zoom === {zoom}", 5.0); await settle(0.5)


async def checks(person, _app) -> dict:
    """Every width at every zoom; then the narrowest at the largest zoom."""
    page, seen = person.page, {}
    await page.viewport(1440, 900); await unfolded(person, GUIDE)                 # a session, for FILES
    await until(page, "document.querySelector('.label-files').getClientRects().length > 0", 10.0); await settle(0.6)
    for zoom in ZOOMS:
        for width in WIDTHS:
            await wide(page, width, zoom); seen[f"{zoom} {width}"] = await page.eval(HEADS)
            await person.shot(f"heads-{zoom}-{width}")
    return seen


def test_the_headings_are_equal_at_every_width_and_zoom(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SIX, checks)
    print(json.dumps(seen, ensure_ascii=False))
    assert len(seen) == 8
    for case, one in seen.items():
        zoom, width = case.split(); a, b = one["sessions"], one["files"]
        same = ("size", "weight", "gap", "left", "colour")
        # Catches: one heading that loses its gap or its weight alone when its line is short, as SESSIONS did at 240 px.
        assert [a[value] for value in same] == [b[value] for value in same], (case, a, b)
        assert a["edge"] == b["edge"] == one["sign"], case                   # on the rows' signs: the word, or its box
        gap = "normal" if one["tight"] else f"{14 * int(zoom) / 100 * 0.14:g}px"  # 0.14em of its own size: 14, the labels' (the body, 13, plus one)
        assert (a["gap"], b["whole"]) == (gap, True) and (a["whole"] or width == "160"), (case, a)
        assert not one["tight"] or width in ("160", "240"), case             # Catches: a gap given away before the rest
        assert one["inside"] and one["lens"] and one["need"].startswith("2"), case
