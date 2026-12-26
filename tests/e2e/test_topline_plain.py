"""The line over the session without the framework («I agree
with nothing drawn and fillable, but a greyed out icon could be misleading»; no top line region; no place for an
installed layer's parts), in headless Chrome on the fake app with the scene
`waits`, which installs no layer: no node stands between the line's spacer and `#marks`, no `.trail` or
`.top-marks` exists, and no control of the page is greyed (no `disabled`, no `aria-disabled="true"`, no control drawn
with an opacity under 1). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_topline_plain.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PLACES = """(() => { const s = document.querySelector('#tabs > .spacer'), between = [];
  for (let n = s && s.nextElementSibling; n && n.id !== 'marks'; n = n.nextElementSibling) between.push(n.id || n.className);
  return {spacer: !!s, between, places: document.querySelectorAll('.trail, .top-marks').length}; })()"""
GREYED = """(() => { const out = [];
  for (const e of document.querySelectorAll('[disabled], [aria-disabled="true"]')) out.push('disabled: ' + (e.className || e.tagName));
  for (const e of document.querySelectorAll('.ctl, [role="button"], button')) {
    if (!e.getClientRects().length) continue;                                // in a box that is not drawn (js/closing)
    let k = e; while (k && k !== document.documentElement) { if (parseFloat(getComputedStyle(k).opacity) < 1) {
      out.push('opacity: ' + (e.getAttribute('aria-label') || e.textContent)); break; } k = k.parentElement; } }
  return out; })()"""                                                       # every greyed control, named


async def checks(person, _app) -> dict:
    """The line's two places and every control, the manager unfolded, then with a row selected."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager: every control drawn
    await settle(1.0)                                                        # a poll or two
    seen["places"], seen["greyed"] = await page.eval(PLACES), await page.eval(GREYED)
    await person.key("ArrowDown")                                            # a row selected: its actions
    await settle(1.0)
    seen["selected"] = await page.eval(GREYED)                               # still nothing greyed
    return seen                                                              # for the assertions


def test_nothing_of_the_framework_drawn_and_no_control_greyed(tmp_path, request):
    """Without a layer, nothing stands between the spacer and the marks, and nothing is greyed."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a place of a layer drawn, or kept fillable, by the page itself where no layer is installed.
    assert seen["places"] == {"spacer": True, "between": [], "places": 0}
    # Catches: a control drawn greyed for something that does not apply (what does not apply is not drawn).
    assert seen["greyed"] == [] and seen["selected"] == []
