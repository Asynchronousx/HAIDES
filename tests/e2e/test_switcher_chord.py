"""The session switcher's chord, the start card's fourth line and the agent view's entry, in headless Chrome at
1440×900 on the fake app: scene `switcher` (the five rows of `alive`, a start on the session alone with nothing
selected), the same with a key map kept from before the chord (`switcher_keys`), and scenes `agents_row` and
`view_row` (two own sessions; the agent view's stand-in, which draws the line it was opened with). No session is
started: a choice attaches the fake `cat`.

C1. The chord (`ctrl+tab`, pushed in `window_keys`) opens the box from the page, from the terminal, with the list
    shown, over a panel and from the filter's field; pressed again it moves the mark down one entry; ↵ chooses; Esc
    gives the keys back where they were (the page, the terminal, the list, the panel, the field).
C2. A key map kept without the chord loads as kept: the chord opens nothing and is not in `window_keys`; ↓ still
    opens the box and the card still offers it.
C3. The start card: «Choose a session» with the keys `↑↓` as its fourth line only while the list is not shown and an
    entry exists; the actions' block four lines high, so the mark stands at the same height over the block with three
    lines drawn and with four (the card's place in the pane is the layout's: the list's wing moves it by 2 px); a
    click on the line opens the box.
C4. The agent view's place set: its entry first, drawn as its row (no sign, no dot, «Agent view», «Background
    sessions»); while the view runs it is the entry where the person is: the chord marks the first session, ↑ the
    last. Chosen, `agent-view` goes with the place's folder, model and effort, and the keys go to the pane.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_switcher_chord.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.settings_page import click                                    # a real press in a shown element
from tests.e2e.switcher_page import (ACTS, BOX, FOCUS, ROWS, SENT, SHUT, blurred, chord, opened, sent,
                                     stays_shut)                             # the box as drawn; the chord
from tests.e2e.test_pane_views import AGENTS, attached_to                    # the pane's probes
from tests.e2e.test_view_row import SUBTITLE, opened_by_command              # its second line; the view opened
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import GARDEN, LEDGER, WORKS              # the scene's facts

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MARK_TOP = "(e => e ? Math.round(document.querySelector('.start-acts').getBoundingClientRect().top - " \
           "e.getBoundingClientRect().top) : null)(document.querySelector('.card-mark-box svg'))"  # the mark over the block
BLOCK = "(e => e ? Math.round(e.getBoundingClientRect().height) : null)(document.querySelector('.start-acts'))"
WING = "(shown => fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: " \
       "JSON.stringify({name: 'wing', args: {wing: 'bar', shown}})}).then((r) => r.json()))"  # the bar's wing
FIELD = "(a => !!a && a.tagName === 'INPUT' && !!a.closest('#sessions'))(document.activeElement)"  # the filter's
ENTRY = """(e => e && [e.querySelectorAll('.cli-sign').length, e.querySelector('.name').textContent, !!e.querySelector('.dot'),
  e.querySelector('.where').textContent, !!e.querySelector('.row-act')])(document.querySelector(
  '.switcher .switch-entry[data-key="agents"]'))"""                          # the view's entry as drawn


async def ready(person, rows: int) -> None:
    """1440×900, `rows` rows pushed, the card drawn, every command recorded from here, the keys on the page."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, f"{ROWS}.length === {rows} && !!document.querySelector('.start-act')", 15.0)
    await page.eval(SENT)                                                    # the recorder
    await blurred(page)                                                      # the keys on the page


async def card_line(person) -> dict:
    """C3."""
    page, seen = person.page, {}                                             # page 1; per step
    seen["hidden"] = [await page.eval(ACTS), await page.eval(BLOCK), await page.eval(MARK_TOP)]  # the list not shown
    await person.shot("switcher-chord-01-the-card")
    await page.eval(f"{WING}(true)"); await until(page, "!document.getElementById('bar').hidden")
    await until(page, f"{ACTS}.length === 3")                                # the fourth line gone
    seen["shown"] = [await page.eval(ACTS), await page.eval(BLOCK), await page.eval(MARK_TOP)]
    await page.eval(f"{WING}(false)"); await until(page, "document.getElementById('bar').hidden")
    await until(page, f"{ACTS}.length === 4")                                # back
    await blurred(page)                                                      # the keys on the page
    await click(person, ".start-act-word", "Choose a session")               # a click on the line
    seen["clicked"] = await opened(page)
    await person.key("Escape"); await until(page, SHUT)
    await sent(page)                                                         # the two `wing`: dropped
    return seen


