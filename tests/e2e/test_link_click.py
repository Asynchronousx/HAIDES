"""A plain click on a link of the session's screen (the person's remark: a path in the screen, clicked, should
open the file), in headless Chrome at 1440×900 on the fake app with the scene
`mouse` (the attach's stand-in asks for the mouse, then echoes what it receives with `cat -v`): an address typed on the
screen, confirmed by `link`, is underlined on its cells while the pointer rests on it (the GPU renderer, then xterm's
own) and the pointer is a hand; a press and its release there send `open-link` once and no mouse report reaches the
session; a wheel turn over it still reaches the session; a candidate the backend does not confirm takes no underline
and its press is the session's; a path written from one folder down (`in.md`, held only as `made-up/in.md` by the
scene `link_reveal`, added to the run for its one file) is underlined and opened by a click. No session is started,
no window is opened (the fake browser keeps the address). The message line says that a browser was asked, after each of
the three presses, since it may come up behind the window.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_link_click.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # the other two presses
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, settle                              # a page's command; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_wheel_session import MOUSE_ASKED, RECORD, attached       # the row attached, the mouse asked
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
URL = "https://made-up.invalid/guide"                                        # an address: confirmed without a read
MISSING = "made-up/missing.md"                                               # a path the checkout does not hold
NESTED = "in.md"                                                             # held one folder down only: `made-up/in.md`
FILE = "window.__ade.state().view.file"                                      # the file pane's file, or null
LINKS = ("open-link", "reveal-link")                                         # the window's commands for a click
SEGS = """(() => { const l = document.querySelector('#term .link-hover'); if (!l || l.hidden) return null;
  return [...l.children].map((s) => { const r = s.getBoundingClientRect(), c = getComputedStyle(s);
    return {x: r.left, y: r.top, w: r.width, h: r.height, line: c.borderBottomWidth, cursor: c.cursor,
      colour: c.borderBottomColor}; }); })()"""
WHERE = """(t => { const rows = window.__ade.screen().split('\\n'); for (let y = 0; y < rows.length; y++) {
  const x = rows[y].indexOf(t); if (x >= 0) return [x, y]; } return null; })"""  # a text's first cell on the screen
GL = "!!document.querySelector('#term canvas')"                              # drawn by the GPU


async def rest_on(person, text: str) -> "tuple[dict, list]":
    """The pointer moved onto the middle of `text` on the screen and left there; the cell grid and its first cell."""
    page = person.page                                                       # page 1
    col, row = await until(page, f"{WHERE}({json.dumps(text)})", 10.0)      # where it stands
    x, y = await person.cell_xy(col + len(text) // 2, row)                   # its middle
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x - 3, "y": y})  # onto it
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # resting
    return await page.eval("window.__ade.cell()"), [col, row, x, y]


def placed(segs: list, grid: dict, at: list, length: int) -> bool:
    """One segment exactly over the candidate's cells, its bottom edge the underline."""
    col, row = at[0], at[1]                                                  # its first cell
    s = segs[0] if segs and len(segs) == 1 else None                         # one row
    return bool(s) and abs(s["x"] - (grid["x"] + col * grid["w"])) < 0.6 and abs(s["y"] - (grid["y"] + row * grid["h"])) < 0.6 \
        and abs(s["w"] - length * grid["w"]) < 0.6 and abs(s["h"] - grid["h"]) < 0.6 and s["line"] == "1px" \
        and s["cursor"] == "pointer"


async def on_screen(person) -> None:
    """The row attached, the mouse asked; the address and a missing path typed (echoed back by the stand-in)."""
    page = person.page                                                       # page 1
    await attached(person)                                                   # no press anywhere
    await until(page, MOUSE_ASKED, 20)                                       # the stand-in asked for the mouse
    await page.eval("(window.__ade.focus(), 1)")                             # the keys to the session
    await person.type(f"{URL} {MISSING} {NESTED} ")                          # echoed as text
    await person.wait_screen(lambda s: f"{MISSING} {NESTED}" in s, 10.0)     # on the screen


async def said_of(person) -> dict:
    """What the message line says after a plain, a Ctrl and a Shift press on the address, then after a browser's failure."""
    page, out = person.page, {}                                              # the page; by press
    clear = "document.querySelector('#keymenu .said')?.textContent && (document.querySelector('#keymenu .said').textContent = '', 1)"
    fails = """(() => { const f = window.fetch; window.fetch = async (url, o) => String(o && o.body).includes('"open-link"')
      ? Response.json({ok: true, result: {opened: null, target: '', problem: {kind: 'browser', message: 'made up: no browser', raw: null}}})
      : f(url, o); })()"""                                                   # the backend's answer without a browser
    for name, held in (("plain", 0), ("ctrl", CTRL), ("shift", SHIFT), ("failed", 0)):  # each
        await page.eval(clear)                                               # nothing of the press before
        if name == "failed":                                                 # the last one
            await page.eval(fails)                                           # none could be started
        _grid, at = await rest_on(person, URL); await until(page, SEGS, 5.0)  # underlined
        await (await person.front()).mouse(at[2], at[3], modifiers=held); await settle(0.6)  # pressed
        out[name] = await page.eval(SAID)                                    # as drawn
    return out                                                               # for the assertions


