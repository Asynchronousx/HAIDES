"""The session alone («equal to a claude code full-windowed session so
it's more familiar; then one can go back to the session/diff view»), in headless Chrome on the fake app with the scene
`whole` at 1440×900. It is today's fold drawn whole, on ONE predicate (`#app[data-alone]`: no wing, no open file, the
selected key a pushed row, no panel open): folded with a session selected, the line over the session, the strip, the
key menu and the margin go, the terminal takes the window under the window's top bar and is refitted once (the
backend told); the way back sits in the top bar's right group, drawn at rest (no pointer move needed: at its spot the
topmost thing is the way back), a press on it never takes the focus and its click unfolds; the two marks that are
never folded away are drawn in that group at rest; the reserved chord unfolds and gives the focus to the list; on the
Diff tab the
diff alone; the left edge still peeks the bar. Anything else is the manager: a file opened while
folded, the bar's wing alone in a window narrower than the bar's rule, a first start with nothing selected, a panel
over the session alone. Checks wait for a state with a bound and gate on no exact time. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_session_alone.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.mark_page import marked                                        # the mark over a session
from tests.e2e.pane_page import SENT, command                                # every command sent; a page's command
from tests.e2e.peek_page import attach_guide, move, peeked, window           # the guide attached; the pointer; a peek
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHOWN = "(id => (e => !!e && getComputedStyle(e).display !== 'none' && !e.closest('[hidden]'))(document.getElementById(id)))"
STATE = f"""(() => {{ const s = {SHOWN}, app = document.getElementById('app'), t = document.getElementById('term').getBoundingClientRect();
  const back = document.querySelector('#topbar .tb-back');
  return {{alone: app.hasAttribute('data-alone'), tabs: s('tabs'), strip: s('strip'), menu: s('keymenu'), corner: !!document.getElementById('corner'),
    pad: getComputedStyle(app).padding, term: [t.left, t.top, t.width, t.height], diff: s('diff-tab'), title: s('pane-title'),
    back: !!back && !back.closest('[hidden]') && getComputedStyle(back).visibility === 'visible', marks: s('marks') && !!document.getElementById('marks').closest('#topbar'),
    grid: window.__ade.size(), told: window.__ade.state().terminal.cols}}; }})()"""
BACK = """(() => { const r = document.querySelector('#topbar .tb-back').getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })()"""                # the way back's middle
VIEW = "window.__ade.state().view"                                           # the shared view as pushed


async def state(page) -> dict:
    """What the window draws now."""
    return await page.eval(STATE)                                            # plain values


async def folded(person, seen: dict) -> None:
    """The guide attached in the manager; folded: the session alone, refitted once and told; the way back drawn at
    rest and the topmost thing at its spot; a click over the session is the session's."""
    page = person.page                                                       # the page
    await command(page, "wing", {"wing": "bar", "shown": True})              # the manager
    await command(page, "wing", {"wing": "menu", "shown": True})
    await until(page, f"{VIEW}.wings.length === 2 && !document.getElementById('app').hasAttribute('data-alone')")
    await asyncio.sleep(0.5)                                                 # the terminal fitted to the manager
    seen["manager"] = await state(page)                                      # its grid
    await command(page, "fold")                                              # the session alone
    seen["alone"] = await until(page, f"(s => s.alone && s.grid.cols > {seen['manager']['grid']['cols']} && "
                                      "s.told === s.grid.cols && s)(" + STATE + ")", 10.0)  # refitted, the backend told
    await asyncio.sleep(2.6)                                                 # no move for more than two seconds
    seen["rest"] = await state(page)                                         # the way back at rest
    seen["spot"] = await page.eval(f"(([x, y]) => !!document.elementFromPoint(x, y).closest('.tb-back'))({BACK})")
    await move(page, 700, 400); await asyncio.sleep(2.6)                     # a move, then rest again
    seen["after"] = await state(page)                                        # the same
    await page.eval(SENT)                                                    # count what is sent
    await page.eval("(window.__sent.length = 0, 1)")                         # from here
    await person.click_cell(5, 5)                                            # a click over the session
    await asyncio.sleep(0.6)                                                 # anything sent would be by now
    seen["elsewhere"] = {"sent": await page.eval("window.__sent.slice()"), "alone": (await state(page))["alone"]}


async def back_click(person, seen: dict) -> None:
    """The focus in the terminal; the way back clicked: unfolded, the focus still in the terminal, `s` typed there."""
    page = person.page                                                       # the page
    await person.click_cell(2, 2)                                            # into the terminal
    await until(page, "document.getElementById('term').contains(document.activeElement)")
    await page.eval(SENT)                                                    # count what is sent
    x, y = await until(page, f"(s => s.back && {BACK})({STATE})", 5.0)       # where it is, at rest
    await move(page, x, y)                                                   # onto it
    await (await person.front()).mouse(x, y)                                 # pressed and released
    seen["back"] = await until(page, f"(s => !s.alone && {VIEW}.wings.length === 2 && s)({STATE})", 5.0)  # unfolded
    seen["focus"] = await page.eval("document.activeElement.className")      # still the terminal's field
    await page.eval("(window.__sent.length = 0, 1)")                         # from here
    await person.type("s")                                                   # a letter: the session's
    await asyncio.sleep(0.6)                                                 # anything sent would be by now
    seen["sent"] = await page.eval("window.__sent.slice()")                  # no command


