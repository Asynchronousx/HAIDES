"""Where a program's own link leads (OSC 8: words over an address) is said before it opens, and opens there, in headless
Chrome at 1440×900 on the fake app with the scenes `osc_links`, whose every pty prints links with words that say
something else, and `link_reveal`. While the pointer rests on one, the browser's hint (`title`) holds its address as the
browser would read it: a look-alike letter of its host as `xn--…`, no name before an `@`. The hint goes with the
pointer, and follows a link that is drawn again over another address.

Shift+click opens that address, once, also where the words look like a file, a version or a page without `https://`; the
screen's own rule took those for a path, refused them, and the address could not be opened at all. No underline of the
page's own lies over such words, not even over the name of a file that the folder holds, and a plain click on them sends
nothing. Words that hold an address stay with the screen's rule: that address opens, never the one behind it. The same
once more without the GPU, by xterm's own rows; then in the shell's drawer. No window is opened (the fake browser keeps
the address); no session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_osc_leads.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # the protocol's modifier bit
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import SHELL_SCREEN, attached, toggled             # a row attached; the drawer
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_link_click import GL                                     # drawn by the GPU
from tests.e2e.test_osc_links import GRID, ROW, SESSION, WHERE               # the row; a text's place on a screen
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.link_reveal import INSIDE                            # a file that the row's folder holds
from tests.fakes.scenes.osc_links import (AN_ADDRESS, HIDDEN, HOLDS_ONE, LEADS, MISREAD, NO_ADDRESS,  # the links, by
                                          TO, WORD)                          # what their words look like

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOW = "Shift+click opens it"                                                 # the hint's second line
READ = {"a Cyrillic letter": "https://xn--mde-up-3nf.invalid/x",             # an address made to be misread, as the
        "a name before": "https://made-up.invalid/y"}                        # browser reads it
TWICE = "v1.0.0"                                                             # the words whose link is drawn again
TWO = ("release notes", TWICE)                                               # enough by xterm's own rows: one rule
HINT = "document.querySelector('{at} .xterm').title"                         # the hint on a terminal's widget
OVER = "(l => l && !l.hidden ? l.title : null)(document.querySelector('#term .link-hover'))"  # the page's own underline
NO_GPU = """(() => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext =
  function (type, ...rest) { return type === 'webgl2' ? null : g.call(this, type, ...rest); }; })()"""


async def rest(person, screen: str, at: str, words: str) -> "tuple[float, float]":
    """The pointer onto the third cell of `words` where `screen` shows them, and left there; its place."""
    col, row = await until(person.page, f"{WHERE}({screen}, {json.dumps(words)})", 10.0)  # where they stand
    grid = await person.page.eval(f"{GRID}({json.dumps(at + ' .xterm-screen')})")  # the widget's cells
    x, y = grid["x"] + (col + 2.5) * grid["w"], grid["y"] + (row + 0.5) * grid["h"]  # inside the first word
    front = await person.front()                                             # the page in front
    for step in (4, 0):                                                      # onto it, then resting
        await front.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x - step, "y": y})
    return x, y


async def click(person, x: float, y: float, modifiers: int = 0) -> "list[str]":
    """Press and release there; the texts that it sent to be opened."""
    page = person.page                                                       # page 1
    await page.eval(TAKE)                                                    # counted from this click
    await (await person.front()).mouse(x, y, modifiers)                      # moved, pressed and released
    await asyncio.sleep(0.2)                                                 # sent in the same step: a second one too
    return [a[1]["text"] for a in await page.eval(TAKE) if a[0] in ("open-link", "reveal-link")]


async def comes(page, expression: str, wanted: str) -> str:
    """What `expression` says once it says `wanted`, or after five seconds: the caller judges."""
    for _ in range(50):                                                      # a drawing is a frame away, or late
        said = await page.eval(expression)
        if said == wanted:
            return said
        await asyncio.sleep(0.1)
    return said


async def one(person, words: str, screen: str = SESSION, at: str = "#term") -> dict:
    """One link: its hint and the page's underline while the pointer rests there, a Shift+click, a plain one where the
    words are no address, and the hint once the pointer has left."""
    page, hint = person.page, HINT.format(at=at)                             # page 1; this widget's hint
    x, y = await rest(person, screen, at, words)
    if words in AN_ADDRESS:                                                  # the page's own underline is awaited
        await until(page, OVER, 5.0)
    await asyncio.sleep(0.4)                                                 # past the page's own rest and its question
    seen = {"hint": await page.eval(hint), "underline": await page.eval(OVER)}  # while it rests
    seen["shift"] = await click(person, x, y, SHIFT)
    if words not in AN_ADDRESS:                                              # a visible address opens on a plain click
        seen["plain"] = await click(person, x, y)
    await (await person.front()).send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 5, "y": 5})  # away
    seen["after"] = await page.eval(hint)                                    # nothing under it
    return seen


async def session(person, names: "tuple[str, ...]") -> dict:
    """Each of `names` tried in the session's widget; then one drawn again over another address while the pointer rests
    on it, gone, and a path of the screen's own in its place."""
    page, hint = person.page, HINT.format(at="#term")                        # page 1; the session's hint
    seen = {"gpu": await page.eval(GL), **{words: await one(person, words) for words in names}}
    await rest(person, SESSION, "#term", TWICE)                              # rests on it from now on
    col, row = await page.eval(f"{WHERE}({SESSION}, {json.dumps(TWICE)})")   # where it stands
    there = f"\x1b[{row + 1};{col + 1}H"                                     # the same cells
    again = f"{there}\x1b]8;;{TO}again\x07{TWICE}\x1b]8;;\x07"               # the same words over another address
    await page.eval(f"(window.__ade.widget().write({json.dumps(again)}), 1)")  # the pointer still
    seen["again"] = await comes(page, hint, f"{TO}again\n{HOW}")
    gone = f"{there}\x1b[2K"                                                 # the row emptied under the pointer
    await page.eval(f"(window.__ade.widget().write({json.dumps(gone)}), 1)")
    seen["gone"] = await comes(page, hint, "")
    await page.eval(f"(window.__ade.widget().write({json.dumps(there + INSIDE)}), 1)")  # no link: a file of the folder
    x, y = await rest(person, SESSION, "#term", INSIDE)                      # the upper one of the two
    seen["path"] = [await comes(page, OVER, INSIDE), await click(person, x, y, SHIFT)]
    return seen


