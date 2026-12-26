"""Three details of the look, in
headless Chrome on the fake app with the scene `whole` at 1440×900: the palette swatches stay squares in both corner
modes while their chip takes the corner; the strip's shown entry and the marks' boxes take the one corner; a Diff tag
with no counts (`binary`) ends on the counts' right edge, in the index and in its file's head. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_corners_tag.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.mark_page import marked                                        # the mark over a session
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the scene's row with a strip and a diff
COMMAND = ("((name, args) => fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
           "body: JSON.stringify({name, args})}).then((r) => r.json()))")    # one command, as the page sends it
RADIUS = "getComputedStyle(document.documentElement).getPropertyValue('--radius').trim()"
CORNERS = """(() => { const r = (s) => { const e = document.querySelector(s); return e ? getComputedStyle(e).borderTopLeftRadius : null; };
  return {swatch: r('.settings-swatch'), chip: r('.settings-chip'), entry: r('#strip .entry.on'), other: r('#strip .entry:not(.on)'),
          mark: r('#marks .mark-box')}; })()"""                              # each corner as drawn
EDGES = """(() => { const right = (e) => e && Math.round(e.getBoundingClientRect().right * 10) / 10;
  const tagged = (sel) => [...document.querySelectorAll(sel)].find((e) => (e.querySelector('.tag') || {}).textContent === 'binary');
  const counted = (sel) => [...document.querySelectorAll(sel)].find((e) => (e.querySelector('.counts') || {}).textContent);
  const ie = tagged('.diff-entry'), he = tagged('.diff-head'), ic = counted('.diff-entry'), hc = counted('.diff-head');
  return {index: [right(ie && ie.querySelector('.tag')), right(ic && ic.querySelector('.counts'))],
          head: [right(he && he.querySelector('.tag')), right(hc && hc.querySelector('.counts'))]}; })()"""  # right edges


async def corners_in(person, value: str) -> dict:
    """The corners set to `value`; the settings panel opened and closed again; each corner read while it is open."""
    page = person.page                                                       # the page
    await page.eval(f"{COMMAND}('corners', {{value: {value!r}}})")           # as the settings panel sends it
    await until(page, f"{RADIUS} === {('0px' if value == 'square' else '6px')!r}")  # the variable applied
    await click(person, ".tb-settings")                                    # the settings panel
    await until(page, "!!document.querySelector('.settings-swatch')")        # its swatches drawn
    await marked(page)                                                       # again: a push may have taken it away
    seen = await page.eval(CORNERS)                                          # every corner
    await person.shot(f"corners-{value}")
    await person.key("Escape")                                               # closed
    await until(page, "document.getElementById('panel').hidden")
    return seen                                                              # as read


async def checks(person, _app) -> dict:
    """Both corner modes over the strip, the marks and the swatches; then the Diff tab's binary file."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the guide's row: its strip
    await until(page, "!!document.querySelector('#strip .entry.on')")        # `main` shown
    await marked(page)                                                       # the mark of a command from outside
    await until(page, "!!document.querySelector('#marks .mark-box')")        # drawn
    seen["square"] = await corners_in(person, "square")                      # as drawn
    seen["round"] = await corners_in(person, "round")                        # the person's
    await page.eval(f"{COMMAND}('tab', {{tab: 'diff'}})")                    # the Diff tab
    await until(page, "document.querySelectorAll('#diff-tab .diff-entry').length > 3", 30.0)
    if await page.eval("!!document.querySelector('.diff-other') && document.querySelectorAll('.diff-index').length < 2"):
        await page.eval("(document.querySelector('.diff-other').click(), 1)")  # the second group, where `binary` is
                                                                             # (below the window: a click of the page)
    for _ in range(12):                                                      # the files load as they come into view
        await page.eval("(s => { s.scrollTop = s.scrollHeight; return 1; })(document.querySelector('#diff-tab .diff-scroll'))")
        await asyncio.sleep(0.5)
        edges = await page.eval(EDGES)                                       # both places
        if None not in edges["index"] + edges["head"]:                       # the binary file's head drawn too
            break
    seen["edges"] = await page.eval(EDGES)                                   # the right edges
    await person.shot("diff-binary-tag")
    return seen                                                              # for the assertions


def test_square_swatches_round_blocks_and_the_tag_on_the_counts_edge(tmp_path, request):
    """The swatches, the one corner and the tag on the counts' edge, each with its values written out."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (row 3): the palette swatches drawn as dots with round corners.
    assert (seen["square"]["swatch"], seen["round"]["swatch"]) == ("0px", "0px")
    assert (seen["square"]["chip"], seen["round"]["chip"]) == ("0px", "6px")  # the chip keeps its corner
    # Catches (row 11): the strip's shown entry and the marks' boxes left square inside a round window.
    assert [seen["round"][k] for k in ("entry", "other", "mark")] == ["6px", "6px", "6px"]
    assert [seen["square"][k] for k in ("entry", "other", "mark")] == ["0px", "0px", "0px"]
    # Catches (row 15): a tag with no counts ending 8 px short of the counts column (the empty counts' gap).
    index, head = seen["edges"]["index"], seen["edges"]["head"]              # [tag's right, counts' right]
    assert index[0] is not None and index[0] == index[1]                     # in the index
    assert head[0] is not None and head[0] == head[1]                        # in the file's head
