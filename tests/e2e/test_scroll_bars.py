"""Thin scroll bars that show only while scrolling or hovered (the person: «why dont we have a scrolling bar in our
sessions?»), on the fake app in headless Chrome; the left bar's three lists then lost theirs (the person: «the scroll
bar on the left side … needs to go»: `test_bar_no_thumbs.py`). Per region (the help panel: `crowd`; the Diff tab and
the file pane: `diff_many`; a subagent's view: `agent_view`; the drawer and the Shell tab after a paste of 20 KB:
`shell`): B1 at rest none · B2 a wheel turn then the pointer moved out: shown within 0.3 s, gone within 1.5 s; a turn
with the pointer resting over it: still shown · B3 hovered: shown; left: gone · B4 at rest, hovered and scrolling the
region's room, a row's width, a shell's columns and screen width equal to BASE's · B5 three notches move as on BASE,
↑↓ walk the list as on BASE · B6 the thumb's colour is `--dim` and its width `--bar-size` (xterm's slider too) · B7
content that fits: none · B8 the session's terminal: none · B9 a drag scrolls · B10 a press under a hidden thumb reaches
the row · B11 a region closed by a key under a resting pointer takes its thumb with it, and has one again when it is open
again. BASE's figures were read with BASE's page (its own report names the run). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_scroll_bars.py [--shots DIR]
"""
import asyncio                                                               # a rest, measured
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e import bars_scenes                                            # each region brought to scroll
from tests.e2e.bars_page import (ANY_SHOWN, PAGE, XTERM, figures, place, point, thumb, turn,  # read and turned
                                 until_thumb)
from tests.e2e.bars_scenes import notches                                    # three notches, as on BASE
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import attach_full, command                         # the attached row's 80 lines; a command
from tests.e2e.shell_tab_page import TO_LIST                                 # the keys in the list

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REST_S = 1.6                                                                 # past the 500 ms and the fade
BASE = {                                                                     # BASE's figures, read with BASE's page
    "files": {"figures": {"cw": 360, "row": 336}, "notches": [0, 300]},
    "panel": {"figures": {"cw": 1000, "row": 600}, "notches": [0, 300]},
    "sessions": {"figures": {"cw": 360, "row": 360}, "notches": [0, 300]},
    "diff": {"figures": {"cw": 490, "row": 490}, "notches": [0, 300]},
    "file": {"figures": {"cw": 461, "row": 429}, "notches": [0, 300]},       # one more: no line at its right (row 151)
    "agent": {"figures": {"cw": 968, "row": 968}, "notches": [1740, 1440]},
    "drawer": {"figures": {"cw": 1000, "screen": 952, "cols": 136},
               "notches": ["61 w02662 w02663 w02664 w02665 w02666 w02667 w02668 w02669 w02670 w02671 w02672 w02673 "
                           "w02674 w02675 w02676 w02677 w02678 w02679 w02680 ",
                           "6 w02487 w02488 w02489 w02490 w02491 w02492 w02493 w02494 w02495 w02496 w02497 w02498 "
                           "w02499 w02500 w02501 w02502 w02503 w02504 w02505 w"]},  # rows of 1.15 (task p9c2e1)
    "tab": {"figures": {"cw": 1000, "screen": 952, "cols": 136},     # the Shell tab has no BASE: read before the bars
            "notches": ["w02409 w02410 w02411 w02412 w02413 w02414 w02415 w02416 w02417 w02418 w02419 w02420 "
                        "w02421 w02422 w02423 w02424 w02425 w02426 w02427 w02",
                        "02234 w02235 w02236 w02237 w02238 w02239 w02240 w02241 w02242 w02243 w02244 w02245 "
                        "w02246 w02247 w02248 w02249 w02250 w02251 w02252 w022"]},  # rows of 1.15 (task p9c2e1)
}
HIGHER = 8                                                                   # px the pane has more than on BASE: 24 of
                                                                             # the foot's room, less 16 for the top bar


def under_bar(region: str, places: list) -> list:
    """BASE's places as the bars move them, the distances kept: a subagent's view rests at its end, which is `HIGHER`
    px less far down; a shell has the rows it had (less than a row of 17 px more), the others rest at their top."""
    return [n - HIGHER for n in places] if region == "agent" else places     # its end; from the top: unmoved


WALK = ["000000c7"] + [f"sid:00000000-0000-4000-8000-0000000c000{n}" for n in (5, 4, 3, 2, 1, 1, 1, 2, 3, 4, 5)]
SELECTED_IN_VIEW = ("(() => { const b = document.querySelector('#sessions .rows > .list-body').getBoundingClientRect();"
                    " const r = document.querySelector('#sessions .row.selected, #sessions .row[aria-selected=\"true\"]');"
                    " if (!r) return false; const q = r.getBoundingClientRect();"
                    " return q.top >= b.top - 0.5 && q.bottom <= b.bottom + 0.5; })()")  # the selected row wholly seen
