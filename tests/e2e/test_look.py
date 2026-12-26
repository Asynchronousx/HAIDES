"""The look, asserted on the fake app (`--look`: eight made-up rows) in headless Chrome at 1440×900:
the root's margins under the window's top bar (36 px, then 4 px of room), a row's anatomy and heights, the label
boxes, the selected row, the one line over the session (the tabs are words, two controls; the top line's region is
gone), the key menu's exact words, each key bright and
its word dim,
colours equal to their role variables, the pane's corner equal to `--radius`, the new-session panel, the bar hidden.
It starts no session; selecting a row attaches the fake app's `cat`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_look.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository, the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
KEY_BAR = ("n new session ↵ open f session alone w waiting "   # chosen on pictures
           "? help")                                                    # `w` while a row needs you
BOX = ("((sel) => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect(); "
       "const c = getComputedStyle(e); return {x: r.left, y: r.top, w: r.width, h: r.height, pad: c.padding, "
       "fg: c.color, bg: c.backgroundColor, weight: c.fontWeight, size: c.fontSize, lead: c.lineHeight, "
       "line: c.borderTopColor, left: c.borderLeftColor, bottom: c.borderBottomColor, corner: c.borderTopLeftRadius, "
       "text: (e.innerText || e.placeholder || '').replace(/\\s+/g, ' ').trim()}; })")  # one element, as drawn
TERMINAL_KEYS = "document.querySelector('.menu-keys').innerText.replace(/\\s+/g, ' ').trim()"  # the menu's words
BORDERS = ("(() => { const w = (s, side) => getComputedStyle(document.querySelector(s))[`border${side}Width`]; "
           "return {session: w('.tab-session', 'Bottom'), diff: w('.tab-diff', 'Left'), controls: w('#controls', 'Left'), "
           "line: w('#tabs', 'Bottom'), pane: w('#pane', 'Top')}; })()")      # the tabs', the box's, the line's, the pane's
ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; document.body.append(d); "
        "const c = getComputedStyle(d).color; d.remove(); return c; })")     # a role variable as the page draws it


async def look_app() -> "tuple[asyncio.subprocess.Process, str]":
    """Start `python -m tests.fakes.app --look` and read the address it prints."""
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", "--look", cwd=str(REPO),
                                               stdout=asyncio.subprocess.PIPE)  # the eight made-up rows
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


async def boxes(page, selectors: "dict[str, str]") -> dict:
    """Each selector's box and computed style, by name."""
    return {name: await page.eval(f"{BOX}({sel!r})") for name, sel in selectors.items()}  # as drawn now


async def roles(page) -> dict:
    """The role variables the palette set, as computed colours."""
    names = ("ground", "raised", "text", "dim", "line", "purple", "blue", "green", "orange", "accent")  # read here
    return {name: await page.eval(f"{ROLE}({name!r})") for name in names}   # rgb(...) each