async def the_chord(person) -> dict:
    """C1 from the page and from the terminal."""
    page = person.page                                                       # page 1
    seen = {"window_keys": await page.eval("window.__ade.state().window_keys")}  # as pushed
    await chord(page); seen["page"] = await opened(page)         # from the page
    await chord(page); seen["again"] = await page.eval(BOX)      # the mark down one
    await person.key("Enter")                                                # chosen
    seen["chosen"] = [await sent(page), await until(page, f"{FOCUS} === 'term' && {FOCUS}", 15.0)]
    await chord(page); seen["term"] = await opened(page)         # from the terminal
    await person.shot("switcher-chord-02-from-the-terminal")
    await person.key("Escape")
    seen["term_back"] = [await stays_shut(page), await page.eval(FOCUS), await sent(page)]
    return seen


async def elsewhere(person) -> dict:
    """C1 with the list shown, over a panel, from the filter's field."""
    page, seen = person.page, {}                                             # page 1; per step
    await person.key("q", CTRL); await until(page, f"{FOCUS} === 'list'")   # the manager, the list's keys
    await chord(page); seen["list"] = await opened(page)
    await person.key("Escape"); seen["list_back"] = [await stays_shut(page), await page.eval(FOCUS)]
    await person.key(","); await until(page, f"{FOCUS} === 'panel'")         # the settings panel
    await chord(page); seen["panel"] = await opened(page)
    await person.key("Escape"); seen["panel_back"] = [await stays_shut(page), await page.eval(FOCUS)]
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    await until(page, f"{FOCUS} !== 'panel'"); await page.eval("document.getElementById('sessions').focus()")
    await person.key("/"); await until(page, FIELD)                          # the filter's field
    await chord(page); seen["field"] = await opened(page)
    await person.key("Escape"); seen["field_back"] = [await stays_shut(page), await page.eval(FIELD)]
    await person.key("Escape")                                               # the filter's line closed
    seen["sent"] = [n for n, _a in await sent(page)]                         # what was sent meanwhile
    return seen


async def chord_checks(person, _app) -> dict:
    """C3, then C1."""
    await ready(person, 5)                                                   # the five rows, the keys on the page
    seen = {"rows": await person.page.eval(ROWS)}                            # in the list's order
    seen.update(await card_line(person))                                     # C3
    seen.update(await the_chord(person))                                     # C1
    seen.update(await elsewhere(person))                                     # C1, elsewhere
    return seen


async def kept_checks(person, _app) -> dict:
    """C2."""
    page, seen = person.page, {}                                             # page 1; per step
    await ready(person, 5)                                                   # the five rows
    seen["window_keys"] = await page.eval("window.__ade.state().window_keys")  # as kept
    await chord(page); seen["chord"] = await stays_shut(page)    # nothing bound
    seen["acts"] = await page.eval(ACTS)                                     # the card's lines
    await person.key("ArrowDown"); seen["down"] = await opened(page)         # the arrows still
    seen["sent"] = await sent(page)                                          # nothing
    return seen


