"""«waiting», in headless Chrome on the fake app with the scene `waiting`: the row `BUILD` ends its turn while a program
that it started runs on, its list saying `working` and `busy` all the while. It is «ready» first, without a notice; once
it was looked at it says «waiting» under a round dot in the palette's deep violet, whose halo breathes in step with a
working one's, in that violet; «Working»
leaves it out; what a screen reader hears and what the box says are the same; Help's legend has its line. `CUT`, which
its person stopped, waits too and was never ready.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_waiting.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import attach                                     # a row in the pane
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_look import ROLE                                         # a role variable as the page draws it
from tests.e2e.test_notify_page import install, restart                      # the stand-in; a row moved on
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waiting import BUILD, CUT, HERE, NEEDS, WORKS        # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = """((key) => { const e = document.querySelector(`#sessions .row[data-key="${key}"]`), d = e.querySelector('.dot');
  const s = window.__ade.state(), r = s.rows.find((one) => one.key === key);
  return {cls: d.className, glyph: d.textContent, colour: getComputedStyle(d).color, words: e.querySelector('.words').textContent,
    orange: e.querySelector('.words').className, moves: d.getAnimations({subtree: true}).length,
    begins: d.getAnimations({subtree: true}).map((a) => [a.animationName, a.startTime % 2400]), own: getComputedStyle(d).textShadow,
    layer: getComputedStyle(d, '::after').content, glow: getComputedStyle(d, '::after').textShadow.split(' 0px')[0], said: e.getAttribute('aria-label'),
    hint: r.hint, raw: [r.state, r.status], events: s.events.map((one) => one.key)}; })"""  # a row as drawn
SAYS = "window.__ade.state().rows.some((r) => r.key === '%s' && r.words === '%s')"
HALO = """(() => { const e = document.body.appendChild(document.createElement('i')); e.style.color =
  'color-mix(in srgb, var(--waiting) 80%, transparent)'; const c = getComputedStyle(e).color; e.remove(); return c; })()"""
DRAWN = "[...document.querySelectorAll('#sessions .row')].map((r) => r.dataset.key)"
LEGEND = """[...document.querySelectorAll('.panel-help .help-legend .help-row')].map((e) => [e.firstElementChild.textContent,
  e.firstElementChild.className, getComputedStyle(e.firstElementChild).color, e.lastElementChild.textContent])"""


async def checks(person, _app) -> dict:
    """Both turns end; looked at; the filter; Help."""
    page, seen = person.page, {}
    await install(person, "granted")                                         # no desktop notification ever made
    await unfolded(person)
    await attach(page, HERE)                                                 # another row looked at
    await until(page, SAYS % (BUILD, "working"), 10.0)
    seen["violet"] = await page.eval(f"{ROLE}('waiting')")
    seen["halo"] = await page.eval(HALO)
    seen["works"] = await page.eval(f"{ROW}('{WORKS}')")
    await restart(page, BUILD); await restart(page, CUT)                     # both turns end
    await until(page, SAYS % (CUT, "waiting"), 10.0)
    await until(page, SAYS % (BUILD, "ready"), 10.0)
    seen["ready"], seen["cut"] = await page.eval(f"{ROW}('{BUILD}')"), await page.eval(f"{ROW}('{CUT}')")
    await attach(page, BUILD)                                                # looked at
    await until(page, SAYS % (BUILD, "waiting"), 10.0)
    await attach(page, HERE)
    await until(page, f"{ROW}('{BUILD}').cls === 'dot waits'", 5.0)
    seen["waits"] = await page.eval(f"{ROW}('{BUILD}')")
    await person.shot("waiting-list")
    assert (await command(page, "filter", {"text": ""}))["ok"]
    assert (await command(page, "filter-working", {"on": True}))["ok"]       # «Working»
    seen["working"] = sorted(await until(page, f"(k => k.length < 5 && k)({DRAWN})", 5.0))
    assert (await command(page, "filter-working", {"on": False}))["ok"] and (await command(page, "filter", {}))["ok"]
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # `?`'s action
    await until(page, "document.querySelectorAll('.panel-help .help-legend .help-row').length >= 8", 10.0)
    seen["legend"] = await page.eval(LEGEND)
    return seen


def test_a_session_that_waits_for_its_own_program_says_so(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, ("waiting",), checks)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    hint = "waiting: its turn is over, and what it started runs on; it goes on by itself once that has ended"
    # Catches: «working» while only a program runs on; a ring, a grey dot; one that stands still, or glows still as if it
    # called; a halo in the accent; a breath out of step; an orange word.
    for one in (seen["waits"], seen["cut"]):
        assert (one["cls"], one["glyph"], one["colour"]) == ("dot waits", "●", seen["violet"])
        assert (one["begins"], one["layer"], one["own"]) == ([["breath", 0]], '"●"', "none") and one["glow"] != seen["works"]["glow"]
        assert one["glow"] == seen["halo"]
        assert "waiting" in one["words"] and "orange" not in one["orange"] and one["hint"] == hint
        assert ", waiting, " in one["said"] and one["raw"] == ["working", "busy"]
    assert (seen["works"]["cls"], seen["works"]["glyph"]) == ("dot alive", "●") and seen["works"]["raw"] == ["working", "busy"]
    # Catches: a turn whose end nobody is shown; a notice for a session that goes on by itself.
    assert seen["ready"]["cls"] == "dot ready" and seen["ready"]["glyph"] == "●"
    assert not {BUILD, CUT} & set(seen["waits"]["events"])
    assert seen["working"] == sorted([NEEDS, WORKS]) or seen["working"] == sorted([NEEDS, WORKS, HERE])  # the selected one
    assert ["●", "help-name dot waits", seen["violet"], "waiting: its turn is over, what it started runs on"] in seen["legend"]