async def look_checks(person) -> dict:
    """The window unfolded with row 3 selected, then the new-session panel, then the bar hidden, then folded."""
    seen, page = {}, person.page                                             # what was found; the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    seen["folded"] = await boxes(page, {"app": "#app", "pane": "#pane"})     # the session alone
    await person.key("q", CTRL)                                              # the reserved chord: the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, "0000000d")                                      # the third row
    await until(page, "window.__ade.state().view.selected === '0000000d'")   # selected
    await until(page, "!!document.activeElement.closest('#term')")           # its terminal took the keys
    await asyncio.sleep(0.8)                                                 # drawn
    seen["terminal_keys"] = await page.eval(TERMINAL_KEYS)                    # the menu there
    await person.key("q", CTRL)                                              # the focus in the list: the whole menu
    await until(page, "!!document.activeElement.closest('#sessions')")       # (a comparison reads it from there)
    await asyncio.sleep(0.4)                                                 # drawn
    seen["roles"] = await roles(page)                                        # after js/theme set them
    seen["radius"] = await page.eval("getComputedStyle(document.documentElement).getPropertyValue('--radius').trim()")
    seen["list"] = await boxes(page, {
        "app": "#app", "bar": "#bar", "gutter": "#handle-bar", "gline": "#handle-bar .handle-line", "head": "#sessions .section-head",
        "sessions": ".label-sessions", "count": "#sessions .section-head > .dim", "plus": "#sessions .plus",
        "need": ".label-need", "hide": "#sessions .section-head > .ctl:last-child", "row1": "#sessions .row",
        "name1": "#sessions .row .name", "line2": "#sessions .row .line + .line",
        "words1": "#sessions .row .words", "dot1": "#sessions .row .dot", "selected": "#sessions .row.selected",
        "selname": "#sessions .row.selected .name", "line": "#tabs", "title": "#tabs .tab-session .tab-text",
        "pane": "#pane", "session": ".tab-session", "diff": ".tab-diff", "controls": "#controls",
        "fold": "#controls .fold-ctl", "term": "#term", "menu": "#keymenu", "keys": ".menu-keys",
        "open": ".menu-keys .key:nth-child(2)", "sep": ".menu-keys .sep", "shell": ".menu-shell"})
    seen["list"]["where1"] = await page.eval("document.querySelector('#sessions .row .where-folder').textContent")  # folder
    seen["list"]["borders"] = await page.eval(BORDERS)                       # the tabs' and the line's own lines
    await person.shot("look-01-list-row-selected")
    await page.eval("document.querySelector('#sessions .plus').click()")     # the new-session panel
    await until(page, "!document.getElementById('panel').hidden")            # open
    seen["panel"] = await boxes(page, {
        "line": "#tabs", "pane_title": "#pane-title", "column": ".panel-new", "box": ".new-box", "top": ".new-top",
        "in": ".choice-fold[data-row=in]", "word": ".choice-fold[data-row=in] .choice-word",
        "folder": ".choice-fold[data-row=in] .choice-value", "model": ".choice-fold[data-row=model] .choice-value",
        "prompt": ".prompt-box", "start": ".act.start", "cancel": ".act.cancel"})
    await person.shot("look-02-new-session-panel")
    await page.key("Escape")                                                 # closed
    await until(page, "document.getElementById('panel').hidden")             # the centre back
    await page.eval("document.querySelector('#sessions .section-head > .ctl:last-child').click()")  # `‹`
    await until(page, "document.getElementById('bar').hidden")               # the bar hidden
    seen["hidden"] = await boxes(page, {"show": "#tabs > .ctl", "title": "#tabs .tab-session .tab-text", "pane": "#pane"})
    await person.shot("look-03-left-bar-hidden")
    return seen                                                              # for the assertions


def check_ground(s, role) -> None:
    """The root's margins, the columns, the gutter, the pane from under the top bar, the key menu (Window)."""
    assert s["app"]["pad"] == "4px 24px 0px" and s["app"]["bg"] == role["ground"]  # the root's margins
    assert (s["bar"]["x"], s["bar"]["y"], s["bar"]["w"]) == (24, 40, 360)    # the bar under the top bar, 360 px
    assert (s["gutter"]["x"], s["gutter"]["w"], s["gline"]["x"], s["gline"]["w"]) == (384, 32, 399.5, 1)  # the gutter
    assert s["gline"]["bg"] == role["line"]                                  # its thin line
    assert (s["pane"]["x"], s["pane"]["y"], s["pane"]["w"]) == (416, 40, 1000)  # under the top bar: no top line
    assert (s["menu"]["x"], s["menu"]["y"], s["menu"]["w"], s["menu"]["h"]) == (0, 864, 1440, 36) and s["menu"]["fg"] == role["dim"]  # the key menu


