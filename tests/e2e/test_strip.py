"""The strip is one line (207 entries must not fill the pane and leave the
terminal one row), in headless Chrome on the fake app with the scene `strip`. The terminal has the same rows on the
row with one subagent and on the row with 207; the line holds `main`, the entries that fit, then «… n more»; that
opens the list of the others, which takes the focus out of the terminal: Esc closes it and reaches neither the session
nor `page:back`, a letter goes nowhere, a click elsewhere only closes it, a click on an entry shows it (and it is on
the line from then on); a push that changes nothing makes no mutation in the strip. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_strip.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, click_listed                           # every command sent; a row's click
from tests.e2e.test_files import click                                       # a real click on an element
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.strip import MANY, ONE                               # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LIVE = ("(k => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && t.session === k; })"
        "(%r)")                                                              # a pty of that row
LINE = """(() => { const strip = document.getElementById('strip'), line = strip.querySelector('.strip-line');
  const shown = [...line.children].filter((e) => !e.hidden);
  return {height: strip.getBoundingClientRect().height, tops: [...new Set(shown.map((e) => Math.round(e.getBoundingClientRect().top)))],
          keys: shown.map((e) => e.dataset.agent), words: shown.map((e) => e.innerText.replace(/\\s+/g, ' ').trim()),
          right: Math.max(...shown.map((e) => e.getBoundingClientRect().right)), room: line.getBoundingClientRect().right,
          pushed: window.__ade.state().panels.strip.map((e) => e.agent)}; })()"""  # the line as drawn
LIST = """(() => { const box = document.querySelector('#strip .strip-list');
  const rows = [...box.querySelectorAll('.strip-row')].filter((e) => !e.hidden);
  const more = box.querySelector('.list-more');
  return {open: !box.hidden, focus: box.contains(document.activeElement), keys: rows.map((e) => e.dataset.agent),
          first: rows.length && rows[0].innerText.replace(/\\s+/g, ' ').trim(), more: more && !more.hidden ? more.textContent : '',
          above: box.getBoundingClientRect().bottom <= document.getElementById('strip').getBoundingClientRect().top + 0.5}; })()"""
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the keys go to the session
WATCH = """(() => { window.__muts = []; window.__obs = new MutationObserver((r) => { window.__muts.push(...r.map((x) => x.type)); });
  window.__obs.observe(document.getElementById('strip'), {subtree: true, childList: true, attributes: true, characterData: true});
  return 1; })()"""                                                          # every change in the strip
STOP_WATCH = "(window.__obs.disconnect(), window.__muts)"                    # what changed meanwhile
STATE = "(s => [s.view.subagent, s.view.wings.length, s.view.selected])(window.__ade.state())"  # what a key could move


async def rows_on(person, key: str) -> dict:
    """Click the row `key`; once its terminal is live and its strip drawn, the terminal's size and the line."""
    page = person.page                                                       # the page
    await click_listed(person, key)                                          # its live terminal
    await until(page, LIVE % key, 10.0)                                      # attached
    await until(page, "window.__ade.state().panels.strip.length && "
                      "document.querySelector('#strip .strip-line').children.length", 10.0)  # its strip drawn
    await asyncio.sleep(0.6)                                                 # the widget fitted to its room
    return {"size": await page.eval("window.__ade.size()"), "line": await page.eval(LINE)}


async def esc_and_letters(person, seen: dict) -> None:
    """Open the list; Esc closes it (the focus back in the terminal); letters while open, then a click elsewhere."""
    page = person.page                                                       # the page
    await page.eval(SENT)                                                    # every command sent, from here
    await page.eval("(window.__sent.length = 0, 1)")
    screen, state = await page.eval("window.__ade.screen()"), await page.eval(STATE)  # before
    await click(person, "#strip .more")                                      # «… n more»
    seen["open"] = await until(page, f"(l => l.open && l.focus && l)({LIST})", 5.0)  # the focus in the list
    await person.key("Escape")                                               # closes it, and only that
    seen["esc"] = [await until(page, f"!{LIST}.open", 5.0), await until(page, IN_TERM, 3.0)]
    await click(person, "#strip .more")                                      # open again
    await until(page, f"{LIST}.open", 5.0)
    for key in "sf":                                                         # stop, fold: commands in the list
        await page.key(key, 0, key)
    seen["letters_open"] = (await page.eval(LIST))["open"]                   # still open, nothing done
    await click(person, "#term")                                             # a click elsewhere: closes, nothing else
    seen["elsewhere"] = [await until(page, f"!{LIST}.open", 5.0), await until(page, IN_TERM, 3.0)]
    await asyncio.sleep(1.2)                                                 # anything sent would be echoed by now
    seen["after"] = {"sent": await page.eval("window.__sent"), "screen": await page.eval("window.__ade.screen()") == screen,
                     "state": await page.eval(STATE) == state}


