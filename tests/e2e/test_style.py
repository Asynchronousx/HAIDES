"""The setting «Style», retro or minimal (`js/cells`, `js/line_signs`, `js/cerberus_lines`; its line: `js/settings_look`),
in headless Chrome on the fake app with thirty sessions of five CLIs, one of them leading. No session is started.

1. Chosen by its line in Settings, every sign on the page is a drawing of thin lines, all equally thick, and back again
   one of cells: the CLIs' own and Cerberus with the others, with nothing loaded again. Nothing in the window moves: at
   zoom 100 and 140 each element stands where it stood, each sign in the box it had.
2. What is opened later has them: the box of the accounts, the menu of a row; and so has the window of a session of its
   own, that changes with the first.
3. Under the pointer a sign of lines grows, one of cells is never stretched. Cerberus' eyes are red where he leads.
4. In the switcher's box the marked line's ground is flat to its end.
5. The line in Settings shows three signs of each kind before its word, whatever is chosen; a reader is told a choice of
   two and which one is made, and no sign; a press leaves the keys with the panel, whose Escape closes it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_style.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import own_page                                    # the window of a session of its own
from tests.e2e.lead_page import ROLE, ROWS, SCENES, in_front, leads          # five CLIs; who leads; a palette's colour
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.peek_page import move                                         # the pointer
from tests.e2e.reader_page import heard                                      # the page as a reader is given it
from tests.e2e.settings_page import click, into_view                         # a real press; a line in view
from tests.e2e.switcher_page import SHUT, chord, opened                      # the session switcher
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PLACES = """[...document.body.querySelectorAll('*')].filter((e) => (e.localName === 'svg' || !e.closest('svg')) && e.getClientRects().length)
  .map((e) => { const r = e.getBoundingClientRect(); return [e.dataset.icon || `${e.localName}.${[...e.classList].join('.')}`,
    ...[r.left, r.top, r.width, r.height].map((v) => Math.round(v * 100) / 100)]; })"""  # each element, where it stands
HANDS = """((of) => [...document.querySelectorAll(`${of} svg.cells`)].filter((e) => e.getClientRects().length).map((e) => [
  e.dataset.icon, e.querySelector('.lines') ? +e.querySelector('.lines').getAttribute('stroke-width') : 0,
  e.querySelectorAll('.cells-rest').length, e.classList.contains('lined')]))"""  # each sign: a line's weight, 0 in cells
STYLE = ".settings-box-look [aria-label='Style']"                            # the line's end in Settings
CHOICES = f"""[...document.querySelectorAll("{STYLE} .settings-btn")].map((e) => [e.innerText.trim(), e.classList.contains('chosen'),
  [...e.querySelectorAll('svg')].map((s) => [s.dataset.icon, s.classList.contains('lined'), s.getAttribute('aria-hidden')])])"""
SIGNS = ["search", "folder", "clis"]                                         # what each choice shows
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)"  # as `,` opens it
CLOSED = "!document.querySelector('.panel-settings')?.getClientRects().length"
PLUS = """(() => { const e = document.querySelector('#sessions .section-head .ctl svg[data-icon="plus"]'), c = getComputedStyle(e);
  const r = e.closest('.ctl').getBoundingClientRect(); return { at: [r.left + r.width / 2, r.top + r.height / 2], grown: c.transform }; })()"""
EYES = """[...document.querySelectorAll('.lead-ctl .lines-eye')].filter((e) => e.getClientRects().length).map((e) => getComputedStyle(e).stroke)"""
MARKED = """(() => { const c = getComputedStyle(document.querySelector('.switcher .marked')), e = document.querySelector('.switch-end');
  return [c.backgroundImage === 'none', getComputedStyle(e).display === 'none']; })()"""  # flat; no loose cells


async def chosen(person, style: str) -> None:
    """The style chosen by a real press on its line in Settings, which is closed again by Escape: the keys stayed there."""
    page = person.page
    await page.eval(OPEN); await into_view(page, f"{STYLE} .settings-btn", style)
    await click(person, f"{STYLE} .settings-btn", style)
    await until(page, f"window.__ade.state().settings.values.style === {json.dumps(style)}")
    await person.key("Escape"); await until(page, CLOSED)
    await move(page, 700, 500); await settle(0.4)                            # nothing answers there


async def both(person, zoom: int) -> dict:
    """The window in one style and in the other, at a zoom: where each thing stands, how each sign is drawn."""
    page, seen = person.page, {}
    await command(page, "zoom", {"percent": zoom})
    for style in ("retro", "minimal"):
        await chosen(person, style)
        seen[style] = {"places": await page.eval(PLACES), "hands": await page.eval(f"{HANDS}('body')")}
        await person.shot(f"style-{style}-{zoom}")
    return seen


async def later(person, page, seen: dict) -> None:
    """With thin lines chosen: a menu, the accounts' box, the switcher, the pointer, and a session's own window."""
    await page.eval("document.querySelector('#sessions .row').dispatchEvent(new MouseEvent('contextmenu', "
                    "{bubbles: true, cancelable: true, clientX: 200, clientY: 200}))")
    await until(page, "document.querySelector('.popup-menu')?.getClientRects().length"); await person.key("Escape")
    await click(person, "#topbar .ctl:has([data-icon='user'])")
    await until(page, f"{HANDS}('#tb-menu').length > 3"); await settle(0.3)  # painted once
    seen["box"] = await page.eval(f"{HANDS}('#tb-menu')")
    await person.key("Escape")
    seen["pointer"] = {}
    for style in ("retro", "minimal"):
        await command(page, "style", {"value": style}); await move(page, 700, 500); await settle(0.4)
        at = (await page.eval(PLUS))["at"]; await move(page, *at); await settle(0.4)
        seen["pointer"][style] = (await page.eval(PLUS))["grown"]; await move(page, 700, 500)
        await chord(page); await opened(page); await settle(0.3); seen[f"marked {style}"] = await page.eval(MARKED)
        await person.key("Escape"); await until(page, SHUT)
    seen["eyes"] = [await page.eval(EYES), await page.eval(f"{ROLE}('red')")]


async def own_window(person, key: str) -> list:
    """The signs of a session's own window, opened with thin lines chosen, then with the other style chosen beside it."""
    page, out = await own_page(person, key), []
    out.append(await page.eval(f"{HANDS}('body')"))
    await command(person.page, "style", {"value": "retro"})
    await until(page, "!document.documentElement.dataset.style"); await settle(0.4)
    return [*out, await page.eval(f"{HANDS}('body')")]


