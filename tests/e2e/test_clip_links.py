"""Copy on select, paste on a right press, and the browser's menu (the person's remarks: «highlight + left click copy,
then right click paste»; «i can right click in the app via chrome and see the web page right click menu»), on the
fake app in headless Chrome at 1440×900. No session and no shell of the person is started: every pty runs `cat -v`,
so what reaches it comes back as text. Headless Chrome keeps its own clipboard: the desktop's is never touched.

- scene `shell` (no mouse asked anywhere): a drag over a word of the session writes it to the clipboard once, at the
  release and not while dragging; a right press pastes the clipboard into the session, and into the shell cleaned as
  its Ctrl+V is; the browser's menu is kept from the terminal, the shell and the bar, and left to an editable field; a
  refused clipboard is said on the message line;
- scene `clip_links` (the shell's program asked for mouse reports): a plain right press is the program's (its report
  arrives, nothing is pasted); with Shift held it pastes, cleaned;
- scene `clip_links` (the session rewrites a line ten times a second, as Claude Code does while it works): a pointer
  resting on an address gets its underline and keeps it while the session writes, and the backend is asked once; a
  plain click there opens exactly that address and nothing reaches the session; a path the checkout does not hold
  takes no underline, is asked about once, and its click stays the session's. The times are printed, never gated.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_clip_links.py [--shots DIR]
"""
import asyncio                                                               # the pauses between samples
import json                                                                  # the record, printed
import time                                                                  # the measures

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # modifier bits
from tests.e2e.clip_page import (MENUS, SAID, WRITES, clipboard_on, drag, held, put, refuse_read, right_press,  # the
                                 word_edges)                                 # clipboard's helpers
from tests.e2e.new_session_page import press_line                            # a real press on a value
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_link_click import SEGS, rest_on                          # the overlay as drawn; a rest on a text
from tests.e2e.shell_page import SHELL_SCREEN, attached, drawer_box, has, toggled  # the row attached; the drawer
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # a running row of the default fixture
SESSION = "window.__ade.screen()"                                            # the session's screen
SHELL_MOUSE = "document.querySelector('#shell .xterm').classList.contains('enable-mouse-events')"  # the shell's mode


async def session_checks(person, seen: dict) -> None:
    """In the session: a word dragged over is copied at the release; a right press pastes the clipboard."""
    page = person.page                                                       # page 1
    await person.type("one copied word ")                                    # echoed by `cat -v`
    await until(page, f"{SESSION}.includes('one copied word')")              # on the screen
    await page.eval(WRITES)                                                  # every write from now on
    start, end = await word_edges(person, "copied")                          # over the word
    seen["while_dragging"] = await drag(person, start, end)                  # what was written before the release
    seen["writes"] = await until(page, "window.__writes.length && window.__writes")  # after it
    seen["copied"] = await held(page)                                        # what the clipboard holds
    await person.shot("clip-01-selected-in-the-session")
    await put(page, "pasted by a right press")                               # copied by another program
    x, y = await person.cell_xy(20, 10)                                      # inside the terminal
    await right_press(person, x, y)                                          # the paste
    seen["session"] = await person.wait_screen(lambda s: "pasted by a right press" in s)  # what reached the pty


async def shell_and_menu_checks(person, seen: dict) -> None:
    """In the shell: a right press pastes, cleaned; the menu kept from the bar, left to a field; a refusal said."""
    page = person.page                                                       # page 1
    await toggled(person, True)                                              # the drawer, a shell running
    await put(page, "a\x1b[201~b")                                           # an escape that would end a bracket
    box = await drawer_box(page)                                             # the drawer's middle
    await right_press(person, box["x"], box["y"])                            # the paste
    seen["shell"] = await until(page, has("a[201~b"))                        # what reached the stand-in
    bar = await page.eval("(r => [r.left + r.width / 2, r.top + r.height / 2])"
                          "(document.querySelector('#sessions .section-head').getBoundingClientRect())")  # the
                                                                             # list's head: no menu of the rows' there
    await right_press(person, bar[0], bar[1])                                # a right press in the bar
    await refuse_read(person)                                                # the person said «Block»
    await right_press(person, box["x"], box["y"])                            # a paste asked again
    seen["said"] = await until(page, f"(t => t.startsWith('paste:') && t)({SAID})")  # said on the line
    await person.shot("clip-02-paste-refused-said")
    await page.eval("document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})) || true")  # `+`
    await until(page, "!!document.querySelector('.panel-new .choice-fold')"); await press_line(person, "in")  # its list
    field = await until(page, "(e => e && e.offsetWidth > 0 && (r => [r.left + 10, r.top + r.height / 2])"
                              "(e.getBoundingClientRect()))(document.querySelector('.other-folder'))")  # its field
    await right_press(person, field[0], field[1])                            # a right press on the field
    seen["menus"] = await until(page, "window.__menus.length >= 5 && window.__menus")  # every menu asked


