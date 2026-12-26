"""A list in New session moves nothing under it (measured on 2026-11-20: at the last notch of the folders `… n more` went
and took 22 px with it, and all that stood under them jumped). It keeps the height it opened with until it closes: as
many rows as there is room for, three at least, eight at most, with the hint's line. In headless Chrome on the fake app: real
wheel notches over the fifteen folders of the scene `folders`, from the first to the end and back, then letters that
narrow them to one and to none, at 1440×900 and at 1280×800; the list on the scenes `field` (four known folders),
`table6` (six) and `table7` (seven). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_lists_still.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker, the scenes

from tests.e2e.new_session_page import holds, press_line                     # New session, as it is drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.resume_page import OPEN_NEW                                   # `+`
from tests.e2e.test_panel_table import CENTRE, FRAMES                        # the wheel's place; two frames
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
TOPS = """(() => { const q = (s) => document.querySelector('#panel ' + s), t = q('.folder-names');
  const top = (e) => Math.round(e.getBoundingClientRect().top * 10) / 10, more = t.querySelector(':scope > .list-more');
  const b = t.querySelector(':scope > .list-body').getBoundingClientRect(), all = [...t.querySelectorAll('.folder-name')];
  const whole = all.filter((r) => { const k = r.getBoundingClientRect();
    return !r.hidden && k.top >= b.top - 0.5 && k.bottom <= b.bottom + 0.5; }).length;
  return { places: [top(t), top(q('.first-prompt')), top(q('.act.start'))], list: Math.round(t.getBoundingClientRect().height * 10) / 10,
    rows: all.length, whole, hint: more.hidden ? null : more.textContent }; })()"""
NOTCHES = 9                                                                  # past the fifteen rows' end (seven more)


async def opened(person, width: int, height: int) -> dict:
    """The list of `in` opened by a press, in a window of this size; its measures."""
    page = person.page                                                       # the page
    await page.viewport(width, height)
    await page.eval(OPEN_NEW); await holds(page, "p.focus === 'new-first-prompt'")
    await press_line(person, "in"); await holds(page, "p.open === 'in'"); await page.eval(FRAMES)
    return await page.eval(TOPS)


async def walk(person, width: int, height: int) -> list:
    """The measures as opened, after each notch down to the end and past it, then up, then with letters typed."""
    page = person.page
    seen = [await opened(person, width, height)]                             # as opened
    x, y = await page.eval(CENTRE)                                           # over the rows
    for delta in [100] * NOTCHES + [-100] * NOTCHES:                         # down past the end, then back up
        await page.wheel(x, y, delta); await page.eval(FRAMES)               # one notch, laid out
        seen.append(await page.eval(TOPS))                                   # as drawn
    await person.shot(f"panel-lists-still-{width}")                          # back at the top
    for letters, rows in (("zeph", 1), ("qqq", 0)):                          # one folder left, then none
        await person.type(letters)
        await until(page, f"document.querySelectorAll('#panel .folder-name').length === {rows}", 5.0); await page.eval(FRAMES)
        seen.append(await page.eval(TOPS))
    await person.key("Escape"); await person.key("Escape")                   # the list, then the panel
    await until(page, "document.getElementById('panel').hidden")
    return seen


async def fifteen(person, _app) -> dict:
    """The fifteen folders walked at the two sizes."""
    await unfolded(person)                                                   # the list's keys
    await until(person.page, "window.__ade.state().panels.folders.length === 15")  # the scene's rows listed
    return {"1440": await walk(person, 1440, 900), "1280": await walk(person, 1280, 800)}


def test_what_stands_under_the_folders_stays_at_every_notch_and_letter(tmp_path, request):
    """One run, both sizes."""
    seen = run_pair(tmp_path, request, ("folders",), fifteen)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    for size, notches in seen.items():                                       # each size
        first = notches[0]                                                   # as opened
        # Catches: the hint's line given back at the end, or a list as high as what is left of it while one types: the
        # prompt and the start would go up under the hand.
        assert [(n["places"], n["list"]) for n in notches] == [(first["places"], first["list"])] * len(notches), size
        # Catches: a list that takes another number of rows than there is room for: eight of 32 px and the hint's line.
        assert (first["whole"], first["hint"]) == (8, "… 7 more") and 8 * 32 < first["list"] < 9 * 32, (size, first)
        assert notches[NOTCHES]["hint"] is None and notches[NOTCHES]["whole"] >= 8, size  # the end: no hint
        assert [n["rows"] for n in notches[-2:]] == [1, 0], size             # narrowed, and nothing moved


async def heights(person, _app) -> dict:
    """The list as opened at 1440×900."""
    await unfolded(person)
    return await opened(person, 1440, 900)


@pytest.mark.parametrize("scene, rows", [("field", 4), ("table6", 6), ("table7", 7)])
def test_the_list_is_as_high_as_its_rows_up_to_its_bound(tmp_path, request, scene, rows):
    """All the rows when they fit, and no hint."""
    seen = run_pair(tmp_path, request, (scene,), heights)                    # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    # Catches: a list that keeps the bound's height with fewer rows, cuts the last row, or hides it silently.
    assert (seen["rows"], seen["whole"], seen["hint"]) == (rows, rows, None) and rows * 32 < seen["list"] < (rows + 1) * 32, seen
