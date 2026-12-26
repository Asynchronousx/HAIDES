"""A panel taller than the window opens at its top (`js/panel_settings`, `js/panel_help`, `js/panel_about`), in headless
Chrome on the fake app at zoom 140. The keys go to its box as it opens, and a browser brings what takes them into view:
of a box taller than the window it shows some place in the middle, so the first head stood under the line over it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_top.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # a session whose screen is drawn
AT = """(() => { const p = document.querySelector('#panel'), box = p.firstElementChild;
  const first = [...box.children].find((e) => e.getClientRects().length);     // its first head
  return {top: p.scrollTop, taller: p.scrollHeight > p.clientHeight + 40, keys: box.contains(document.activeElement),
    gap: first.getBoundingClientRect().top >= p.getBoundingClientRect().top}; })()"""
OPEN = "document.getElementById('pane').dataset.panel === '%s'"              # which panel has the centre


async def tops(person, _app) -> dict:
    """Settings by its control and by its key, help over Settings' end, About: where each stands as it opens."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await command(page, "zoom", {"percent": 140}); await settle(0.6)
    await click(person, "#topbar .tb-settings"); await until(page, OPEN % "settings"); await settle(0.6)
    seen["by its control"] = await page.eval(AT); await person.shot("panel-top-settings")
    await person.key("Escape"); await until(page, "document.querySelector('#panel').hidden"); await settle(0.2)
    for name in ("settings", "help", "about"):                               # one over the other, each left at its end
        await page.eval("document.querySelector('#panel').scrollTop = 9999")
        await page.eval(f"(document.dispatchEvent(new CustomEvent('ade:panel', {{detail: '{name}'}})), 1)")
        await until(page, OPEN % name); await settle(0.6); seen[name] = await page.eval(AT)
    await person.shot("panel-top-help")
    return seen


def test_a_panel_taller_than_the_window_opens_at_its_top(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, ("whole",), tops)
    print(json.dumps(seen, ensure_ascii=False))
    assert all(seen[one]["taller"] for one in ("by its control", "settings", "help")), seen  # else nothing is tried
    # Catches: Settings that opens some lines down, its first head gone; a panel that keeps the last one's place.
    assert all((one["top"], one["gap"]) == (0, True) for one in seen.values()), seen
    # Catches: the keys left outside, so that Esc no longer closes it.
    assert all(one["keys"] for one in seen.values()), seen
