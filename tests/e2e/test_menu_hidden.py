"""The key menu hidden by the person's setting `quick_commands` («a way to hide the bottom menu»), in headless
Chrome on the fake app with the scene `whole` at 1440×900, the guide's row attached (the edge peek's window).

The row «Quick commands» of the settings panel shows the chosen value; a press on `hidden` hides the menu at once with the
view unchanged, for every page, and a reload keeps it. Hidden, in the manager, the centre is taller by the menu's box
and its top margin; the session alone is unchanged; `f` twice leaves the menu hidden; a panel opened from the session
alone has no menu while hidden and has it while shown. A message (a refused `hide`: the fake app refuses every stop)
is drawn as the line alone over the lower edge, the centre's box and the terminal's size the same before, during and
after, gone five seconds after it was said; one said in the session alone is drawn, once the manager is entered within
the five seconds, for what is left of them. With «Edge peek» on the pointer resting at the lower edge shows the whole
menu in the manager (the bar shown, a file open beside the centre), and with it off does not; a message while the menu
is peeked leaves the peek whole, with the new words; the end of a message's five seconds changes nothing of a peek.
No session is started.

The reserved chord opens a hidden menu (`tests/e2e/test_quick_bar.py`), so the manager is entered by the command here.
The rest with «Edge peek» off is made at the lower edge away from its middle: the middle then holds the hidden menu's
grip, which shows the menu whatever that setting says (the menu's own way back, the person: «i can hide the
shell/settings bottom panel but never recover it»); the edge itself, away from the grip, still shows nothing. The
rest with «Edge peek» on is made there too, so that it is the edge's rest, not the grip, that shows the menu.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_hidden.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pane_page import command                                      # a command as the page sends it
from tests.e2e.peek_page import (attach_guide, centre, gone, move, none_after_a_second, peeked, record_sent,  # the
                                 settled, window)                            # edge peek's shared parts
from tests.e2e.test_settings import click                                    # a real click on an element
from tests.e2e.settings_page import unfold                                   # a folding row opened
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MENU = """(() => { const k = document.getElementById('keymenu'), c = getComputedStyle(k);
  const shown = (s) => (e => !!e && getComputedStyle(e).display !== 'none')(k.querySelector(s));
  return {hidden: k.hidden, display: c.display, position: c.position, peek: k.classList.contains('peek'),
    said: k.querySelector('.said').textContent, said_shown: shown('.said'), keys: shown('.menu-keys'),
    settings: shown('.menu-right'), alone: document.getElementById('app').hasAttribute('data-alone')}; })()"""
BOX = """(() => { const r = (id) => (b => [b.left, b.top, b.width, b.height])(document.getElementById(id).getBoundingClientRect());
  return {pane: r('pane'), menu: r('keymenu'), margin: parseFloat(getComputedStyle(document.getElementById('keymenu')).marginTop),
    term: r('term'), size: window.__ade.size()}; })()"""                    # the centre and the menu as laid out
ROW = """(() => { const r = [...document.querySelectorAll('.settings-line')].find((l) =>
  l.querySelector('.settings-word').innerText === 'Quick commands'); return r &&
  [...r.querySelectorAll('.settings-btn')].map((b) => b.innerText + (b.classList.contains('chosen') ? '*' : '')); })()"""
PRESS = """(w => { const r = [...document.querySelectorAll('.settings-line')].find((l) =>
  l.querySelector('.settings-word').innerText === 'Quick commands'); const b = [...r.querySelectorAll('.settings-btn')]
  .find((e) => e.innerText === w); b.scrollIntoView({block: 'center'}); const x = b.getBoundingClientRect();
  return [x.left + x.width / 2, x.top + x.height / 2]; })"""                # a value of the row, where it is drawn
WENT = "window.__line.length > 0 && !window.__line.at(-1)[1]"                # the last frame noted: not drawn
WATCH = """(() => { window.__line = []; window.__words = []; const k = document.getElementById('keymenu');
  let last = null; const tick = () => { const now = k.hidden && !k.classList.contains('peek')
    && getComputedStyle(k).display !== 'none'; if (now !== last) { window.__line.push([performance.now(), now]);
    last = now; } requestAnimationFrame(tick); }; tick();
  new MutationObserver(() => window.__words.push([performance.now(), k.querySelector('.said').textContent]))
    .observe(k.querySelector('.said'), {childList: true, characterData: true, subtree: true}); return 1; })()"""
VIEW = "JSON.stringify(window.__ade.state().view)"                          # the shared view, as pushed
HIDDEN = "window.__ade.state().settings.values.quick_commands === 'asked'"       # the setting, as pushed
DRAWN_ALONE = f"(m => m.hidden && !m.peek && m.display !== 'none' && m)({MENU})"  # the line alone is drawn
NOT_DRAWN = f"(m => m.display === 'none' && m)({MENU})"                       # nothing of the menu drawn
PANEL = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)"  # as `,` opens it
NO_FOCUS = "(document.activeElement && document.activeElement.blur(), 1)"   # the keys to the page's key map
STILL = """new Promise((done) => { const box = document.querySelector('.panel-settings'), end = performance.now() + 10000;
  let last = performance.now(); const seen = new MutationObserver(() => { last = performance.now(); });
  seen.observe(box, {childList: true, subtree: true});
  const tick = () => { if (performance.now() - last > 800 || performance.now() > end) { seen.disconnect();
    return done(performance.now() - last > 800); } setTimeout(tick, 100); }; tick(); })"""  # its reads drawn
FITS = """(() => { const wide = (e) => e.getBoundingClientRect().width, term = document.getElementById('term');
  return wide(term.querySelector('.xterm-screen')) <= wide(term); })()"""      # the terminal is no wider than its place


async def manager(person) -> None:
    """The reserved chord: the manager unfolded, the focus in the list."""
    await person.key("q", CTRL)                                              # as a person unfolds
    await until(person.page, "!document.getElementById('bar').hidden && !document.getElementById('app')"
                             ".hasAttribute('data-alone')")                  # the bar back, not the session alone


async def manager_closed(person) -> None:
    """The manager with the keys in the list and the menu still closed: as a press in the list, not by the chord."""
    await command(person.page, "unfold")                                     # what the last fold hid
    await until(person.page, "!document.getElementById('bar').hidden && !document.getElementById('app')"
                             ".hasAttribute('data-alone')")                  # the bar back, not the session alone
    await person.page.eval("(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)")


async def press_value(person, word: str) -> None:
    """A real press on the value `word` of the row «Quick commands» (the settings panel open), once the panel is still: the
    answers of its reads (palettes, families, profiles) each draw it whole, and a button replaced between a press and
    its release gets no click."""
    assert await person.page.eval(STILL), "the settings panel never stood still"  # 0.8 s with no redraw
    x, y = await person.page.eval(f"{PRESS}({json.dumps(word)})")            # where it is drawn
    await asyncio.sleep(0.3)                                                 # the scroll settles before the press
    await (await person.front()).mouse(x, y)                                 # pressed and released


async def the_row_and_the_boxes(person) -> dict:
    """The row, a press on `hidden` (a second page open), the boxes shown and hidden, `f` twice, a reload."""
    page, seen = person.page, {}                                             # page 1; what was found
    seen["alone_shown"] = await page.eval(BOX)                               # the session alone, the menu shown
    await manager(person)                                                    # the manager
    seen["manager_shown"] = [await page.eval(BOX), await page.eval(MENU)]    # the menu drawn, its box
    other = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a second page
    assert await person.wait_ready(page=other)                               # booted
    await click(person, ".tb-settings")                                    # the settings panel
    await unfold(person, "More")                                             # the row is inside «More»
    seen["row"] = await until(page, ROW)                                     # the row, the chosen value marked
    seen["view"] = await page.eval(VIEW)                                     # the view before the press
    await press_value(person, "when asked")                                      # pressed
    seen["pressed"] = [await until(page, f"{HIDDEN} && document.getElementById('keymenu').hidden"), await page.eval(ROW),
                       await page.eval(VIEW)]                                # pushed and hidden, the view unchanged
    seen["other"] = await until(other, f"{HIDDEN} && document.getElementById('keymenu').hidden")  # every page
    await person.chrome.close_page(other)                                    # gone
    await person.shot("menu-hidden-01-settings")
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")  # closed
    seen["manager_hidden"] = [await page.eval(BOX), await page.eval(MENU)]   # the centre taller
    await person.shot("menu-hidden-02-manager")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)")  # the list's keys
    await person.key("f"); await until(page, "document.getElementById('app').hasAttribute('data-alone')")  # alone
    await asyncio.sleep(0.5)                                                 # the terminal refitted
    seen["alone_hidden"] = await page.eval(BOX)                              # the session alone, the menu hidden
    await page.eval(NO_FOCUS); await person.key("f")                         # `f` again, by the key map
    await until(page, "!document.getElementById('app').hasAttribute('data-alone')")  # back
    seen["f_twice"] = await page.eval(MENU)                                  # still hidden
    again = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a reload
    assert await person.wait_ready(page=again)                               # booted
    seen["reloaded"] = await until(again, f"{HIDDEN} && document.getElementById('keymenu').hidden")
    await person.chrome.close_page(again)                                    # gone
    return seen                                                              # for the assertions


async def a_panel_from_the_session_alone(person) -> dict:
    """From the session alone, the settings panel opened: no menu while hidden; `shown` pressed there: the menu."""
    page, seen = person.page, {}                                             # page 1; what was found
    await command(page, "fold")                                              # the session alone
    await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    await page.eval(PANEL); await until(page, ROW)                           # the panel over it
    await unfold(person, "More")                                             # the row is inside «More»
    seen["hidden"] = await page.eval(MENU)                                   # no menu
    await press_value(person, "always")                                      # shown again, from the row
    seen["shown"] = [await until(page, "window.__ade.state().settings.values.quick_commands === 'always' && "
                                       "!document.getElementById('keymenu').hidden"), await page.eval(ROW)]
    return seen                                                              # for the assertions


def test_the_row_hides_the_menu_in_the_manager_and_nothing_else(tmp_path):
    """The row, the press, every page, the centre's room, the session alone, `f` twice, a reload, a panel."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            await attach_guide(person.page)                                  # the guide's terminal: the session alone
            seen = await the_row_and_the_boxes(person)                       # the row and the boxes
            seen["panel"] = await a_panel_from_the_session_alone(person)     # a panel from the session alone
            return seen
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    shown, menu = seen["manager_shown"]                                      # the manager, the menu drawn
    hidden, gone_menu = seen["manager_hidden"]                               # the manager, the menu hidden
    # Catches: a row missing, or `hidden` chosen at a first start (the app must be straightforward out of the box).
    assert seen["row"] == ["when asked", "always*"] and menu["hidden"] is False and menu["keys"] is True
    # Catches: a press that waits for a move of the view to hide the menu (layout's inputs), writes the view (the wing
    # `menu`), or is not pushed to every page.
    assert seen["pressed"] == [True, ["when asked*", "always"], seen["view"]] and seen["other"] is True
    # Catches: a hidden menu that keeps its room (its box or its 12 px margin), or one that moves the pane sideways.
    assert gone_menu["display"] == "none" and hidden["pane"][:3] == shown["pane"][:3]
    assert abs(hidden["pane"][3] - (shown["pane"][3] + shown["menu"][3] + shown["margin"])) < 0.5
    # Catches: a menu that stops short of the window's sides, or is not as tall as the top bar.
    assert shown["margin"] == 0 and shown["menu"] == [0, 864, 1440, 36]     # under everything, one line
    # Catches: the session alone drawn otherwise once the menu is hidden.
    assert seen["alone_hidden"]["pane"] == seen["alone_shown"]["pane"] and seen["alone_hidden"]["size"] == seen["alone_shown"]["size"]
    # Catches: a fold and an unfold that bring the menu back (the setting is not the view's wing), or a reload that
    # forgets it.
    assert seen["f_twice"]["hidden"] is True and seen["f_twice"]["alone"] is False and seen["reloaded"] is True
    # Catches: a panel from the session alone that brings the menu back while hidden, or keeps it away while shown.
    assert seen["panel"]["hidden"]["hidden"] is True and seen["panel"]["hidden"]["alone"] is False
    assert seen["panel"]["shown"] == [True, ["when asked", "always*"]]