async def view_checks(person, _app) -> dict:
    """C4."""
    page, seen = person.page, {}                                             # page 1; per step
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, f"{ROWS}.length === 2", 15.0)                          # both rows
    await page.eval(SENT)                                                    # the recorder
    await opened_by_command(page, {"folder": GARDEN, "model": "opus", "effort": "high"})  # the view, with its choice
    await chord(page); seen["lit"] = await opened(page)          # while the view runs
    seen["entry"] = await page.eval(ENTRY)                                   # drawn as its row
    await person.shot("switcher-chord-03-the-view-first")
    await person.key("Escape"); await until(page, SHUT)
    await page.eval(f"{WING}(false)"); await until(page, "document.getElementById('bar').hidden")
    await blurred(page); await person.key("ArrowUp"); seen["up"] = await opened(page)  # ↑ goes round
    await person.key("Escape"); await until(page, SHUT)
    await command(page, "select", {"session": WORKS}); await until(page, attached_to(WORKS), 15.0)
    await blurred(page); await chord(page); seen["works"] = await opened(page)  # after WORKS
    await sent(page)                                                         # `wing` and `select`: dropped
    await person.key("ArrowUp"); await person.key("ArrowUp"); await person.key("Enter")  # the view's entry chosen
    seen["chosen"] = [await sent(page), await until(page, AGENTS, 15.0),
                      await until(page, f"{FOCUS} === 'term' && {FOCUS}", 10.0)]
    return seen


def test_the_chord_the_card_and_the_view_open_the_switcher(tmp_path, request):
    """C1-C4."""
    seen = run_pair(tmp_path, request, ("switcher",), chord_checks)          # the session alone start
    seen["kept"] = run_pair(tmp_path / "kept", request, ("switcher", "switcher_keys"), kept_checks)  # an old map
    seen["view"] = run_pair(tmp_path / "view", request, ("agents_row", "view_row"), view_checks)  # the view's place
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    rows = seen["rows"]                                                      # the five, in the list's order
    # Catches: the fourth line drawn with the list shown, keys other than the map's arrows, or the mark moving.
    four = [["page:new", "n", "New session"], ["page:type", "↵", "Resume where I left"],
            ["page:settings", ",", "Settings"], ["page:switch", "↑↓", "Choose a session"]]
    assert seen["hidden"] == [four, 140, seen["shown"][2]] and seen["shown"][:2] == [four[:3], 140]
    assert seen["clicked"]["mark"] == rows[0]                                # a click on it: the box
    # Catches: the chord missing from the keys the page keeps, or acting only in one place.
    assert seen["window_keys"][-1] == "ctrl+tab" and seen["page"]["mark"] == rows[0] and seen["again"]["mark"] == rows[1]
    assert seen["chosen"] == [[["select", {"session": rows[1], "now": True}]], "term"]
    assert (seen["term"]["mark"], seen["term"]["here"], seen["term"]["holds"]) == (rows[2], rows[1], True)
    assert seen["term_back"] == [True, "term", []]
    # Catches: Esc that does not give the keys back where they were, or a chord sent to the backend.
    assert seen["list"]["mark"] == rows[2] and seen["list_back"] == [True, "list"]
    assert seen["panel"]["holds"] and seen["panel_back"] == [True, "panel"]
    assert seen["field"]["holds"] and seen["field_back"] == [True, True] and "page:switch" not in seen["sent"]
    # Catches: a kept map refused for lacking the chord, a chord taken from a literal, the arrows lost with it.
    kept = seen["kept"]                                                      # C2
    assert "ctrl+tab" not in kept["window_keys"] and kept["chord"] is True and kept["sent"] == []
    assert kept["acts"][-1] == ["page:switch", "↑↓", "Choose a session"] and kept["down"]["mark"] == rows[0]
    view = seen["view"]                                                      # C4
    # Catches: the view's entry missing, not first, drawn with a session's parts or an edit control.
    assert view["lit"]["keys"] == ["agents", WORKS, LEDGER] and view["entry"] == [0, "Agent view", False, SUBTITLE,
                                                                                   False]
    # Catches: a mark that starts on the view's own entry while it runs, or ↑ that stays on it.
    assert (view["lit"]["here"], view["lit"]["mark"], view["up"]["mark"]) == ("agents", WORKS, LEDGER)
    assert view["works"]["mark"] == LEDGER and view["works"]["here"] == WORKS
    # Catches: the view's entry pressed as a session row, or without the place's model and effort.
    assert view["chosen"][0] == [["agent-view", {"folder": GARDEN, "model": "opus", "effort": "high"}]]
    assert view["chosen"][2] == "term"