def check_bar(s, role) -> None:
    """The Sessions head, the labels (quiet by default: bold words, no box; «n need you» orange text), a
    row's anatomy and height, the selected row (the raised ground, a 2 px bar, its name bold) (Left bar)."""
    assert (s["head"]["y"], s["head"]["h"]) == (40, 40)                      # the head line, the tabs' height
    assert (s["sessions"]["x"], s["sessions"]["y"], s["sessions"]["h"], s["sessions"]["pad"]) == (36, 50.25, 19.5, "0px")
    assert (s["sessions"]["bg"], s["sessions"]["fg"], s["sessions"]["weight"]) == ("rgba(0, 0, 0, 0)", role["text"], "700")
    assert s["count"]["text"] == "8" and s["count"]["fg"] == role["dim"]     # how many
    assert (s["plus"]["w"], s["plus"]["h"], s["plus"]["fg"]) == (24, 24, role["dim"])  # `+`
    assert (s["need"]["text"], s["need"]["bg"], s["need"]["fg"], s["need"]["h"]) == ("2 need you", "rgba(0, 0, 0, 0)",
                                                                                     role["orange"], 19.5)
    assert s["need"]["weight"] == "400"                                      # orange in the normal weight
    assert (s["hide"]["text"], s["hide"]["x"], s["hide"]["w"]) == ("", 348, 24)  # on the rows' right edge
    assert (s["row1"]["x"], s["row1"]["y"], s["row1"]["w"], s["row1"]["h"], s["row1"]["pad"]) == (24, 92, 360, 55, "8px 12px 8px 40px")  # the names after the signs
    assert (s["name1"]["text"], s["name1"]["x"], s["name1"]["fg"]) == ("tidy the retry test", 64, role["text"])
    assert (s["line2"]["pad"], s["line2"]["fg"], s["where1"]) == ("0px", role["dim"], "shop")  # the
    assert s["words1"]["text"] == "needs approval"                           # line's parts: its wait apart
    assert (s["words1"]["fg"], s["dot1"]["fg"], s["dot1"]["text"]) == (role["orange"], role["orange"], "●")  # needs you
    assert (s["selected"]["y"], s["selected"]["bg"], s["selected"]["fg"]) == (202, role["raised"], role["text"])  # row 3
    assert (s["selname"]["fg"], s["selname"]["weight"]) == (role["text"], "700")  # its name bold
    assert s["selected"]["text"] == "write the api guide ● guide working"


def check_centre(s, role, radius) -> None:
    """The one line over the session: the session's name as the shown tab's word, bold; the tabs words
    with no line of their own, 24 px apart, the first 16 px into the line (on the terminal's column); the line 40 px
    with one line under it; at its right end three controls (the lead's, 25 px; help at the top for whoever does not know the window
    yet, then the fold), 8 px apart (the HAIDES mark stands in the window's top bar); the terminal's margin, the
    corner (Pane)."""
    assert (s["title"]["weight"], s["title"]["text"]) == ("700", "write the api guide")  # bold, the session's name
    assert (s["line"]["x"], s["line"]["y"], s["line"]["w"], s["line"]["h"]) == (416, 40, 1000, 40)  # no outline
    assert (s["session"]["x"], s["session"]["fg"]) == (432, role["text"])    # 16 px into the line, lit
    assert (s["diff"]["fg"], s["diff"]["text"]) == (role["dim"], "Diff")     # no counts in the fake state
    assert abs(s["diff"]["x"] - (s["session"]["x"] + s["session"]["w"] + 24)) < 0.5  # 24 px after the shown tab
    assert s["line"]["bottom"] == role["line"]                               # the line under it, in `line`
    assert s["borders"] == {"session": "0px", "diff": "0px", "controls": "0px", "line": "1px", "pane": "0px"}  # no
    assert (s["controls"]["x"], s["controls"]["w"], s["controls"]["h"]) == (1328, 88, 24)  # box; the lead, help, the fold,
                                                                             # 8 apart (the shell's: key menu); the lead's box is 24 px (25 with the old 15 px sign), so the right edge stays and the left moves 1 px
    assert (s["fold"]["w"], s["fold"]["h"]) == (24, 24)                      # the fold control, 24 px
    assert s["term"]["pad"] == "16px 16px 12px" and s["term"]["bg"] == role["ground"]  # the terminal's margin
    assert s["pane"]["corner"] == radius == "0px"                            # --radius, square at a first start


