"""A session in a window of its own, as a person has it on a real desktop, on any system: sent out by its row's menu, or
dragged out of the list with the system's mouse; it is among the system's windows under the session's name, takes a line
of the system's keyboard, and the list has its sign meanwhile. The control in its bar brings the session back; closed by
the window's own control or by the system's key, it is in the history, and starts again from there. The app goes on.

`person` is the one of `story_macos.py` or `story_windows.py`, with a session of each CLI started already; what differs
between the systems is behind their hands: `called`, `corner`, `bring`, `carry`, `close_pressed`, `close_by_key`."""
from __future__ import annotations

import asyncio                                                               # the hands work beside the page
import json                                                                  # a text in a page's expression
import time                                                                  # the bounds
from typing import Awaitable, Callable                                       # a way out; a way to close

from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.person import AutoPerson                                      # who works in that window's page
from tests.e2e.test_window import until                                      # a page's condition
from tests.native import other_cli, steps                                    # the other CLI; the page's steps
from tests.native.said import NotSo                                          # what a step says
from tests.native.window_page import InWindow                                # a page in a window

ENTRY = "Open in its own window"                                             # of the row's menu
BACK, HISTORY = ".own-back", "#sessions .section-head .history-ctl"          # the way back; the history's control in the list
OUT = "(window.__ade.state().apart || []).map((one) => one.key)"             # which sessions are out
KEYS = "window.__ade.state().rows.map((row) => row.key)"                     # the list, in its order
LINE_OF = "[...document.querySelectorAll('.popup-menu > *')].findIndex((e) => e.textContent.startsWith(%s)) + 1"  # an entry
KEPT = "([...document.querySelectorAll('#panel .history-row')].find((e) => e.querySelector('.name').textContent === %s) || " \
       "{ dataset: {} }).dataset.sid"                                        # its row in the history, by the conversation
SCREEN = "[screenX, screenY, outerWidth, outerHeight, screen.width, screen.height]"  # where the window stands, on what
# From the middle of the terminal to its lower left: a system that asks something does it over the middle of the screen,
# and a press there would give that question the keys (met on macOS 26: «find devices on local networks», for Python).
ASIDE = "(r => [24 - r.width / 2, r.height / 2 - 24])(document.querySelector('#term').getBoundingClientRect())"
WINDOW_S = 20.0                                                              # until a window has come, or has gone
ATTACHES_S = 2.0                                                             # longer than a pane takes to attach after a press on a row
OUTSIDE = 24                                                                 # so far beyond the window's edge the row is let go


async def lived(person) -> None:
    """Out by the menu and back; out by the mouse, closed by its control; out again, closed by the key."""
    story, first = person.story, "typed in its own window"                   # a line of each window
    with story.step("a session goes into a window of its own by its row's menu, answers there and comes back into its place"):
        before = await listed(person)                                        # the list as it stands
        await by_menu(person, person.key)                                    # of Claude Code
        own = await used(person, person.key, first, steps.answered(first))   # typed, answered
        await brought_back(person, person.key, own)                          # by the control in its bar
        await steps.reply_read(person.page, first)                           # what was said there is here
        if (after := await listed(person)) != before:                        # moved, or gone
            raise NotSo(f"the list was {before} and is {after}")             # said
    with story.step("dragged out of the list by the mouse, closed by its own control: it starts again from the history"):
        person.other = await out_and_closed(person, person.other, by_mouse, person.desk.close_pressed, "dragged out",
                                            "you said {}")                   # of the made-up CLI
    with story.step("closed by the system's key: it starts again from the history as well"):  # that window, not the app
        person.key = await out_and_closed(person, person.key, by_menu, person.desk.close_by_key, "closed by a key",
                                          steps.answered("{}"))              # of Claude Code
    with story.step("the main window goes on, with no session out"):         # after all of it
        await home(person), person.window()                                  # there, as the system lists it
        await steps.session_shown(person.page, person.key), await person.both("own-windows-gone")  # as before


async def asleep(person) -> None:
    """One that its person stopped goes out by the mouse, which starts it there; it comes back running."""
    with person.story.step("a session that sleeps is dragged out: it starts in its own window, answers there and comes back"):
        await home(person), await put_to_sleep(person, person.key)           # nothing of it runs
        await by_mouse(person, person.key)                                   # as one that runs
        own = await used(person, person.key, line := "woken in its window", steps.answered(line))  # no press more
        await brought_back(person, person.key, own)                          # to the pane, running
        await steps.reply_read(person.page, line)                            # said there


