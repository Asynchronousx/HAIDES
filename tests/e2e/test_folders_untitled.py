"""The filter's folder offer carries no title, in headless Chrome at 1440×900 on the fake app. No session is started.

1. (F1) Scene `folders_offer`, the lens pressed: no element whose words are `folders` or `sessions` stands between the
   filter's line and the first row; the first folder line stands at the list's top, where the title stood. Scene
   `hidden`, a word every row and every hidden entry holds: `history` still titles the hidden matches, before them.
2. (F2) The lens pressed, the first row stands under the offer as a row stands under the row before it: the band
   between the offer's last line's box and the first row's box, plus that line's own padding below, is the row's own
   padding below (± 0.5 px, every padding read from the page), the band above 0 and nothing pressable in it; read with
   a range over the words, the offer's last text → the first row's first text and a row's last text → the next row's
   first text differ by 2 px at most (a folder line's icon sits 2 px low, so a box is not its text). Scene
   `folders_many` (the last line the line of the rest), folded and unfolded, in the palettes `haides` and
   `haides-light`, at the text size and zoom the app starts with, at zoom 110, at the smallest and the largest text
   size the Settings offer, and at size 12 with zoom 90 (the settings in use of `test_gaps`; the tokens are rounded
   per zoom); scene `folders_offer` (the last line a folder line), its pinned row first.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folders_untitled.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from ade.model.settings import FONT_SIZE_MAX, FONT_SIZE_MIN                  # the sizes the Settings offer, both ends
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager; a head press
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_folders_steady import OPEN                               # the offer drawn
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders_offer import PINNED                          # the scene's pinned row, first

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MORE = "#sessions .filter-folders-more"                                      # the line of the rest
TITLES = """(() => { const line = document.querySelector('#sessions .filter-line'), row = document.querySelector('#sessions .row');
  const between = [...document.querySelectorAll('#sessions *')].filter((e) =>
    line.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING && !e.contains(line) &&
    e.compareDocumentPosition(row) & Node.DOCUMENT_POSITION_FOLLOWING && !e.contains(row));
  const first = document.querySelector('#sessions .filter-folder').getBoundingClientRect();
  const list = document.querySelector('#sessions .list-body').getBoundingClientRect();
  return {titles: between.map((e) => e.textContent.trim()).filter((t) => t === 'folders' || t === 'sessions'),
    first_at_top: Math.abs(first.top - list.top) <= 0.5}; })()"""           # the words between; the first line's place
HISTORY = """(() => { const h = document.querySelector('#sessions .filter-history'), e = document.querySelector('#sessions .filter-hidden');
  return {words: h ? h.textContent : null, before: !!(h && e && h.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING)}; })()"""
BAND = """(() => { const body = document.querySelector('#sessions .list-body');
  const offer = [...body.querySelectorAll('.filter-folder, .filter-folders-more')], last = offer[offer.length - 1];
  const [first, next] = [...body.querySelectorAll('.row')].filter((r) => last.compareDocumentPosition(r) & Node.DOCUMENT_POSITION_FOLLOWING);
  const box = (e) => e.getBoundingClientRect(), pad = (e, side) => parseFloat(getComputedStyle(e)[side]);
  const words = (e) => { const walk = document.createTreeWalker(e, NodeFilter.SHOW_TEXT), range = document.createRange(), at = [];
    for (let n = walk.nextNode(); n; n = walk.nextNode()) if (n.data.trim() && !n.parentElement.closest('.dot')) {
      range.selectNodeContents(n); if (range.getClientRects().length) at.push(range.getBoundingClientRect()); }
    return {top: Math.min(...at.map((r) => r.top)), bottom: Math.max(...at.map((r) => r.bottom))}; };
  const two = (x) => Math.round(x * 100) / 100, x = box(last).left + box(last).width / 2;
  const y = (box(last).bottom + box(first).top) / 2, hit = document.elementFromPoint(x, y), list = box(body);
  return {band: two(box(first).top - box(last).bottom), line_below: pad(last, 'paddingBottom'),
    row_above: pad(first, 'paddingTop'), row_below: pad(first, 'paddingBottom'),
    offer_text: two(words(first).top - words(last).bottom), rows_text: two(words(next).top - words(first).bottom),
    first: first.dataset.key, size: window.__ade.state().settings.values.size, zoom: window.__ade.state().settings.values.zoom,
    in_view: y > list.top && y < list.bottom,
    pressable: !!(hit && hit.closest('#sessions') && hit.closest('.filter-folder, .filter-folders-more, .filter-folders-gap, .row'))}; })()"""
                                                                             # in one evaluation: the band between the two
                                                                             # boxes, the paddings, text to text both ways
                                                                             # (the dot, drawn larger, is a mark, not words;
                                                                             # what a narrow list does not draw has no place),
                                                                             # the first row, size and zoom, a press at the band
SET = "window.__ade.state().settings.values.%s === %d"                       # a setting as pushed
UNIT = {"size": "px", "zoom": "percent"}                                     # each setting's argument, as the Settings send it
CASES = ((), (("zoom", 110),), (("zoom", 100), ("size", FONT_SIZE_MIN)), (("size", FONT_SIZE_MAX),),
         (("size", 12), ("zoom", 90)))                                       # as started; zoom 110; the smallest and the
                                                                             # largest size; the settings in use of
                                                                             # `test_gaps` (size 12, zoom 90), each case set
                                                                             # over the one before


async def offer(person, _app) -> dict:
    """F1: the offer drawn by the lens."""
    await unfolded(person)                                                   # the manager
    await press_head(person, ".filter-ctl"); await until(person.page, OPEN, 5.0)  # the offer
    return await person.page.eval(TITLES)                                    # what stands before the rows


async def history(person, _app) -> dict:
    """F1: the hidden matches under the rows."""
    await unfolded(person)                                                   # the manager
    await person.key("/"); await settle(0.6)                                 # the line
    await person.type("garden"); await settle(0.8)                           # every row, every hidden entry
    return await person.page.eval(HISTORY)                                   # the title of the history


async def bands(person, _app) -> dict:
    """F2: the band folded and unfolded, in both palettes, at each case's size and zoom (`CASES`)."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await press_head(person, ".filter-ctl"); await until(page, OPEN, 5.0)    # six lines and the rest's
    for settings in CASES:                                                   # as started, then each case
        for name, value in settings:                                         # each setting of the case
            assert (await command(page, name, {UNIT[name]: value}))["ok"]    # the page's own command
            await until(page, SET % (name, value)); await settle(0.8)        # pushed, drawn
        for palette in ("haides", "haides-light"):                           # both palettes
            assert (await command(page, "palette", {"name": palette}))["ok"]; await settle(0.8)
            for fold in ("folded", "unfolded"):                              # six lines, then eight
                got = await page.eval(BAND)                                  # the case, in one evaluation
                seen[f"{got['size']} px {got['zoom']} % {palette} {fold}"] = got  # named by what was drawn
                await click(person, MORE); await settle(0.6)                 # unfolded, then folded again
    return seen


