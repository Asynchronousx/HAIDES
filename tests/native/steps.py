"""What a person does in the app's page, by its own controls, on any system: starts a session in a folder, reads what it
says, types a line in it, finds it again after the window was closed. The made-up Claude Code answers
(`tests/windows/fake_claude.py`)."""
from __future__ import annotations

import asyncio                                                               # a movement of the system's
import contextlib                                                            # a press that fell beside
import itertools                                                             # the lines typed in a shell, counted
import json                                                                  # a text in a page's expression
import os                                                                    # which shell a person has here
from pathlib import Path                                                     # the folder
from typing import Awaitable, Callable, Sequence                             # a system's own key; a picture; some of them

from tests.e2e.cdp import CTRL                                               # a key held
from tests.e2e.person import AutoPerson                                      # who does it
from tests.e2e.shell_tab_page import IN_TAB_SHELL, TAB_RUNNING, TAB_SCREEN, VIEW_TAB, has  # the Shell tab
from tests.e2e.test_window import until                                      # a page's condition

PROMPT, HELLO = "say hello", "claude: hello"                                 # the first words, and what answers them
IN = ".panel-new .choice-fold[data-row=in]"                                  # the form's folder; a press opens its list
FIELD, FIRST = ".panel-new .other-folder", ".panel-new .first-prompt"        # the list's field, the prompt
OPEN = "!!(document.querySelector('.panel-new .other-folder') || {}).offsetParent"  # the list is open
PLUS, BROWSE = "#bar [title='New session (n)']", ".panel-new .other-box .browse"  # the list's `+`; the folder's button
VALUE = f"document.querySelector('{IN} .choice-value').dataset.whole"        # the folder, as a person reads it
CLOSED = "document.getElementById('panel').hidden"                           # no form is open
ATTACHED = "(() => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && t.session; })()"
# the same with no loader over it: what is typed under one goes in once it has gone, and its ↵ is never sent
READY = "(() => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && !t.card && t.session; })()"
CHOSEN = "window.__ade.state().terminal.session"                              # the session the pane is for, attached or not yet
ROWS = "window.__ade.state().rows.map((row) => [row.title || row.name, row.state, row.cwd])"  # the list as pushed
MENU = "!!document.querySelector('#keymenu .key') && document.querySelector('#keymenu .key').getClientRects().length > 0"
LISTED = "!document.getElementById('bar').hidden"                            # the list is shown
NEW, RESUME = ".start-acts .start-act:nth-child(1)", ".start-acts .start-act:nth-child(2)"  # «New session», «Resume …»
FILES = "document.getElementById('files').innerText"                         # the files of the session's folder, with their marks
CHANGES = "document.getElementById('diff-tab').innerText"                    # what the session's Diff tab says
OTHERS = "#diff-tab .diff-other"                                             # «other changes in this folder», folded
CHANGED = f"{OTHERS} + .diff-index .diff-entry"                              # the first file of them
TURNS = itertools.count(1)                                                   # each line of a shell ends with a number of its own
FULL = "outerWidth >= screen.width && outerHeight >= screen.height"          # the window is the whole screen
Ways = Sequence[tuple[str, Callable[[], None]]]                              # what a person does for one thing, one by one
TAB = """(() => { const s = window.__ade.state(), a = document.activeElement; return JSON.stringify({ tab: s.shell_tab,
  view: s.view, terminal: [s.terminal.kind, s.terminal.session, s.terminal.alive], keys: a && (a.id || a.className),
  drawn: [...document.querySelectorAll('#tab-row > *')].map((e) => e.className) }); })()"""  # when a tab does not show


def answered(line: str) -> str:
    """What the made-up one answers to a line."""
    return f"a made-up answer to «{line}»"                                   # its own words


async def corner(person: AutoPerson) -> "list[float]":
    """Where the page begins on the screen, as the page itself knows it: a window with no frame of the system's."""
    return await person.page.eval("[screenX + (outerWidth - innerWidth) / 2, screenY + outerHeight - innerHeight]")


async def middle(person: AutoPerson, selector: str) -> "list[float]":
    """The middle of an element of the page, where it stands now."""
    place = f"(() => {{ const e = document.querySelector({json.dumps(selector)}); if (!e || !e.getClientRects().length) " \
            "return null; const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"
    return await until(person.page, place)                                   # once it is drawn


async def pressed(person: AutoPerson, selector: str) -> None:
    """A press of the mouse in the middle of an element, once it stands still: a line that comes above a list moves it."""
    before, now = None, await middle(person, selector)                       # where it is drawn
    for _ in range(20):                                                      # two seconds at most
        if now == before:                                                    # as a moment ago
            break
        await asyncio.sleep(0.1)                                             # a hand is no quicker
        before, now = now, await middle(person, selector)                    # once more
    await person.page.mouse(*now)                                            # onto it, pressed, released