async def out_and_closed(person, key: str, way: "Callable[[object, str], Awaitable[None]]", close: "Callable[[str], None]",
                         line: str, answer: str) -> str:
    """`key` sent out by `way`, `line` said there and answered, its window closed by `close`; its key once it is started
    again from the history."""
    await home(person), await way(person, key)                               # whatever the step before has left
    own = await used(person, key, line, words := answer.format(line))        # said, answered
    name = await name_of(person, key)                                        # the window's title, the history's row
    await until(person.page.page, f"['done', 'idle'].includes({other_cli.state(key)})", 20.0)  # at rest: nothing is asked
    await asyncio.to_thread(close, name)                                     # its control, or a key
    await gone(person, name), await own.stop()                               # that window alone
    await until(person.page.page, f"!{KEYS}.includes({json.dumps(key)}) && !{OUT}.length", 15.0)  # not in the list
    return await from_the_history(person, name, words)                       # and there


async def listed(person) -> list:
    """The sessions of the list, in their order."""
    await steps.list_shown(person.page)                                      # unfolded
    return await person.page.page.eval(KEYS)                                 # by their keys


async def name_of(person, key: str) -> str:
    """What the list calls a session: its own window is called so."""
    return await person.page.page.eval(f"window.__ade.state().rows.find((row) => row.key === {json.dumps(key)}).name")


async def home(person) -> None:
    """Every session that is out brought back, as after a step that failed: the next one begins with none."""
    for key in await person.page.page.eval(OUT):                             # seldom one
        await command(person.page.page, "back", {"session": key})  # sent as a click sends it
    await until(person.page.page, f"!{OUT}.length", 10.0)                    # none


async def put_to_sleep(person, key: str) -> None:
    """The session stopped as its row's menu stops one: it is in the list, and nothing of it runs."""
    await asyncio.sleep(ATTACHES_S)                                          # a pane that still attaches would wake it again
    said = await command(person.page.page, "stop", {"session": key})         # sent as a press sends it
    if not said["ok"]:                                                       # refused
        raise NotSo(said["error"])
    row = f"window.__ade.state().rows.find((one) => one.key === {json.dumps(key)})"  # as pushed
    await until(person.page.page, f"{row}.pid === null", 20.0)               # no process


# ---- the two ways out ----
async def by_menu(person, key: str) -> None:
    """The row's menu opened by the right button, its entry pressed."""
    page = person.page                                                       # the app's
    await steps.list_shown(page)                                             # its rows
    await page.page.mouse(*await steps.middle(page, steps.row(key)), button="right")  # its menu
    entry = await until(page.page, LINE_OF % json.dumps(ENTRY), 5.0)         # which of its lines
    await steps.pressed(page, f".popup-menu > :nth-child({entry})")          # that one


async def by_mouse(person, key: str) -> None:
    """The row taken by the system's mouse, carried out of the window in steps and let go there; a picture on the way."""
    page, window = person.page, person.window()                              # the app's one window
    await steps.list_shown(page), await asyncio.to_thread(person.desk.bring, window)  # in front: the press is for it
    start = await on_screen(person, page, window, f"{steps.row(key)} .name")  # on its name
    end = beyond(*await page.page.eval(SCREEN))                              # outside
    person.story.fact("dragged", {"from": start, "to": end})                 # both on the screen
    await asyncio.to_thread(person.desk.carry, start, end, lambda: person.seen("carried"))  # pressed, moved, let go


def beyond(left: float, top: float, width: float, height: float, wide: float, tall: float) -> "tuple[float, float]":
    """A place outside the window, on the screen: right of it, under it, or left of it, whichever there is room for."""
    if left + width + OUTSIDE < wide:                                        # usual
        return left + width + OUTSIDE, top + height / 2                      # at its right
    if top + height + OUTSIDE < tall:                                        # as wide as the screen
        return left + width * 0.6, top + height + OUTSIDE                    # under it
    if left > OUTSIDE:                                                       # at the screen's right edge
        return left - OUTSIDE, top + height / 2                              # at its left
    raise NotSo("the window leaves no room beside it")                       # said: nothing to be let go on


async def on_screen(person, page: AutoPerson, window, selector: str) -> "tuple[float, float]":
    """Where the middle of an element stands on the screen: from the window's corner where the system tells it, else as
    the page knows it."""
    x, y = await steps.middle(page, selector)                                # in the page
    left, top = person.desk.corner(window) or await steps.corner(page)       # where the page begins
    return left + x, top + y                                                 # on the screen


