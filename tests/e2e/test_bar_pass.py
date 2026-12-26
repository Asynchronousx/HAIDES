"""The left bar balanced and resizable (the person's words: «adaptive resize on the sessions/files because having blank
space seems weird … should be other than toggable, resizable»), in headless Chrome on the fake app at 1440×900, row
`00000002` selected. No session is started; every press and drag is a real one through the browser's protocol.

1. Scene `bar_pass` (Sessions short, Files long): Sessions takes its rows only (every row in view, no blank under the
   last), Files the rest, nothing is left under it; Files folded by its label gives its room to Sessions, Sessions
   folded gives its room to Files.
2. Scenes `bar_pass` and `bar_pass_crowd` (both long): halves, within a pixel. The one divider is drawn with a grip
   (24×3, `dim`) and its line and grip take the accent while hovered; a drag of 60 px moves 60 px from Files to
   Sessions; a drag past Files' floor leaves it its head; a double press gives the halves back; after another drag the
   page holds it while a new load of the page gives the halves back.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_bar_pass.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.double_press import double_press                              # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause for a frame
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # the row with the long tree
BAR = """(() => { const h = (el) => Math.round(el.getBoundingClientRect().height * 10) / 10;
  const bar = document.getElementById('bar'), out = {};
  const lines = [...bar.querySelectorAll(':scope > .bar-divider')].filter((d) => !d.hidden).map(h);
  const foot = parseFloat(getComputedStyle(bar).paddingBottom);              // bar.css's `--foot`, under the last line
  out.room = Math.round((h(bar) - foot - lines.reduce((a, b) => a + b, 0)) * 10) / 10; out.lines = lines;
  for (const id of ['sessions', 'files']) {
    const s = document.getElementById(id), body = s.querySelector(':scope > * > .list-body');
    const rows = body ? [...body.children] : [], last = rows.length ? rows[rows.length - 1] : null;
    out[id] = {h: h(s), head: h(s.querySelector(':scope > .section-head')), list: body ? h(body) : null,
      cut: body && body.clientHeight ? body.scrollHeight - body.clientHeight : null,
      blank: last && body.clientHeight ? Math.round((s.getBoundingClientRect().bottom
        - last.getBoundingClientRect().bottom) * 10) / 10 : null};
  }
  return out; })()"""                                                        # each section's height, its list
LINE = """(() => { const d = [...document.querySelectorAll('#bar > .bar-divider')].filter((e) => !e.hidden)[%d];
  const r = d.getBoundingClientRect(); return [r.left + r.width / 2, r.top + 14.5]; })()"""  # a divider's line
GRIP = """(() => { const d = [...document.querySelectorAll('#bar > .bar-divider')].filter((e) => !e.hidden)[0];
  const g = d.querySelector('.grip'), s = g ? getComputedStyle(g) : null, b = getComputedStyle(d, '::before');
  return {grip: s && [s.width, s.height, s.backgroundColor, s.display], line: b.backgroundColor,
          cursor: getComputedStyle(d).cursor}; })()"""                       # the first divider as drawn
ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; document.body.append(d); "
        "const c = getComputedStyle(d).color; d.remove(); return c; })")     # a role variable as the page draws it
DRAWN = "document.querySelectorAll('#files .tree-line').length > 30"          # the long tree drawn


async def mouse(page, kind: str, x: float, y: float, buttons: int = 0) -> None:
    """One mouse event through the browser's protocol."""
    extra = {"button": "left", "clickCount": 1} if kind != "mouseMoved" else ({"button": "left"} if buttons else {})
    await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "buttons": buttons, **extra})


async def drag(page, index: int, dy: float) -> None:
    """Press on a divider's line, move by `dy` in five steps, release."""
    x, y = await page.eval(LINE % index)                                     # its line's middle
    await mouse(page, "mouseMoved", x, y)                                    # over it
    await mouse(page, "mousePressed", x, y, 1)                               # pressed
    for step in range(1, 6):                                                 # held, moving
        await mouse(page, "mouseMoved", x, y + dy * step / 5, 1)
    await mouse(page, "mouseReleased", x, y + dy)                            # released
    await settle(0.3)                                                        # drawn


async def shown(person) -> dict:
    """The manager unfolded, the row selected, its tree drawn; the bar as measured."""
    page = person.page                                                       # page 1
    await unfolded(person, ROW)                                              # the bar shown, the row selected
    await until(page, DRAWN, 10.0)                                           # listed
    await settle(0.5)                                                        # their split, at a frame
    return await page.eval(BAR)                                              # as drawn


async def short_long(person, _app) -> dict:
    """The balance with one short section; a fold of Files, then of Sessions."""
    page, seen = person.page, {}                                             # the page; per step
    seen["balance"] = await shown(person)                                    # the first split
    await person.shot("bar-01-short-long")
    await click(person, "#files .label-files"); await settle(0.8)            # Files folded by its label
    seen["files_folded"] = await page.eval(BAR)
    await click(person, "#files .label-files"); await settle(0.8)            # unfolded
    await click(person, "#sessions .label-sessions"); await settle(0.8)      # Sessions folded by its label
    seen["sessions_folded"] = await page.eval(BAR)
    return seen


