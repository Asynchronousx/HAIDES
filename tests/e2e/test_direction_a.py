"""Direction A's frame on the grid and the key menu under the centre, in headless Chrome on the fake app (scene
`whole`, the guide attached). No session is started.

A1. (1440×900, the list has the keys) the Sessions head's words on the tabs' line, the first tab word on the
    terminal's column, the keys centred on the window (each within 1 px); the window's margin under the top bar
    4 24 0;
    the Sessions head 40 px high; each head of the bar padded 12 px at both sides, the Sessions label over the rows' numbers; the
    strip's first words on the terminal's column; each key in the text colour, its word dim, its words as before.
A2. The Diff tab's summary, the Shell tab's words and the drawer's start on the terminal's column (within 1 px).
A3. (a file open; 1440×900 and 1280×800) the menu lies under everything, from one edge of the window to the other, and
    what it holds from the bar's left (the window's margin) to the file pane's right; no two of its cells (nor the right
    cell's controls) overlap; the keys centred on the menu within 1 px, or the right cell at its own minimum width.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_direction_a.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import IN, guide_in_list                          # the shared probes
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.shell_page import toggled                                     # the drawer opened
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
KEYS = ["n new session", "↵ open", "f session alone", "w waiting", "? help"]  # the list's keys in `whole`
COLUMN = """(() => { const t = document.getElementById('term'); return t.getBoundingClientRect().left
  + parseFloat(getComputedStyle(t).paddingLeft); })()"""                    # where the terminal's text begins
FRAME = r"""(() => { const r = (e) => e.getBoundingClientRect(), q = (s) => document.querySelector(s), cs = (e) => getComputedStyle(e);
  const cy = (b) => b.top + b.height / 2, cx = (b) => b.left + b.width / 2;
  const label = r(q('.label-sessions')), tab = r(q('#tab-row .tab .tab-text')), pane = r(q('#pane')), keys = r(q('#keymenu .menu-keys'));
  const app = cs(q('#app')), entry = q('#strip .entry:not([hidden])');
  return {baseline_dy: +(cy(label) - cy(tab)).toFixed(1), tab_left: tab.left, keys_axis_dx: +(cx(keys) - innerWidth / 2).toFixed(1),
    app: [app.paddingTop, app.paddingRight, app.paddingBottom, app.paddingLeft], head: r(q('#sessions .section-head')).height,
    pads: [...document.querySelectorAll('#bar .section-head')].map((h) => [cs(h).paddingLeft, cs(h).paddingRight]),
    label_left: label.left, name_left: r(q('#sessions .row .name')).left,
    strip_words: r(entry).left + parseFloat(cs(entry).paddingLeft),
    keys: [...document.querySelectorAll('#keymenu .menu-keys .key')].map((k) => { const key = k.querySelector('.key-key');
      return [k.textContent, key ? cs(key).color : null, cs(k).color]; })}; })()"""  # A1's figures, as drawn
TEXT_LEFT = """((sel) => { const e = [...document.querySelectorAll(sel)].find((x) => x.getClientRects().length); if (!e) return null;
  return e.getBoundingClientRect().left + parseFloat(getComputedStyle(e).paddingLeft); })"""  # where an element's text begins
CELLS = """(() => { const box = (s) => (e => (r => [r.left, r.right])(e.getBoundingClientRect()))(document.querySelector(s));
  const m = box('#keymenu'), k = box('#keymenu .menu-keys'), right = document.querySelector('#keymenu .menu-right');
  const kids = [...right.children].filter((e) => e.getClientRects().length);
  const gap = parseFloat(getComputedStyle(right).columnGap) || 0;            // `normal`: none
  const min = kids.reduce((s, e) => s + e.scrollWidth, 0) + gap * (kids.length - 1);  // its content
  return {menu: m, bar: box('#bar'), file: box('#filepane'), cells: [box('#keymenu .menu-left'), k, box('#keymenu .menu-right')],
    offset: Math.abs((k[0] + k[1]) / 2 - (m[0] + m[1]) / 2), right_min: min,
    drawn: Math.min(...kids.map((e) => e.getBoundingClientRect().left))}; })()"""  # the menu's cells; where «shell» starts


async def checks(person, _app) -> dict:
    """A1 in the list, A2 on the three surfaces, A3 with a file open at both sizes."""
    page, seen = person.page, {}                                             # page 1; what was found
    await guide_in_list(person)                                              # the list has the keys
    await asyncio.sleep(0.6)                                                 # laid out
    seen["roles"] = {n: await page.eval(f"{ROLE}({n!r})") for n in ("text", "dim")}  # the two tones
    seen["column"] = await page.eval(COLUMN)                                 # the terminal's column
    seen["frame"] = await page.eval(FRAME)                                   # A1
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab
    seen["diff"] = await until(page, f"{TEXT_LEFT}('.diff-summary')")        # its summary
    await command(page, "tab", {"tab": "shell"})                             # the Shell tab, no shell started
    seen["tab"] = await until(page, f"{TEXT_LEFT}('#shell-tab .tab-words, #shell-tab .shell-box')")
    await command(page, "tab", {"tab": "session"})                           # back
    await until(page, "getComputedStyle(document.getElementById('term')).display !== 'none'")
    await toggled(person, True)                                              # the drawer, a shell running
    seen["drawer"] = await page.eval(f"{TEXT_LEFT}('#shell .shell-words:not([hidden]), #shell .shell-box:not([hidden])')")
    await toggled(person, False)                                             # closed
    path = await until(page, "(d => d && d.first.length && d.first[0].path)(window.__ade.state().panels.diff)")
    await command(page, "open-file", {"path": path})                         # a file beside the centre
    await until(page, "!document.getElementById('filepane').hidden")         # drawn
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)")
    await until(page, f"{IN}('#sessions') && document.querySelector('#keymenu .menu-keys').innerText.includes('file alone')")
    for w, h in ((1440, 900), (1280, 800)):                                  # the two sizes of the look
        await page.viewport(w, h); await asyncio.sleep(0.8)                  # laid out
        seen[f"file-{w}"] = await page.eval(CELLS)                           # A3
    await page.viewport(1440, 900)                                           # the board again
    return seen                                                              # for the assertions


def test_direction_a_frame_and_keys(tmp_path, request):
    """A1-A3."""
    seen = run_pair(tmp_path, request, ("whole", "shell"), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    f, col, role = seen["frame"], seen["column"], seen["roles"]              # A1's figures
    # Catches: the Sessions head and the tabs on two lines, the first tab word off the terminal's column, or the keys
    # off the window's middle (direction A's one top line, one left edge; the keys on the window's axis, task p9c2e1).
    assert (abs(f["baseline_dy"]) <= 1, abs(f["tab_left"] - col) <= 1, abs(f["keys_axis_dx"]) <= 1) == (True, True, True)
    # Catches: the frame off the six steps, a head of another height, a head's label off the rows' signs (the names 28 px after them).
    assert (f["app"], f["head"], f["pads"]) == (["4px", "24px", "0px", "24px"], 40, [["12px", "12px"]] * 2)
    assert abs(f["name_left"] - f["label_left"] - 28) <= 1 and abs(f["strip_words"] - col) <= 1
    # Catches: a key and its word in one tone, or words changed by the split (a menu that reads otherwise).
    assert f["keys"] == [[k, role["text"], role["dim"]] for k in KEYS]
    # Catches: the Diff tab, the Shell tab or the drawer at another margin than the terminal's.
    assert [abs(seen[s] - col) <= 1 for s in ("diff", "tab", "drawer")] == [True, True, True], col
    for w in (1440, 1280):                                                   # with a file open
        c = seen[f"file-{w}"]                                                # the menu's cells
        (l0, l1), (k0, k1), (r0, r1) = c["cells"]                            # left to right
        # Catches: a menu that ends before the window does, cells off the window's margins, or a right column that lets
        # «shell» run over the keys.
        assert c["menu"] == [0, w] and abs(l0 - c["bar"][0]) <= 0.5 and abs(r1 - c["file"][1]) <= 0.5, (w, c)
        assert l1 <= k0 + 0.5 and k1 <= min(r0, c["drawn"]) + 0.5 and r1 <= c["menu"][1] + 0.5, w  # no overlap, none out
        assert r1 - r0 >= c["right_min"] - 1, w                              # «shell» never squeezed
        assert c["offset"] <= 1 or abs((r1 - r0) - c["right_min"]) <= 1, w  # centred, or the right cell at its minimum