# ---- the window ----
async def used(person, key: str, line: str, words: str) -> InWindow:
    """The window that came: the system's under the session's name, its page with that session, a line typed by the
    system's keyboard and answered with `words`, the sign in the list. The person at its page."""
    name, main = await name_of(person, key), person.page                     # what it is called; the app's page
    window = await came(person, name)                                        # as the system lists it
    person.story.fact(f"the window of «{name}»", window)                     # where, how large
    own = await page_of(person)                                              # its page
    await until(own.page, f"{steps.ATTACHED} === {json.dumps(key)}", 20.0)   # this session's terminal
    await until(main.page, f"!!document.querySelector({json.dumps(steps.row(key) + ' .out-mark')}).getClientRects().length", 10.0)
    await other_cli.shows(own, steps.PROMPT)                                 # drawn: from now on it reads what is typed
    x, y = await on_screen(person, own, window, "#term")                     # the middle of its terminal
    x, y = [at + part for at, part in zip((x, y), await own.page.eval(ASIDE))]  # where no question of the system's stands
    await asyncio.to_thread(lambda: (person.desk.bring(window), person.desk.click(x, y), person.desk.type(line),
                                     person.desk.press("enter")))            # the system's mouse and keyboard
    await other_cli.shows(own, words)                                        # answered there
    await person.both(f"own-window-{line.replace(' ', '-')}")                # the screen; the main page, with the sign
    return own                                                               # for what is done in it


async def page_of(person) -> AutoPerson:
    """The person at the page of the one session that is out, through the port the app was started with."""
    own = InWindow(person.page.port, person.pictures, apart=True)            # that page, not the main one
    await own.start()                                                        # connected
    if not await own.wait_ready(30.0):                                       # no state came
        raise NotSo(f"its page is not ready: {await own.page.eval('document.body.innerText')}")  # what it says
    return own                                                               # there


async def came(person, name: str):
    """The window called `name`, once the system lists it."""
    end = time.monotonic() + WINDOW_S                                        # bounded
    while not (window := await asyncio.to_thread(person.desk.called, name)):  # not yet
        if time.monotonic() > end:                                           # long enough
            raise NotSo(f"no window called {name!r}: {person.desk.windows()}")  # what there is
        await asyncio.sleep(0.4)                                             # a moment
    return window                                                            # as the system tells it


async def gone(person, name: str) -> None:
    """No window is called `name` any more."""
    end = time.monotonic() + WINDOW_S                                        # bounded
    while await asyncio.to_thread(person.desk.called, name):                 # still there
        if time.monotonic() > end:                                           # long enough
            raise NotSo(f"the window {name!r} is still there")               # said
        await asyncio.sleep(0.3)                                             # a moment


async def brought_back(person, key: str, own: AutoPerson) -> None:
    """The control in the window's bar pressed by the system's mouse: that window goes, the session is in the app's pane."""
    name = await name_of(person, key)                                        # whose window
    x, y = await on_screen(person, own, await asyncio.to_thread(person.desk.called, name), BACK)      # in its bar
    await asyncio.to_thread(person.desk.click, x, y)                         # pressed
    await gone(person, name), await own.stop()                               # closed by itself
    await until(person.page.page, f"!{OUT}.length && {steps.ATTACHED} === {json.dumps(key)}", 15.0)  # here again


async def from_the_history(person, name: str, words: str) -> str:
    """The history opened by its control in the list, the session called `name` started again from there with ↵; its key,
    once the words that were said in its own window are on the screen."""
    page = person.page                                                       # the app's
    await steps.list_shown(page), await steps.pressed(page, HISTORY)         # its control
    row = await until(page.page, KEPT % json.dumps(name), 10.0)              # which of its rows
    await person.both("history")                                             # as a person finds it
    await steps.pressed(page, f"#panel .history-row[data-sid={json.dumps(row)}] .name"), await page.key("Enter")  # chosen, started
    await until(page.page, steps.CLOSED, 15.0)                               # the panel goes once it is back
    key = await until(page.page, steps.ATTACHED, 30.0)                       # in the app's pane
    await other_cli.shows(page, words)                                       # its whole conversation
    if await name_of(person, key) != name:                                   # another one
        raise NotSo(f"the history gave back {await name_of(person, key)!r}, not {name!r}")  # said
    return key                                                               # it may be a new one
