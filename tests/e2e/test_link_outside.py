"""A link that leads out of the session's folder says so (a person, on the installed build: a path outside the
session's folder, underlined like any file, showed its folder on a click and nothing said why), in headless Chrome at
1440×900 on the fake app with the scenes `mouse` and `link_reveal` (and `link_outside` for B1): a file of the
session's checkout, a file outside it that exists and an address are typed on the session's screen.

A1. With the pointer resting on each, its underline as computed: `dashed` for the outside path, `solid` for the file
    and the address; the three colours equal, the three widths one pixel; the outside path dashed in the light
    palette too.
B1. A plain click on the outside path sends `reveal-link` and the message line then reads the sentence; ONE poll on a
    deadline finds it still there `SAID_MS` + 500 ms after its write, with no write between (the round's one wait: it
    measures the missing five seconds themselves), a pointer move off the link and back and two state pushes (the
    palette, there and back) meanwhile; the next key press
    clears it. Said again, a pointer press on the terminal clears it. Said again, a click on an outside path that no
    file manager can show says the problem, not the sentence.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_link_outside.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import SAID                                         # the message line's words
from tests.e2e.pane_page import command                                      # a command as the page sends it
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_link_click import WHERE, rest_on                         # a text's cell; resting on a text
from tests.e2e.test_menu_hidden import WATCH                                 # every write of the message line, stamped
from tests.e2e.test_wheel_session import MOUSE_ASKED, attached               # the row attached, the mouse asked
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.link_outside import PROBLEM, UNSHOWN                 # the outside path nothing can show
from tests.fakes.scenes.link_reveal import INSIDE, OUTSIDE                   # a file of the checkout; one outside

pytestmark = pytest.mark.browser                                             # collected only with --e2e
URL = "https://made-up.invalid/guide"                                        # an address: confirmed without a read
SENTENCE = "outside this session's folder: shown in the file manager"       # the click's words on the message line
SAID_MS = 5000                                                               # the page's five seconds (`js/keymenu`)
LINE = """(t => { const l = document.querySelector('#term .link-hover');
  if (!l || l.hidden || l.title !== t) return null; return [...l.children].map((s) => { const r = s.getBoundingClientRect(), c = getComputedStyle(s);
    return {style: c.borderBottomStyle, width: c.borderBottomWidth, colour: c.borderBottomColor,
      box: [r.left, r.top, r.width, r.height]}; }); })"""                    # the underline drawn for `t`, or null
BOX = "(r => [r.left, r.top, r.width, r.height])(document.querySelector('#keymenu .said').getBoundingClientRect())"
WORDS = "window.__words.slice()"                                             # every write of the line: [stamp, text]


async def on_screen(person, texts: str) -> None:
    """The row attached, the mouse asked; `texts` typed (echoed back by the stand-in)."""
    page = person.page                                                       # page 1
    await attached(person)                                                   # no press anywhere
    await until(page, MOUSE_ASKED, 20)                                       # the stand-in asked for the mouse
    await page.eval("(window.__ade.focus(), 1)")                             # the keys to the session
    await person.type(f"{texts} ")                                           # echoed as text
    await person.wait_screen(lambda s: texts in s, 10.0)                     # on the screen


async def underline(person, text: str) -> "tuple[list, list]":
    """The pointer resting on `text`: its underline's segments as computed, once drawn; where the pointer is."""
    _grid, at = await rest_on(person, text)                                  # the pointer on its middle
    return await until(person.page, f"{LINE}({json.dumps(text)})", 5.0), at  # the backend answered, drawn


async def press(person, text: str) -> None:
    """A plain click on `text`'s underline, once drawn."""
    _segs, at = await underline(person, text)                                # resting, underlined
    await (await person.front()).mouse(at[2], at[3])                         # pressed and released on it


async def said(page, text: str) -> float:
    """Wait until the message line reads `text`; the page's stamp of that write."""
    await until(page, f"({SAID}) === {json.dumps(text)}", 5.0)               # on the line
    return await page.eval(f"(w => w[w.length - 1][0])({WORDS})")            # its write, the last one


async def underlines(person, _app) -> dict:
    """A1: each kind's underline in `haides`, the outside one again in `haides-light`; the pictures."""
    page, seen = person.page, {}                                             # the page; what was found
    await on_screen(person, f"{INSIDE} {OUTSIDE} {URL}")                     # the three kinds
    seen["outside"], _at = await underline(person, OUTSIDE)                  # outside: the folder on a click
    await person.shot("built_link_outside_haides")
    seen["inside"], _at = await underline(person, INSIDE)                    # a file of the checkout
    await person.shot("built_link_inside_haides")
    seen["address"], _at = await underline(person, URL)                      # an address
    assert (await command(page, "palette", {"name": "haides-light"}))["ok"]  # the light palette
    await until(page, "window.__ade.state().settings.values.palette === 'haides-light'")
    seen["outside_light"], _at = await underline(person, OUTSIDE)            # the same path, light
    await person.shot("built_link_outside_haides-light")
    assert (await command(page, "palette", {"name": "haides"}))["ok"]       # as it was
    return seen                                                              # for the assertions


