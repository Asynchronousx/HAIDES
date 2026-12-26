"""New session's sessions that run elsewhere, under its line «or resume one», follow while the panel is open (`js/panel_elsewhere`), in headless
Chrome at 1440×900 on the fake app with the scene `elsewhere_moves`. No session is started.

F1. Nothing elsewhere: no section, and the line names the agent view alone. Two appear: the line counts them, the
    section is there with no press; the panel's parts above it keep their places and the keys theirs.
F2. The keys on the second; another comes before both: the highlight stays on its session. That one ends: the highlight is
    on the one beside it. The last ones end: the section goes, the keys back above it.
F3. The same answer draws nothing. The page asks about once a second, never while the window is not visible, and no more
    once the panel is closed. A refusal that comes each second is said once.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_elsewhere_follows.py [--shots DIR]
"""
import asyncio                                                               # seconds that pass
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.new_session_page import NEW                                   # New session, as it is drawn
from tests.e2e.resume_page import OPEN_NEW, said, to_line, unfold_resume     # the line, pressed open
from tests.e2e.test_elsewhere_page import DRAWN, FOCUS, ROWS                 # the section, as drawn
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.elsewhere import INVOICES, SHOP                      # two of them
from tests.fakes.scenes.elsewhere_moves import LATE                          # the one that comes later

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PLACES = """[...document.querySelectorAll('#panel :is(.new-box, .new-box *, .resume-line)')].filter((e) => e.getClientRects().length)
  .map((e) => { const r = e.getBoundingClientRect(); return [e.tagName, Math.round(r.left), Math.round(r.top)]; })"""  # over it
WATCH = """(() => { window.__drawn = 0; new MutationObserver((all) => { window.__drawn += all.length; })
  .observe(document.querySelector('#panel .panel-elsewhere'), { subtree: true, childList: true, attributes: true, characterData: true }); return 1; })()"""
REFUSE = """(() => { const f = window.fetch; window.fetch = (url, opts) => { let b = null;
  try { b = JSON.parse((opts && opts.body) || 'null'); } catch (e) {}
  return window.__refuse && b && b.name === 'elsewhere' ? (window.__refused = (window.__refused || 0) + 1, Promise.resolve(new Response(
    JSON.stringify({ ok: false, error: 'made-up: the list could not be read' }), { headers: { 'Content-Type': 'application/json' } }))) : f(url, opts); };
  window.__says = []; new MutationObserver(() => { const e = document.querySelector('#keymenu .said'); const t = e ? e.textContent : '';
    if (t && t !== window.__says.at(-1)) window.__says.push(t); if (!t) window.__says.push(''); })
    .observe(document.getElementById('keymenu'), { subtree: true, childList: true, characterData: true }); return 1; })()"""
SIGHT = "(Object.defineProperty(document, 'hidden', { configurable: true, get: () => %s }), 1)"  # what the page is told


async def step(page, count: int) -> list:
    """One step on in the scene; the rows once there are `count`."""
    assert (await command(page, "restart", {"session": "00000001"}))["ok"]
    await until(page, f"document.querySelectorAll('#panel .elsewhere-row').length === {count}", 10.0); await settle(0.2)
    return [[r[0], r[4]] for r in await page.eval(ROWS)]                     # which; lit or not


async def asked(page, seconds: float) -> int:
    """How often the page asks in some seconds."""
    await page.eval(TAKE); await asyncio.sleep(seconds)
    return [n for n, _a in await page.eval(TAKE)].count("elsewhere")


async def checks(person, _app) -> dict:
    """F1, F2, F3."""
    page, seen = person.page, {}
    await unfolded(person); await page.eval(SENT); await page.eval(REFUSE)
    await page.eval(OPEN_NEW); await until(page, "!!document.querySelector('#panel .panel-elsewhere')", 10.0); await settle(1.5)
    seen["line"] = [await said(page, "agent view")]; await unfold_resume(person); await to_line(person)
    seen["none"] = await page.eval(DRAWN); before = [await page.eval(PLACES), await page.eval(FOCUS)]
    seen["two"] = await step(page, 2); seen["still"] = [await page.eval(PLACES), await page.eval(FOCUS)] == before
    seen["line"].append((await page.eval(NEW))["resume"])
    await person.shot("elsewhere-follows-two")
    await person.key("ArrowDown"); await person.key("ArrowDown"); await settle(0.2)  # on the second
    seen["on"] = [[r[0], r[4]] for r in await page.eval(ROWS)]
    seen["before it"] = await step(page, 3); seen["keys"] = (await page.eval(FOCUS)).split(" ")[0]
    await page.eval(WATCH); seen["asked"] = await asked(page, 5); seen["drawn"] = await page.eval("window.__drawn")
    await page.eval(SIGHT % "true"); await settle(0.5); seen["unseen"] = await asked(page, 3)
    await page.eval(SIGHT % "false"); seen["it left"] = await step(page, 2)
    await page.eval("(window.__refuse = true, window.__says.length = 0, 1)"); await asyncio.sleep(3.5)
    seen["refused"] = [await page.eval("window.__refused"), await page.eval("window.__says.filter((t) => t.includes('made-up')).length")]
    await page.eval("(window.__refuse = false, 1)"); seen["gone"] = [await step(page, 0), await page.eval(DRAWN), await page.eval(FOCUS)]
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden", 5.0); await settle(0.5)
    seen["closed"] = await asked(page, 3)
    return seen


def test_the_open_panel_follows_what_runs_elsewhere(tmp_path, request):
    """One run; every value read, then judged."""
    seen = run_pair(tmp_path, request, ("elsewhere_moves",), checks)
    print(json.dumps(seen, ensure_ascii=False))
    # Catches: a section that waits for the panel to be opened again, or one that moves what stands above it.
    assert seen["line"] == ["or open Claude Code's agent view", "or resume one2 elsewhere"], seen["line"]
    assert seen["none"] is False and seen["two"] == [[SHOP, False], [INVOICES, False]] and seen["still"] is True
    # Catches: a highlight kept by its place, keys taken away, a highlight lost with its session.
    assert seen["on"] == [[SHOP, False], [INVOICES, True]]
    assert seen["before it"] == [[LATE, False], [SHOP, False], [INVOICES, True]] and seen["keys"] == "elsewhere-list"
    assert seen["it left"] == [[LATE, False], [SHOP, True]]
    assert seen["gone"][:2] == [[], False] and seen["gone"][2].split(" ")[0] == "resume-line"                       # Catches: keys nowhere
    # Catches: a list drawn again each second, questions that pile up, go on unseen or after the panel.
    assert 3 <= seen["asked"] <= 6 and seen["drawn"] == 0 and seen["unseen"] == 0 and seen["closed"] == 0
    assert seen["refused"][0] >= 2 and seen["refused"][1] == 1               # Catches: a refusal said each second
