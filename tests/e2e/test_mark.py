"""The HAIDES mark always shown (the person: «the logo should be always visible somewhere»), in headless Chrome on the
fake app with the scene `whole`. Every press is a real one; no session is started.

G1. The mark is shown, inside the window and the topmost thing at its middle, in the manager, the help panel open,
    the bar folded, the session alone at rest and after a move, and at 1280×800; one mark at a time, always in the
    window's top bar, at its left end (33, 6: its ink on the word SESSIONS), its drawing 24 px. The line over the
    session `#controls` holds help and the fold only.
G2. The lit square is filled with the accent and the rest with dim; its aura's filter lies in its own drawing; after
    `palette dark` the lit square takes that palette's accent.
G3. A real press on the mark, with the session alone and in the manager, opens About; the press itself moves no focus.
G4. With the session alone at rest (no move for more than two seconds) help and the way back are shown in the top
    bar, and at the way back's middle the topmost thing is the way back itself.
G5. While a file takes the centre's place (the file alone; a 1000×800 window with a file open) the mark stays in the
    top bar, the only mark on screen, and a real press opens About; the file's head holds no mark in any layout.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_mark.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.identity_page import ABOUT_OPEN, CONTROLS, HELP_OPEN, KEYS, held_press, marks  # the shared probes
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.peek_page import attach_guide, move                           # the guide attached; the pointer
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ALONE = "document.getElementById('app').hasAttribute('data-alone')"           # the session alone
MANAGER = "!document.getElementById('bar').hidden && !document.getElementById('app').hasAttribute('data-alone')"
IN_FILE = "document.querySelectorAll('#filepane .mark-ctl').length"           # marks in the file's head
REST = """(() => { const el = (s) => document.querySelector(s), b = el('#topbar .tb-back').getBoundingClientRect();
  const vis = (s) => !!el(s) && !el(s).closest('[hidden]') && getComputedStyle(el(s)).visibility;
  return {help: vis('#topbar .tb-help'), back: vis('#topbar .tb-back'),
    spot: !!document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2).closest('.tb-back')}; })()"""
FILL = """(() => { const svg = document.querySelector('#topbar .mark-ctl svg.mark-svg');
  const lit = svg.querySelector('.mark-lit'), rest = svg.querySelector('.mark-rest');
  const id = ((lit.getAttribute('filter') || '').match(/^url\\(#(.+)\\)$/) || [])[1];
  return {lit: getComputedStyle(lit).fill, rest: getComputedStyle(rest).fill, overflow: getComputedStyle(svg).overflow,
    own: !!id && !!svg.querySelector(`filter[id="${id}"]`), unique: !!id && document.querySelectorAll(`[id="${id}"]`).length === 1}; })()"""


async def esc_closes(person) -> None:
    """Esc in the open panel; wait until the panel is gone."""
    await person.key("Escape")                                               # its own close
    await until(person.page, "document.getElementById('panel').hidden", 5.0)  # gone
    await asyncio.sleep(0.4)                                                 # drawn


async def layouts(person, _app) -> dict:
    """The session alone at rest and after a move, a press on the mark; the manager, a press there; the help panel,
    the bar folded, 1280×800; the fills, then `palette dark`."""
    page, seen = person.page, {}                                             # the page; per layout
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # every wing hidden: the session alone
    await until(page, ALONE); await asyncio.sleep(2.6)                       # no move for more than two seconds
    seen["rest"] = [await marks(person), await page.eval(REST)]              # G4, G1
    await move(page, 700, 400); await asyncio.sleep(0.4)                     # the pointer moves
    seen["awake"] = await marks(person)                                      # G1
    await person.shot("mark-01-alone")
    alone = seen["awake"][0]["centre"] if seen["awake"] else [45, 18]        # the bar's mark
    await page.eval("(window.__ade.focus(), 1)"); await asyncio.sleep(0.3)  # the keys in the terminal
    seen["alone_press"] = [await page.eval(KEYS), await held_press(person, *alone),
                            bool(await until(page, ABOUT_OPEN, 5.0))]        # G3: before, while down, opened
    await esc_closes(person)                                                 # back to the session alone
    await person.key("q", CTRL); await until(page, MANAGER, 5.0); await asyncio.sleep(0.6)  # the manager
    seen["manager"] = [await marks(person), await page.eval(CONTROLS)]       # G1
    await person.shot("mark-02-manager")
    line = seen["manager"][0][0]["centre"] if seen["manager"][0] else [45, 18]  # the bar's mark
    seen["manager_press"] = [await page.eval(KEYS), await held_press(person, *line), bool(await until(page, ABOUT_OPEN, 5.0))]
    seen["about_open"] = await marks(person)                                 # the bar's mark over About
    await esc_closes(person)                                                 # closed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")
    await until(page, HELP_OPEN, 5.0); await asyncio.sleep(0.4)
    seen["help"] = await marks(person)                                       # G1, a panel open
    await esc_closes(person)                                                 # closed
    await command(page, "wing", {"wing": "bar", "shown": False}); await until(page, "document.getElementById('bar').hidden")
    await asyncio.sleep(0.6)
    seen["folded"] = await marks(person)                                     # G1, the bar folded
    await command(page, "wing", {"wing": "bar", "shown": True}); await until(page, MANAGER, 5.0)
    await page.viewport(1280, 800); await asyncio.sleep(0.8)                 # a smaller window
    seen["1280"] = await marks(person)                                       # G1
    await page.viewport(1440, 900); await move(page, 700, 400); await asyncio.sleep(0.6)  # off the mark: it answers there
    seen["fill"] = [await page.eval(FILL), await page.eval(f"{ROLE}('accent')"), await page.eval(f"{ROLE}('dim')")]  # G2
    assert (await command(page, "palette", {"name": "dark"}))["ok"]          # another palette
    await until(page, "window.__ade.state().settings.values.palette === 'dark'", 5.0); await asyncio.sleep(0.4)
    seen["dark"] = (await page.eval(FILL))["lit"]                            # G2
    return seen                                                              # for the assertions


def one_mark(found: list, where: str, box: "list | None" = None) -> None:
    """Exactly one mark shown, at `where`, 24 px, inside the window, the topmost thing at its middle (and at `box`)."""
    assert len(found) == 1, found                                            # one at a time, never two
    m = found[0]                                                             # the one
    assert (m["where"], m["name"], m["drawing"], m["inside"], m["topmost"]) == (where, "About HAIDES", [24, 24], True,
                                                                                 True), m
    assert box is None or m["box"] == box, m


def test_the_mark_stands_in_every_layout_and_opens_about(tmp_path, request):
    """G1–G4: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), layouts)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (G4): help or the way back hidden at rest (the person: controls that come and go read as a bug), or the
    # way back's spot covered.
    assert seen["rest"][1] == {"help": "visible", "back": "visible", "spot": True}
    # Catches (G1): the mark missing, hidden under something, two at once, moved, or drawn at another size.
    for layout in ("awake", "about_open", "help", "folded", "1280"):         # a move, a panel, folded, smaller
        one_mark(seen[layout], "bar", [33, 6, 24, 24])
    one_mark(seen["rest"][0], "bar", [33, 6, 24, 24]); one_mark(seen["manager"][0], "bar", [33, 6, 24, 24])
    assert seen["manager"][1] == ["Let this session lead the others", "Help: what each part does", "Session alone"]  # the line: no mark
    # Catches (G3): a press that opens nothing, or one that takes the focus (Esc would then hand the keys elsewhere).
    assert seen["alone_press"] == ["terminal", "terminal", True]
    assert seen["manager_press"] == ["list", "list", True]
    # Catches (G2): the flame drawn in another role, the rest not dim, an aura whose filter lies in another drawing
    # (a `url(#…)` into a hidden SVG draws nothing), a clipped glow, or a lit square that ignores the palette.
    fill, accent, dim = seen["fill"]                                         # as drawn; the roles
    assert (fill["lit"], fill["rest"], fill["own"], fill["unique"], fill["overflow"]) == (accent, dim, True, True,
                                                                                          "visible")
    assert seen["dark"] == "rgb(102, 217, 239)"                              # dark's accent, #66d9ef


async def file_centre(person, _app) -> dict:
    """A file beside the session; alone; a press on its mark; a 1000×800 window with the file open."""
    page, seen = person.page, {}                                             # the page; per layout
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the guide selected
    await person.key("q", CTRL); await until(page, MANAGER, 5.0)             # the manager
    assert (await command(page, "open-file", {"path": "guide/build.py"}))["ok"]  # a file of the guide
    await until(page, "(e => !!e && e.offsetWidth > 0)(document.getElementById('filepane'))", 5.0)
    await asyncio.sleep(0.6)
    seen["beside"] = [await marks(person), await page.eval(IN_FILE)]         # the bar's alone
    assert (await command(page, "centre"))["ok"]                             # the file alone
    await until(page, "document.getElementById('app').hasAttribute('data-file-only')", 5.0); await asyncio.sleep(0.6)
    seen["alone"] = [await marks(person), await page.eval(IN_FILE)]          # G5
    await person.shot("mark-03-file-alone")
    m = seen["alone"][0][0]["centre"] if seen["alone"][0] else [0, 0]        # the bar's mark
    await (await person.front()).mouse(*m)                                   # a real press
    seen["press"] = [bool(await until(page, ABOUT_OPEN, 5.0)), await marks(person)]  # About; the pane takes it back
    await esc_closes(person)                                                 # closed: the file alone again
    assert (await command(page, "centre"))["ok"]                             # the file beside again
    await page.viewport(1000, 800)                                           # narrow: the file takes the centre
    await until(page, "document.getElementById('app').hasAttribute('data-file-only')", 5.0); await asyncio.sleep(0.8)
    seen["narrow"] = [await marks(person), await page.eval(IN_FILE)]         # G5
    await person.shot("mark-04-file-narrow")
    return seen                                                              # for the assertions


def test_the_mark_stands_in_the_files_head_while_a_file_takes_the_centre(tmp_path, request):
    """G5: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), file_centre)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a mark in the file's head (two marks), or none in the bar while a file takes the centre (the line is
    # hidden then), or a press that opens nothing.
    for case in ("beside", "alone", "narrow"):                               # the file beside, alone, narrow
        one_mark(seen[case][0], "bar", [33, 6, 24, 24])
        assert seen[case][1] == 0, case                                      # none in the file's head
    assert seen["press"][0] is True
    one_mark(seen["press"][1], "bar")                                        # a panel takes the pane back
