"""A fork of an own session joins the list as `<original> - Fork`, in headless Chrome at 1440×900 on the fake app with
the scene `fork`: `General` (`PARENT`) selected and attached, the page ready and activated (a real press on the
terminal), then `/fork` and Enter typed in its pane. The fork's row ARRIVES: listed first, under `General - Fork`;
the selection and the pane's session stay `PARENT`'s; no pop (`window.__ade.noticeSounds` unchanged) and no notice
line for it, though it waits on a permission prompt. The new-session panel's «elsewhere» section does not list it;
it lists the fork that existed from the start (`OLD`) and the stranger's fork that arrived with it (`STRAY`), and
neither has a row.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_fork_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_sound_page import gesture, pops                        # the person's press; the pops recorded
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_elsewhere_page import open_panel                         # the new-session panel, answered
from tests.e2e.test_pane_views import attached_to                            # the pane on a row
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.fork import ERRANDS, FORK, LEDGER, OLD, PARENT, STRAY  # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = "window.__ade.state().rows.map((r) => [r.key, r.name])"               # the list as pushed: key, drawn name
DRAWN = """[...document.querySelectorAll('#sessions .row[data-key]')].map((r) => [r.dataset.key,
  r.querySelector('.name').textContent])"""                                  # the rows as drawn, in order
ELSEWHERE = "[...document.querySelectorAll('#panel .elsewhere-row')].map((r) => r.dataset.key)"  # the section's rows
LINES = "[...document.querySelectorAll('#notice .notice-line')].map((e) => e.dataset.key)"  # notice lines shown
SELECTED = "window.__ade.state().view.selected"                              # the selection as pushed
SESSION = "window.__ade.state().terminal.session"                            # the pane's session as pushed
LISTED = "window.__ade.state().rows.some((r) => r.key === %s)"               # a row is in the list


async def arrived(person, _app) -> dict:
    """`PARENT` attached, the page activated; the list before; `/fork` typed; the list, the pane, the sounds after."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, PARENT)                                           # the manager, `PARENT` pressed
    await until(page, attached_to(PARENT), 15.0)                             # attached
    await gesture(person)                                                    # a real press on the terminal
    await settle(1.5)                                                        # a read or more with nothing new
    seen["before"] = {"rows": await page.eval(ROWS), "pops": await pops(page)}  # the own rows only
    await person.type("/fork")                                               # typed in `PARENT`'s pane
    await person.key("Enter")                                                # sent
    await until(page, LISTED % json.dumps(FORK), 10.0)                       # the fork's row arrives
    await settle(2.0)                                                        # two more reads; sounds would play
    seen["after"] = {"rows": await page.eval(ROWS), "drawn": await page.eval(DRAWN), "selected": await page.eval(
        SELECTED), "session": await page.eval(SESSION), "pops": await pops(page), "lines": await page.eval(LINES),
                     "need_you": await page.eval("window.__ade.state().need_you")}  # what the person sees now
    await person.shot("fork")                                                # the list with the fork's row
    await open_panel(person, 3)                                              # the new-session panel, its line open
    await settle(0.5)                                                        # its section answered
    seen["elsewhere"] = await page.eval(ELSEWHERE)                           # the sessions elsewhere
    return seen                                                              # for the assertions


def test_a_fork_typed_in_an_own_session_joins_on_top_as_original_fork_quietly(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, ("fork",), arrived)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a session elsewhere drawn in the list, or a pop before anything happened.
    assert seen["before"] == {"rows": [[PARENT, "General"], [LEDGER, "made-up ledger"]], "pops": []}
    # Catches: the fork listed only under «elsewhere», drawn under Claude Code's `General ⑂`, or not on top.
    assert seen["after"]["rows"] == [[FORK, "General - Fork"], [PARENT, "General"], [LEDGER, "made-up ledger"]]
    assert seen["after"]["drawn"] == seen["after"]["rows"]                   # as drawn, in that order
    # Catches: the selection or the pane moved onto the fork (`/fork` keeps the person in the parent).
    assert (seen["after"]["selected"], seen["after"]["session"]) == (PARENT, PARENT)
    # Catches: «needs you» sounded or shown for the fork at the read that takes it in (it is counted, as orange).
    assert (seen["after"]["pops"], seen["after"]["lines"], seen["after"]["need_you"]) == ([], [], 1)
    # Catches: the fork still offered elsewhere; an old fork or a stranger's fork taken into the list.
    assert FORK not in seen["elsewhere"] and {OLD, STRAY, ERRANDS} <= set(seen["elsewhere"])
    assert {OLD, STRAY, ERRANDS}.isdisjoint(key for key, _name in seen["after"]["rows"])