def check_bottom(s, role) -> None:
    """The key menu's exact words, the key bright and its word dim (an entry in `dim`, its key in the
    text colour), no `│`; at the right end the shell control alone, its word at the root's margin."""
    assert s["keys"]["text"] == KEY_BAR and (s["open"]["text"], s["open"]["fg"]) == ("↵ open", role["dim"])
    # (read with the focus in the list: with the focus in the terminal the menu holds two entries, `check_terminal`)
    assert s["sep"] is None                                                   # no bar
    assert (s["shell"]["text"], s["shell"]["x"] + s["shell"]["w"]) == ("shell", 1416)  # the right end


def check_terminal(keys: str) -> None:
    """The key menu with the focus in the terminal: the reserved chord's entry and help, nothing else."""
    assert keys == "ctrl+q quick commands help"                                  # what works there


def check_panel(p, role) -> None:
    """New session: its title at the line's left, the column, the one box in the accent, its values as words, the prompt
    between its two lines, the words that end it."""
    assert (p["pane_title"]["text"], p["pane_title"]["weight"]) == ("New session", "700")  # bold
    assert p["pane_title"]["x"] == p["line"]["x"] + 16                       # at the left, where the tabs start
    assert (p["column"]["x"], p["column"]["w"]) == (616, 600) and (p["box"]["x"], p["box"]["w"]) == (616, 600)
    assert p["box"]["line"] == role["accent"] and p["top"]["bottom"] == role["line"]  # one accent line; a thin one in it
    assert (p["word"]["text"], p["word"]["fg"]) == ("in", role["dim"])       # a dim word, then the value
    assert (p["folder"]["text"], p["folder"]["fg"], p["model"]["text"]) == ("~/guide", role["text"], "Auto")
    assert p["in"]["bg"] == "rgba(0, 0, 0, 0)" and p["in"]["h"] == 28        # a word, not a button in a frame
    assert (p["prompt"]["y"], p["prompt"]["h"]) == (p["top"]["y"] + p["top"]["h"], 87)  # three lines, on whole pixels
    assert (p["start"]["h"], p["start"]["text"], p["start"]["bg"]) == (28, "↵ start", role["text"])
    assert (p["cancel"]["text"], p["cancel"]["fg"]) == ("esc close", role["dim"])
    assert p["start"]["x"] + p["start"]["w"] <= p["box"]["x"] + p["box"]["w"]  # in the box, at the end of its last line


def check_hidden(h) -> None:
    """The bar hidden: `›` at the left end of the line over the session, the pane across the width."""
    assert (h["show"]["text"], h["show"]["x"], h["title"]["x"]) == ("", 40, 84)  # 16 px in, the control, the name
    assert (h["pane"]["x"], h["pane"]["w"]) == (24, 1392)                    # the pane takes the width


def test_the_look_of_docs_look_md(tmp_path, request):
    """The look's facts, with their values written out."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await look_app()                                          # the eight made-up rows
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await look_checks(person)                                 # the three states
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())                                               # one run
    role, radius, s, p, h = seen["roles"], seen["radius"], seen["list"], seen["panel"], seen["hidden"]
    assert seen["folded"]["app"]["pad"] == "0px 24px 0px 8px" and seen["folded"]["pane"]["x"] == 8  # folded: 8 px, none
                                                                             # under the top bar; at the right the arrow's
    check_ground(s, role)                                                    # the ground
    check_bar(s, role)                                                       # the left bar
    check_centre(s, role, radius)                                            # the centre
    check_bottom(s, role)                                                    # the bottom
    check_terminal(seen["terminal_keys"])                                    # the menu from the terminal
    check_panel(p, role)                                                     # the new-session panel
    check_hidden(h)                                                          # the bar hidden