UNDER = ("((sel, xterm) => { const el = document.querySelector(sel), r = el.getBoundingClientRect();"
         " let x = r.right - 2, y = r.top + r.height / 2;"
         " const t = xterm ? el.querySelector('.xterm-scrollable-element > .scrollbar.vertical > .slider') : "
         "[...document.querySelectorAll('body > .scroll-bars > *')].find((e) => e.scroller === el);"
         " if (t && t.getBoundingClientRect().height > 0) { const b = t.getBoundingClientRect(); x = b.left + b.width / 2;"
         " y = b.top + b.height / 2; } const at = document.elementFromPoint(x, y);"
         " return !!at && !at.closest('.scroll-bars') && !at.closest('.scrollbar') && el.contains(at); })")  # B10: a
# press where the hidden thumb was last drawn (over the right edge of a row) reaches the region


async def region_checks(page, region: str) -> dict:
    """B2–B6, B9, B10 of one region, from rest; the region left at rest where it was."""
    out = {"rest": await figures(page, region)}                              # B4 at rest
    out["notches"] = await notches(page, region)                             # B5
    await asyncio.sleep(REST_S)                                              # at rest again
    await point(page, region, "centre")                                      # B3: hovered
    out["hover_s"] = await until_thumb(page, region, "shown", 0.6)           # shown
    out["hovered"], out["thumb"] = await figures(page, region), await thumb(page, region)  # B4 hovered; B6
    await point(page, region, "out")                                         # left
    out["left_s"] = await until_thumb(page, region, "gone", 1.5)             # gone
    await asyncio.sleep(REST_S)                                              # the hide settled
    await turn(page, region, down(region))                                   # B2: a wheel turn over it
    out["turn_s"] = await until_thumb(page, region, "shown", 0.3)            # shown
    out["scrolling"] = await figures(page, region)                           # B4 while scrolling
    await point(page, region, "out")                                         # the pointer moved out
    out["out_s"] = await until_thumb(page, region, "gone", 1.5)              # gone
    await point(page, region, "centre")                                      # resting over it
    await turn(page, region, -down(region))                                  # a turn back
    await asyncio.sleep(REST_S)                                              # past the 500 ms and the fade
    out["resting"] = (await thumb(page, region))["shown"]                    # still shown
    out["dragged"] = await dragged(page, region)                             # B9
    await point(page, region, "out")                                         # left
    await until_thumb(page, region, "gone", 1.5)                             # hidden
    out["under"] = await page.eval(f"{UNDER}({json.dumps(XTERM.get(region) or PAGE[region])}, "
                                   f"{json.dumps(region in XTERM)})")        # B10
    return out                                                               # for the judging


def down(region: str) -> int:
    """A turn away from where the region rests (a page region rests at its top; a shell and a subagent's view at their
    end)."""
    return 100 if region in PAGE and region != "agent" else -100             # one notch


async def dragged(page, region: str) -> list:
    """B9: the thumb shown (the pointer over the region), pressed in its middle, moved 40 px, released: the place
    before and after."""
    before, t = await place(page, region), await thumb(page, region)         # where it is; the thumb as drawn
    sel = XTERM.get(region) or PAGE[region]                                  # its box
    box = await page.eval(f"((sel, xterm) => {{ const el = document.querySelector(sel); const t = xterm ? "
                          f"el.querySelector('.scrollbar.vertical > .slider') : [...document.querySelectorAll("
                          f"'body > .scroll-bars > .shown')].pop(); const b = t.getBoundingClientRect(); "
                          f"return [b.left + b.width / 2, b.top + b.height / 2]; }})({json.dumps(sel)}, "
                          f"{json.dumps(region in XTERM)})")                 # the thumb's middle
    step = -40 if down(region) < 0 else 40                                   # away from where it rests
    for kind, y in (("mouseMoved", box[1]), ("mousePressed", box[1]), ("mouseMoved", box[1] + step / 2),
                    ("mouseMoved", box[1] + step), ("mouseReleased", box[1] + step)):  # a drag
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": box[0], "y": y, "button": "left",
                                                     "buttons": 1 if kind != "mouseReleased" else 0, "clickCount": 1})
        await asyncio.sleep(0.1)                                             # a person's pace
    await asyncio.sleep(0.3)                                                 # its scroll ends
    return [t["shown"], before != await place(page, region)]                 # shown, and moved


