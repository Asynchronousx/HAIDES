"""The panels say they are loading, on the page: while `panels.pending` names a panel of the selected session, Files is
drawn with its title alone and the sign where its rows go, the pages' word is not there (no sign, no
number: it comes once with what was read), the Diff tab's body is the sign; the sign is laid out at once and painted 300 ms after it enters the page;
once the names leave with no data, Files is hidden again, the word stays away and the Diff body is empty;
the Files head stands on the same pixel with the sign and with the tree.

The states are pushed from the page itself (`js/store.setState`, the page's own module), never by a held read (the
backend runs in another process); the 300 ms are checked by seeking the sign's animation (`document.getAnimations()`,
`currentTime` 100 then 400), never by waiting. On the fake app with the scene `whole` in headless Chrome at
1440×1200 (at 1440×900 its bar is overfull: Sessions shows six of its eight rows), row 3 («write the api guide»)
selected: Sessions and Files show every row (checked), so the bar's split gives Files the same top with one line or
with the tree.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panels_loading.py [--shots DIR]
"""
import json                                                                  # the states, written into the page

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # row 3 of the scene `whole`
CUT = ("[...document.querySelectorAll('#sessions .list-body, #files .list-body')]"
       ".some((b) => b.scrollHeight > b.clientHeight + 1)")                  # a list of the bar that cuts its rows
ALL = ["files", "diff", "artifacts"]                                         # the three names, as the backend pushes
NOTHING = {"files": None, "diff": None, "artifacts": [], "strip": []}        # every panel not read yet
READ = """() => { const files = document.getElementById('files'), art = document.querySelector('#tabs .tab-pages');
  const scroll = document.querySelector('#diff-tab .diff-scroll'), sign = files.querySelector('.loading');
  const seek = (t) => document.getAnimations().filter((a) => a.animationName === 'loading-late')
    .map((a) => { a.currentTime = t; return getComputedStyle(a.effect.target).opacity; });
  return { filesShown: !files.hidden, headTop: files.querySelector('.section-head').getBoundingClientRect().top,
    where: files.querySelector('.root-text').textContent, branchShown: !files.querySelector('.branch').hidden,
    foldersShown: !files.querySelector('.wt-folders').hidden, rows: files.querySelectorAll('.tree-line').length,
    filesSign: !!files.querySelector('.tree > .list-body > .loading'), signParent: sign && sign.parentElement.className,
    problem: files.querySelector('.problem').textContent, art: art.getClientRects().length ? art.textContent : null, artSign: !!art.querySelector('.loading'),
    diffSign: !!scroll.querySelector(':scope > .loading'), diffChildren: scroll.children.length,
    signs: document.querySelectorAll('.loading').length, words: sign ? sign.textContent : null,
    drawn: [...document.querySelectorAll('.loading')].filter((e) => e.getClientRects().length).length,
    overfull: """ + CUT + """,
    early: seek(100), late: seek(400) }; }"""                               # what the page draws, then the seeks


def pushed(view: dict, panels: dict) -> str:
    """A page script: the backend's state (kept at the first call, `window.__pushed`) with `view` and `panels` laid
    over it, drawn as a push draws it, two frames waited (the bar's split is measured at a frame), then read (`READ`);
    `kept` says no push of the backend replaced it meanwhile."""
    return f"""(async () => {{ const store = await import('./js/store.js');
  const before = window.__pushed || (window.__pushed = store.getState());
  const state = {{ ...before, view: {{ ...before.view, ...{json.dumps(view)} }},
    panels: {{ ...before.panels, ...{json.dumps(panels)} }} }};
  store.setState(state);
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  return {{ kept: store.getState() === state, ...({READ})() }}; }})()"""


async def draw(page, view: dict, panels: dict) -> dict:
    """`pushed` in the page, again when a push of the backend came in between (three times at most)."""
    for _ in range(3):                                                       # a poll may push meanwhile
        seen = await page.eval(pushed(view, panels))                         # drawn and read in one script
        if seen["kept"]:                                                     # nothing came in between
            return seen                                                      # as drawn
    raise AssertionError("the backend pushed over every state drawn")        # a failure, not a guess