async def session_started(person: AutoPerson, folder: Path) -> str:
    """The new session's form filled as a person fills it; the session's key once it is drawn in the pane."""
    page = person.page                                                       # the app's
    await pressed(person, NEW)                                               # the start card's first line
    await folder_typed(person, folder)                                       # its whole path, as this system writes it
    await person.key("Enter"), await until(page, f"!({OPEN})", 10.0)         # taken: the list closes
    await pressed(person, FIRST)                                             # the first words
    await person.type(PROMPT)                                                # typed
    await person.key("Enter")                                                # started
    key = await until(page, READY, 60.0)                                     # attached by itself, its loader gone
    if not await person.wait_screen(lambda text: HELLO in text, 30.0):       # drawn
        raise AssertionError(f"the session does not say its first words: {await person.screen()!r}")  # what is there
    return key                                                               # its row's


async def folder_typed(person: AutoPerson, folder: Path) -> None:
    """The list of folders open, as it is by itself where none is known, and `folder` typed in its field."""
    await middle(person, IN), await asyncio.sleep(0.5)                       # drawn, its folders read
    if not await person.page.eval(OPEN):                                     # one is known
        await pressed(person, IN)                                            # its list
    await pressed(person, FIELD), await person.type(str(folder))             # typed
    await asyncio.sleep(0.6)                                                 # read


async def folder_chosen(person: AutoPerson, folder: Path, answered: "Callable[[], Awaitable[None]]") -> str:
    """The new session's form opened from the list, `folder` typed in it and the folder's button pressed; `answered` presses
    «choose» in the system's own dialog, which must have opened there. The folder the form has then; the form is closed."""
    page = person.page                                                       # the app's
    await list_shown(person), await pressed(person, PLUS)                    # its `+`
    await folder_typed(person, folder)                                       # where the dialog opens
    await pressed(person, BROWSE)                                            # the button
    await answered()                                                         # in the system's window
    said = await until(page, f"!({OPEN}) && {VALUE}", 15.0)                  # taken, as a person reads it
    for _ in range(3):                                                       # the form
        if not await page.eval(CLOSED):                                      # still open
            await person.key("Escape"), await asyncio.sleep(0.4)             # one of them closed
    await until(page, CLOSED, 5.0)                                           # nothing was started
    return said                                                              # to be compared


async def line_answered(person: AutoPerson, line: str) -> None:
    """A line typed in the session and answered there."""
    await pressed(person, "#term")                                           # the keys are the session's
    await person.type(line)                                                  # typed
    await person.key("Enter")                                                # sent
    await reply_read(person, line)                                           # answered


async def reply_read(person: AutoPerson, line: str) -> None:
    """The answer to `line` is on the terminal's screen."""
    if not await person.wait_screen(lambda text: answered(line) in text, 20.0):  # not within the bound
        raise AssertionError(f"no answer to {line!r}: {await person.screen()!r}")  # what is there


async def list_shown(person: AutoPerson, by: "Callable[[], None] | None" = None) -> None:
    """The list of the sessions brought back by its key, the tabs over the session with it; as it is when it is shown.
    `by`: how that key is pressed on the system's own keyboard; None: in the page."""
    if not await person.page.eval(LISTED):                                   # folded
        _ = by() if by else await person.key("q", CTRL)                      # Control on every system
        await until(person.page, LISTED)                                     # drawn


async def menu_shown(person: AutoPerson) -> None:
    """The quick commands at the window's foot, by their key: they stand there only when they are asked for."""
    if not await person.page.eval(MENU):
        await person.key("q", CTRL)                                          # from anywhere
        await until(person.page, MENU)                                       # drawn


def row(key: str) -> str:
    """The row of a session in the list."""
    return f"#sessions .row[data-key={json.dumps(key)}]"                     # by its key


async def session_shown(person: AutoPerson, key: str) -> None:
    """Another session chosen in the list, by a press on its row; pressed again when the list moved in that moment and
    the press fell beside, as a person does who sees that nothing happened. Its loader is waited for: a line typed
    under it is not sent (`READY`). One that is in the pane already and takes a line is not pressed: a press opens it
    anew, and `READY` still says so of the moment before."""
    chosen, there = (f"{what} === {json.dumps(key)}" for what in (CHOSEN, READY))  # the pane is for it; it takes a line
    await list_shown(person)                                                 # as every caller has it after
    if await person.page.eval(there):                                        # nothing to choose
        return
    for _ in range(3):                                                       # seldom more than one
        await list_shown(person), await pressed(person, row(key))            # the list; its row
        with contextlib.suppress(AssertionError):                            # not heard: once more
            await until(person.page, chosen, 4.0)                            # its CLI may take longer than this
            break                                                            # heard
    await until(person.page, there, 30.0)                                    # drawn, or it is said what never came


async def whole_screen(person: AutoPerson, ways: "Ways", bar: str, seen: "Callable[[], Awaitable[None]]") -> dict:
    """The window over the whole screen by one of `ways`, this system's own, looked at there, and back again. What the
    page's `bar` is before, there and after, and which way it went each time."""
    page = person.page                                                       # the app's
    if await page.eval(FULL):                                                # nothing could be seen to change
        raise AssertionError("the window has the screen's size already")     # said
    found = {"before": await page.eval(bar)}                                 # as the page has it
    for name, there in (("in full screen", True), ("after", False)):         # there, and back
        found[f"{name}, by"] = await turned(page, ways, there)               # asked for, and drawn
        await asyncio.sleep(1.0)                                             # the system's movement is over
        found[name] = await page.eval(bar)                                   # as the page has it now
        if there:                                                            # the one that is new
            await seen()                                                     # as a person sees it
    return found                                                             # to be compared


