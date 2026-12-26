"""A line's number in the file pane, pressed, on the fake app with the scenes `whole` and `file_pane` in headless Chrome
at 1440×900: the reference goes into the selected session's input as one paste, never sent. What the stand-in read is
what counts: its recording, byte by byte. No session is started.

- At rest nothing is drawn; under the pointer the number's box lights, nothing moves, the hint says what a press does.
- A press, a double press, two presses with Shift, Esc, the numbers by keys.
- The session out of sight (the Diff tab, a subagent, the file alone, a panel, a narrow window) comes back first.
- Refused, not one byte read: a session that waits for an approval, a program that takes no paste, a pane that went to
  Claude Code's agent view.
- A diff: a line of the file on disk has a number to press, a removed one none; the Diff tab has both (`test_diff_ref.py`).
  A redraw of the file keeps the mark and the keys; another session drops the mark.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_line_ref.py [--shots DIR]
"""
import asyncio                                                               # a late byte would be there by then
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import move                                         # the pointer
from tests.e2e.stream_page import recordings                                 # what each stand-in read
from tests.e2e.test_key_line_kept import WORDS                               # the key line as drawn
from tests.e2e.test_look import ROLE                                         # a role variable as the page draws it
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.file_pane import APPROVAL, CHANGED, CODE             # the waiting row; two files

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the guide's row
SCENES = ("whole", "file_pane")                                              # the guide, then its files and its input
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the keys in the terminal
DRAWN = "window.__ade.screen().includes('made-up prompt')"                   # the stand-in's screen
PLACE = """((n) => { const e = document.querySelector(`#filepane .gutter[data-line="${n}"]`);
  if (!e) return null; e.scrollIntoView({block: 'nearest'}); const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                 # a number's gutter, in view
LOOK = """((n) => { const e = document.querySelector(`#filepane .gutter[data-line="${n}"]`), s = getComputedStyle(e.querySelector('.line-no'));
  return [s.backgroundColor, s.color, s.boxShadow, e.nextSibling ? Math.round(10 * (() => { const r = document.createRange();
    r.selectNodeContents(e); return r.getBoundingClientRect().right; })()) : null]; })"""  # the box as drawn; the gutter's right edge
LIT = """[...document.querySelectorAll('#filepane .line-no')].filter((e) => getComputedStyle(e).boxShadow !== 'none')
  .map((e) => e.textContent)"""                                              # the numbers whose box is drawn
FACTS = """((n) => { const e = document.querySelector(`#filepane .gutter[data-line="${n}"]`);
  return [e.title, e.getAttribute('role'), e.getAttribute('aria-label') === e.title, getComputedStyle(e).cursor]; })"""
HERE = "(e => e && e.dataset ? e.dataset.line || null : null)(document.activeElement)"  # the number with the keys


class Read:
    """What the stand-in of the pane read since the last look."""

    def __init__(self, tmp):
        """`tmp`: where the app made its folder."""
        self._tmp, self._seen = tmp, {}                                      # each recording's length, as last looked

    def new(self) -> bytes:
        """Every byte read since, whichever attach read it."""
        now = recordings(self._tmp)                                          # all of them
        fresh = b"".join(data[self._seen.get(name, 0):] for name, data in now.items())  # past the last look
        self._seen = {name: len(data) for name, data in now.items()}         # for the next one
        return fresh                                                         # as read

    async def until(self, want: bytes) -> bytes:
        """What was read since, once `want` is in it and nothing more came for a moment."""
        got = b""                                                            # collected
        for _ in range(60):                                                  # six seconds at most
            got += self.new()                                                # as it comes
            if want in got:                                                  # there
                break                                                        # one more look below
            await asyncio.sleep(0.1)                                         # a pause
        await asyncio.sleep(0.4)                                             # a second paste would be here
        return got + self.new()                                              # everything


async def press(person, line: int, shift: bool = False, count: int = 1) -> None:
    """A real press on the number of `line` (`count` 2: a double press)."""
    x, y = await until(person.page, f"{PLACE}({line})")                      # its place now
    page = await person.front()                                              # in front
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # onto it
    for n in range(1, count + 1):                                            # each click of the press
        for kind in ("mousePressed", "mouseReleased"):                       # down, up
            await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left",
                                                         "clickCount": n, "modifiers": SHIFT if shift else 0})


async def opened(person, path: str) -> None:
    """`path` open in the pane, its lines drawn."""
    await command(person.page, "open-file", {"path": path})                  # as a click in Files opens it
    await until(person.page, f"document.querySelector('#filepane .path').textContent === {json.dumps(path)}"
                             " && !!document.querySelector('#filepane .file-lines .gutter')")


async def looks(person, seen: dict) -> None:
    """At rest; under the pointer; away again."""
    page = person.page                                                       # the page
    await move(page, 700, 500)                                               # over the terminal
    seen["rest"] = [await page.eval(LIT), await page.eval(f"{LOOK}(12)")]    # nothing drawn; the box and the text's place
    seen["stops"] = await page.eval("[...document.querySelectorAll('#filepane [tabindex]')]"
                                    ".filter((e) => e.tabIndex >= 0).map((e) => e.dataset.line)")  # what Tab stops at
    x, y = await page.eval(f"{PLACE}(12)")                                   # the gutter's middle, not the digits'
    await move(page, x + 12, y)                                              # beside the number
    seen["hover"] = [await page.eval(LIT), await page.eval(f"{LOOK}(12)"), await page.eval(f"{FACTS}(12)")]
    seen["roles"] = [await page.eval(f"{ROLE}('raised')"), await page.eval(f"{ROLE}('text')"),
                     await page.eval(f"{ROLE}('dim')")]                      # the palette's own
    await person.shot("line-ref-01-hover")
    await move(page, 700, 500)                                               # away
    seen["away"] = await page.eval(LIT)                                      # dark again


async def presses(person, read: Read, seen: dict) -> None:
    """One line, then words typed after it; a double press; a range; the mark dropped by Esc and by a plain press."""
    page = person.page                                                       # the page
    await press(person, 12)                                                  # one line
    seen["one"] = await read.until(b":12 ")                                  # as the program read it
    seen["after"] = [await page.eval(IN_TERM), await page.eval(SAID)]        # the keys there; nothing said
    await person.type("why")                                                 # the person goes on
    seen["typed"] = await read.until(b"why")                                 # right after it
    await press(person, 13, count=2)                                         # by habit
    seen["double"] = await read.until(b":13 ")                               # once
    await press(person, 21, shift=True)                                      # the range's one end
    seen["marked"] = [await page.eval(LIT), await page.eval(HERE), (await read.until(b":21")) or None]  # lit, the keys, no byte
    await person.shot("line-ref-02-marked")
    await press(person, 17, shift=True)                                      # the other, above it
    seen["range"] = [await read.until(b" \x1b[201~"), await page.eval(IN_TERM)]  # in order; the keys back
    await press(person, 5, shift=True)                                       # a mark again
    await person.key("Escape")                                               # dropped: the session never hears it
    seen["dropped"] = [await page.eval("document.querySelectorAll('.gutter.marked').length"), await page.eval(IN_TERM),
                       (await read.until(b"\x1b")) or None]                  # in one press, the keys back
    await press(person, 5, shift=True)                                       # once more
    await press(person, 6)                                                   # a plain press: its own line alone
    seen["plain"] = [await read.until(b":6 "), await page.eval("document.querySelectorAll('.gutter.marked').length")]


async def by_keys(person, read: Read, seen: dict) -> None:
    """From the list: Shift+Tab to the numbers, the moves, a press, a range, and out by Esc."""
    page = person.page                                                       # the page
    await person.key("q", CTRL)                                              # the list takes the keys
    await until(page, "document.getElementById('sessions').contains(document.activeElement)")
    await page.key("Tab", SHIFT)                                             # one press: the pane's numbers
    seen["stop"] = await page.eval(HERE)                                     # the last number that had them
    for key, name in (("ArrowDown", "down"), ("ArrowDown", "down"), ("End", "end"), ("ArrowDown", "past"),
                      ("PageUp", "page"), ("Home", "home"), ("ArrowUp", "above")):  # each move
        await page.key(key)                                                  # one key
        seen[f"move-{name}"] = await page.eval(HERE)                         # where the keys are
    seen["keys-line"] = await page.eval("[document.getElementById('app').hasAttribute('data-keys-own'), "
                                        "getComputedStyle(document.querySelector('.gutter:focus .line-no')).boxShadow]")
    seen["accent"] = await page.eval(f"{ROLE}('accent')")                    # the keys' own colour
    seen["words"] = await page.eval(WORDS)                                   # the keys that work on a number
    await page.key("ArrowDown")                                              # line 2
    await page.key("Enter")                                                  # pressed
    seen["enter"] = [await read.until(b":2 "), await page.eval(IN_TERM)]     # typed; the keys in the session
    await person.key("q", CTRL)                                              # back to the list
    await until(page, "document.getElementById('sessions').contains(document.activeElement)")
    await page.key("Tab", SHIFT)                                             # the numbers again
    seen["again"] = await page.eval(HERE)                                    # where the person was
    await page.key("Enter", SHIFT)                                           # marked
    await page.key("ArrowDown"), await page.key("ArrowDown")                 # two lines down
    await page.key("Enter", SHIFT)                                           # the range's end
    seen["enter-range"] = await read.until(b" \x1b[201~")                    # in one text
    await person.key("q", CTRL)                                              # the list once more
    await until(page, "document.getElementById('sessions').contains(document.activeElement)")
    await page.key("Tab", SHIFT)                                             # the numbers
    await page.key("Enter", SHIFT)                                           # marked by keys
    await page.key("Escape")                                                 # the mark alone
    seen["unmarked"] = [await page.eval("document.querySelectorAll('.gutter.marked').length"), await page.eval(HERE)]
    await page.key("Escape")                                                 # back to where the person came from
    seen["left"] = [await page.eval("document.activeElement.id"), (await read.until(b"\x1b")) or None]


async def in_sight(person, read: Read, seen: dict) -> None:
    """The session hidden in each way the window hides it, then a press: back in sight with the keys."""
    page = person.page                                                       # the page
    hidden = "!document.getElementById('term').offsetHeight"                 # its terminal takes no room
    ways = {"diff": ("tab", {"tab": "diff"}), "subagent": ("show-subagent", {"agent": "a0000000000000001"}),
            "alone": ("centre", {"shown": False})}                           # by the shared view
    for name, (does, args) in ways.items():                                  # each
        answer = await command(page, does, args)                             # hidden
        assert answer["ok"], answer                                          # by its own command
        await until(page, hidden)                                            # gone
        await press(person, 3)                                               # a line
        got = await read.until(b":3 ")                                       # typed
        seen[f"back-{name}"] = [got, await until(page, f"{IN_TERM} && !({hidden})")]  # in sight, with the keys
    await page.eval("document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'}))")  # a panel over it
    await until(page, hidden)                                                # it covers the session
    await press(person, 4)                                                   # a line
    seen["back-panel"] = [await read.until(b":4 "), await until(page, f"{IN_TERM} && !({hidden})")]
    await page.viewport(1000, 900)                                           # narrow: the file has the centre's place
    await until(page, hidden)                                                # the session under it
    await press(person, 5)                                                   # a line
    seen["back-narrow"] = [await read.until(b":5 "), await until(page, f"{IN_TERM} && !({hidden})"),
                           await page.eval("window.__ade.state().view.file")]  # the file closed
    await page.viewport(1440, 900)                                           # wide again


async def refusals(person, read: Read, seen: dict) -> None:
    """A program that takes no paste; a pane that went to the agent view, and the same attached again; a session that
    waits for an approval, the Diff tab still shown."""
    page = person.page                                                       # the page
    await page.eval("document.querySelector('#term textarea').focus()")      # the keys in the terminal
    await person.key("p", CTRL)                                              # the stand-in takes the paste mode back
    await until(page, "!window.__ade.widget().modes.bracketedPasteMode")     # as the widget knows
    read.new()                                                               # the key itself
    await press(person, 7)                                                   # refused by the widget
    seen["no-paste"] = [await until(page, SAID), (await read.until(b":7")) or None]
    await page.eval("document.querySelector('#term textarea').focus()")      # the keys in the terminal
    await person.key("p", CTRL)                                              # asked for again
    await until(page, "window.__ade.widget().modes.bracketedPasteMode")
    await person.key("g", CTRL)                                              # the agent view's title
    await asyncio.sleep(0.5)                                                 # drawn
    read.new()                                                               # the keys themselves
    await press(person, 8)                                                   # refused: it may show another session
    seen["strayed"] = [await until(page, SAID), (await read.until(b":8")) or None]
    await click_row(person, GUIDE)                                           # attached again
    await asyncio.sleep(0.8)                                                 # the old screen gone
    await until(page, f"{DRAWN} && window.__ade.widget().modes.bracketedPasteMode")
    read.new()                                                               # nothing of before
    await press(person, 9)                                                   # taken
    seen["attached"] = await read.until(b":9 ")                              # typed
    await press(person, 10, shift=True)                                      # a mark on this session's file
    await click_row(person, APPROVAL)                                        # the one that waits
    await until(page, f"window.__ade.state().terminal.session === {json.dumps(APPROVAL)} && {DRAWN}")
    await command(page, "open-file", {"path": CODE})                         # the same file, the other's session
    await until(page, f"!!document.querySelector('#filepane .gutter[data-line=\"11\"]') && {DRAWN}")
    await asyncio.sleep(0.5)                                                 # its last redraw
    seen["other"] = await page.eval("document.querySelectorAll('.gutter.marked').length")  # no mark of the first's
    await command(page, "tab", {"tab": "diff"})                              # the person looks at its Diff
    read.new()                                                               # nothing of before
    await press(person, 11)                                                  # a digit could approve
    seen["approval"] = [await until(page, SAID), (await read.until(b"1")) or None,
                        await page.eval("window.__ade.state().view.tab")]    # said, not a byte, nothing moved
    await person.shot("line-ref-03-approval")


async def of_a_diff(person, read: Read, seen: dict) -> None:
    """A changed file: its numbers are those of the file on disk; a redraw keeps the mark and the keys."""
    page = person.page                                                       # the page
    await click_row(person, GUIDE)                                           # the guide again
    await until(page, f"window.__ade.state().terminal.session === {json.dumps(GUIDE)} && {DRAWN}")
    await opened(person, CHANGED)                                            # shown as its diff
    await until(page, "!!document.querySelector('#filepane .dline.del')")    # removed lines among them
    seen["removed"] = await page.eval("document.querySelectorAll('#filepane .dline.del .gutter[data-line]').length")
    seen["removed-text"] = await page.eval("document.querySelector('#filepane .dline.del .gutter').textContent")
    added = await page.eval("document.querySelector('#filepane .dline.add .gutter').dataset.line")  # an added line
    seen["added-text"] = [added, await page.eval("document.querySelector('#filepane .dline.add .gutter').textContent")]
    read.new()                                                               # nothing of before
    await press(person, int(added))                                          # its number on disk
    seen["added"] = await read.until(b" \x1b[201~")                          # typed
    await press(person, int(added), shift=True)                              # a mark, and the keys
    await page.eval("(document.querySelector('#filepane .file-lines').dataset.old = '1')")  # this drawing
    await page.eval("window.__ade.widget().input('\\x05', true)")            # the file written again on disk
    await until(page, "!!document.querySelector('#filepane .file-lines:not([data-old]) .gutter')")  # drawn again
    seen["redrawn"] = [await page.eval("[...document.querySelectorAll('.gutter.marked')].map((e) => e.dataset.line)"),
                       await page.eval(HERE)]                                # both where they were
    await page.key("Escape")                                                 # the mark goes
    seen["out"] = await until(page, IN_TERM)                                 # the session has the keys again
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab
    await command(page, "diff-unfold", {"path": CHANGED, "unfolded": True})  # its lines
    seen["tab"] = await until(page, "((n) => n && [n, document.querySelectorAll('#diff-tab .gutter[data-line]').length])"
                                    "(document.querySelectorAll('#diff-tab .gutter').length)")


async def checks_of(person, read: Read) -> dict:
    """Every step in one window, in the order a person might meet them."""
    seen: dict = {}                                                          # what was found
    await unfolded(person, GUIDE)                                            # the guide selected, attached
    await until(person.page, DRAWN)                                          # its screen
    await opened(person, CODE)                                               # a file as itself
    await looks(person, seen)                                                # what is drawn
    await presses(person, read, seen)                                        # by the pointer
    await by_keys(person, read, seen)                                        # by keys
    await in_sight(person, read, seen)                                       # out of sight first
    await opened(person, CODE)                                               # closed by the narrow window
    await refusals(person, read, seen)                                       # nothing typed
    await of_a_diff(person, read, seen)                                      # a changed file
    return seen                                                              # for the assertions


def pasted(text: str) -> bytes:
    """`text` as one bracketed paste: what the program reads, whole."""
    return b"\x1b[200~" + text.encode() + b"\x1b[201~"                       # its start, its end, nothing else


def test_a_lines_number_puts_its_reference_in_the_sessions_input(tmp_path, request):
    # Catches: a box drawn at rest, or one that moves the text; a reference typed as keys, sent, typed twice by a
    # double press, written backwards; an Esc of the page's that reaches the session; numbers no key reaches; a text put
    # in a session out of sight; a byte given to a session that waits for an approval, to a program that takes no paste,
    # to a pane that shows the agent view; a removed line with a number; one of the Diff tab without; a mark lost at a redraw.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()                                                              # made first
    read = Read(tmp)                                                         # what its stand-ins read
    seen = run_pair(tmp_path, request, SCENES, lambda person, _app: checks_of(person, read), tmp=tmp)
    # what is drawn
    lit, (ground, colour, shadow, edge) = seen["rest"]                       # at rest
    raised, text, dim = seen["roles"]                                        # the palette's
    assert lit == [] and ground == "rgba(0, 0, 0, 0)" and colour == dim and shadow == "none"  # a plain dim number
    assert seen["stops"] == ["1"]                                            # one stop of Tab: the first line in view
    lit, look, facts = seen["hover"]                                         # the pointer beside the digits
    assert lit == ["12"] and look[0] == raised and look[1] == text and look[3] == edge  # one box; nothing moved
    assert facts == ["Put line 12 in the session's input; with Shift, two lines give a range", "button", True, "pointer"]
    assert seen["away"] == []                                                # nothing stays
    # by the pointer
    assert seen["one"] == pasted(f"{CODE}:12 ") and seen["after"] == [True, ""]  # whole, unsent, silent
    assert seen["typed"] == b"why" and seen["double"] == pasted(f"{CODE}:13 ")  # right after; once
    assert seen["marked"] == [["21"], "21", None]                            # lit, with the keys, nothing typed
    assert seen["range"] == [pasted(f"{CODE}:17-21 "), True]                 # in order
    assert seen["dropped"] == [0, True, None]                                # the keys back; the session heard nothing
    assert seen["plain"] == [pasted(f"{CODE}:6 "), 0]                        # one line, no mark left
    # by keys
    assert [seen["stop"]] + [seen[f"move-{n}"] for n in ("down", "end", "past", "home", "above")] == ["5", "7", "33", "33", "1", "1"]
    assert 1 <= int(seen["move-page"]) < 33                                  # a page up from the end
    own, shadow = seen["keys-line"]                                          # the page's one line for the keys
    assert own is True and seen["accent"] in shadow                          # is the box's
    assert seen["words"] == "↵ put in the session esc back help"         # not the list's keys
    assert seen["enter"] == [pasted(f"{CODE}:2 "), True] and seen["again"] == "2"  # back to where the person was
    assert seen["enter-range"] == pasted(f"{CODE}:2-4 ")
    assert seen["unmarked"] == [0, "4"] and seen["left"] == ["sessions", None]  # Esc: the mark, then back to the list
    # out of sight
    for name, line in (("diff", 3), ("subagent", 3), ("alone", 3), ("panel", 4)):  # each way
        assert seen[f"back-{name}"] == [pasted(f"{CODE}:{line} "), True], name  # typed, in sight, with the keys
    assert seen["back-narrow"] == [pasted(f"{CODE}:5 "), True, None]         # the file gave its place back
    # refused
    assert seen["no-paste"] == ["not typed: this session shows no input now", None]
    assert seen["strayed"] == ["not typed: the terminal went to Claude Code's agent view: press the session in the list first", None]
    assert seen["attached"] == pasted(f"{CODE}:9 ")                          # attached again: taken
    assert seen["other"] == 0                                                # another session's file starts with no mark
    assert seen["approval"] == ["not typed: this session needs approval: answer it first", None, "diff"]
    # a diff
    added, shown = seen["added-text"]                                        # an added line's number, as drawn
    assert seen["removed"] == 0 and seen["removed-text"].endswith(" - ") and shown == f"{int(added):3d} + "
    assert seen["added"] == pasted(f"{CHANGED}:{added} ")                    # the file's own number
    assert seen["redrawn"] == [[added], added] and seen["out"] is True       # kept over a redraw; Esc gives the keys back
    assert seen["tab"][0] == seen["tab"][1] > 0                              # the Diff tab: each line, both sides
