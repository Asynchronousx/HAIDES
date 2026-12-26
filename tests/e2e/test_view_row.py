"""The agent view's row at the top of the session list, in headless Chrome at 1440×900 on the fake app with the scenes
`agents_row` and `view_row` (two own running sessions; the view's stand-in draws the line it was opened with and ends
at `x` with code 3), and `view_row_kept` (the app started with a place the last run left, its folder gone since).

- Opened, the view's place is pushed and its row is drawn first, lit, no session row lit, the tab line as before; a
  press on it while the view runs sends nothing and gives the keys to the pane. Its second line is the fixed words
  «Background sessions», its hint the view's name and the folder; armed, the second line is the trash's words alone;
  neither is cut at the widest bar (360 px) nor at the narrowest (240 px). A session pressed: the row stays, not
  lit. A press on the row: `agent-view` with the kept folder, model and effort (the stand-in's screen says what it
  was opened with), the keys to the pane. The filter's line open: no row; closed: back. In the edit mode a press on
  the row sends nothing; its trash, pressed twice, sends `agent-view-close` and the row goes. The view's own end
  (code 3): the row gone, the pane back on the session.
- The keys with a place: ↑ with nothing selected selects the last row as before; a press refused (the folder gone) is
  said and the row stays; while the row is lit ↑, `s`, `r`, `d` send nothing, ↵ gives the keys to the pane (in the
  edit mode too, nothing renamed), ↓ selects the first session row even when it is the hidden selection; ↑ from the
  first session row opens the view, the keys staying in the list.
- The keys without a place: ↑ with nothing selected, and ↑ from the first row, as before; no row drawn.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_view_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a command as the page sends it; a pause
from tests.e2e.settings_page import click                                    # a real click on an element
from tests.e2e.test_account_menu import TAB_WORD                              # the tab line's first word
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_pane_views import AGENTS, LIT, SAID, SELECTED, attached_to  # the pane's probes
from tests.e2e.test_window import click_row, until                           # a real press on a row; a condition
from tests.fakes.scenes.agents_row import GARDEN, GONE, WORKS                # the scene's facts
from tests.fakes.scenes.view_row import FAIL, OPENED                         # the view's failing key; its line

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "agents"                                                               # the view's row's `data-key`
NAME = "Claude Code's agent view"                                            # the tab line's word; its spoken name's start
HINT = f"{NAME}, garden"                                                    # its accessible name: the folder
SUBTITLE = "Background sessions"                                             # its second line, fixed
ARMED = "again to remove · esc cancel"                                       # its second line, the trash pressed once
SHORT = "again to remove"                                                    # the same in the narrowest bar, never cut
KEYS = "[...document.querySelectorAll('#sessions .row[data-key]')].map((r) => r.dataset.key)"  # the rows, in order
PLACE = "window.__ade.state().view.agents"                                   # the place as pushed
LOOK = """(r => r && [r.className, r.hasAttribute('title'), r.getAttribute('aria-label'), r.querySelectorAll('.cli-sign').length,
  r.querySelector('.name').textContent, r.querySelector('.where').textContent, !!r.querySelector('.dot'),
  r.querySelectorAll('.line').length])(document.querySelector('#sessions .row[data-key="agents"]'))"""  # as drawn
FOCUS = """(a => !a ? null : a.closest('#term') ? 'pane' : a.closest('#sessions') ? 'list' : a.tagName)(
  document.activeElement)"""                                                 # where the keys go
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # the keys to the list
EDITING = "document.getElementById('sessions').classList.contains('editing')"  # the edit mode on
TRASH = '#sessions .row[data-key="agents"] .row-act'                         # the row's trash
RENAMING = "!!document.querySelector('#sessions .rename-field')"             # a name's field open
FIRST = "window.__ade.state().rows[0].key"                                   # the first session row
CUT = """(w => w && [w.scrollWidth <= w.clientWidth, w.scrollWidth, w.clientWidth, w.textContent,
  Math.round(document.getElementById('bar').getBoundingClientRect().width)])(
  document.querySelector('#sessions .row[data-key="agents"] .where'))"""      # the second line whole, or cut with …
BAR_IS = "Math.round(document.getElementById('bar').getBoundingClientRect().width) === %d"  # the bar drawn so wide
LAST = "(r => r[r.length - 1].key)(window.__ade.state().rows)"               # the last one


def on_screen(words: str) -> str:
    """The condition: the pane's screen shows `words`."""
    return f"window.__ade.screen().includes({json.dumps(words)})"             # read from the widget