async def checks(person, _app) -> dict:
    """One window: both styles at two zooms, what opens later, the line itself, a second window."""
    page, seen = person.page, {}
    await page.viewport(1440, 900); await unfolded(person)
    rows = await page.eval(ROWS); await leads(page, rows["lead"])
    seen["at"] = {str(zoom): await both(person, zoom) for zoom in (140, 100)}
    await later(person, page, seen)
    await page.eval(OPEN); seen["line"] = {}
    for style in ("retro", "minimal"):
        await into_view(page, f"{STYLE} .settings-btn", style); await click(person, f"{STYLE} .settings-btn", style)
        await until(page, f"window.__ade.state().settings.values.style === {json.dumps(style)}"); await settle(0.2)
        seen["line"][style] = await page.eval(CHOICES)
    await person.shot("style-line")
    seen["heard"] = await heard(page, f"{STYLE}, {STYLE} .settings-btn, {STYLE} svg")
    await person.key("Escape"); await until(page, CLOSED)
    await in_front(page, rows["next"]); seen["own"] = await own_window(person, rows["next"])
    return seen


def test_one_choice_draws_every_sign_and_moves_nothing(tmp_path, request):
    seen = run_pair(tmp_path, request, (*SCENES, "apart"), checks)           # one run; a parent that has windows
    print(json.dumps({k: v for k, v in seen.items() if k != "at"}))          # before any is judged
    for zoom, one in seen["at"].items():
        retro, lined = one["retro"], one["minimal"]
        # Catches: a sign that stays as it was drawn first; a CLI's own, or Cerberus, that has one hand alone.
        assert {name for name, *_ in retro["hands"]} == {name for name, *_ in lined["hands"]} >= {"cli", "lead", "plus"}
        assert all(how == [0, 1, False] for _, *how in retro["hands"]), (zoom, retro["hands"])
        # Catches: two weights side by side, by each sign's own box.
        assert all(how == [2 if zoom == "140" else 1, 0, True] for _, *how in lined["hands"]), (zoom, lined["hands"])
        # Catches: a box of another size, a line pushed on by it, a word that is somewhere else.
        moved = [(a, b) for a, b in zip(retro["places"], lined["places"]) if a != b]
        assert len(retro["places"]) == len(lined["places"]) > 300 and moved == [], (zoom, moved[:5])
    # Catches: a menu that is built with the hand of the start; the box of the accounts too.
    assert seen["box"] and all(lined for *_, lined in seen["box"]), seen["box"]
    # Catches: cells stretched under the pointer, or a line drawing that no longer answers it.
    assert seen["pointer"] == {"retro": "none", "minimal": "matrix(1.15, 0, 0, 1.15, 0, 0)"}
    assert seen["marked retro"] == [False, False] and seen["marked minimal"] == [True, True]
    # Catches: eyes in the words' colour while he leads.
    assert len(seen["eyes"][0]) == 4 and set(seen["eyes"][0]) == {seen["eyes"][1]}
    line_and_windows(seen)


def line_and_windows(seen: dict) -> None:
    """5, and the second window of 2."""
    for style, choices in seen["line"].items():
        # Catches: a choice whose signs change with the window, so that both look alike.
        assert [(word, on, [name for name, *_ in signs]) for word, on, signs in choices] == [
            (word, word == style, SIGNS) for word in ("retro", "minimal")], (style, choices)
        assert [[lined for _, lined, _ in signs] for *_, signs in choices] == [[False] * 3, [True] * 3], (style, choices)
        assert all(hidden == "true" for *_, signs in choices for *_, hidden in signs)
    group, *buttons = [one for one in seen["heard"] if one["role"]]
    # Catches: a choice that is seen alone; a sign read out before each word.
    assert (group["role"], group["name"]) == ("radiogroup", "Style")
    assert [(b["role"], b["name"], b["checked"]) for b in buttons] == [("radio", "retro", False), ("radio", "minimal", True)]
    # Catches: a window of its own that keeps the hand of the moment it was opened.
    first, then = seen["own"]
    assert first and all(lined for *_, lined in first) and then and not any(lined for *_, lined in then)