async def pinned(person, _app) -> dict:
    """F2: the band over the pinned row, under a folder line."""
    await unfolded(person)                                                   # the manager
    await press_head(person, ".filter-ctl"); await until(person.page, OPEN, 5.0)  # four folder lines
    await person.shot("folders-step")                                        # the offer over the rows, for a person
    return {"pinned first": await person.page.eval(BAND)}                    # one case


def test_no_title_stands_before_the_rows_and_the_history_keeps_its_own(tmp_path, request):
    seen = {"offer": run_pair(tmp_path / "offer", request, ("folders_offer",), offer),
            "history": run_pair(tmp_path / "history", request, ("hidden",), history)}  # two runs
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (F1): a title `folders` or `sessions` drawn with the offer, the first line moved, the history untitled.
    assert seen["offer"] == {"titles": [], "first_at_top": True}
    assert seen["history"] == {"words": "History", "before": True}


def test_the_first_row_stands_under_the_offer_as_a_row_under_the_row_before(tmp_path, request):
    seen = {**run_pair(tmp_path / "many", request, ("folders_many",), bands),
            **run_pair(tmp_path / "pinned", request, ("folders_offer",), pinned)}  # two runs
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["pinned first"]["first"] == PINNED                           # the case is the one it names
    for case, got in seen.items():                                           # each size, zoom, palette, fold; the pin
        # Catches (F2): an empty line as tall as a folder line's box before the rows (over by that box), no band, a
        # band of another height, something drawn or pressable in it.
        assert abs(got["band"] + got["line_below"] - got["row_below"]) <= 0.5 and got["band"] > 0, case
        assert abs(got["offer_text"] - got["rows_text"]) <= 2, case           # text to text, measured, wide
        assert got["in_view"] is True and got["pressable"] is False, case