async def turned(page, ways: "Ways", there: bool) -> str:
    """The first of `ways` that the system hears: after it the window is the whole screen, or is not any more."""
    for name, asked in ways:                                                 # as a person tries the one, then the other
        asked()                                                              # its key, its entry
        with contextlib.suppress(AssertionError):                            # nothing happened: the next one
            await until(page, FULL if there else f"!({FULL})", 6.0)          # the system takes its time to draw it
            return name                                                      # this one
    raise AssertionError(f"none of {[name for name, _ in ways]} changes the full screen")  # a person would be stuck


async def tab_chosen(person: AutoPerson, name: str) -> None:
    """One of the session's three tabs shown by a press on it. The press is made again when it fell beside: the tabs stand
    after the session's title, and move in the moment in which it comes."""
    for turn in range(3):                                                    # as a person who sees that nothing happened
        await pressed(person, f"#tab-row .tab-{name}")                       # where it stands now
        with contextlib.suppress(AssertionError):                            # not shown: once more
            return await until(person.page, f"{VIEW_TAB} === {json.dumps(name)}", 2.0)  # as pushed
    raise AssertionError(f"three presses do not show the tab «{name}»: {await person.page.eval(TAB)}")  # what is there


async def change_read(person: AutoPerson) -> str:
    """The one change of the checkout (`world.checkout`), as the app reads it with this system's git: the file marked in the
    list of the files, and the new line in the session's Diff tab, under the changes that the session has not made itself:
    the made-up one writes no transcript. What the tab says; the session's own is shown again."""
    await until(person.page, f"/notes\\.txt\\s+M/.test({FILES})", 30.0)      # its row, with the mark of a change
    await tab_chosen(person, "diff")                                         # the tab, by a press
    await pressed(person, OTHERS), await pressed(person, CHANGED)            # opened; the file, its lines with it
    said = await until(person.page, has(CHANGES, "TWO"), 30.0)               # the line as it stands in the folder now
    await tab_chosen(person, "session")                                      # back to the session
    return said                                                              # both lines, the old one too


def end_said(number: int) -> str:
    """What is typed after a line so that its end is seen: a sum, which the shell prints and the typed line does not hold."""
    return f'echo "end-$({number}+0)"' if os.name == "nt" else f"echo end-$(({number}+0))"  # as either shell writes one


async def shell_says(person: AutoPerson, line: str) -> str:
    """The Shell tab opened, a line typed in it; its screen once the line has ended: this one, and not one before it, whose
    end is on the screen too. The session's tab is shown again."""
    page, number = person.page, next(TURNS)                                  # the app's; this line's own
    await tab_chosen(person, "shell")                                        # the tab, which starts it
    try:
        await until(page, TAB_RUNNING, 30.0)                                 # the person's own shell runs
        await until(page, IN_TAB_SHELL, 10.0)                                # and has the keys
    except AssertionError as error:                                          # neither says what is there instead
        raise AssertionError(f"{error}: {await page.eval(TAB)}") from error  # as pushed, as drawn, and who has the keys
    await person.page.type_text(f"{line}; {end_said(number)}")               # typed
    await person.key("Enter")                                                # sent
    said = await until(page, has(TAB_SCREEN, f"end-{number}"), 60.0)         # it has come to its end
    await tab_chosen(person, "session")                                      # back to the session
    return said                                                              # the whole screen


async def found_again(person: AutoPerson, key: str, line: str) -> str:
    """The session of an earlier window: known to the app, opened, with what was said in it. A backend that was running
    all the time opens it by itself, after a moment in which nothing is drawn; a new one offers it on its start card. How
    it was there: `opened`, `offered`, or `another` when the pane had another session and it was chosen in the list."""
    page = person.page                                                       # a new life of the page
    await until(page, f"window.__ade.state().rows.some((row) => row.key === {json.dumps(key)})", 30.0)  # listed
    which = f"(() => {{ const e = document.querySelector({json.dumps(RESUME)}), a = {ATTACHED}; if (a) return " \
            f"a === {json.dumps(key)} ? 'opened' : 'another'; " \
            "return e && e.getClientRects().length ? 'offered' : null; })()"  # none of them, for a moment
    how = await until(page, which, 30.0)                                     # as this person finds it
    if how == "offered":                                                     # it waits for the person
        await pressed(person, RESUME)                                        # the start card's second line
        await until(page, f"{ATTACHED} === {json.dumps(key)}", 30.0)         # attached
    elif how == "another":                                                   # the one that was looked at last
        await session_shown(person, key)                                     # chosen by its row
    await reply_read(person, line)                                           # its earlier words
    return how                                                               # to be said