async def plain_checks(person, _app) -> dict:
    """Scene `shell`: the session's copy and paste, then the shell's paste, the menu and a refusal."""
    page, seen = person.page, {}                                             # page 1; what was found
    await clipboard_on(person)                                               # granted, focused
    await attached(person, ROW)                                              # the session, its terminal live
    await page.eval(MENUS)                                                   # every menu from now on
    await session_checks(person, seen)
    await shell_and_menu_checks(person, seen)
    return seen


def test_a_drag_copies_at_its_release_and_a_right_press_pastes(tmp_path, request):
    """Copied once at the release, not while dragging; pasted by a right press in the session and in the shell, the
    shell's paste cleaned; the menu kept from the page but over a field; a refused clipboard said."""
    seen = run_pair(tmp_path, request, ("shell",), plain_checks)             # the default stand-ins
    # catches a copy on each change of the selection while the pointer moves, or no copy at all
    assert seen["while_dragging"] == [], seen["while_dragging"]
    assert seen["writes"] == ["copied"] and seen["copied"] == "copied", (seen["writes"], seen["copied"])
    # catches a right press that pastes nothing into the session
    assert seen["session"] is not None, "the right press pasted nothing into the session"
    # catches the shell's right-press paste going around its cleaning (ESC kept: a bracket ended early)
    assert "a[201~b" in seen["shell"] and "^[" not in seen["shell"], seen["shell"]
    # catches a refused clipboard dropped in silence
    assert seen["said"].startswith("paste: the clipboard could not be read"), seen["said"]
    # catches the browser's menu shown over the page, or taken from a field where its paste is the field's
    menus = [(m["inside"], m["kept"]) for m in seen["menus"]]                # where, and whether the page kept it
    assert menus == [("term", True), ("shell", True), ("bar", True), ("shell", True), ("input", False)], menus


async def mouse_checks(person, _app) -> dict:
    """Scene `clip_links`: the shell's program asked for the mouse; a plain right press, then one with Shift."""
    page, seen = person.page, {}                                             # page 1; what was found
    await clipboard_on(person)                                               # granted, focused
    await attached(person, ROW)                                              # the session, its terminal live
    await toggled(person, True)                                              # the drawer, a shell running
    await until(page, SHELL_MOUSE, 20)                                       # its program asked for the mouse
    await put(page, "not for the program")                                   # in the clipboard
    box = await drawer_box(page)                                             # the drawer's middle
    await right_press(person, box["x"], box["y"])                            # plain: the program's
    seen["report"] = await until(page, f"(s => s.split('^[[<2;').length === 3 && s)({SHELL_SCREEN})")  # its press
                                                                             # and its release, reported
    await put(page, "c\x1b[201~d")                                           # another text, with an escape
    await right_press(person, box["x"], box["y"], SHIFT)                     # with Shift: the paste
    seen["pasted"] = await until(page, has("c[201~d"))                       # pasted, cleaned
    await person.shot("clip-03-shell-mouse-shift-pasted")
    return seen


def test_where_the_program_asked_for_the_mouse_a_plain_right_press_is_its_own(tmp_path, request):
    """Mouse reports asked: the plain right press reaches the program as a report and pastes nothing; with Shift held
    the clipboard is pasted, cleaned, and no report of it is sent."""
    seen = run_pair(tmp_path, request, ("clip_links",), mouse_checks)        # the shell asks for the mouse
    # catches a right press that is both a report and a paste in vim, htop or tmux (its text there before Shift's)
    assert "not for the program" not in seen["pasted"], seen["pasted"]
    # catches Shift+right press going around the shell's cleaning (ESC kept: `cat -v` shows it as `^[`)
    assert "c^[[201~d" not in seen["pasted"], seen["pasted"]
    # catches a Shift+right press also reported to the program: the plain press and its release only
    assert seen["pasted"].count("^[[<2;") == 2, seen["pasted"]


