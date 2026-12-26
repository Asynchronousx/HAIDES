"""The one line over the session (chosen on pictures): the top line's
region is gone; `#tabs` carries the tab row (the Session tab's word is the selected session's name), `#marks` and the
controls (`#controls`: it held the fold control alone, and now holds the HAIDES mark and the help control before it,
help at the top for whoever does not know the window yet), and no place of a layer (`.trail`, `.top-marks`: a layer's own module puts its
nodes after the spacer); the
panel's title stands at the left in the tabs' place; with nothing selected the line holds no words; the bar's arrow is
signs of the family (`bar-hide` in the Sessions head, `panel-left-open` at the line's left end while the bar is hidden
here); the key menu is drawn
with the manager whatever the wing `menu` says, its left cell kept. In headless Chrome on the fake app (scenes `whole`
and `waits`, no layer installed).
No session is started: a selected row attaches the fake app's `cat`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_one_line.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, settle                              # a command as a click sends it; a pause
from tests.e2e.test_settings import click                                    # a real click on an element
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE, TIDY = "0000000d", "0000000a"                                         # «write the api guide», «tidy the retry test»
LINE = """(() => { const t = document.getElementById('tabs'), text = (e) => e ? e.innerText.replace(/\\s+/g, ' ').trim() : null;
  const shown = (e) => !!e && getComputedStyle(e).display !== 'none';
  const words = [...t.children].filter((e) => shown(e) && !e.classList.contains('ctl')).map(text).join(' ').trim();
  return {topline: document.getElementById('topline') !== null, tabs: [...t.querySelectorAll('#tab-row .tab')].map(text),
    shown: text(t.querySelector('.tab.shown')), words, layer: document.querySelectorAll('.trail, .top-marks').length,
    controls: [...document.querySelectorAll('#controls .ctl')].map((c) => c.getAttribute('aria-label')),
    parts: [...t.children].filter((e) => shown(e) && !e.classList.contains('spacer')).map((e) => e.id || e.className),
    menu: shown(document.getElementById('keymenu')), tab: document.getElementById('pane').dataset.tab,
    card: (c => c && [c.getAttribute('aria-label'), !!c.querySelector('.start-acts').offsetParent])(
      document.querySelector('#session-tab .pane-card')), first: (e => e ? (s => s ? s.dataset.icon : e.textContent)(
      e.querySelector('svg[data-icon]')) : undefined)([...t.children].find(shown)) }; })()"""
PLACES = """(() => { const r = (s) => (e => e && e.getBoundingClientRect())(document.querySelector(s));
  const t = r('#tabs'), title = r('#pane-title'), m = r('#keymenu'), k = r('.menu-keys');
  return {tabs: t.left + parseFloat(getComputedStyle(document.getElementById('tabs')).paddingLeft), title: title.left,
    titleShown: getComputedStyle(document.getElementById('pane-title')).display !== 'none',
    row: getComputedStyle(document.getElementById('tab-row')).display,
    menuMiddle: Math.round(m.left + m.width / 2), keysMiddle: Math.round(k.left + k.width / 2),
    left: document.querySelector('#keymenu .menu-left') ? document.querySelector('#keymenu .menu-left').children.length : null}; })()"""
VIEW = "window.__ade.state().view"                                           # the shared view as pushed


async def line(page) -> dict:
    """The one line as drawn now."""
    return await page.eval(LINE)                                             # plain values


async def nothing_selected(person, seen: dict) -> None:
    """A first start (nothing selected), then the manager unfolded with nothing selected, then the wing `menu` hidden
    with the bar shown and a refusal said."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    seen["start"] = await line(page)                                         # a first start
    await person.key("q", CTRL)                                              # the reserved chord: the manager
    await until(page, "!document.getElementById('bar').hidden")              # the bar shown
    seen["none"] = await line(page)                                          # nothing selected
    await command(page, "wing", {"wing": "menu", "shown": False})            # the wing `menu` hidden, the bar shown
    await until(page, f"!{VIEW}.wings.includes('menu')")                     # pushed
    await page.eval("(document.getElementById('sessions').focus(), 1)")      # the key map applies in the list
    await person.key("s")                                                    # stop, with nothing selected
    seen["said"] = await until(page, "(e => e && e.textContent)(document.querySelector('#keymenu .said'))", 5.0)
    seen["menu-hidden-wing"] = await line(page)                              # the key menu still drawn
    await command(page, "wing", {"wing": "menu", "shown": True})             # back