async def marks_at_rest(person, seen: dict) -> None:
    """A command from outside, folded: its mark in the top bar at rest; without it: nothing there."""
    page = person.page                                                       # the page
    await command(page, "fold")                                              # the session alone
    await until(page, f"(s => s.alone && s)({STATE})")
    await asyncio.sleep(2.6)                                                 # at rest
    await marked(page)                                                       # a command from outside
    seen["mark"] = await state(page)                                         # the mark drawn
    seen["mark-text"] = await page.eval("document.querySelector('#topbar #marks').innerText.replace(/\\s+/g, ' ')")
    await marked(page, False)                                                # as after a press
    seen["mark-off"] = await until(page, f"(s => !s.marks && s)({STATE})")   # nothing in the top bar
    await command(page, "fold")                                              # the manager back
    seen["mark-home"] = await until(page, "!!document.getElementById('marks').closest('#tabs') && "
                                          f"!{STATE}.alone")                 # the marks back in the line


async def manager_cases(person, seen: dict) -> None:
    """Folded, then `open-file`; a panel over the session alone; the Diff tab alone; the chord; the bar's wing alone at
    680 px; the left edge's peek."""
    page = person.page                                                       # the page
    await command(page, "fold")                                              # the session alone
    await until(page, f"{STATE}.alone")
    await command(page, "open-file", {"path": "README.md"})                  # a file opened while folded
    seen["file"] = await until(page, f"(s => !s.alone && s.tabs && s.menu && s)({STATE})")  # the manager
    await command(page, "close-file")                                        # closed: alone again
    await until(page, f"{STATE}.alone")
    await page.eval("document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'}))")  # a panel over it
    seen["panel"] = await until(page, f"(s => !s.alone && s.title && s.menu && s)({STATE})")
    await person.key("Escape")                                               # closed: alone again
    seen["panel-closed"] = await until(page, f"(s => s.alone && s)({STATE})")
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab, alone
    seen["diff"] = await until(page, f"(s => s.alone && s.diff && s)({STATE})")
    await command(page, "tab", {"tab": "session"})
    await person.click_cell(2, 2)                                            # the focus in the terminal
    await person.key("q", CTRL)                                              # the reserved chord
    seen["chord"] = await until(page, f"(s => !s.alone && s)({STATE})")      # the manager
    seen["chord-focus"] = await until(page, "!!document.activeElement.closest('#sessions') && 'list'")
    await command(page, "fold")                                              # alone again
    await until(page, f"{STATE}.alone")
    await move(page, 720, 450); await move(page, 0, 450)                     # rest at the left edge
    seen["peek"] = await peeked(page, "left")                                # the bar over the session
    await move(page, 720, 450)                                               # away
    await command(page, "wing", {"wing": "bar", "shown": True})              # the bar's wing alone
    await page.viewport(680, 800)                                            # narrower than the bar's rule
    seen["narrow"] = await until(page, f"(s => document.getElementById('bar').hidden && s)({STATE})")
    await page.viewport(1440, 900)                                           # back


async def checks(person) -> dict:
    """Every case, in the order a person meets them."""
    seen = {}                                                                # what was found
    page = person.page                                                       # the page
    seen["first"] = await state(page)                                        # a first start: nothing selected
    await attach_guide(page)                                                 # the guide, every wing hidden
    await folded(person, seen)                                               # alone, its way back
    await person.shot("session-alone")
    await back_click(person, seen)                                           # the way back
    await marks_at_rest(person, seen)                                        # the marks never folded away
    await manager_cases(person, seen)                                        # the manager's cases
    return seen                                                              # for the assertions


def test_the_session_alone_its_way_back_and_the_manager_otherwise(tmp_path):
    """The scene `whole` at 1440×900: every case of the session alone and of the manager around it."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden as it starts
            return await checks(person)
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    first, alone, rest = seen["first"], seen["alone"], seen["rest"]          # three states
    # Catches: a first start with nothing selected drawn as an empty window.
    assert (first["alone"], first["tabs"], first["menu"]) == (False, True, True)
    # Catches: the line, the strip, the key menu or the margin left around the session alone; a terminal not given the
    # window, or refitted without the backend being told.
    assert (alone["tabs"], alone["strip"], alone["menu"], alone["pad"]) == (False, False, False, "0px")
    assert alone["term"] == [0, 36, 1440, 864] and alone["told"] == alone["grid"]["cols"]  # under the top bar
    # Catches: the way back hidden at rest (the person: controls that come and go read as a bug), a layer left at
    # the top right corner, or a group holding a mark that has nothing to say.
    assert (rest["corner"], rest["back"], rest["marks"]) == (False, True, False) and seen["spot"] is True
    assert seen["after"]["back"] is True                                     # the same after a move and a rest
    assert seen["elsewhere"] == {"sent": [], "alone": True}                  # a click over the session is its own
    # Catches: a click on the way back that leaves the keys to the list (the next `s` would stop it).
    assert seen["back"]["alone"] is False and seen["focus"] == "xterm-helper-textarea" and seen["sent"] == []
    # Catches: the notice folded away with the line.
    assert seen["mark"]["marks"] is True and seen["mark"]["back"] is True    # in the top bar, at rest
    assert seen["mark-text"].startswith("outside select")                    # its words
    assert seen["mark-off"]["marks"] is False and seen["mark-home"] is True  # nothing when silent; home again
    # Catches: a file, a panel or a narrow window's own rule drawn as the session alone.
    assert (seen["file"]["tabs"], seen["file"]["menu"]) == (True, True)
    assert (seen["panel"]["title"], seen["panel"]["menu"], seen["panel-closed"]["alone"]) == (True, True, True)
    assert (seen["narrow"]["alone"], seen["narrow"]["tabs"]) == (False, True)
    # Catches: the Diff tab's content not drawn alone; the chord that no longer unfolds or leaves the keys elsewhere;
    # the left edge's peek lost over the session alone.
    assert (seen["diff"]["diff"], seen["diff"]["tabs"]) == (True, False)
    assert seen["chord"]["alone"] is False and seen["chord-focus"] == "list" and seen["peek"] is True