async def say_with_d_twice(person) -> None:
    """A refused command said by the page: `d` twice on the guide (a row the fake runs: its stop is refused)."""
    await person.key("d"); await asyncio.sleep(0.3); await person.key("d")   # the second press sends `hide`


async def the_line_alone(person) -> dict:
    """Hidden; a refused `hide` in the manager: the line alone, the boxes before, during, after, its five seconds;
    then one said in the session alone, the manager entered within the five seconds."""
    page, seen = person.page, {}                                             # page 1; what was found
    await command(page, "setting", {"name": "quick_commands", "value": "asked"}); await until(page, HIDDEN)
    await manager_closed(person)                                             # the manager, the guide selected
    await page.eval(WATCH)                                                   # the line's frames, the words' times
    seen["before"] = await centre(page)                                      # the centre, the terminal's size
    await say_with_d_twice(person)                                           # said
    seen["during"] = [await until(page, DRAWN_ALONE, 10.0), await centre(page)]  # drawn alone
    await person.shot("menu-hidden-03-line-alone")
    seen["after"] = [await until(page, NOT_DRAWN, 10.0), await centre(page)]  # gone
    await until(page, WENT, 10.0)                                            # the frame that saw it go is noted too
    seen["times"] = [await page.eval("window.__words.splice(0)"), await page.eval("window.__line.splice(0)")]
    await command(page, "fold"); await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    await asyncio.sleep(0.5); await page.eval(NO_FOCUS)                      # the keys to the key map
    await say_with_d_twice(person)                                           # said in the session alone
    await until(page, "window.__words.length > 0", 10.0)                     # its words written
    seen["alone"] = await page.eval(MENU)                                    # nothing drawn there
    await asyncio.sleep(2.0)                                                 # two of the five seconds
    await command(page, "unfold")                                            # the manager, with no key pressed
    await until(page, DRAWN_ALONE, 10.0); await until(page, NOT_DRAWN, 10.0)  # drawn, then gone
    await until(page, WENT, 10.0)                                            # noted by the frame that saw it
    seen["later"] = [await page.eval("window.__words.splice(0)"), await page.eval("window.__line.splice(0)")]
    return seen                                                              # for the assertions