async def checks(person, _app) -> dict:
    """The session's widget drawn by the GPU, with every link; the shell's; then the session's by xterm's own rows."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ROW)                                              # the session, its terminal live
    await until(page, f"{SESSION}.includes({json.dumps(WORD)})", 15)         # the links drawn, the last row too
    await page.eval(SENT)                                                    # every command and its arguments
    seen["gpu"] = await session(person, tuple(LEADS))
    await rest(person, SESSION, "#term", TWO[0]); await person.shot("osc-leads-01")  # what a person sees
    await toggled(person, True)                                              # the drawer, a shell running
    await until(page, f"{SHELL_SCREEN}.includes({json.dumps(WORD)})", 15)    # its links drawn
    seen["shell"] = await one(person, WORD, SHELL_SCREEN, "#shell-term")     # the shell's widget
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": NO_GPU})
    await page.send("Page.reload")                                           # xterm's own rows
    await until(page, "document.documentElement?.dataset.state === 'ready'", 30)
    await attached(person, ROW)
    await until(page, f"{SESSION}.includes({json.dumps(WORD)})", 15)
    await page.eval(SENT)                                                    # again, after the reload
    seen["rows"] = await session(person, TWO)
    return seen


def test_a_program_s_link_says_where_it_leads_and_opens_there(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("link_reveal", "osc_links"), checks)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False, indent=1)}")         # every value, before any is judged
    assert (seen["gpu"]["gpu"], seen["rows"]["gpu"]) == (True, False)        # both ways of drawing
    for look, names in (("gpu", NO_ADDRESS), ("rows", TWO)):
        for words in names:
            link, to = seen[look][words], LEADS[words]
            # Catches: a link whose real address stands nowhere before the click.
            assert link["hint"] == f"{to}\n{HOW}", (look, words, link)
            # Catches: words that look like a path sent in place of the address behind them; two opened by one click.
            assert link["shift"] == [to], (look, words, link)
            # Catches: the page's own underline over a program's link (its click would open a file of that name), or a
            # plain click that opens one.
            assert link["underline"] is None and link["plain"] == [], (look, words, link)
            # Catches: an address that goes on standing once the pointer is elsewhere.
            assert link["after"] == "", (look, words, link)
        # Catches: a hint that keeps the address of a link drawn before; one that outlives its link.
        assert seen[look]["again"] == f"{TO}again\n{HOW}" and seen[look]["gone"] == "", (look, seen[look]["again"])
        # Catches: a path of the screen's own left without its underline, or not opened, once a program's link was there.
        assert seen[look]["path"] == [INSIDE, [INSIDE]], (look, seen[look]["path"])
    for words in AN_ADDRESS:                                                 # an address over another one
        link = seen["gpu"][words]
        # Catches: the hidden address opened where the words show one, or the page's underline lost there.
        assert link["shift"] == [words] and link["underline"] == words and link["after"] == "", (words, link)
    run = seen["gpu"][HOLDS_ONE]                                             # the screen's rule: read as it stands
    # Catches: the hidden address opened where the words hold another one; a hint that promises to open it.
    assert run["shift"] == [HOLDS_ONE] and run["hint"] == LEADS[HOLDS_ONE] and run["plain"] == [], run
    for words, to in MISREAD.items():
        # Catches: an address shown as it was written to be misread.
        assert seen["gpu"][words]["hint"] == f"{READ[words]}\n{HOW}", (words, seen["gpu"][words])
        assert seen["gpu"][words]["shift"] == [to], (words, seen["gpu"][words])
    # Catches: the shell's own links left without their address.
    assert seen["shell"] == {"hint": f"{HIDDEN}\n{HOW}", "underline": None, "shift": [HIDDEN], "plain": [], "after": ""}
