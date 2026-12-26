"""The terminal's stream at a session's start (the person's observation: «everything i start a new session
it shows some strange characters at the beginning like its some unicode»), on the fake app with the scene
`terminal_stream` in headless Chrome at 1440×900. Two candidates for those characters, each played here:

1. the banner's block and quadrant glyphs drawn badly: a row attached by a click writes the start-up bytes of a fresh
   Claude Code screen; the widget's buffer holds the very characters, and the pixels the browser drew show each glyph's
   shape (the four quarters of each banner cell painted or not, each unpainted quarter on its ground) and no glyph of
   the prompt or the status line spilling into the blank cell beside it; with the GPU, then in a page given no WebGL2
   (xterm's own renderer, which draws them from the font);
2. the widget's automatic answers (DA1's answer, the focus reports) taken as typed text: a person's start made by real
   key presses and clicks (so that the page owns the size and its answers are sent), played in the real app's order:
   the launch writes the start-up bytes, reads what reaches it for half a second with echo on and ends; the list then
   holds the new session, which is selected and attached (two numbered resets clear the widget); the attach writes the
   same bytes and records what reaches it; the focus leaves the terminal and comes back. On screen after the attach:
   the session's own screen only; the attach received its own answers only: the focus report the widget sends when
   focus reports are switched on, DA1's answer, then the reports of the focus moving; nothing meant for the launch.
And the flicker the person saw when the watched session started a subagent («a small flicker/blackscreen refresh»),
on a row whose program draws its whole screen again at every SIGWINCH, as Claude Code does, attached by a click.
Counted meanwhile: the widget's resets, its new grids, the size reports the page sends, the resizes the pty is asked
and the sizes its program is told (the scene's records), the frames that began with the renderer cleared and not drawn
since; and every frame the browser paints (a screencast).
3. with no subagent yet the strip has no room: the terminal ends at the pane's edge. Its first subagent brings the
   room: one new grid, told once, no reset, no frame painted empty. It goes, and comes again: no new grid, no size
   report, no resize of the pty, no redraw by the program, the session's screen as it was. The room kept meanwhile is
   empty: the same box, no pixel drawn in it, no press and no focus taken, nothing read by a screen reader. Another
   session in front and back: no room again. The session alone gives the strip none: the terminal takes the window.
4. a new grid from another cause (the window made shorter): one new grid, told once to the pty, no reset, no frame
   painted with the terminal empty (red on the code before that repair: the frame after the new grid). Then the GPU's
   context is lost: xterm's own renderer draws the screen again, no reset, its grid told once.
No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_terminal_stream.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # the reserved chord's modifier
from tests.e2e.choice_page import choose                                     # a press on a model and an effort
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.stream_page import (COUNTERS, COUNTS, ZERO, banner_drawn, expected_quarters, frames_while,  # the rig
                                   recordings, room, run_stream, told)
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.terminal_stream import AGENTS, BANNER_ROWS, GO, ROW, started  # the scene's rows and banner

pytestmark = pytest.mark.browser                                             # collected only with --e2e
NEW = started(1)["id"]                                                       # the session the start lists
HINT = "made-up hint"                                                        # the start-up screen's prompt line
LIVE = ("(k => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && t.session === k "
        "&& window.__ade.screen().includes('made-up hint'); })(%r)")         # the row's attach, its screen drawn
# the blank cells beside the prompt's mark, the status line's two glyphs: (column, row)
BESIDE, GLYPHS = [(1, 5), (4, 7), (24, 7)], [(0, 5), (3, 7), (23, 7)]
NO_GL = ("(() => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = "
         "function (type, ...rest) { return type === 'webgl2' ? null : g.call(this, type, ...rest); }; })()")
AT_WORK = ("(k => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && t.session === k "
           "&& window.__ade.screen().includes('made-up prompt'); })(%r)")    # `AGENTS`'s attach, its screen drawn
GL = "#term .xterm-screen canvas:not(.xterm-link-layer)"                     # the GPU's canvas
JUNK = ("^[", "?1;2c", "[I", "[O")                                           # an answer or a report shown as text
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the keys go to the session
# what the session's attach must receive, by where the focus was when it switched focus reports on (the vendored
# xterm reports the focus at once then): that report, DA1's answer, then the focus leaving (only when it was in the
# terminal) and coming back by a click
FOR_SESSION = {False: ("\x1b[O\x1b[?1;2c\x1b[I",), True: ("\x1b[I\x1b[?1;2c\x1b[O\x1b[I", "\x1b[O\x1b[?1;2c\x1b[I\x1b[O\x1b[I")}
                                                                             # the focus there when it asked, or right after
ALONE = [201, 49]                                                            # the session alone's grid at 1440×900,
                                                                             # 16 px sides, under the 36 px top bar:
                                                                             # (864 - 16 - 12) // 17 px rows


async def drawn_now(person, name: str) -> dict:
    """The screen's start-up rows as the buffer holds them, and the banner as drawn; a picture."""
    page = person.page                                                       # the page
    await person.front()                                                     # in front: frames run
    await asyncio.sleep(0.5)                                                 # drawn
    lines = (await page.eval("window.__ade.screen()")).split("\n")           # the buffer, row by row
    seen = {"rows": [line[:len(want)] for line, want in zip(lines, BANNER_ROWS)],  # the banner's cells
            "marks": [lines[5][:2], lines[7][2:4], lines[7][23:24]]}         # the prompt's mark, the status glyphs
    seen.update(await banner_drawn(page, BESIDE + GLYPHS))                   # the pixels
    await person.shot(name)                                                  # what eyes would see
    return seen                                                              # for the assertions