async def checks(person, _app) -> dict:
    """The underline, the click, the wheel, an unconfirmed path; then the same underline without the GPU."""
    page, seen = person.page, {}                                             # the page; what was found
    await on_screen(person)
    await page.eval(SENT)                                                    # every command and its arguments
    seen["gl"] = await page.eval(GL)
    grid, at = await rest_on(person, URL)                                    # rest on the address
    seen["segs"] = await until(page, SEGS, 5.0)                              # underlined
    seen["accent"] = await page.eval(f"{ROLE}('accent')")                    # the quiet look's touch
    seen["placed"] = placed(seen["segs"], grid, at, len(URL))
    await person.shot("link-01-underlined")
    await page.eval(RECORD)                                                  # what the page sends from now on
    await (await person.front()).mouse(at[2], at[3])                         # pressed and released on it
    await settle(1.0)
    seen["click"] = [[a for a in await page.eval(TAKE) if a[0] != "link"],
                     await page.eval("window.__sent.filter((f) => f.startsWith('bytes:')).length"),
                     "^[[<0;" in await page.eval("window.__ade.screen()")]  # no report reached the session
    grid, at = await rest_on(person, URL)                                    # again
    await until(page, SEGS, 5.0)
    await page.wheel(at[2], at[3], -120)                                     # a turn over the underline
    seen["wheel"] = await person.wait_screen(lambda s: "^[[<64;" in s, 10.0) is not None
    grid, at = await rest_on(person, MISSING)                                # an unconfirmed candidate
    await settle(1.0)
    seen["missing"] = [await page.eval(SEGS), [a[0] for a in await page.eval(TAKE)]]
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": (
        "(() => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = "
        "function (type, ...rest) { return type === 'webgl2' ? null : g.call(this, type, ...rest); }; })()")})
    await page.send("Page.reload")                                           # xterm's own renderer
    await until(page, "document.documentElement?.dataset.state === 'ready'", 30)
    await on_screen(person)
    seen["gl_after"] = await page.eval(GL)
    grid, at = await rest_on(person, URL)
    seen["placed_dom"] = placed(await until(page, SEGS, 5.0), grid, at, len(URL))
    await person.shot("link-02-underlined-dom")
    await page.eval(SENT)                                                    # the commands again, after the reload
    grid, at = await rest_on(person, NESTED)                                 # a path written from one folder down
    seen["nested_placed"] = placed(await until(page, SEGS, 5.0), grid, at, len(NESTED))  # underlined on its cells
    await page.eval(TAKE)                                                    # counted from the click
    await (await person.front()).mouse(at[2], at[3])                         # pressed and released on it, last
    seen["nested_file"] = await until(page, FILE, 5.0)                       # once the pane opened it
    seen["nested_sent"] = [a for a in await page.eval(TAKE) if a[0] in LINKS]  # the click's one command
    seen["nested_said"] = await page.eval(SAID)                              # the pane shows it: no word
    await command(page, "close-file"); seen["said"] = await said_of(person)  # the address again, each press
    return seen


def test_a_plain_click_opens_a_confirmed_link_and_never_reaches_the_session(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("mouse", "link_reveal"), checks)     # one run; one file one folder down
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: no underline on a confirmed link, or one off its cells, with either renderer.
    assert seen["gl"] is True and seen["placed"] is True
    assert seen["gl_after"] is False and seen["placed_dom"] is True
    # Catches: the underline under the pointer in another colour than the accent (the quiet look's touch).
    assert {s["colour"] for s in seen["segs"]} == {seen["accent"]}
    # Catches: a plain click that opens nothing, opens twice, or whose press reaches the session as a mouse report.
    assert seen["click"] == [[["open-link", {"text": URL}]], 0, False]
    # Catches: an overlay that swallows the wheel the session asked for.
    assert seen["wheel"] is True
    # Catches: an underline on a path the checkout does not hold, or a click there taken from the session.
    assert seen["missing"][0] is None and "open-link" not in seen["missing"][1]
    # Catches: a path written from one folder down (the person's case: written from the code folder under the
    # session's folder) left without an underline, or a click on it that opens nothing, opens twice, or another file.
    assert seen["nested_placed"] is True
    assert seen["nested_sent"] == [["open-link", {"text": NESTED}]] and seen["nested_file"] == "made-up/in.md"
    # Catches: a press on an address that looks dead while the browser comes up behind the window; a browser said where
    # none was started, or for a file that the pane shows.
    opened = "opened in your browser"                                        # the words
    assert seen["said"] == {"plain": opened, "ctrl": opened, "shift": opened, "failed": "made up: no browser"}
    assert seen["nested_said"] == ""                                         # a file: seen, not said