def test_a_message_is_drawn_alone_for_five_seconds_and_resizes_nothing(tmp_path):
    """The line alone over the lower edge, the centre and the terminal unmoved, gone after five seconds."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            await attach_guide(person.page)                                  # the guide's terminal
            return await the_line_alone(person)                              # the checks
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    line, during = seen["during"]                                            # the line, the centre then
    # Catches: a message lost while the menu is hidden, the keys or `settings` drawn with it, `hidden` written for it
    # (the layout asked to redraw), or a line in the flow.
    assert line["said"] == "hide: the fake app stops no session" and line["said_shown"] is True
    assert (line["keys"], line["settings"], line["hidden"], line["position"]) == (False, False, True, "fixed")
    # Catches: a message that resizes the centre or the terminal (each would resize the session's pty twice).
    assert seen["before"] == during == seen["after"][1]
    # Catches: a line that stays, or one that goes before its five seconds.
    (said_at, _w), (_t, emptied) = seen["times"][0]                          # the one message, then its words gone
    drawn = [t for t, on in seen["times"][1] if on]                          # frames it came
    went = [t for t, on in seen["times"][1] if not on and t > said_at]       # frames it went
    assert len(drawn) == 1 and len(went) == 1 and 4950 <= went[0] - said_at <= 8000 and emptied == "", seen["times"]
    # Catches: the line drawn in the session alone (it is the session alone, unchanged).
    assert seen["alone"]["display"] == "none" and seen["alone"]["alone"] is True
    # Catches: a message said in the session alone lost in the manager, or drawn there for five fresh seconds.
    (said_at, _w), *_rest = seen["later"][0]                                 # the second message, then its end
    came = [t for t, on in seen["later"][1] if on][0]                        # drawn in the manager
    left = [t for t, on in seen["later"][1] if not on and t > came][0]       # gone
    assert came - said_at >= 1500 and 4950 <= left - said_at <= 8000, seen["later"]


async def the_peek_in_the_manager(person) -> dict:
    """The manager with a file beside the centre, the menu hidden: a message, a rest at the lower edge, the five
    seconds' end, another message while peeked; then the setting off."""
    page, seen = person.page, {}                                             # page 1; what was found
    await command(page, "setting", {"name": "quick_commands", "value": "asked"}); await until(page, HIDDEN)
    await manager_closed(person)                                             # the manager, the bar shown
    path = await until(page, "(d => d && d.first.length && d.first[0].path)(window.__ade.state().panels.diff)")
    await command(page, "open-file", {"path": path})                         # a file beside the centre
    await until(page, "!document.getElementById('filepane').hidden && document.querySelector('#filepane .file-body').childElementCount")
    await until(page, FITS, 10.0)                                            # its new width comes just after the file's words
    seen["base"], seen["view"] = await centre(page), await page.eval(VIEW)   # the centre; the view
    await say_with_d_twice(person); await until(page, DRAWN_ALONE, 10.0)     # the line alone
    await record_sent(page)                                                  # every command from now on
    await move(page, 720, 450); await move(page, 300, 899)                   # a rest at the lower edge, off the grip
    seen["peeked"] = await peeked(page, "bottom"); await settled(page, "bottom")  # shown whole
    seen["whole"] = await page.eval(MENU)                                    # the keys, `settings`, the words
    await person.shot("menu-hidden-04-peek")
    await asyncio.sleep(6.0)                                                 # past the message's five seconds
    seen["after_five"] = await page.eval(MENU)                               # the peek unchanged
    await person.key("s"); await until(page, f"(m => m.said.startsWith('stop') && m)({MENU})", 10.0)  # new words
    seen["new_words"] = [await page.eval(MENU), await centre(page), await page.eval("window.__sent.slice()")]
    await move(page, 720, 450); seen["gone"] = await gone(page, "bottom")    # out of it: gone
    seen["view_after"] = await page.eval(VIEW)                               # the shared view
    await command(page, "edge-peek", {"value": "off"})                      # the peek off
    await until(page, "window.__ade.state().settings.values.edge_peek === 'off'")
    await move(page, 720, 450); await move(page, 300, 899)                   # a rest at the lower edge, off the grip
    seen["off"] = await none_after_a_second(page)                            # nothing
    return seen                                                              # for the assertions