async def held(person, _app) -> dict:
    """B1: the sentence said, held past five seconds, cleared by a key; said, cleared by a press; said, then a
    problem in its place."""
    page, seen = person.page, {}                                             # the page; what was found
    await on_screen(person, f"{OUTSIDE} {UNSHOWN}")                          # two outside paths
    await page.eval(SENT); await page.eval(WATCH)                            # the commands; the line's writes
    await press(person, OUTSIDE)                                             # shown in its folder
    stamp = await said(page, SENTENCE)                                       # the sentence, when written
    seen["sent"] = [a for a in await page.eval(TAKE) if a[0] == "reveal-link"]  # the click's command
    seen["boxes"] = {"line": await page.eval(BOX), "link": (await underline(person, OUTSIDE))[0][0]["box"]}
    await person.shot("built_link_said_haides")
    col, row = await until(page, f"{WHERE}({json.dumps(OUTSIDE)})")          # the path's first cell
    away = await person.cell_xy(col, row + 3)                                # a blank cell below it
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": away[0], "y": away[1]})  # off the link
    await underline(person, OUTSIDE)                                         # back on it
    for name in ("haides-light", "haides"):                                  # two state pushes, nothing moved
        assert (await command(page, "palette", {"name": name}))["ok"]       # pushed
        await until(page, f"window.__ade.state().settings.values.palette === {name!r}")
    # The round's one wait, on a deadline: the five seconds of a timed message, and half a second more.
    seen["held"] = await until(page, f"performance.now() >= {stamp + SAID_MS + 500} && "
                                     f"[{SAID}, {WORDS}.filter((w) => w[0] > {stamp}).length]", SAID_MS / 1000 + 5)
    await person.key("Shift")                                                # a key press that says nothing
    seen["key"] = await until(page, f"({SAID}) === '' && 'cleared'", 5.0)    # gone at once
    await press(person, OUTSIDE)                                             # said again
    await said(page, SENTENCE)                                               # on the line
    await person.click_cell(col, row + 3)                                    # a press on the terminal, off the link
    seen["pointer"] = await until(page, f"({SAID}) === '' && 'cleared'", 5.0)  # gone at once
    await press(person, OUTSIDE)                                             # said again
    await said(page, SENTENCE)                                               # on the line
    await press(person, UNSHOWN)                                             # no file manager for it
    await said(page, PROBLEM)                                                # the problem said
    seen["last"] = (await page.eval(WORDS))[-2:]                             # the press's clear, then the problem
    return seen                                                              # for the assertions


def test_a_link_that_leads_out_is_dashed(tmp_path, request):
    """A1: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("mouse", "link_reveal"), underlines)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    kinds = ("outside", "inside", "address")                                 # the three kinds in `haides`
    # Catches: an outside path drawn as any file (the person's confusion), or a file or an address no longer solid.
    assert [{s["style"] for s in seen[k]} for k in kinds] == [{"dashed"}, {"solid"}, {"solid"}], seen
    # Catches: the outside line in another colour or thickness than the rules that stand (dashed only).
    assert len({s["colour"] for k in kinds for s in seen[k]}) == 1, seen
    assert {s["width"] for k in (*kinds, "outside_light") for s in seen[k]} == {"1px"}, seen
    # Catches: the dashed line lost in the light palette.
    assert {s["style"] for s in seen["outside_light"]} == {"dashed"}, seen["outside_light"]


def test_the_click_on_a_link_that_leads_out_says_so_until_the_next_press(tmp_path, request):
    """B1: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("mouse", "link_reveal", "link_outside"), held)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the click sending another command, or none.
    assert seen["sent"] == [["reveal-link", {"text": OUTSIDE}]], seen["sent"]
    # Catches: the sentence gone with a timer (the file manager took the focus: it would be gone at the return), or
    # rewritten by a pointer move or a state push.
    assert seen["held"] == [SENTENCE, 0], seen["held"]
    # Catches: a key press or a pointer press that leaves the sentence standing.
    assert seen["key"] == "cleared" and seen["pointer"] == "cleared", seen
    # Catches: the sentence said over a file manager that could not be started (the problem wins).
    assert [w for _t, w in seen["last"]] == ["", PROBLEM], seen["last"]