async def glyph_checks(person, _tmp) -> dict:
    """The row attached by a click, drawn with the GPU; then the page reloaded with no WebGL2, drawn again."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the reserved chord: the list
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, ROW)                                             # selected and attached
    await until(page, LIVE % ROW, 15.0)                                      # its start-up screen
    seen["gpu"] = await drawn_now(person, "stream-banner-gpu")               # with the GPU
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": NO_GL})  # no WebGL2 from now on
    await page.send("Page.reload")                                           # the same page, attached again by the rule
    assert await person.wait_ready()                                         # the reloaded page drew a state
    await until(page, LIVE % ROW, 20.0)                                      # attached again, its screen drawn
    seen["dom"] = await drawn_now(person, "stream-banner-dom")               # xterm's own renderer
    return seen                                                              # for the assertions


def test_the_banner_is_drawn_as_its_glyphs(tmp_path, request):
    """Candidate 1: the start-up banner's glyphs, in the buffer and on screen, with and without the GPU."""
    seen = run_stream(tmp_path, request, glyph_checks)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name, gpu in (("gpu", True), ("dom", False)):                        # both renderers
        s = seen[name]                                                       # what was drawn
        assert s["gpu"] is gpu, (name, s["gpu"])                             # the renderer meant
        # Catches: a glyph lost or replaced before it is drawn (the buffer holds other characters).
        assert s["rows"] == list(BANNER_ROWS), (name, s["rows"])
        assert s["marks"] == ["❯ ", "⏵⏵", "◐"], (name, s["marks"])
        # Catches: a block or quadrant glyph drawn from a font that lacks it (a box, a question mark, a shape other
        # than its quarters), or on another ground than the one written.
        assert s["quarters"] == expected_quarters(), (name, s["quarters"])
        assert s["grounds"] == [], (name, s["grounds"])
        # Catches: a glyph of the prompt or the status line drawn wider than its cell (a fallback font's), spilling
        # into the blank cell beside it; or not drawn at all.
        assert all(far <= 40 for far in s["ink"][:3]), (name, s["ink"])
        assert all(far >= 60 for far in s["ink"][3:]), (name, s["ink"])


async def start_checks(person, tmp) -> dict:
    """A start by real presses; the launch's screen while it runs; the attach; the focus out and back; what each
    stand-in received."""
    page, seen = person.page, {"launch_screens": []}                         # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the reserved chord: the list
    await until(page, "document.getElementById('sessions').contains(document.activeElement)")
    await person.type("n")                                                   # the new-session panel, by its key
    await until(page, "!!document.querySelector('.panel-new .choice-fold')")  # open
    await choose(person, "sonnet", "high")                                   # real clicks
    await person.key("Enter")                                                # the start, from the prompt's field
    await until(page, "window.__ade.state().terminal.kind === 'launch'", 15.0)  # the launch runs in the pane
    while await page.eval("window.__ade.state().terminal.kind") == "launch":  # until the attach replaces it
        seen["launch_screens"].append(await page.eval("window.__ade.screen()"))  # what the launch shows
        await asyncio.sleep(0.1)                                             # a pause
    await until(page, LIVE % NEW, 15.0)                                      # the new session attached, its screen
    seen["focused"] = await page.eval(IN_TERM)                               # where the focus was when it asked
    await asyncio.sleep(0.6)                                                 # its answers sent
    await person.shot("stream-start-attached")
    await person.key("q", CTRL)                                              # the focus leaves the terminal
    await until(page, "document.getElementById('sessions').contains(document.activeElement)")
    await person.click_cell(30, 12)                                          # and comes back by a click
    await until(page, IN_TERM)                                               # in the terminal again
    await asyncio.sleep(0.6)                                                 # the reports sent
    seen["screen"] = await page.eval("window.__ade.screen()")                # after the attach
    seen["selected"] = await page.eval("window.__ade.state().view.selected")
    seen["recorded"] = {k: v.decode("latin-1") for k, v in recordings(tmp).items()}  # what each stand-in read
    return seen                                                              # for the assertions