async def sent(page, wait: float = 0.6) -> list:
    """The commands sent since the last read, after a pause for any to go."""
    await settle(wait)                                                       # anything on its way
    return await page.eval(TAKE)                                             # name and arguments


async def opened_by_command(page, args: dict) -> None:
    """`agent-view` as the panel's last row sends it, the view then in the pane, the recorder emptied."""
    await command(page, "agent-view", args)                                  # the view in the pane
    await until(page, AGENTS, 15.0)                                          # running
    await sent(page)                                                         # that command, recorded: dropped


async def row_pressed(person, _app) -> dict:
    """The row opened, pressed, left, pressed again, hidden by the filter, removed in the edit mode; the view's end."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, WORKS)                                            # the manager, WORKS pressed
    await until(page, attached_to(WORKS), 15.0)                              # attached
    seen["before"] = [await page.eval(KEYS), await page.eval(PLACE)]         # no row, no place
    await page.eval(SENT)                                                    # every command recorded from here
    await opened_by_command(page, {"folder": GARDEN, "model": "opus", "effort": "high"})  # the view, with its choice
    await settle(0.5)                                                        # drawn
    seen["opened"] = {"rows": await page.eval(KEYS), "lit": await page.eval(LIT), "place": await page.eval(PLACE),
                      "look": await page.eval(LOOK), "tab": await page.eval(TAB_WORD)}  # the row, first and lit
    await person.shot("view-row-01-lit")
    await click_row(person, ROW)                                             # a press while the view runs
    seen["alive"] = [await sent(page), await page.eval(FOCUS), await page.eval(AGENTS)]  # nothing; the keys there
    await click_row(person, WORKS)                                           # a session pressed
    await until(page, attached_to(WORKS), 15.0)                              # attached
    await settle(0.5)                                                        # drawn
    seen["left"] = {"rows": await page.eval(KEYS), "lit": await page.eval(LIT), "place": await page.eval(PLACE),
                    "look": (await page.eval(LOOK))[0]}                      # the row kept, not lit
    await person.shot("view-row-02-not-lit")
    await sent(page)                                                         # the select: dropped
    await click_row(person, ROW)                                             # the row pressed
    await until(page, AGENTS, 15.0)                                          # the view again
    line = f"{OPENED} agents --model opus --effort high in {GARDEN}"         # what the stand-in was given
    seen["pressed"] = [await sent(page), await until(page, on_screen(line), 10.0), await page.eval(FOCUS),
                       await page.eval(LIT)]                                 # the place sent; the keys in the pane
    return await row_removed(person, seen)                                   # then filtered, removed, ended


async def row_removed(person, seen: dict) -> dict:
    """With the view's row lit: the filter's line open and closed; the edit mode's press and trash; the view's end."""
    page = person.page                                                       # page 1
    await page.eval(TO_LIST)                                                 # the keys to the list
    await person.type("/")                                                   # the filter's line
    await until(page, "window.__ade.state().view.filter !== null", 10.0)     # open
    await settle(0.3)                                                        # drawn
    seen["filter"] = [await page.eval(KEYS)]                                 # no row while it is open
    await person.key("Escape")                                               # closed
    await until(page, "window.__ade.state().view.filter === null", 10.0)     # as pushed
    await settle(0.3)                                                        # drawn
    seen["filter"].append(await page.eval(KEYS))                             # the row back
    await sent(page)                                                         # the filter's commands: dropped
    await page.eval(TO_LIST)                                                 # the keys to the list
    await person.type("m")                                                   # the edit mode
    await until(page, EDITING, 10.0)                                         # on
    await click_row(person, ROW)                                             # a press on the row in the mode
    seen["edit"] = [await sent(page), await page.eval(AGENTS)]               # nothing sent, the view still there
    seen["cut"] = {"rest 360": await page.eval(CUT)}                         # at rest, the widest bar
    assert (await command(page, "widths", {"bar": 240}))["ok"]               # the narrowest bar
    await until(page, BAR_IS % 240, 5.0)                                     # drawn
    seen["cut"]["rest 240"] = await page.eval(CUT)                           # at rest, the narrowest bar
    await click(person, TRASH)                                               # its trash, once
    await settle(0.3)                                                        # its words
    seen["armed"] = (await page.eval(LOOK))[5]                               # the second line
    seen["cut"]["armed 240"] = await page.eval(CUT)                          # armed, the narrowest bar
    assert (await command(page, "widths", {"bar": 360}))["ok"]               # the widest bar (5 s before it disarms)
    await until(page, BAR_IS % 360, 5.0)                                     # drawn
    seen["cut"]["armed 360"] = await page.eval(CUT)                          # armed, the widest bar
    await page.eval(TAKE)                                                    # the two `widths`: dropped
    await person.shot("view-row-03-edit-armed")
    await click(person, TRASH)                                               # twice
    await until(page, f"{PLACE} === null", 10.0)                             # removed
    await until(page, attached_to(WORKS), 15.0)                              # the pane on the selected session
    seen["removed"] = [await sent(page), await page.eval(KEYS), await page.eval(LIT)]  # the command; the row gone
    await page.eval(TO_LIST)                                                 # the keys to the list
    await person.type("m")                                                   # the edit mode left
    await until(page, f"!{EDITING}", 10.0)                                   # off
    await opened_by_command(page, {"folder": GARDEN})                        # the view once more
    await person.click_cell(2, 2)                                            # the keys in the pane
    await person.type(FAIL)                                                  # its own end, code 3
    await until(page, f"{PLACE} === null", 15.0)                             # the place gone
    await until(page, attached_to(WORKS), 15.0)                              # the landing: the row it opened over
    seen["ended"] = [await page.eval(KEYS), await page.eval(LIT)]            # the row gone
    return seen                                                              # for the assertions


def test_the_view_s_row_is_drawn_lit_pressed_filtered_removed_and_gone_at_its_end(tmp_path, request):
    """One run of `row_pressed`."""
    seen = run_pair(tmp_path, request, ("agents_row", "view_row"), row_pressed)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    assert seen["before"][1] is None and ROW not in seen["before"][0]        # no place, no row before
    # Catches: the place not pushed, the row not first or not lit, a session row lit under the view, the tab line
    # changed, or the row not looking like a session row (a dot, a sign, another name, no hint).
    place = {"folder": GARDEN, "where": "garden", "model": "opus", "effort": "high"}  # as pushed
    assert seen["opened"]["rows"][0] == ROW and seen["opened"]["lit"] == [ROW]
    assert seen["opened"]["place"] == place and seen["opened"]["tab"] == NAME
    assert seen["opened"]["look"] == ["row selected", False, HINT, 0, "Agent view", SUBTITLE, False, 2]
    # Catches: a press on the lit row sending `agent-view` again (a second program), or the keys left in the list.
    assert seen["alive"] == [[], "pane", True]
    # Catches: the row dropped, or still lit, when a session is pressed.
    assert seen["left"]["rows"][0] == ROW and seen["left"]["lit"] == [WORKS]
    assert seen["left"]["place"] == place and seen["left"]["look"] == "row"
    # Catches: the press sending another folder, model or effort than kept, or the keys not given to the pane.
    assert seen["pressed"][0] == [["agent-view", {"folder": GARDEN, "model": "opus", "effort": "high"}]]
    assert seen["pressed"][1:] == [True, "pane", [ROW]]
    # Catches: the row drawn among the filter's matches, or not back once the line is closed.
    assert ROW not in seen["filter"][0] and seen["filter"][1][0] == ROW
    # Catches: a press in the edit mode opening or closing anything; the trash's words or command not the row's own.
    assert seen["edit"] == [[], True] and seen["armed"] == SHORT
    # Catches: the second line cut with … (the cue to cancel lost) at the widest or the narrowest bar.
    assert {k: [v[0], v[3], v[4]] for k, v in seen["cut"].items()} == {
        "rest 360": [True, SUBTITLE, 360], "rest 240": [True, SUBTITLE, 240],
        "armed 240": [True, SHORT, 240], "armed 360": [True, ARMED, 360]}
    assert seen["removed"][0] == [["agent-view-close", {}]] and seen["removed"][2] == [WORKS]
    assert ROW not in seen["removed"][1]
    # Catches: a view that failed by itself leaving its row in the list.
    assert ROW not in seen["ended"][0] and seen["ended"][1] == [WORKS]


async def keys_kept(person, _app) -> dict:
    """With a place kept from the last run (its folder gone): the keys, each one, and a refused press."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager, nothing pressed
    await until(page, f"{KEYS}[0] === {json.dumps(ROW)}", 10.0)              # the row drawn at the start
    seen["start"] = [await page.eval(SELECTED), await page.eval(LIT), await page.eval(AGENTS)]  # nothing selected
    first, last = await page.eval(FIRST), await page.eval(LAST)              # the session rows' ends
    await page.eval(SENT)                                                    # every command recorded from here
    await person.key("ArrowUp")                                              # ↑ with nothing selected
    seen["up_none"] = await sent(page)                                       # the last row, as before
    await click_row(person, ROW)                                             # a press: its folder is gone
    await until(page, f"{SAID}.includes('could not open')", 10.0)            # said
    seen["refused"] = [await sent(page), await page.eval(SAID), await page.eval(KEYS), await page.eval(AGENTS)]
    await click_row(person, first)                                           # the first session row
    await until(page, attached_to(first), 15.0)                              # attached
    await opened_by_command(page, {"folder": GARDEN, "model": "sonnet", "effort": "low"})  # over it: hidden selection
    await page.eval(TO_LIST)                                                 # the keys to the list
    await person.key("ArrowUp")                                              # ↑ while lit
    seen["up_lit"] = [await sent(page), await page.eval(LIT)]                # nothing
    for key in ("s", "r", "d", "d"):                                         # stop, restart, hide twice
        await person.type(key)                                               # on the hidden selection
    seen["session_keys"] = [await sent(page), await page.eval(AGENTS)]       # nothing sent
    await person.key("Enter")                                                # ↵ while lit
    seen["enter"] = [await sent(page), await page.eval(FOCUS)]               # the keys to the pane
    await page.eval(TO_LIST)                                                 # back to the list
    await person.type("m")                                                   # the edit mode
    await until(page, EDITING, 10.0)                                         # on
    await page.eval(TO_LIST)                                                 # the keys in the list
    await person.key("Enter")                                                # ↵ while lit, in the mode
    seen["enter_edit"] = [await sent(page), await page.eval(FOCUS), await page.eval(RENAMING)]  # no rename
    await page.eval(TO_LIST)                                                 # back to the list
    await person.type("m")                                                   # the mode left
    await until(page, f"!{EDITING}", 10.0)                                   # off
    await person.key("ArrowDown")                                            # ↓ while lit
    await until(page, attached_to(first), 15.0)                              # the first row again
    seen["down"] = [await sent(page), await page.eval(LIT)]                  # sent though it was selected
    await page.eval(TO_LIST)                                                 # the keys in the list
    await person.key("ArrowUp")                                              # ↑ from the first session row
    await until(page, AGENTS, 15.0)                                          # the view opened
    line = f"{OPENED} agents --model sonnet --effort low in {GARDEN}"        # the kept place
    seen["up_first"] = [await sent(page), await until(page, on_screen(line), 10.0), await page.eval(FOCUS),
                        await page.eval(LIT)]                                # opened; the keys stay in the list
    seen["ends"] = [first, last]                                             # the rows read
    return seen                                                              # for the assertions