def test_the_lower_edge_peeks_the_whole_menu_in_the_manager_and_a_message_keeps_it(tmp_path):
    """Hidden by the setting, the menu peeked whole in the manager; a message keeps the peek whole; off, none."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            await attach_guide(person.page)                                  # the guide's terminal
            return await the_peek_in_the_manager(person)                     # the checks
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    whole, after, (words, box, sent) = seen["whole"], seen["after_five"], seen["new_words"]  # the peek's moments
    # Catches: the peek closed or cut to the line alone while a message stands, or no peek in the manager.
    assert seen["peeked"] is True and (whole["peek"], whole["keys"], whole["settings"], whole["hidden"]) == (
        True, True, True, True)
    # Catches: the end of the five seconds taking anything from a peek.
    assert (after["peek"], after["keys"], after["settings"], after["said"]) == (True, True, True, "")  # words gone
    # Catches: a message that ends the peek or takes its keys, or a peek that moved the centre or wrote anything.
    assert (words["peek"], words["keys"], words["said"]) == (True, True, "stop: the fake app stops no session")
    assert box == seen["base"] and [n for n in sent if n != "stop"] == [] and seen["view_after"] == seen["view"]
    # Catches: a peek that stays after the pointer left, or one that opens with the setting off.
    assert seen["gone"] is True and seen["off"] == []