async def selected(person, seen: dict) -> None:
    """The guide selected, then another row; the Diff tab; a panel; the bar hidden by `‹` and brought back by `›`."""
    page = person.page                                                       # the page
    await click_row(person, GUIDE)                                           # the guide, as a click selects it
    seen["guide"] = await until(page, f"(l => l.shown === 'write the api guide' && "
                                      f"l.tabs[1] !== 'Diff' && l)({LINE})", 15.0)  # its counts arrived too
    await command(page, "select", {"session": TIDY})                         # another row
    seen["tidy"] = await until(page, f"(l => l.tabs[0] === 'tidy the retry test' && l)({LINE})", 10.0)
    await command(page, "select", {"session": GUIDE, "now": True})           # the guide again
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab
    seen["diff"] = await until(page, f"(l => l.tab === 'diff' && l.shown === 'Diff' && l)({LINE})")
    await command(page, "tab", {"tab": "session"})                           # back
    await page.eval("document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'}))")  # a panel
    seen["panel"] = await until(page, f"(p => p.titleShown && p)({PLACES})")  # its title in the line
    seen["panel-line"] = await line(page)                                    # what else the line holds
    await person.key("Escape")                                               # the panel's own Esc
    await until(page, "document.getElementById('panel').hidden")             # closed
    seen["menu"] = await page.eval(PLACES)                                   # the key menu's cells
    await click(person, "#sessions .section-head > .ctl:last-child")         # `‹`
    await until(page, "document.getElementById('bar').hidden")               # the bar hidden
    seen["hidden"] = await until(page, f"(l => l.first === 'panel-left-open' && l)({LINE})")  # at the line's left end
    seen["arrow"] = await page.eval("(() => { const a = document.querySelector('#tabs > .ctl'), t = "
                                    "document.getElementById('tabs'); return a === t.firstElementChild && "
                                    "a.getBoundingClientRect().left - t.getBoundingClientRect().left - "
                                    "parseFloat(getComputedStyle(t).paddingLeft); })()")  # where the line's text starts
    await click(person, "#tabs > .ctl:first-child")                          # `›`
    seen["back"] = await until(page, f"!document.getElementById('bar').hidden && {VIEW}.wings.includes('bar') && "
                                     f"{LINE}.first !== 'panel-left-open'")  # the bar back, the arrow gone


async def checks(person, _app) -> dict:
    """Every state of the line, in the order a person meets them."""
    seen = {}                                                                # what was found
    await nothing_selected(person, seen)                                     # no session
    await selected(person, seen)                                             # sessions
    await person.shot("one-line-manager")                                    # as drawn
    return seen                                                              # for the assertions


def test_the_one_line_over_the_session(tmp_path, request):
    """The scene `whole`: the line's parts, its words, its one control, the panel's title, the bar's two arrows, the
    key menu with the manager."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the top line's region left on the page.
    assert seen["start"]["topline"] is False and seen["guide"]["topline"] is False
    # Catches: words in the line with nothing selected (the start card is drawn), or a tab drawn for no session.
    assert (seen["start"]["tabs"], seen["start"]["words"]) == ([], "") and seen["start"]["menu"] is True
    assert (seen["none"]["tabs"], seen["none"]["words"], seen["none"]["card"]) == ([], "", ["No session selected", True])
    # Catches: the key menu hidden by its wing while the manager is drawn, and a message lost with it.
    assert seen["said"] == "stop: no session is selected" and seen["menu-hidden-wing"]["menu"] is True
    # Catches: the Session tab still saying «Session», or not following the selection.
    assert seen["guide"]["tabs"] == ["write the api guide", "Diff +80,-48", "Shell"] and seen["guide"]["shown"] == "write the api guide"
    assert seen["tidy"]["tabs"][0] == "tidy the retry test"
    # Catches: a place of a layer left in the line by the page itself (a layer's module makes its own), more than
    # one control.
    assert seen["guide"]["layer"] == 0                                       # no `.trail`, no `.top-marks`
    assert seen["guide"]["controls"] == ["Let this session lead the others", "Help: what each part does", "Session alone"]  # the mark: the top bar; the
    assert seen["guide"]["menu"] is True                                     # shell's left
    # Guards: the Diff tab shown sets the pane's tab (the outline's colour keys on it).
    assert seen["diff"]["tab"] == "diff" and seen["diff"]["shown"] == "Diff"
    # Catches: the panel's title centred over the pane, or the tabs beside it.
    assert seen["panel"]["title"] == seen["panel"]["tabs"] and seen["panel"]["row"] == "none"
    assert seen["panel-line"]["layer"] == 0                                  # no place of a layer
    # Catches: the key menu's keys moved left with its left cell gone, or its arrow left in that cell.
    assert seen["menu"]["left"] == 0 and abs(seen["menu"]["menuMiddle"] - seen["menu"]["keysMiddle"]) <= 1
    # Catches: no way on the page to bring back a bar hidden by `‹`.
    assert seen["hidden"]["first"] == "panel-left-open" and seen["arrow"] == 0 and seen["back"] is True


async def plain_checks(person, _app) -> dict:
    """The scene `waits` (no layer): the manager, a row selected."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    key = await page.eval("window.__ade.state().rows[0].key")                # the first row
    await command(page, "select", {"session": key})                          # selected
    await until(page, f"{VIEW}.selected === {json.dumps(key)}")              # as pushed
    await settle(1.0)                                                        # a poll or two
    seen["line"] = await line(page)                                          # as drawn
    return seen                                                              # for the assertions


def test_the_line_without_the_layer_holds_the_tabs_and_the_control(tmp_path, request):
    """With no layer the line holds the tab row, the (silent) marks and the one control, and no place of a layer."""
    seen = run_pair(tmp_path, request, ("waits",), plain_checks)             # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: a place of a layer kept in the line by the page (even empty) where no layer is installed.
    assert seen["line"]["layer"] == 0
    assert seen["line"]["parts"] == ["tab-row", "controls"] and len(seen["line"]["tabs"]) == 3