def judge(region: str, seen: dict, size: str) -> list:
    """The must-be-trues of one region, each failure named with its region."""
    fail, base, s = [], BASE[region], seen                                  # what failed; BASE; what was read
    # Catches (B4): a bar that takes width at rest, hovered or while scrolling (rows narrow, or the width jumps).
    if not s["rest"] == s["hovered"] == s["scrolling"] == base["figures"]:
        fail.append(f"{region}: B4 {s['rest']} / {s['hovered']} / {s['scrolling']} != {base['figures']}")
    # Catches (B5): a notch that moves by another distance than BASE's (a wheel listener of the bars).
    if s["notches"] != under_bar(region, base["notches"]):
        fail.append(f"{region}: B5 {s['notches']} != {under_bar(region, base['notches'])}")
    t = s["thumb"]                                                           # the thumb hovered
    # Catches (B6): a thumb of another colour or width than the role and the measure.
    if t["colour"] != t["dim"] or abs(t["width"] - float(size.rstrip("px"))) > 0.5:
        fail.append(f"{region}: B6 colour {t['colour']} (dim {t['dim']}), width {t['width']} (size {size})")
    # Catches (B2, B3): a thumb that never shows, shows late, never hides, or hides under a resting pointer.
    times = [s["hover_s"], s["left_s"], s["turn_s"], s["out_s"]]             # hovered, left, a turn, out (None: never)
    if None in times or not s["resting"]:
        fail.append(f"{region}: B2/B3 times {times} (hover ≤ 0.6, left ≤ 1.5, turn ≤ 0.3, out ≤ 1.5), resting "
                    f"{s['resting']}")
    # Catches (B9, B10): a thumb that cannot be dragged, or a hidden one that takes a press meant for the row.
    if s["dragged"] != [True, True] or s["under"] is not True:
        fail.append(f"{region}: B9 {s['dragged']}, B10 {s['under']}")
    return fail                                                              # empty when it holds


async def scene_checks(person, setup) -> dict:
    """One scene: its regions set up, B1 at rest, then each region's checks; B5's walk and B7 where they apply."""
    page, seen = person.page, {}                                             # page 1; what was read
    regions = await setup(person)                                            # brought to scroll
    for region in regions:                                                   # each region passed over once
        await point(page, region, "centre")                                  # its thumb made and shown
        await asyncio.sleep(0.2)                                             # a frame or two
        await point(page, region, "out")                                     # the pointer out
    await asyncio.sleep(REST_S)                                              # past every scroll of the setup
    seen["rest"] = await page.eval(ANY_SHOWN)                                # B1
    for region in regions:                                                   # each region
        seen[region] = await region_checks(page, region)                     # B2–B6, B9, B10
    await person.shot(f"bars-{regions[0]}")
    if setup is bars_scenes.crowd:                                           # the short window's list too
        await bars_scenes.short(person)                                      # Sessions at 1440×560, for the walk
                                                                             # (its list shows no thumb)
        seen["walk"] = await walk(person)                                    # B5: ↑↓
    seen["size"] = await page.eval("getComputedStyle(document.body).getPropertyValue('--bar-size').trim()")
    return seen                                                              # for the assertions


async def walk(person) -> list:
    """Sessions: the keys in the list, ↓ eight times then ↑ four: the selection after each, and whether it is
    wholly in view."""
    page, seen = person.page, []                                             # page 1; each press
    await page.eval(TO_LIST)                                                 # the keys in the list
    for key in ["ArrowDown"] * 8 + ["ArrowUp"] * 4:                          # the walk
        await person.key(key)                                                # pressed
        await asyncio.sleep(0.3)                                             # its row brought into view
        seen.append([await page.eval("window.__ade.state().view.selected"), await page.eval(SELECTED_IN_VIEW)])
    return seen                                                              # for the judging


def assert_scene(seen: dict, regions: "tuple[str, ...]") -> None:
    """B1 and every region's must-be-trues."""
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (B1): a thumb drawn at rest.
    assert seen["rest"] == {"page": 0, "xterm": 0}
    fail = [f for region in regions for f in judge(region, seen[region], seen["size"])]  # every region's
    assert fail == [], fail


@pytest.mark.parametrize("scene, setup, regions", [
    ("crowd", bars_scenes.crowd, ("panel",)),
    ("diff_many", bars_scenes.diff_many, ("diff", "file")),
    ("agent_view", bars_scenes.agent_view, ("agent",)),
    ("shell", bars_scenes.shells, ("drawer", "tab")),
])
def test_each_region_shows_a_thin_bar_only_while_scrolled_or_hovered(tmp_path, request, scene, setup, regions):
    """B1–B6, B9, B10 per region; B5's ↑↓ walk on Sessions."""
    seen = run_pair(tmp_path, request, (scene,), lambda person, _app: scene_checks(person, setup))  # one run
    assert_scene(seen, regions)                                              # judged
    if scene == "crowd":                                                     # the walk of the list's keys
        # Catches (B5): ↑↓ walking the list otherwise than on BASE, or a selected row left out of view.
        assert [k for k, _ in seen["walk"]] == WALK and all(v for _, v in seen["walk"])


