"""The key menu's three cells with the shell control at the right and the update line at the left, the menu along the
window's bottom (the whole row inside the margins, task p9c2e1): in the widest state of the keys (the scene `whole`, a file open, someone
waiting, the focus in the list) at 1440×900 and 1280×800, zoom 100 %, with no line, with the offered line and with the
installed line, no cell overlaps another and the keys stay centred on the menu (within 1 px, as `test_one_line.py`
measures) or, where the menu is narrower than the keys and the cells need, the right cell stands at its own minimum
(the grid's rule: «settings» never over the keys; measured on the window's row: on the axis at both); at 680×800
(the narrowest a check already uses), with the focus in the session's terminal, the three cells' boxes do not overlap
and the offered line's words are clipped while its control is whole. The host window is the stand-in
of `tests/e2e/update_page.py`. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_widths.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_menu_clicks import TO_LIST                               # the focus to the list
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.update_page import INSTALL, again, answer_install, checked, with_host  # the stand-in host

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WIDEST = "n new session ↵ open e file alone f session alone w waiting ? help"  # a file open, someone waits
KEYS = "document.querySelector('#keymenu .menu-keys').innerText.replace(/\\s+/g, ' ').trim()"  # the keys' words
CELLS = """(() => { const box = (s) => (e => e ? (r => [r.left, r.right])(e.getBoundingClientRect()) : null)(
  document.querySelector(s)); const m = document.getElementById('keymenu').getBoundingClientRect();
  const k = document.querySelector('#keymenu .menu-keys').getBoundingClientRect(), left = box('#keymenu .menu-left');
  const whole = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
    return r.left >= left[0] - 0.5 && r.right <= left[1] + 0.5 && e.scrollWidth <= e.clientWidth + 0.5; };
  const words = document.querySelector('.update-words'), right = document.querySelector('#keymenu .menu-right');
  const kids = [...right.children].filter((e) => e.getClientRects().length);
  const rmin = kids.reduce((s, e) => s + e.getBoundingClientRect().width, 0) + parseFloat(getComputedStyle(right).columnGap) * (kids.length - 1);
  return {offset: Math.abs(Math.round(k.left + k.width / 2) - Math.round(m.left + m.width / 2)), rmin,
    cells: [left, box('#keymenu .menu-keys'), box('#keymenu .menu-right')],
    words: words && words.textContent, clipped: words ? words.scrollWidth > words.clientWidth : null,
    control: whole('.update-install')}; })()"""  # the menu's cells as drawn
OFFERED = {"state": "available", "version": "0.1.1", "page": True}           # a newer version offered, by the longer word


async def widest(page) -> None:
    """The guide selected, a file of its diff open, the focus in the list: the widest keys."""
    await command(page, "unfold")                                            # the wings
    key = await page.eval("window.__ade.state().rows[2].key")                # «write the api guide»
    await command(page, "select", {"session": key})                          # selected
    path = await until(page, "(d => d && d.first.length && d.first[0].path)(window.__ade.state().panels.diff)")
    await command(page, "open-file", {"path": path})                         # a file beside the centre
    await until(page, "!document.getElementById('filepane').hidden")         # drawn
    await page.eval(TO_LIST)                                                 # the keys in the list
    await until(page, f"{KEYS} === {json.dumps(WIDEST)}")                    # the widest keys


async def sizes(person, label: str, seen: dict) -> None:
    """The cells at 1440×900 and 1280×800."""
    for w, h in ((1440, 900), (1280, 800)):                                  # the two sizes of the look
        await person.page.viewport(w, h)                                     # the window
        await asyncio.sleep(0.6)                                             # laid out
        seen[f"{label}-{w}"] = await person.page.eval(CELLS)                 # as drawn
    await person.page.viewport(1440, 900)                                    # the board again


async def checks(person, _app) -> dict:
    """No line, the offered line, the installed line at both sizes; then the offered line at 680×800."""
    page, seen = person.page, {}                                             # page 1; what was found
    await person.front()                                                     # in front: focus events are delivered
    await page.viewport(1440, 900)                                           # the drawn window's size
    await widest(page); await sizes(person, "none", seen)                    # no host window: no line
    await with_host(page); await person.front(); await widest(page)          # the stand-in, a new page life
    await checked(page, OFFERED); await sizes(person, "offered", seen)       # offered
    await person.shot("menu-widths-offered-1440x900")
    await page.eval(f"({INSTALL}.click(), 1)")                               # «install»
    await answer_install(page, {"state": "installed", "version": "0.1.1"})   # in place
    await sizes(person, "installed", seen)                                   # installed
    await command(page, "close-file")                                        # the file closed
    key = await page.eval("window.__ade.state().view.selected")              # the guide
    await again(page); await person.front()                                  # a new page life
    await command(page, "select", {"session": key, "now": True})             # attached
    await until(page, f"(t => t.kind === 'attach' && t.alive && t.session === {json.dumps(key)} && !t.card)("
                      "window.__ade.state().terminal)", 20)                  # live
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'terminal'})), 1)")  # its keys
    await until(page, f"{KEYS} === 'ctrl+q quick commands help'")                # the terminal's menu
    await page.viewport(680, 800); await asyncio.sleep(0.6)                  # the narrow window
    await checked(page, OFFERED)                                             # offered
    seen["narrow"] = [await page.eval(KEYS), await page.eval(CELLS)]         # as drawn
    await person.shot("menu-widths-offered-680x800")
    return seen                                                              # for the assertions


def test_the_keys_stay_centred_and_the_line_clips_without_overlap(tmp_path, request):
    """Centred within 1 px at 1440 and 1280 with any line; at 680 no cell overlaps another and only words clip."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for label in ("none", "offered", "installed"):                           # each line
        for w in (1440, 1280):                                               # each size
            # Catches: keys pushed by the update line or by the wider right cell where the window has room, or cells
            # that overlap («settings» over the keys).
            c = seen[f"{label}-{w}"]; (l0, l1), (k0, k1), (r0, r1) = c["cells"]  # the three boxes
            assert l1 <= k0 + 0.5 and k1 <= r0 + 0.5 and (c["offset"] <= 1 or abs((r1 - r0) - c["rmin"]) <= 1), (label, w)
    # Catches: the offered line cut where it has room (its cell starts at the window's margin: whole at 1440 and 1280),
    # or the installed line's words not clipped.
    assert (seen["offered-1440"]["clipped"], seen["offered-1440"]["control"], seen["offered-1280"]["control"]) == (False, True, True)
    assert seen["installed-1280"]["clipped"] is True and seen["installed-1280"]["control"] is None
    keys, narrow = seen["narrow"]                                            # 680×800, the focus in the terminal
    (l0, l1), (k0, k1), (r0, r1) = narrow["cells"]                           # the three boxes
    # Catches: a cell that overlaps another in a narrow window (a line that pushes, or a column with no minimum).
    assert keys == "ctrl+q quick commands help" and l1 <= k0 + 0.5 and k1 <= r0 + 0.5, narrow
    # Catches: the control cut before the words, or words that wrap instead of clipping.
    assert (narrow["words"], narrow["clipped"], narrow["control"]) == ("0.1.1 is available", True, True)