async def pick_from_list(person, seen: dict) -> None:
    """Open the list and click its first entry: shown, the list closed, the entry on the line."""
    page = person.page                                                       # the page
    await click(person, "#strip .more")                                      # «… n more»
    listed = await until(page, f"(l => l.open && l)({LIST})", 5.0)
    agent = listed["keys"][0]                                                # the first one behind it
    await click(person, f"#strip .strip-row[data-agent={json.dumps(agent)}]")  # chosen
    await until(page, f"window.__ade.state().view.subagent === {json.dumps(agent)}", 5.0)
    await asyncio.sleep(0.4)                                                 # drawn
    line = await page.eval(LINE)
    seen["pick"] = {"agent": agent, "closed": not (await page.eval(LIST))["open"], "on_line": agent in line["keys"],
                    "one_line": len(line["tops"]) == 1, "words": line["words"][-1]}
    await person.shot("strip-03-picked")
    await click(person, "#strip .entry[data-agent='']")                      # `main` again
    await until(page, "window.__ade.state().view.subagent === null", 5.0)


async def checks(person, _app) -> dict:
    """The row with one subagent, then the one with 207; the list; a quiet push."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # 1440×900, the manager
    seen["one"] = await rows_on(person, ONE)                                 # one subagent
    await person.shot("strip-01-one")
    seen["many"] = await rows_on(person, MANY)                               # 207 subagents
    await person.shot("strip-02-many")
    seen["list"] = await page.eval(LIST)                                     # closed
    await esc_and_letters(person, seen)
    await pick_from_list(person, seen)
    await asyncio.sleep(1.5)                                                 # its last push drawn
    await page.eval(WATCH)                                                   # from here
    await asyncio.sleep(2.5)                                                 # two polls at least (one a second)
    seen["quiet"] = await page.eval(STOP_WATCH)                              # nothing in the strip
    return seen


def test_the_strip_is_one_line_and_its_list_takes_the_focus(tmp_path, request):
    """One line whatever the number; «… n more» opens the rest; Esc and clicks act on the list only."""
    seen = run_pair(tmp_path, request, ("strip",), checks)                   # one run
    print(f"strip: {json.dumps(seen)}")                                      # every value, before any is judged
    one, many = seen["one"], seen["many"]                                    # the two rows
    # Catches: the strip growing with its subagents and taking the terminal's rows.
    assert one["size"]["rows"] == many["size"]["rows"] and one["line"]["height"] == many["line"]["height"]
    assert one["line"]["tops"] == many["line"]["tops"] and len(many["line"]["tops"]) == 1  # one line
    assert one["line"]["words"] == ["main", "Explore: made-up lone subtask ●"]  # no hint: all fit; a row's dot
    keys = many["line"]["keys"]                                              # `main`, entries, the hint
    hidden = 207 - (len(keys) - 2)                                           # the subagents not on the line
    assert keys[0] == "" and keys[-1] == "\u0001more" and many["line"]["words"][-1] == f"… {hidden} more"
    # Catches: an order of the page's own (the backend's: the three running first, by id, then the newest).
    assert keys[1:-1] == many["line"]["pushed"][:len(keys) - 2] and many["line"]["pushed"][:4] == [
        "a0000000000000032", "a0000000000000078", "a00000000000000c8", "a0000000000000000"]  # running, then newest
    assert many["line"]["right"] <= many["line"]["room"] + 0.5 and 0 < hidden < 207  # nothing cut, some behind
    # Catches: Esc reaching the session (it interrupts Claude Code) or `page:back`, or the focus left in the list.
    assert seen["list"]["open"] is False and seen["open"]["above"] and seen["open"]["focus"]
    assert seen["open"]["keys"][0] == many["line"]["pushed"][len(keys) - 2] and seen["open"]["more"]  # the rest
    assert seen["esc"] == [True, True] and seen["letters_open"] is True and seen["elsewhere"] == [True, True]
    assert seen["after"] == {"sent": [], "screen": True, "state": True}      # no command, no byte, no move
    # Catches: a chosen entry not shown, or shown while off the line.
    assert seen["pick"]["closed"] and seen["pick"]["on_line"] and seen["pick"]["one_line"]
    # Catches: the strip rewritten at every push (a press straddling one would be lost).
    assert seen["quiet"] == []
