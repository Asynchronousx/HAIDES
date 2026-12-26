"""The edge peek's right edge, on the fake app with the scene `whole`, the guide's row attached: a file
open, then `fold`; the pointer resting at the right edge shows that file as a look (its path and its lines, no `×`, no
«file alone», its text selectable), asked with `folded-file`; the centre keeps its box, the view keeps no file and
`panels.file` is what it was. Out of it, gone. With nothing put away nothing opens; after `fold` again (the file back
for real) and closed with `×`, the pane works as before. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_file.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import (attach_guide, centre, gone, move, none_after_a_second, peeked, record_sent,  # the
                                 window)                                     # shared parts of the peek's checks
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHOWN = "(sel => { const e = document.querySelector(sel); return !!e && getComputedStyle(e).display !== 'none' && !!e.offsetParent; })"
PANE = """(() => ({path: document.querySelector('#filepane .path').textContent,
  lines: document.querySelectorAll('#filepane .dline').length,
  close: getComputedStyle(document.querySelector('#filepane .file-close')).display !== 'none',
  alone: getComputedStyle(document.querySelector('#filepane .file-alone')).display !== 'none',
  select: getComputedStyle(document.querySelector('#filepane .dline') || document.body).userSelect}))()"""  # as drawn
STATE = "JSON.stringify([window.__ade.state().view.file, window.__ade.state().panels.file])"  # the view's file, its facts


async def open_then_fold(page) -> str:
    """Open the guide's first changed file that is shown as its lines (a Markdown file is shown formatted) in the file
    pane, then `fold`: the file put away, the terminal fitted to the pane's box again (the page fits it one frame after
    the file's pane goes). Its path."""
    path = await until(page, "(d => d && d.first.length && d.first.find((f) => !f.path.endsWith('.md')).path)"
                             "(window.__ade.state().panels.diff)")
    await command(page, "open-file", {"path": path})                         # open
    await until(page, f"window.__ade.state().view.file === {json.dumps(path)} && !document.getElementById('filepane').hidden")
    await until(page, "document.querySelectorAll('#filepane .dline').length > 0")  # its lines drawn
    await command(page, "fold")                                              # put away
    await until(page, "window.__ade.state().view.file === null && document.getElementById('filepane').hidden")
    await frames(page)                                                       # the whole pane's grid, not the file's
    return path                                                              # for the checks


async def right_edge(person) -> dict:
    """The file put away peeked at the right edge, then left; then `fold` again, `×`, and the pane opened again."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attach_guide(page)                                                 # the guide's terminal
    seen["path"] = await open_then_fold(page)                                # a file put away
    seen["base"], seen["state"] = await centre(page), await page.eval(STATE)  # before the pointer moves
    await record_sent(page)                                                  # every command from now on
    await move(page, 720, 450); await move(page, 1439, 450)                  # rest at the right edge
    seen["peeked"] = await peeked(page, "right")                             # shown (bounded at 10 s)
    seen["pane"] = await until(page, f"(p => p.lines > 0 && p)({PANE})")     # its lines drawn
    seen["centre"], seen["state_after"] = await centre(page), await page.eval(STATE)  # nothing moved, nothing written
    seen["sent"] = await page.eval("window.__sent.slice()")                  # the read, then the lines' fetch
    await move(page, 720, 450)                                               # out of it
    seen["gone"] = await gone(page, "right")                                 # gone
    await command(page, "fold")                                              # the file back for real
    await until(page, "!document.getElementById('filepane').hidden && !document.getElementById('filepane').classList.contains('peek')")
    seen["back"] = await until(page, f"(p => p.lines > 0 && p)({PANE})")     # drawn as an open file
    x, y = await page.eval("(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector('#filepane .file-close').getBoundingClientRect())")
    await (await person.front()).mouse(x, y)                                 # `×` pressed
    await until(page, "window.__ade.state().view.file === null && document.getElementById('filepane').hidden")
    await move(page, 720, 450); await move(page, 1439, 450)                  # rest at the right edge again
    seen["nothing"] = await none_after_a_second(page)                        # nothing put away: nothing opens
    await move(page, 720, 450)                                               # away
    await command(page, "open-file", {"path": seen["path"]})                 # opened again
    seen["again"] = await until(page, f"(p => p.lines > 0 && p.close && p)({PANE})")  # as before
    return seen                                                              # for the assertions


def test_the_right_edge_peeks_the_file_a_fold_put_away(tmp_path):
    """The file put away, as a look, over the centre; nothing written; with none put away nothing; the pane as before."""
    # Catches: a peek drawn from `panels.file` instead of the backend's answer (a stale file), a peek that writes the
    # view or `panels.file`, `×` or «file alone» drawn on a look, a pane that no longer draws a real open after a peek.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            return await right_edge(person)                                  # the checks
    seen = asyncio.run(body())                                               # one run
    pane = seen["pane"]                                                      # the peeked file
    assert seen["peeked"] is True and pane["path"] == seen["path"] and pane["lines"] > 0  # its path and lines
    assert pane["close"] is False and pane["alone"] is False and pane["select"] == "text"  # a look, selectable
    assert seen["centre"] == seen["base"] and seen["state_after"] == seen["state"]  # nothing moved or written
    assert json.loads(seen["state"])[0] is None                              # the view holds no file
    assert seen["sent"][0] == "folded-file" and set(seen["sent"]) <= {"folded-file", "file", "file-diff"}  # a read
    assert seen["gone"] is True and seen["back"]["close"] is True            # gone; back for real with its `×`
    assert seen["nothing"] == [] and seen["again"]["path"] == seen["path"]   # none put away; the pane as before
