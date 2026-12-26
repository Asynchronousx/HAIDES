"""The help's wheel (the person: «some small bugs into the help section: it doesnt scroll sometimes»), in headless
Chrome on the fake app with the scene `alive` (its folder is on the fake disk), at zoom 110, in a 1920×1200 window and a 1280×800 one. A wheel turn
over the keys list (it shows every key: nothing of its own to scroll) scrolls the help; over the commands list its
own rows move first, and the help moves once that list is at its end; New session's list of folders, another list of
`js/scroll`, still keeps every turn (only the help's two lists hand an unused turn on). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_help_wheel.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import press_line                            # a real press on a value
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = ((1920, 1200), (1280, 800))                                          # the person's window, the tests' own
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {{detail: {}}})), 1)"  # `?`'s action, or `+`'s
LISTED = "document.querySelectorAll('.panel-help .help-commands .help-row').length > 20"  # the table drawn
PANEL = "(p => ({top: p.scrollTop, max: p.scrollHeight - p.clientHeight}))(document.getElementById('panel'))"
TO = "(v => (document.getElementById('panel').scrollTo({top: v, behavior: 'instant'}), 1))"  # `#panel` placed
FIRST = "[...document.querySelectorAll('.panel-help .help-commands .help-row')].findIndex((r) => !r.hidden)"
AT = """(sel => { const p = document.getElementById('panel').getBoundingClientRect();
  const r = document.querySelector(sel).getBoundingClientRect();
  const top = Math.max(r.top, p.top), bottom = Math.min(r.bottom, p.bottom);
  return bottom > top + 4 ? [r.left + r.width / 2, (top + bottom) / 2] : null; })"""  # the middle of what is shown
BESIDE = "(r => [r.left + 40, r.top + r.height / 2])(document.getElementById('panel').getBoundingClientRect())"


async def turns(page, at, n: int) -> None:
    """`n` wheel turns down at `at`, then the smooth scroll settled."""
    for _ in range(n):                                                       # each notch
        await page.wheel(at[0], at[1], 100)                                  # one turn
        await asyncio.sleep(0.15)                                            # its scroll
    await asyncio.sleep(0.6)                                                 # settled


async def commands_list(page) -> dict:
    """`#panel` a little above its end, the commands list in view: turns over the list until `#panel` moves."""
    await page.eval(f"{TO}({(await page.eval(PANEL))['max'] - 120})")       # the list in view, `#panel` not at its end
    await asyncio.sleep(0.3)                                                 # placed
    start, at, trace = (await page.eval(PANEL))["top"], await page.eval(f"{AT}('.panel-help .help-commands')"), []
    rows = await page.eval("document.querySelectorAll('.panel-help .help-commands .help-row').length")  # one a turn
    for _ in range(rows + 5):                                                # the list's rows, then the help (bounded)
        await page.wheel(at[0], at[1], 100)                                  # one turn
        await asyncio.sleep(0.1)                                             # its scroll
        trace.append([await page.eval(FIRST), (await page.eval(PANEL))["top"]])  # the list's first row, `#panel`
        if trace[-1][1] > start + 0.5:                                       # the help moved
            break                                                            # handed on
    end = await page.eval("document.querySelector('.panel-help .help-commands .list-body').classList.contains('list-end')")
    return {"start": start, "at": at, "trace": trace[-3:], "turns": len(trace), "at_end": end,
            "panel_still": all(top <= start + 0.5 for _first, top in trace[:-1])}  # the help kept still before


async def help_at(person, width: int, height: int) -> dict:
    """At one window size: the keys list's turns, the commands list's, the new session's folder list's."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(width, height)                                       # the window
    await page.eval(OPEN.format(json.dumps("help")))                         # the help
    await until(page, LISTED)                                                # drawn
    await page.eval(f"{TO}(0)")                                              # the help from its top
    seen["panel"] = await page.eval(PANEL)                                   # it can scroll
    at = await page.eval(f"{AT}('.panel-help .help-keys')")                  # over the keys list
    await turns(page, at, 3)                                                 # three turns
    seen["keys"] = {"at": at, "top": (await page.eval(PANEL))["top"]}        # where the help went
    seen["commands"] = await commands_list(page)                             # the commands list, then the help
    await page.key("Escape")                                                 # the help closed
    await page.viewport(width, 420)                                          # a low window: the new panel scrolls
    await page.eval(OPEN.format(json.dumps("new")))                          # the new session's panel
    await until(page, "!!document.querySelector('.panel-new .choice-fold')")  # drawn
    await press_line(person, "in")                                           # its list of folders
    await until(page, "!!document.querySelector('.folder-names .folder-name')")  # filled
    await asyncio.sleep(0.5)                                                 # laid out
    await page.eval(f"{TO}(0)")                                              # from the panel's top
    await page.eval("(document.querySelector('.folder-names').scrollIntoView({block: 'nearest', behavior: 'instant'}), 1)")
    before, folders = (await page.eval(PANEL))["top"], await page.eval(f"{AT}('.folder-names .folder-name')")  # its first
    await turns(page, folders, 3)                                            # three turns
    over = (await page.eval(PANEL))["top"]                                   # the panel kept still
    await turns(page, await page.eval(BESIDE), 3)                            # beside the column
    seen["new"] = {"max": (await page.eval(PANEL))["max"], "before": before, "over_list": over, "at": folders,
                   "rows": await page.eval("document.querySelectorAll('.folder-names .list-body > *').length"),
                   "beside": (await page.eval(PANEL))["top"]}                # where the panel went
    await page.key("Escape"); await page.key("Escape")                       # its list, then the panel
    return seen                                                              # for the assertions


async def checks(person, _app) -> dict:
    """The manager, the person's zoom, both window sizes."""
    await unfolded(person)                                                   # the manager
    await command(person.page, "zoom", {"percent": 110})                     # the person's zoom
    await asyncio.sleep(0.5)                                                 # applied
    return {f"{w}x{h}": await help_at(person, w, h) for w, h in SIZES}       # both sizes


def test_a_wheel_turn_over_the_help_s_lists_scrolls_the_help_when_they_do_not_use_it(tmp_path, request):
    """Keys list: the help scrolls. Commands list: its rows first, the help at its end. The new panel's list: as
    before, it keeps every turn."""
    seen = run_pair(tmp_path, request, ("alive",), checks)                    # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    for size, s in seen.items():                                             # each window
        assert s["panel"]["max"] > 100, size                                 # the help can scroll at this size
        # Catches: the keys list swallowing the turn (it has nothing to scroll; the person's «doesn't scroll»).
        assert s["panel"]["top"] == 0 and s["keys"]["top"] > 0, size
        # Catches: the commands list handing a turn on before its end, or never handing it on at its end.
        c = s["commands"]                                                    # the commands list's run
        assert c["panel_still"] and c["at_end"] and c["trace"][-1][1] > c["start"] + 0.5, size
        assert c["trace"][-1][0] > 0, size                                   # its own rows moved first
        # Catches: the hand-on reaching every list of `js/scroll` (another panel's list must keep its turns).
        n = s["new"]                                                         # the new session's panel
        assert n["rows"] > 0 and n["max"] > 0 and n["over_list"] == n["before"] and n["beside"] > n["over_list"], size
