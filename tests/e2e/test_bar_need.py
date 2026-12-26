"""A section of the bar keeps its size from one frame to the next when nothing changed. A balance that rounds the two
lengths of a section apart (what stands above its list, the list's
box), with a line half a pixel high above the list, as the Files section's problem line is, and a box taller than its
rows, reads the two one pixel more than the section has, and the section grows by a pixel at every frame. In headless
Chrome on the fake app; no session is started.
"""
import asyncio                                                               # the pauses

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager open

pytestmark = pytest.mark.browser                                             # collected only with --e2e
IDS = ["sessions", "files"]                                                  # the bar's sections, top to bottom
SIZES = f"{IDS!r}.map((id) => document.getElementById(id).getBoundingClientRect().height)"  # each one's height
LIST = ":scope > .rows, :scope > .tree"                                      # a section's list region
# The first section whose list is drawn is made 40 px taller than its rows need (its box then stands taller than its
# rows, as an empty list's does) and gets a line 19.5 px high above that list, as the problem line is. The bar follows
# what is added under it and measures again. The section's id, or null when no list is drawn.
HALF = f"""(() => {{ const el = {IDS!r}.map((id) => document.getElementById(id)).find((s) => {{
    const list = s.querySelector({LIST!r}); return list && list.getClientRects().length > 0; }});
  if (!el) return null;
  el.style.flex = `0 0 ${{Math.round(el.getBoundingClientRect().height) + 40}}px`;
  const line = document.createElement('div');
  line.style.cssText = 'flex: none; height: 19.5px';
  el.querySelector({LIST!r}).before(line);
  return el.id; }})()"""
ROOMY = """(id => {{ const s = document.getElementById(id), b = s.querySelector({LIST!r}).querySelector(':scope > .list-body');
  const rows = [...b.children].filter((e) => e.getClientRects().length);
  return Math.round(s.getBoundingClientRect().bottom - rows[rows.length - 1].getBoundingClientRect().bottom); }})(%r)""".format(
    LIST=LIST)                                                               # px under the section's last row


async def checks(person, app) -> dict:
    """The bar at rest; a taller box and a half-pixel line above its list; the sizes then, and sixty frames later."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the drawn window's size, the bar shown
    await asyncio.sleep(1.0)                                                 # the first split, settled
    seen["before"] = await page.eval(SIZES)                                  # each section as balanced
    seen["which"] = await page.eval(HALF)                                    # the taller box, the line
    await asyncio.sleep(0.5)                                                 # measured again, drawn
    seen["lined"] = await page.eval(SIZES)                                   # with the line
    seen["roomy"] = await page.eval(ROOMY % seen["which"]) if seen["which"] else None  # its box under its rows
    await asyncio.sleep(1.0)                                                 # sixty frames with nothing changed
    seen["later"] = await page.eval(SIZES)                                   # must be the same
    return seen                                                              # for the assertions


def test_a_section_over_a_half_pixel_line_keeps_its_size(tmp_path, request):
    """From the measure after the change on, no section moves while nothing changes."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    assert seen["which"], "no list is drawn in this scene's bar: the check needs one"
    at = IDS.index(seen["which"])                                            # the section that was changed
    assert seen["roomy"] > 0, seen                                           # its box does stand taller than its rows
    # Catches: a section growing by a pixel a frame (its two lengths rounded apart read one pixel too many).
    assert seen["later"] == seen["lined"], seen