async def the_look(person, seen: dict) -> None:
    """The first divider at rest and hovered; the roles it must take."""
    page = person.page                                                       # the page
    seen["roles"] = {r: await page.eval(f"{ROLE}('{r}')") for r in ("line", "accent", "dim")}
    seen["rest"] = await page.eval(GRIP)                                     # at rest
    x, y = await page.eval(LINE % 0)                                         # its line
    await mouse(page, "mouseMoved", x + 60, y); await settle(0.3)            # hovered, off the grip
    seen["hover"] = await page.eval(GRIP)
    await person.shot("bar-03-divider-hovered")
    await mouse(page, "mouseMoved", x + 60, y + 200); await settle(0.3)      # away
    seen["away"] = await page.eval(GRIP)


async def all_long(person, _app) -> dict:
    """Halves; the look; drags, the floor, a double press, a drag kept by the page and not by a new load."""
    page, seen = person.page, {}                                             # the page; per step
    seen["halves"] = await shown(person)                                     # the first split
    await person.shot("bar-02-all-long")
    await the_look(person, seen)                                             # the divider drawn
    await drag(page, 0, 60)                                                  # 60 px down
    seen["dragged"] = await page.eval(BAR)
    await drag(page, 0, 2000)                                                # far past Files' floor
    seen["floor"] = await page.eval(BAR)
    x, y = await page.eval(LINE % 0)                                         # its line
    await double_press(person, x, y); await settle(0.5)                      # pressed twice
    seen["again"] = await page.eval(BAR)
    await drag(page, 0, -40)                                                 # the divider, 40 px up
    seen["held"] = await page.eval(BAR)
    again = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a new load of the page
    assert await person.wait_ready(page=again)                               # booted
    await until(again, DRAWN, 10.0); await settle(0.8)                       # its lists drawn, split
    seen["reloaded"] = await again.eval(BAR)
    await person.chrome.close_page(again)                                    # gone
    seen["kept"] = await page.eval(BAR)                                      # the first page, still as dragged
    return seen


def near(a: float, b: float, by: float = 1.0) -> bool:
    """`a` and `b` within `by` px."""
    return abs(a - b) <= by


def heights(bar: dict) -> list:
    """The two sections' heights."""
    return [bar[s]["h"] for s in ("sessions", "files")]


def halves(bar: dict) -> bool:
    """Two equal shares of the room, within a pixel, nothing left under them but the bar's foot."""
    h = heights(bar)                                                         # px
    return max(h) - min(h) <= 1 and near(sum(h), bar["room"])


def test_one_short_section_takes_its_rows_and_a_fold_gives_its_room_away(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("bar_pass",), short_long)            # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    b, ff, sf = seen["balance"], seen["files_folded"], seen["sessions_folded"]  # the three moments
    # Catches the blank space he saw (the 3 to 2 split whatever the rows): a short list given more than its rows, or cut.
    assert b["sessions"]["cut"] == 0 and near(b["sessions"]["blank"], 0)
    # Catches: a long section that does not take the rest, or room left unused under it.
    assert near(sum(heights(b)), b["room"]) and b["files"]["cut"] > 0
    # Catches: a fold that keeps its room, in either section.
    assert near(ff["files"]["h"], ff["files"]["head"]) and near(ff["sessions"]["h"], ff["room"] - ff["files"]["h"])
    assert near(sf["sessions"]["h"], sf["sessions"]["head"]) and near(sf["files"]["h"], sf["room"] - sf["sessions"]["h"])


def test_the_divider_drags_and_a_double_press_or_a_new_load_balance_again(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("bar_pass", "bar_pass_crowd"), all_long)  # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    t, d, f = seen["halves"], seen["dragged"], seen["floor"]                 # halves; dragged; at the floor
    roles = seen["roles"]                                                    # the colours the roles draw
    # Catches: two long sections not given a half each (the 3 to 2 split), or a second divider.
    assert halves(t) and len(t["lines"]) == 1
    # Catches the divider «seen, unlike today»: no grip, or a line that does not light when hovered.
    assert seen["rest"]["grip"] == ["24px", "3px", roles["dim"], "block"] and seen["rest"]["line"] == roles["line"]
    assert seen["hover"]["line"] == roles["accent"] and seen["away"]["line"] == roles["line"]
    # Catches: a divider whose grip does not light with its line under the pointer (quiet: the accent).
    assert (seen["hover"]["grip"][2], seen["away"]["grip"][2]) == (roles["accent"], roles["dim"])
    assert seen["rest"]["cursor"] == "row-resize"
    # Catches: a drag that moves more or less than the pointer.
    assert d["sessions"]["h"] == t["sessions"]["h"] + 60 and d["files"]["h"] == t["files"]["h"] - 60
    # Catches: a drag that takes a section below its head (its head cut).
    assert f["files"]["list"] == 0 and f["files"]["h"] >= f["files"]["head"]
    assert near(f["sessions"]["h"] + f["files"]["h"], t["sessions"]["h"] + t["files"]["h"])
    # Catches: a double press that leaves the dragged split.
    assert halves(seen["again"])
    # Catches: a dragged split lost by the page that holds it, or kept by a new load (it is the page's alone).
    assert seen["held"]["files"]["h"] == seen["again"]["files"]["h"] + 40 and seen["kept"] == seen["held"]
    assert halves(seen["reloaded"])
