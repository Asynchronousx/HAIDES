"""The box under the person icon beside the open session's bar, in headless Chrome on the fake app (scene `two_accounts`)
in a window as wide as a screen, at 140 and at 100 %. No session starts, nobody is signed in or out.

1. In every view of the box (the accounts, one account's own, «Add a CLI or an account») no rule and no edge of a
   button stands at the height of the line under the open session's bar, or less than 4 px from it: the line would seem
   to run on through the box.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_accounts_line.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_start_scene import mouse                                 # the pointer
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.two_accounts")                          # one CLI with two accounts, a session of each
PRESS = ("mouseMoved", "mousePressed", "mouseReleased")                      # a click of a person
PART = "document.querySelectorAll('#tb-menu .tb-menu-part')"                 # what the box's lines carry at their end
MIDDLE = "((e) => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })"
READ = """(() => { const box = document.getElementById('tb-menu'), all = [...box.querySelectorAll('*')];
  const line = document.getElementById('tabs').getBoundingClientRect().bottom, edges = [];
  for (const e of all) { const r = e.getBoundingClientRect(), s = getComputedStyle(e); if (!r.width || !r.height) continue;
    const drawn = (side) => parseFloat(s[`border${side}Width`]) > 0 && s[`border${side}Style`] !== 'none';
    if (drawn('Top')) edges.push([e.className, r.top]); if (drawn('Bottom')) edges.push([e.className, r.bottom]);
    if (r.height <= 3 && s.backgroundColor !== 'rgba(0, 0, 0, 0)') edges.push([e.className, r.top]); }
  return { name: box.getAttribute('aria-label'), top: box.getBoundingClientRect().top, end: box.getBoundingClientRect().bottom,
    line, edges }; })()"""                                                   # the bar's line; what is drawn as one in the box


async def checks(person, _app) -> dict:
    """Each view, at two sizes."""
    page, seen = person.page, {}
    await page.viewport(1920, 1152)                                          # as a window that fills a screen

    async def press(which: str) -> None:
        await mouse(page, *await page.eval(f"{MIDDLE}({which})"), *PRESS); await settle(0.6)

    await command(page, "wing", {"wing": "bar", "shown": True}); await settle(0.6)  # the list
    await press("document.querySelector('#sessions .row')")                  # a session: its bar has the line
    await until(page, "document.getElementById('tabs').getBoundingClientRect().height > 0", 10.0)
    for size in (140, 100):
        assert (await command(page, "zoom", {"percent": size}))["ok"]; await settle(0.6)
        await press("document.querySelector('.tb-account')"); seen[f"{size} the accounts"] = await page.eval(READ)
        await press(f"{PART}[1]"); seen[f"{size} one of them"] = await page.eval(READ)
        await person.shot(f"accounts-line-{size}-own"); await person.key("Escape"); await settle(0.3)
        await press(f"{PART}[0]"); seen[f"{size} one more"] = await page.eval(READ)
        await person.shot(f"accounts-line-{size}-add"); await person.key("Escape"); await person.key("Escape"); await settle(0.3)
    return seen


def test_no_rule_of_the_box_stands_at_the_height_of_the_bars_line(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SCENES, checks)
    print(json.dumps(seen, ensure_ascii=False))
    assert len({one["name"] for one in seen.values()}) >= 1 and len(seen) == 6, seen
    for case, one in seen.items():
        assert one["top"] < one["line"] - 20 < one["end"], (case, one)       # the box lies over the line's height
        # Catches: a rule under the box's first line, or a button's edge, that goes on with the bar's own line.
        assert not [edge for edge in one["edges"] if abs(edge[1] - one["line"]) < 4], (case, one["line"], one["edges"])
    assert any(one["edges"] for one in seen.values()), seen                  # Catches: a reader that sees no edge at all
