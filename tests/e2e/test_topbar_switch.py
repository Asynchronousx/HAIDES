"""The top bar says nothing of the session switcher, in headless Chrome on the fake app with the scene `switcher` (five
rows, a start on the session alone). No session is started.

W1. The session alone, with four others to go to, at 1280 and at 800 px: the bar holds the brand, that session's
    name and its group and nothing else, no word but that name, the group's first box where the group begins, the group
    at the bar's end. The chord opens the switcher all the same, and Help names it.
W2. With the list shown: the same, and no name (it stands in the line over the session).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_topbar_switch.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, settle                              # a command as a click sends it; a pause
from tests.e2e.switcher_page import ROWS, chord, opened, stays_shut          # the box; its chord
from tests.e2e.test_pane_views import attached_to                            # a session in the pane
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.topbar_page import manager                                    # the layout with the list
from tests.fakes.scenes.alive import NAMES, ONE                                  # one of its rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DRAWN = """(() => { const bar = document.getElementById('topbar'), right = bar.querySelector('.tb-right');
  const of = (e) => e.getBoundingClientRect(), first = [...right.querySelectorAll('.ctl')].find((e) => of(e).width);
  return { parts: [...bar.children].filter((e) => of(e).width).map((e) => e.className.split(' ')[0]),
    text: bar.innerText.trim(), lead: of(first).left - of(right).left, end: Math.round(innerWidth - of(right).right),
    alone: document.getElementById('app').hasAttribute('data-alone') }; })()"""  # what the bar holds, as drawn


async def checks(person, _app) -> dict:
    """The session alone at two widths, the chord, the list."""
    page, seen = person.page, {}                                             # the page; per case
    await page.viewport(1280, 800); await until(page, f"{ROWS}.length === 5", 15.0)
    await command(page, "select", {"session": ONE, "now": True}); await until(page, attached_to(ONE), 15.0)  # alone
    seen["name"] = NAMES[ONE]                                                # what stands in it then
    for width in (1280, 800):
        await page.viewport(width, 800); await settle(0.5)
        seen[f"alone {width}"] = await page.eval(DRAWN); await person.shot(f"topbar-alone-{width}")
    await chord(page); seen["box"] = (await opened(page))["here"]            # the key does it still
    await person.key("Escape"); assert await stays_shut(page)
    await page.viewport(1280, 800); await manager(page); await settle(0.4); seen["list"] = await page.eval(DRAWN)
    return seen


def test_the_bar_says_nothing_of_the_switcher(tmp_path, request):
    """W1 and W2; every value read, then judged."""
    seen = run_pair(tmp_path, request, ("switcher",), checks)
    print(json.dumps(seen, ensure_ascii=False))
    for case in ("alone 1280", "alone 800", "list"):
        one = seen[case]
        # Catches: the words back in the bar, or a hole where they stood; the name of a session alone gone from it.
        alone = case.startswith("alone")
        assert one["parts"] == ["tb-brand", *(["name-above"] if alone else []), "tb-right"], (case, one)
        assert (one["text"], one["lead"]) == (seen["name"] if alone else "", 0), (case, one)
        assert one["alone"] is case.startswith("alone") and one["end"] == seen["list"]["end"], (case, one)
    assert seen["box"] == ONE
