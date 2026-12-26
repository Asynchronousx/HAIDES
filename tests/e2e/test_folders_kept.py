"""The filter's folder lines kept across pushes, in headless Chrome at 1440×900 on the fake app, scene `folders_offer`.
No session is started. A state is injected on a clone of the page's own (`js/store.setState`), the pointer moved by the
browser's own `mouseMoved`, the list's children watched by a `MutationObserver`.

A push that changes one count keeping the order, or nothing of the offer, keeps every folder line's node, adds and
removes none, the pointer resting on a line still lights it (B1, B2); a count that moves a folder first moves the same
nodes, makes none, and the keys' highlight stays on its folder, on none once it left the offer (B3); the highlight kept
across a patch; `n more folders` kept while it stands, its lines counted as what stands before the rows when it
comes and goes (C8).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folders_kept.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_folders_steady import KEEP, OPEN, SAME, STEP, inject, pointer  # the rig of the offer's checks
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders_offer import CAFE, LONG, PLAY_API, WORK_API  # the scene's folders

pytestmark = pytest.mark.browser                                             # collected only with --e2e


async def kept_across_pushes(person, _app) -> dict:
    """B1 and B2 (one check), B3, the highlight across a patch, `n more folders` and the count of its lines (C8)."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await person.key("/"); await until(page, OPEN, 5.0); await settle(0.4)  # the offer; the field has the keys
    await person.key("ArrowDown"); await settle(0.2); await person.key("ArrowDown"); await settle(0.2)  # café crème lit
    await pointer(person, CAFE)                                              # the pointer resting on it
    await page.eval(KEEP)                                                    # its nodes and their moves from now on
    bump = f"s.search.folders.find((f) => f.path === {json.dumps(PLAY_API)}).sessions = 2"  # play/api 1 → 2: same order
    seen["count_only"] = {"lines": await page.eval(inject(bump)), **await page.eval(SAME),
                          "hover": await page.eval(f"document.querySelector('#sessions .filter-folder[data-path=\"{CAFE}\"]').matches(':hover')")}
    other = "s.view.selected = s.rows[s.rows.length - 1].key"                # a push that changes nothing of the offer
    seen["nothing"] = {"lines": await page.eval(inject(other)), **await page.eval(SAME)}
    seen["more_comes"] = {"lines": len(await page.eval(inject("s.search.folders_more = 2"))), **await page.eval(SAME),
                          "step": await page.eval(STEP)}                     # `2 more folders` appears
    await page.eval(KEEP)                                                    # with it from now on
    seen["more_kept"] = {"lines": len(await page.eval(inject(bump.replace("= 2", "= 3")))), **await page.eval(SAME),
                         "step": await page.eval(STEP)}                      # a count again: the line stays
    seen["more_goes"] = {"lines": len(await page.eval(inject("s.search.folders_more = 0"))), "step": await page.eval(STEP)}
    await page.eval(KEEP)                                                    # the four lines and the empty one
    first = ("const o = s.search.folders, c = o.find((f) => f.path === " + json.dumps(CAFE) + "); c.sessions = 3; "
             "s.search.folders = [c, ...o.filter((f) => f !== c)]")          # café crème + 1: first by its label
    seen["reorder"] = {"lines": await page.eval(inject(first)), **await page.eval(SAME)}
    gone = f"s.search.folders = s.search.folders.filter((f) => f.path !== {json.dumps(CAFE)})"  # it left the offer
    seen["left"] = await page.eval(inject(gone))
    await person.key("Escape"); await settle(0.6)                            # closed
    return seen


def test_the_folder_lines_are_kept_across_pushes_and_the_highlight_follows_its_folder(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), kept_across_pushes)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    c = seen["count_only"]                                                   # play/api 1 → 2
    # Catches (B1, B2): every folder line made anew at each push (the flicker), the pointer's line lost.
    assert c["same"] is True and c["made"] == [] and c["mutations"] == [] and c["hover"] is True
    assert c["lines"][3] == [PLAY_API, " · 2 sessions", False] and c["lines"][1] == [CAFE, " · 2 sessions", True]
    assert seen["nothing"]["same"] is True and seen["nothing"]["mutations"] == []  # a row's change: no line touched
    # Catches (C8): `n more folders` made anew, or the count of its lines out of step with what stands before the rows.
    assert seen["more_comes"]["made"] == ["filter-folders-more"] and seen["more_comes"]["step"] == [6, 6]  # it alone
    assert seen["more_kept"]["same"] is True and seen["more_kept"]["mutations"] == [] and seen["more_kept"]["step"] == [6, 6]
    assert seen["more_goes"]["step"] == [5, 5]
    # Catches (B3): a reorder that makes lines anew, or the highlight left on the place instead of its folder.
    r = seen["reorder"]                                                      # café crème first
    assert r["same"] is True and r["made"] == [] and [line[0] for line in r["lines"]] == [CAFE, WORK_API, LONG, PLAY_API]
    assert [line[2] for line in r["lines"]] == [True, False, False, False]
    assert [line[2] for line in seen["left"]] == [False, False, False]       # its folder gone: no line lit