def test_a_start_sends_its_answers_to_the_session_only(tmp_path, request):
    """Candidate 2: the widget's answers at a start, in the real app's order."""
    seen = run_stream(tmp_path, request, start_checks)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    recorded = seen["recorded"]                                              # by file name
    attaches = sorted(k for k in recorded if k.startswith("attach-"))        # the attach of the new session
    assert seen["selected"] == NEW and list(recorded) == attaches + ["launch-1.bin"], recorded
    # Catches: an answer or a report of the launch, or the launch's echo of them, left on the session's screen.
    assert not any(junk in seen["screen"] for junk in JUNK), seen["screen"]
    assert seen["screen"].split("\n")[:3] == [r + text for r, text in zip(BANNER_ROWS, (
        "   Made-up", "  made-up model", "   ~/stream"))], seen["screen"]
    # Catches: the session not given DA1's answer or a focus report (Claude Code asks for them), or given an answer
    # meant for the launch (a second DA1 answer, a report from before its reset).
    assert recorded[attaches[-1]] in FOR_SESSION[seen["focused"]], (seen["focused"], recorded)




async def attached_agents(person) -> dict:
    """At 1440×900, `AGENTS` attached by a click (this page owns its size), its screen drawn and settled; the grid."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the reserved chord: the list
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, AGENTS)                                          # selected and attached: this page owns it
    await until(page, AT_WORK % AGENTS, 15.0)                                # its screen drawn
    await person.front()                                                     # in front: frames run
    await asyncio.sleep(1.0)                                                 # settled
    return await page.eval("window.__ade.size()")                            # the grid before


async def strip_phase(person, tmp, shown: bool) -> dict:
    """A `restart` of `GO` (as a click sends it): `AGENTS`'s subagent appears (`shown`) or goes; once the strip
    follows, and past the time a size report would take, the counts, the sizes recorded, the browser's frames, the
    strip's room and the session's screen."""
    page = person.page                                                       # the page
    before = told(tmp)                                                       # what was recorded so far
    frames = await frames_while(page, lambda: command(page, "restart", {"session": GO}), 3.0)  # the frames painted
    await until(page, f"document.getElementById('strip').hidden === {json.dumps(not shown)}", 10.0)  # the strip
    await asyncio.sleep(0.5)                                                 # a new grid's report leaves 120 ms after it
    seen = {"counts": await page.eval(COUNTS), "frames": frames, "size": await page.eval("window.__ade.size()"),
            "room": await room(page), "screen": await page.eval("window.__ade.screen()")}
    seen["told"] = {k: v[len(before.get(k, [])):] for k, v in told(tmp).items()}  # what was added meanwhile
    await page.eval(ZERO)                                                    # counted again from here
    return seen                                                              # for the assertions


async def cycle_checks(person, tmp) -> dict:
    """`AGENTS` attached, no subagent; its subagent appears, goes, comes and goes again; another session and back; then
    the session alone."""
    page, seen = person.page, {}                                             # the page; what was found
    seen["start"] = await attached_agents(person)                            # the grid before
    seen["screen"] = await page.eval("window.__ade.screen()")                # the session's screen before
    seen["room"] = await room(page)                                          # none yet
    await person.shot("stream-strip-room-empty")
    await page.eval(COUNTERS)                                                # counted from here
    seen["appear"] = await strip_phase(person, tmp, True)                    # the subagent appears
    await person.shot("stream-strip-shown")
    seen["go"] = await strip_phase(person, tmp, False)                       # the subagent goes
    seen["again"] = await strip_phase(person, tmp, True)                     # one more
    seen["gone"] = await strip_phase(person, tmp, False)                     # it goes too
    await click_row(person, GO); await until(page, f"window.__ade.state().view.selected === {json.dumps(GO)}")
    await click_row(person, AGENTS); await until(page, AT_WORK % AGENTS, 15.0); await asyncio.sleep(0.6)  # and back
    seen["back"] = {**await room(page), "size": await page.eval("window.__ade.size()")}
    await command(page, "fold")                                              # the session alone
    await until(page, f"document.getElementById('app').hasAttribute('data-alone') && "
                      f"window.__ade.size().rows > {seen['start']['rows']}", 10.0)  # refitted to the window
    await asyncio.sleep(0.6)                                                 # its size told
    seen["alone"] = {**await room(page), "size": await page.eval("window.__ade.size()"),
                     "told": await page.eval("(t => [t.cols, t.rows])(window.__ade.state().terminal)"),
                     "term": await page.eval("(r => [r.left, r.top, r.width, r.height])"
                                             "(document.getElementById('term').getBoundingClientRect())")}
    return seen                                                              # for the assertions


def test_a_subagent_s_start_and_end_leave_the_terminal_as_it_is(tmp_path, request):
    """The flicker when a subagent starts: the first one brings the strip its room, once; every other start and end
    leaves the terminal, the pty and the program untouched."""
    seen = run_stream(tmp_path, request, cycle_checks)                       # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    start = [seen["start"]["cols"], seen["start"]["rows"]]                   # the grid before the subagent
    first, c = seen["appear"], seen["appear"]["counts"]                      # the first one
    grid = [first["size"]["cols"], first["size"]["rows"]]                    # the grid with the strip's room
    # Catches: more than one new grid for the first subagent, or a frame painted with the terminal empty.
    assert grid[0] == start[0] and grid[1] < start[1] and c["grids"] == [grid] and c["reports"] == [grid], (start, c)
    assert c["resets"] == 0 and c["blank"] == 0, c
    assert [line for v in first["told"].values() for line in v] == [f"{grid[0]} {grid[1]}"] * 2, first["told"]
    for name in ("go", "again", "gone"):                                     # it goes, comes again, goes again
        s, c = seen[name], seen[name]["counts"]                              # what was seen; counted
        # Catches (the strip taking its line from the pane, one new grid each way, told to the pty, the
        # program's whole screen drawn again): a subagent's start or end that resizes the terminal.
        assert [s["size"]["cols"], s["size"]["rows"]] == grid, (name, grid, s["size"])
        assert c["resets"] == 0 and c["grids"] == [] and c["reports"] == [], (name, c)
        assert [line for v in s["told"].values() for line in v] == [], (name, s["told"])  # no resize, no SIGWINCH
        assert s["screen"] == first["screen"], name                          # the session's screen as it was
        # Catches: a frame with the renderer cleared, and a frame the browser painted with nothing in the terminal.
        assert c["blank"] == 0, (name, c)
        drawn = s["frames"]                                                  # how much each frame shows
        assert len(drawn) >= 2 and min(drawn) > max(drawn) // 4, (name, drawn)
    none, full, after = seen["room"], seen["appear"]["room"], seen["go"]["room"]  # no subagent yet, one, none again
    # Catches: an empty strip left under a session with no subagent (the terminal ends above the window's edge).
    assert none["box"][3] == 0 and seen["back"]["box"][3] == 0, (none, seen["back"])
    assert [seen["back"]["size"]["cols"], seen["back"]["size"]["rows"]] == start, seen["back"]
    # Catches: a room that comes and goes with the subagents (the terminal's bottom edge moving).
    assert full["box"] == after["box"] == seen["again"]["room"]["box"] and full["box"][3] > 0, (full, after)
    assert full["term"] == after["term"] <= full["box"][1], (full, after)
    assert full["hidden"] is False and full["entries"] == 2 and full.get("odd", 0) > 0, full  # `main`, the subagent
    # Catches: the empty room drawn (its line above, an entry), taking a press or the focus, or read aloud.
    for none in (after, seen["gone"]["room"]):                               # after each one
        assert none["hidden"] is True and none["entries"] == 0 and none.get("odd") == 0, none
        assert none["hits"] == [False, False, False] and none["focused"] == 0 and none["read"] is False, none
    alone = seen["alone"]                                                    # the session alone
    # Catches: a room kept for the strip in the session alone (the terminal shorter than the window under the top bar,
    # fewer rows than before the room was kept).
    assert alone["alone"] is True and alone["shown"] is False and alone["box"][3] == 0, alone
    assert alone["term"] == [0, 36, 1440, 864] and alone["told"] == ALONE == [alone["size"]["cols"], alone["size"]["rows"]]


async def window_phase(person, tmp, height: int) -> dict:
    """The window made `height` px high, its width kept, while the browser's frames are taken; once the grid follows
    and past the time its report takes, the counts, the sizes recorded and the frames."""
    page = person.page                                                       # the page
    before, rows = told(tmp), (await page.eval("window.__ade.size()"))["rows"]  # recorded so far; the rows now
    frames = await frames_while(page, lambda: page.viewport(1440, height), 3.0)  # the frames painted
    await until(page, f"window.__ade.size().rows !== {rows}", 10.0)          # a new grid
    await asyncio.sleep(0.5)                                                 # its report leaves 120 ms after it
    seen = {"counts": await page.eval(COUNTS), "frames": frames, "size": await page.eval("window.__ade.size()")}
    seen["told"] = {k: v[len(before.get(k, [])):] for k, v in told(tmp).items()}  # what was added meanwhile
    await page.eval(ZERO)                                                    # counted again from here
    return seen                                                              # for the assertions


async def grid_checks(person, tmp) -> dict:
    """`AGENTS` attached; the window made shorter (a new grid); then a lost GPU context."""
    page, seen = person.page, {}                                             # the page; what was found
    seen["start"] = await attached_agents(person)                            # the grid before
    await page.eval(COUNTERS)                                                # counted from here
    seen["window"] = await window_phase(person, tmp, 860)                    # 40 px less high
    before = told(tmp)                                                       # what was recorded so far
    await page.eval(f"(c => (c.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext(), 1))"
                    f"(document.querySelector({json.dumps(GL)}))")           # the GPU's context lost
    await until(page, f"!document.querySelector({json.dumps(GL)}) && "
                      "document.querySelector('#term .xterm-rows').children.length > 0", 10.0)  # xterm's own renderer
    await until(page, AT_WORK % AGENTS, 5.0)                                 # the screen drawn again
    await asyncio.sleep(1.0)                                                 # its size told, redrawn
    seen["lost"] = {"counts": await page.eval(COUNTS), "size": await page.eval("window.__ade.size()"),
                    "told": {k: v[len(before.get(k, [])):] for k, v in told(tmp).items()},
                    "lines": await page.eval("document.querySelector('#term .xterm-rows').children.length")}
    return seen                                                              # for the assertions


def test_a_new_grid_redraws_the_pane_without_a_blank_frame(tmp_path, request):
    """A new grid (the window made shorter) under the terminal of the selected session; then a lost GPU context."""
    seen = run_stream(tmp_path, request, grid_checks)                        # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    start, s, c = [seen["start"]["cols"], seen["start"]["rows"]], seen["window"], seen["window"]["counts"]
    grid = [s["size"]["cols"], s["size"]["rows"]]                            # the grid after
    assert grid[0] == start[0] and grid[1] < start[1], (start, grid)         # rows fewer, the width kept
    # Catches: a reset, a refit or a size report that changes nothing of the grid, or a resize told twice.
    assert c["resets"] == 0 and c["grids"] == [grid] and c["reports"] == [grid], c
    assert [line for v in s["told"].values() for line in v] == [f"{grid[0]} {grid[1]}"] * 2, s["told"]  # 1 resize, 1 SIGWINCH
    # Catches (red on the code before the repair of the empty frame: the frame after the new grid painted with
    # nothing drawn): a frame with the renderer cleared, and a frame the browser painted with nothing in the terminal.
    assert c["blank"] == 0, c
    drawn = s["frames"]                                                      # how much each frame shows
    assert len(drawn) >= 2 and min(drawn) > max(drawn) // 4, drawn
    lost, c = seen["lost"], seen["lost"]["counts"]                           # the lost context
    grid = [lost["size"]["cols"], lost["size"]["rows"]]                      # xterm's own renderer's grid
    # Guards: a lost context recovered in the same page with no reset, the screen drawn again by xterm's own renderer
    # at the grid it fits, the pty told that grid once (the two renderers measure a cell their own way), and no frame
    # painted with the renderer cleared at the switch.
    assert c["resets"] == 0 and lost["lines"] == grid[1] and c["blank"] == 0, lost
    assert c["reports"] == c["grids"][-1:] and len(c["grids"]) <= 1, lost
    assert [line for v in lost["told"].values() for line in v] == [f"{g[0]} {g[1]}" for g in c["grids"]] * 2, lost