async def fits_checks(person, _app) -> dict:
    """B7: the look's eight rows (they fit at 1440×900) at rest, hovered and right after a turn."""
    page, seen = person.page, {}                                             # page 1; what was read
    await bars_scenes.unfolded(person, "0000000d")                           # the manager, a running row
    seen["fits"] = await page.eval(f"(e => e.scrollHeight <= e.clientHeight)(document.querySelector({PAGE['sessions']!r}))")
    for step in ("rest", "hovered", "turned"):                               # B7
        if step == "hovered":                                                # the pointer over the list
            await point(page, "sessions", "centre")
        if step == "turned":                                                 # a turn over it
            await turn(page, "sessions", 100)
        await asyncio.sleep(0.2)                                             # a frame or two
        seen[step] = await page.eval(ANY_SHOWN)                              # none
    return seen                                                              # for the assertions


async def term_checks(person, _app) -> dict:
    """B8: the attached row's screen of 80 lines (taller than the pane), the pointer over it, a turn up."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the manager at 1440×900
    await attach_full(person)                                                # its 80 lines drawn
    await point(page, "term", "centre")                                      # over the terminal
    await turn(page, "term", -100)                                           # a turn up
    await asyncio.sleep(0.3)                                                 # a frame or two
    return {"term": await thumb(page, "term"), "any": await page.eval(ANY_SHOWN)}  # none


def test_content_that_fits_shows_no_bar(tmp_path, request):
    """B7 on the look's list."""
    seen = run_pair(tmp_path, request, ("look",), fits_checks)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches (B7): a thumb drawn over a list that has nothing to scroll.
    assert seen["fits"] is True and seen["rest"] == seen["hovered"] == seen["turned"] == {"page": 0, "xterm": 0}


def test_the_sessions_terminal_shows_no_bar(tmp_path, request):
    """B8 on the scene `pane`, whose attached row draws 80 lines."""
    seen = run_pair(tmp_path, request, ("pane",), term_checks)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches (B8): a bar in the session's terminal (a history kept there, which Claude Code's view never needs).
    assert seen["term"]["shown"] is False and seen["any"] == {"page": 0, "xterm": 0}


async def closed_under_the_pointer(person, setup, region: str, close, again) -> dict:
    """B11: the pointer resting over a region with no scroll's timer left, the region closed by `close` and shown once
    more by `again`; every thumb seen in between."""
    page = person.page                                                       # page 1
    await setup(person)                                                      # brought to scroll
    await point(page, region, "centre")                                      # hovered
    seen = {"hover_s": await until_thumb(page, region, "shown", 0.6)}
    await asyncio.sleep(REST_S)                                              # nothing left that asks for a frame
    seen["resting"] = await page.eval(ANY_SHOWN)                             # its own
    await close(person)                                                      # with the pointer left alone
    await asyncio.sleep(0.2)                                                 # a few frames, less than a fade
    seen["closed"] = await page.eval(ANY_SHOWN)
    await again(person)                                                      # the same region
    await asyncio.sleep(0.2)                                                 # drawn
    await point(page, region, "edge")                                        # the pointer moves over it
    seen["again_s"] = await until_thumb(page, region, "shown", 0.6)
    return seen


@pytest.mark.parametrize("scene, setup, region, close, again", [
    ("crowd", bars_scenes.crowd, "panel", lambda person: person.key("Escape"),
     lambda person: person.page.eval(bars_scenes.HELP)),
    ("diff_many", bars_scenes.diff_many, "diff", lambda person: command(person.page, "tab", {"tab": "session"}),
     lambda person: command(person.page, "tab", {"tab": "diff"})),
])
def test_a_region_that_closes_takes_its_thumb_with_it(tmp_path, request, scene, setup, region, close, again):
    checks = lambda person, _app: closed_under_the_pointer(person, setup, region, close, again)
    seen = run_pair(tmp_path, request, (scene,), checks)                     # one run
    print(f"seen: {region}: {json.dumps(seen)}")                             # every value, before any is judged
    # Catches: a panel closed with Esc whose thumb stays over the session until the mouse is moved.
    assert seen["resting"] == {"page": 1, "xterm": 0} and seen["closed"] == {"page": 0, "xterm": 0}
    assert None not in (seen["hover_s"], seen["again_s"])                    # and none that never comes back
