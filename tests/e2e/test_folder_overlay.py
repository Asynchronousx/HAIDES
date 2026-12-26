"""The list of `in` with many folders and a long one, in headless Chrome on the fake app with the scene `folders` (fifteen
folders sessions run in) at 1440×900. Eight rows stand in view, whole, and a line says how many more; the prompt and the
start stand under them in the pane. The dim line under the field stays on one line, a long folder cut in its middle, its
whole text in `data-line` and its hint. The focus is checked before anything is typed. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_overlay.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_folder_complete import listed, open_new, typed           # the field's helpers
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders import LONG                                  # the scene's long folder (made up)

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LONG_SHOWN = "~" + LONG[len("/home/user"):]                                  # as the person reads it
WORK = ["a-made-up-folder-with-a-rather-long-name", "billing", "docs-site", "kiln", "Notes", "notes",
        "old-ledger-tools", "orbit", "quill", "relay", "shop-api", "sprout", "team-ledger-api", "tundra", "zephyr"]
GEOM = """(() => { const q = (s) => document.querySelector(s), r = (e) => e.getBoundingClientRect(), room = r(q('.folder-names .list-body'));
  return { whole: [...document.querySelectorAll('.folder-names .folder-name')].filter((e) => e.offsetParent
      && r(e).top >= room.top - 0.5 && r(e).bottom <= room.bottom + 0.5).length, more: q('.folder-names .list-more').textContent,
    under: r(q('.prompt-box')).top >= r(q('.folder-names')).bottom - 0.5, start: r(q('.act.start')).bottom, pane: r(q('#pane')).bottom }; })()"""
SAID = """(e => ({text: e.textContent, line: e.dataset.line, hint: e.title, one: e.scrollWidth <= e.clientWidth,
  height: e.getBoundingClientRect().height}))(document.querySelector('.folder-said'))"""  # the dim line as drawn


async def checks(person, _app) -> dict:
    """The list as it opens, then on `~/work/`, then the long folder typed."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person); await open_new(person)                           # 1440×900; the panel, the focus in the field
    await until(page, "document.querySelectorAll('.folder-names .folder-name').length > 1"); seen["known"] = await page.eval(GEOM)
    await person.type("~/work/"); seen["names"] = await listed(page, WORK)   # the fifteen the sessions run in
    seen["typed"] = await page.eval(GEOM); await person.shot("overlay-01-fifteen")
    await typed(person, LONG_SHOWN + "/")                                    # the long folder
    try:                                                                     # read, its whole text kept aside
        await until(page, f"(s => s.line === {json.dumps(LONG_SHOWN)} && s)({SAID})", 5.0)
    except AssertionError:                                                   # not reached: what is drawn is said
        pass
    seen["long"] = await page.eval(SAID)                                     # as drawn
    await person.shot("overlay-02-long-dim-line")
    return seen                                                              # for the assertions


def test_many_folders_and_a_long_one(tmp_path, request):
    """Eight rows, the start in the pane; the long folder's line cut in its middle."""
    seen = run_pair(tmp_path, request, ("folders",), checks)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["names"] == WORK
    for one in (seen["known"], seen["typed"]):
        # Catches: a list that pushes the start under the pane's edge, lies over the prompt, or hides rows silently.
        assert (one["whole"], one["more"]) == (8, "… 7 more") and one["under"] and one["start"] <= one["pane"], one
    long = seen["long"]                                                      # the dim line of the long folder
    # Catches: the dim line wrapping to two lines, or cut at its end (the folder's last segment lost).
    assert long["one"] is True and long["height"] <= 24.5 and long["hint"] == LONG_SHOWN
    assert "…" in long["text"] and long["text"].startswith("~/")             # its middle cut
    assert long["text"].endswith("/and-the-session-folder-at-the-end")       # the last segment whole