async def loading_checks(person, app) -> dict:
    """Row 3 selected and drawn; then the two signs, the names gone with no data, the Diff's alone, and the data
    again; pictures of the signs and of the data."""
    page, seen = person.page, {}                                             # page 1; what was read
    await unfolded(person, GUIDE)                                            # the wings, the guide selected
    await page.viewport(1440, 1200)                                          # a bar with room for every section
    await until(page, "document.querySelectorAll('#files .tree-line').length > 0 && "
                      "document.querySelector('#tabs .tab-pages').textContent === 'Artifacts7' && "
                      f"!{CUT}", 15)                                         # drawn, no list cut
    seen["data"] = await draw(page, {}, {})                                  # the pushed state, as it is
    seen["signs"] = await draw(page, {}, {**NOTHING, "pending": ALL})        # a pick: nothing read, all pending
    await person.shot("01-loading-signs")                                    # the bar with its sign
    seen["read"] = await draw(page, {}, {"pending": ["artifacts"]})          # pages there, their read not over
    seen["tab"] = await draw(page, {"tab": "diff"}, {**NOTHING, "pending": ALL})  # the Diff tab shown, its sign
    await person.shot("02-loading-diff-sign")                                # the tab's sign
    seen["none"] = await draw(page, {}, {**NOTHING, "pending": []})          # the names gone, nothing read
    seen["diff_failed"] = [await draw(page, {}, {"diff": None, "pending": ["diff"]}),  # the Diff read under way,
                           await draw(page, {}, {"diff": None, "pending": []})]  # then failed: no data, no name
    seen["back"] = await draw(page, {}, {})                                  # the backend's state again
    await page.eval("(async () => { const s = await import('./js/store.js'); s.setState(window.__pushed); "
                    "return 1; })()")                                        # drawn as pushed, its own object
    await person.shot("03-loading-data")                                     # the data, after
    return seen                                                              # for the assertions


def test_the_panels_draw_a_late_sign_while_they_are_read(tmp_path, request):
    """H6, H7, H8 and the Diff tab's failed read (C7), on the page."""
    seen = run_pair(tmp_path, request, ("whole",), loading_checks)           # one run
    data, signs, tab, none = seen["data"], seen["signs"], seen["tab"], seen["none"]
    assert data["filesShown"] and data["rows"] > 0 and not data["overfull"] and data["signs"] == 0  # the premise
    # Catches (H6): Files hidden while its tree is read, a sign missing, or painted before 300 ms (a flash).
    assert signs["filesShown"] and signs["filesSign"] and signs["words"] == "Loading…" and signs["rows"] == 0
    assert signs["signParent"] == "list-body"                                # where the tree's rows go (bar_split)
    # Catches: the word of the session before, a sign or a zero in its place while the pages are read (a blink).
    assert data["art"] == "Artifacts7" and signs["art"] is None and not signs["artSign"]
    assert seen["read"]["art"] is None and seen["back"]["art"] == "Artifacts7"  # pages known, still named: not yet
    assert signs["diffSign"] and signs["diffChildren"] == 1 and signs["signs"] == 2  # the Diff body: the sign alone
    assert signs["drawn"] == 1 and data["drawn"] == 0                        # drawn: Files' (the tab hidden)
    assert signs["early"] == ["0"] and signs["late"] == ["1"]                # painted at 300 ms, laid out before (the
                                                                             # hidden Diff tab's sign runs no animation)
    # Catches (C8): the session before's path, branch, folders' opener or note under the new title.
    assert (signs["where"], signs["branchShown"], signs["foldersShown"], signs["problem"]) == ("", False, False, "")
    # Catches (H8): the Files head moving when the tree replaces the sign.
    assert signs["headTop"] == data["headTop"] == seen["back"]["headTop"]
    assert tab["diffSign"] and tab["diffChildren"] == 1                      # the tab's own sign, shown
    assert tab["early"] == ["0", "0"] and tab["late"] == ["1", "1"]          # its 300 ms too
    # Catches (H7): a sign kept once the names left with no data (Files shown empty).
    assert not none["filesShown"] and none["art"] is None and none["drawn"] == 0
    assert none["diffChildren"] == 0                                         # the Diff body empty
    # Catches (C7): the Diff tab's memo blind to `pending`: its sign left for ever after a failed read.
    during, failed = seen["diff_failed"]
    assert during["diffSign"] and failed["diffChildren"] == 0 and failed["drawn"] == 0
