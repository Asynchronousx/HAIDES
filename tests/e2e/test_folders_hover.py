"""A folder line under the pointer stands on a session row's band, in headless Chrome at 1440×900 on the fake app,
in the palettes `haides` and `haides-light`. No session is started. The probe is `test_row_hover`'s: one picture of
the page, the pixels 2 px inside the bar's two edges at the line's middle.

1. (C1) Scene `folders_offer`, the line open: the second folder line under the pointer has the ground, the shadow and
   the clip a session row has under the pointer (`--row-hover`, a band from edge to edge of the bar), its words and
   icon take the pointer's colour, the hand is shown; the keys' highlight with the pointer on it stays the highlight's look.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folders_hover.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command; a pause
from tests.e2e.test_folders_steady import OPEN                               # the offer drawn
from tests.e2e.test_row_hover import LOOK, SPOT, channels, pixels            # the row's look; the probe
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "#sessions .row:not(.selected)"                                        # a session row, not selected
SECOND = "#sessions .filter-folder + .filter-folder"                         # the offer's second line
EXTRA = """(sel => { const e = document.querySelector(sel), c = getComputedStyle(e), i = e.querySelector('.icon');
  const probe = (v) => { const p = document.createElement('i'); p.style.color = v; document.body.append(p);
    const got = getComputedStyle(p).color; p.remove(); return got; };
  return {cursor: c.cursor, color: c.color, icon: i ? [getComputedStyle(i).color, i.getBoundingClientRect().width,
    i.getBoundingClientRect().height] : null, dim: probe('var(--dim)'), touch: probe('var(--touch)'), accent: probe('var(--accent)'),
    text: probe('var(--text)'), raised: probe('var(--raised)')}; })"""                                       # the hand, the colours, the icon's size


async def under(page, sel: str) -> dict:
    """`sel` at rest, then under the pointer: its look, the probe's pixels, the hand and colours."""
    spot = await page.eval(f"{SPOT}({json.dumps(sel)})")                     # where it is
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 600})  # off every list
    rest = await page.eval(f"{LOOK}({json.dumps(sel)})")                     # at rest
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot["at"][0], "y": spot["at"][1]})
    await settle(0.2)                                                        # the hover drawn
    return {"rest": rest, "on": await page.eval(f"{LOOK}({json.dumps(sel)})"),
            "px": await pixels(page, spot["points"][:2]), **await page.eval(f"{EXTRA}({json.dumps(sel)})")}


async def lines(person, _app) -> dict:
    """C1: a session row, then the second folder line, under the pointer in both palettes; the highlight with it."""
    page, out = person.page, {}                                              # the page; per palette
    await unfolded(person)                                                   # the manager
    await person.key("/"); await until(page, OPEN, 5.0); await settle(0.4)   # the offer
    for name in ("haides", "haides-light"):                                  # the two of the brief
        assert (await command(page, "palette", {"name": name}))["ok"]; await settle(0.6)
        out[name] = {"row": await under(page, ROW), "line": await under(page, SECOND)}
    await person.key("ArrowDown"); await settle(0.2); await person.key("ArrowDown"); await settle(0.2)  # the second lit
    out["chosen"] = await under(page, SECOND)                                # the pointer on the highlighted line
    return out


def test_a_folder_line_under_the_pointer_stands_on_a_rows_band(tmp_path, request):
    """Every value read once, then judged."""
    out = run_pair(tmp_path, request, ("folders_offer",), lines)             # one run
    print(f"seen: {json.dumps(out, ensure_ascii=False)}")                    # every value, before any is judged
    for name in ("haides", "haides-light"):                                  # each palette
        row, line = out[name]["row"], out[name]["line"]                      # under the pointer
        # Catches (C1): no ground under the pointer, a ground of its own, a box instead of the bar's band.
        assert line["on"]["ground"] == row["on"]["ground"] != line["rest"]["ground"], name
        assert (line["on"]["shadow"], line["on"]["clip"]) == (row["on"]["shadow"], row["on"]["clip"]), name
        band = channels(row["on"]["ground"])                                 # the row's band
        assert all(max(abs(a - b) for a, b in zip(px, band)) <= 2 for px in line["px"]), name  # edge to edge
        # Catches: words or icon that stay as they are under the pointer, one without the other, no hand.
        assert line["color"] == line["icon"][0] == line["touch"] and line["cursor"] == "pointer", name
        assert line["touch"] not in line["rest"]["words"], name
    # Catches: the band drawn over the keys' highlight.
    assert out["chosen"]["on"]["ground"] == out["chosen"]["raised"]           # chosen as in every list