URL = "https://made-up.invalid/guide"                                        # an address: confirmed without a read
MISSING = "made-up/missing.md"                                               # a path the checkout does not hold


async def watched(page, seconds: float) -> dict:
    """The overlay sampled every 50 ms for `seconds` while the pointer rests: when it was first drawn (ms after the
    rest began, or None), the share of samples it was drawn in, whether it was drawn at the last one."""
    start, samples, first = time.monotonic(), [], None                       # from now
    while time.monotonic() - start < seconds:                                # for the whole time
        drawn = await page.eval(SEGS) is not None                            # the underline as drawn now
        if drawn and first is None:                                          # the first time
            first = round((time.monotonic() - start) * 1000)                 # in ms
        samples.append(drawn)                                                # kept
        await asyncio.sleep(0.05)                                            # the next sample
    return {"first_ms": first, "share": round(sum(samples) / len(samples), 2), "last": samples[-1]}


async def busy_link_checks(person, _app) -> dict:
    """Scene `clip_links`: the session writes ten times a second; a rest on an address, its click; a rest on a path
    the checkout does not hold, its click."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ROW)                                              # the session, its terminal live
    await until(page, f"{SESSION}.includes('working ')", 10)                 # the stand-in draws
    await person.type(f"{URL} {MISSING} ")                                   # echoed under the counter
    await person.wait_screen(lambda s: MISSING in s, 10.0)                   # on the screen
    await page.eval(SENT)                                                    # every command and its arguments
    _grid, at = await rest_on(person, URL)                                   # the pointer rests on the address
    seen["url"] = await watched(page, 3.0)                                   # drawn, and kept, while it writes
    seen["url_asks"] = [a for a in await page.eval(TAKE) if a[0] == "link"]  # the backend asked
    await person.shot("links-01-underlined-while-the-session-writes")
    await (await person.front()).mouse(at[2], at[3])                         # pressed and released on it
    await asyncio.sleep(1.0)                                                 # its command sent
    seen["url_click"] = [a for a in await page.eval(TAKE) if a[0] != "link"]  # what the click sent
    _grid, at = await rest_on(person, MISSING)                               # a path the checkout does not hold
    seen["missing"] = await watched(page, 2.0)                               # never drawn
    await (await person.front()).mouse(at[2], at[3])                         # pressed and released on it
    await asyncio.sleep(1.0)                                                 # anything it would send
    sent = await page.eval(TAKE)                                             # every command since
    seen["missing_asks"] = [a for a in sent if a[0] == "link"]               # the backend asked
    seen["missing_click"] = [a for a in sent if a[0] != "link"]              # what the click sent
    return seen


def test_a_link_on_a_screen_that_keeps_drawing_is_underlined_and_opens_what_it_shows(tmp_path, request):
    """While the session writes ten times a second: the address under a resting pointer is underlined and stays so,
    asked about once; its click opens exactly it; the missing path is never underlined and its click is the
    session's."""
    seen = run_pair(tmp_path, request, ("clip_links",), busy_link_checks)    # the session draws
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # the times, for the record
    # catches a rest that every write of the session cancels: no underline while Claude Code works
    assert seen["url"]["first_ms"] is not None and seen["url"]["last"] is True, seen["url"]
    # catches a rest that asks the backend again at every write (two git processes each, for a path)
    assert seen["url_asks"] == [["link", {"text": URL}]], seen["url_asks"]
    # catches a click that opens anything but the underlined address, or opens it twice
    assert seen["url_click"] == [["open-link", {"text": URL}]], seen["url_click"]
    # catches an underline on a path the checkout does not hold, or a click there taken from the session
    assert seen["missing"]["first_ms"] is None and seen["missing_click"] == [], seen
    assert seen["missing_asks"] == [["link", {"text": MISSING}]], seen["missing_asks"]