def test_the_list_s_keys_reach_and_leave_the_view_s_row(tmp_path, request):
    """One run of `keys_kept`."""
    seen = run_pair(tmp_path, request, ("agents_row", "view_row", "view_row_kept"), keys_kept)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    first, last = seen["ends"]                                               # the session rows' ends
    # Catches: a kept place opening the view at the start, or lighting its row with the pane empty.
    assert seen["start"] == [None, [], False]
    # Catches: ↑ with nothing selected taken by the view's row instead of the last session row.
    assert seen["up_none"] == [["select", {"session": last}]]
    # Catches: a refused press unsaid, the row dropped on it, or the view shown.
    assert seen["refused"][0] == [["agent-view", {"folder": GONE}]]
    assert seen["refused"][1].startswith("agent-view: ")
    assert seen["refused"][1].endswith(f"the agent view could not open in {GONE}: No such file or directory; "
                                       "nothing was opened")
    assert seen["refused"][2][0] == ROW and seen["refused"][3] is False
    # Catches: ↑ on the lit row moving anywhere, or a session key acting on the session hidden under the view.
    assert seen["up_lit"] == [[], [ROW]] and seen["session_keys"] == [[], True]
    # Catches: ↵ on the lit row opening, resuming or renaming a session instead of giving the keys to the pane.
    assert seen["enter"] == [[], "pane"] and seen["enter_edit"] == [[], "pane", False]
    # Catches: ↓ from the lit row skipped because the first row is already the (hidden) selection.
    assert seen["down"] == [[["select", {"session": first}]], [first]]
    # Catches: ↑ from the first row not reaching the view's row, sending another place, or moving the keys.
    assert seen["up_first"][0] == [["agent-view", {"folder": GARDEN, "model": "sonnet", "effort": "low"}]]
    assert seen["up_first"][1:] == [True, "list", [ROW]]


