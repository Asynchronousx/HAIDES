"""The tabs as words («no box, no half-width tab, no corner logic»: never two tab boxes sharing the width, nor a
controls' box rounded where it faces the open pane). On the fake app with the scene `whole` in headless Chrome at
1440×900, on each tab and
with square and round corners: no bar over the shown tab; no line of either tab's own (the one line under the whole
line is `#tabs`'); the controls hold no box and no corner, beside a mark and beside a panel's title too. Guards: the
shown word bold, the pane with no outline, square corners 0 (the colours are `test_quiet_colours.py`'s). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_tab_plain.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.mark_page import marked                                        # the mark over a session
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # row 3 of the scene
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
DRAWN = """(() => { const css = (sel) => getComputedStyle(document.querySelector(sel));
  const s = css('.tab-session'), d = css('.tab-diff'), c = css('#controls'), p = css('#pane'), t = css('#tabs');
  const w = css('.tab.shown .tab-text'), shown = document.querySelector('.tab.shown');
  return { shown: shown.classList.contains('tab-session') ? 'session' : 'diff', bar: getComputedStyle(shown).boxShadow,
    word: [w.color, w.fontWeight], line: p.borderTopColor, outline: p.borderTopWidth,
    radius: getComputedStyle(document.documentElement).getPropertyValue('--radius').trim(),
    session: [s.borderRightWidth, s.borderBottomWidth, s.borderBottomRightRadius],
    diff: [d.borderLeftWidth, d.borderBottomWidth, d.borderBottomLeftRadius],
    controls: [c.borderLeftWidth, c.borderBottomWidth, c.borderBottomLeftRadius], under: t.borderBottomWidth }; })()"""


STILL = "!document.getAnimations().some((a) => a instanceof CSSTransition)"  # no colour on its way


async def tab_checks(person, app) -> dict:
    """Both tabs with square corners, then with round ones."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the guide selected
    for corners in ("square", "round"):                                      # both settings
        await page.eval(COMMAND.format("corners", f'{{value: "{corners}"}}'))  # applied at once
        await until(page, f"window.__ade.state().settings.values.corners === {corners!r}")
        for tab in ("session", "diff"):                                      # each tab shown
            await page.eval(COMMAND.format("tab", f'{{tab: "{tab}"}}'))
            seen[f"{corners}/{tab}"] = await until(page, f"(d => d.shown === {tab!r} && {STILL} && d)({DRAWN})")
            await person.shot(f"tab-plain-{corners}-{tab}")
    await page.eval(COMMAND.format("corners", '{value: "square"}'))         # as it was
    return seen                                                              # for the assertions


def test_the_tabs_are_words_with_no_box_on_either_tab(tmp_path, request):
    """The one line, both tabs, both corner settings: no tab box, no controls' box, one line under the line."""
    seen = run_pair(tmp_path, request, ("whole",), tab_checks)               # one run
    for corners in ("square", "round"):                                      # both settings
        for tab in ("session", "diff"):                                      # the shown one
            d = seen[f"{corners}/{tab}"]                                     # as drawn
            # Catches: the 3 px bar left over the shown tab (refused: «the thick bar too»).
            assert d["bar"] == "none", (corners, tab, d)
            # Catches: a tab box left (a side or bottom line of a tab's own, a rounded inner corner).
            assert d["session"] == ["0px", "0px", "0px"] and d["diff"] == ["0px", "0px", "0px"], (corners, tab, d)
            # Catches: the controls' box left (its left and bottom lines, its corner logic).
            assert d["controls"] == ["0px", "0px", "0px"] and d["under"] == "1px", (corners, tab, d)
            # Guards: the word bold, and no outline round the pane.
            assert d["word"] == [d["line"], "700"] and d["outline"] == "0px", (corners, tab, d)
        assert corners == "square" or seen["round/session"]["radius"] not in ("", "0px")  # round is a radius


JOIN = """(() => { const r = (s) => document.querySelector(s).getBoundingClientRect(), t = r('#tabs'), c = r('#controls');
  const cs = getComputedStyle(document.getElementById('controls'));
  const ts = getComputedStyle(document.getElementById('tabs'));
  return { line: [t.right - parseFloat(ts.paddingRight), ts.borderBottomWidth],
    controls: [c.right, cs.borderLeftWidth, cs.borderBottomWidth, cs.borderBottomLeftRadius],
    tab: document.getElementById('pane').dataset.tab }; })()"""


async def join_checks(person, app) -> dict:
    """Round corners: the Session tab shown; the Diff tab with a mark beside the control; then a panel open."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the guide selected
    await page.eval(COMMAND.format("corners", '{value: "round"}'))          # round
    await until(page, "window.__ade.state().settings.values.corners === 'round'")
    await page.eval(COMMAND.format("tab", '{tab: "session"}'))              # the Session tab
    seen["session"] = await until(page, f"(j => j.tab === 'session' && j)({JOIN})")
    await person.shot("tab-join-session")                                    # as drawn
    await page.eval(COMMAND.format("tab", '{tab: "diff"}'))                 # the Diff tab
    await until(page, "window.__ade.state().view.tab === 'diff'")           # pushed
    await marked(page)                                                       # a mark beside the control
    seen["mark"] = await until(page, f"(j => j.tab === 'diff' && !!document.querySelector('#marks .mark') && j)({JOIN})")
    await person.shot("tab-join-mark")                                       # as drawn
    await marked(page, False)                                                # the mark gone
    await until(page, "!document.querySelector('#marks .mark')")             # silent
    await page.eval("document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'}))")  # a panel
    seen["panel"] = await until(page, "document.getElementById('pane').classList.contains('panel-open') && "
                                      f"{JOIN}")                             # the control beside the title
    await person.shot("tab-join-panel")                                      # as drawn
    return seen                                                              # for the assertions


def test_the_control_has_no_box_beside_either_tab_a_mark_or_a_panel(tmp_path, request):
    """No corner of the tabs' box is left: one line runs under the whole line, the control sits
    at its right end with no line and no corner of its own, whatever stands beside it."""
    seen = run_pair(tmp_path, request, ("whole",), join_checks)              # one run
    for state in ("session", "mark", "panel"):                               # each neighbour
        j = seen[state]                                                      # as drawn
        # Catches: the controls' box or its corner logic left beside a tab, a mark or a panel's title.
        assert j["controls"][1:] == ["0px", "0px", "0px"], (state, j)
        # Catches: the line under the line stopping short of the window's pane (one line, the whole width).
        assert j["line"][1] == "1px" and j["line"][0] == j["controls"][0], (state, j)  # at the line's right end