async def keys_plain(person, _app) -> dict:
    """With no place: ↑ with nothing selected, then ↑ from the first row."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager, nothing pressed
    first, last = await page.eval(FIRST), await page.eval(LAST)              # the session rows' ends
    seen["start"] = [await page.eval(SELECTED), await page.eval(KEYS)]       # nothing selected, no row
    await page.eval(SENT)                                                    # every command recorded from here
    await person.key("ArrowUp")                                              # ↑ with nothing selected
    seen["up_none"] = await sent(page)                                       # the last row
    await click_row(person, first)                                           # the first session row
    await until(page, attached_to(first), 15.0)                              # attached
    await sent(page)                                                         # its select: dropped
    await page.eval(TO_LIST)                                                 # the keys in the list
    await person.key("ArrowUp")                                              # ↑ from the first row
    seen["up_first"] = [await sent(page, 1.0), await page.eval(AGENTS), await page.eval(KEYS)]  # nothing
    seen["ends"] = [first, last]                                             # the rows read
    return seen                                                              # for the assertions


def test_with_no_place_the_arrows_are_as_before(tmp_path, request):
    """One run of `keys_plain`."""
    seen = run_pair(tmp_path, request, ("agents_row", "view_row"), keys_plain)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    first, last = seen["ends"]                                               # the session rows' ends
    # Catches: a row drawn, or a key's act changed, when no view was ever opened.
    assert seen["start"][0] is None and ROW not in seen["start"][1]
    assert seen["up_none"] == [["select", {"session": last}]]
    assert seen["up_first"][:2] == [[], False] and ROW not in seen["up_first"][2]
