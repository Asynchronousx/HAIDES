"""A press that means nothing takes the keys from nobody (`js/press_beside`), in headless Chrome on the fake app with
the scenes `whole`, `file_pane` and `apart`: every press is a real one, and a letter is typed after it.

- Round a terminal's text (the four sides of its margin, the rest of a row under its last line) the terminal has the
  keys: the session's in the main window and in a window of its own, the shell's in its tab. So it is after a press that
  found the keys in the list.
- On an empty place of the window's own lines, on the name HAIDES, on the control that shows the session alone and on
  the one that brings the rest back, the keys stay with the session.
- A name that is being typed over the session ends at such a press, as at one anywhere else.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_press_beside.py [--shots DIR]
"""
from __future__ import annotations

import asyncio                                                               # pauses

import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import own_page                                    # a session's own window
from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.shell_tab_page import IN_TAB_SHELL, SHELL_TAB, click          # the Shell tab; a real press
from tests.e2e.test_line_ref import DRAWN, GUIDE, IN_TERM, Read              # a row, its screen; what its stand-in read
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "file_pane", "apart")                                     # the rows, their input, a parent
ROUND = """(() => { const box = document.querySelector(%r), of = (e) => e.getBoundingClientRect();
  const all = of(box), text = of(box.querySelector('.xterm-screen')), x = (all.left + all.right) / 2;
  const y = (all.top + all.bottom) / 2;
  const at = { left: [all.left + 4, y], right: [all.right - 4, y], top: [x, all.top + 4],
    bottom: [x, all.bottom - 3], under: [x, text.bottom + 2] };
  return Object.entries(at).map(([name, [px, py]]) => [name, px, py, document.elementFromPoint(px, py) === box]);
})()"""                                                                     # and whether nothing stands there
EMPTY = """(() => { const out = {};
  for (let y = 2; y < innerHeight; y += 3) for (let x = 2; x < innerWidth; x += 7) {
    const e = document.elementFromPoint(x, y), name = e && (e.id || e.getAttribute('class'));
    if (%s.includes(name) && !out[name]) out[name] = [x, y]; }
  return out; })()"""                                                        # a point of each, with nothing on it
LINES = ["topbar", "tb-brand", "tb-right", "tabs", "tab-row", "controls", "strip", "strip-line", "keymenu",
         "menu-keys", "menu-right"]                                          # by id or class
FOLD, BACK = ".fold-ctl", ".tb-back"                                         # the session alone; the rest back
NAME_THERE, FIELD = "#tabs .tab-session .tab-text", ".name-field"            # its name in the line; while it is typed
TO_LIST = "(document.getElementById('sessions').focus(), 1)"                 # the keys in the list first
ALONE = "document.getElementById('app').hasAttribute('data-alone')"          # nothing but the session


async def round_it(page, box: str, has: str) -> list:
    """The sides of a terminal's margin that did not give it the keys; every one is really beside its text."""
    lost = []                                                                # none, wanted
    for name, x, y, beside in await page.eval(ROUND % box):                  # as laid out now
        assert beside, (box, name, x, y)                                     # else nothing is tried
        await page.eval(TO_LIST)
        await page.mouse(x, y)                                               # pressed
        if not await page.eval(has):
            lost.append(name)
    return lost


async def empty_places(page, wanted: set) -> dict:
    """Whether the session kept the keys at a press on an empty place of each line; `wanted`: lines that have one."""
    places = await page.eval(EMPTY % LINES)                                  # as laid out now
    assert wanted <= set(places), places                                     # else nothing is tried
    kept = {}
    for name, (x, y) in places.items():
        await page.mouse(x, y)
        kept[name] = await page.eval(IN_TERM)
    return kept


async def typed_after(person, read: Read, letter: str) -> bytes:
    """What the session got of a letter."""
    read.new()                                                               # nothing of before
    await person.type(letter)
    return await read.until(letter.encode())


async def checks_of(person, read: Read) -> dict:
    """Every press in one browser."""
    main, seen = person.page, {}
    await unfolded(person, GUIDE)                                            # selected, attached, the keys in it
    await until(main, f"{DRAWN} && window.__ade.widget().modes.bracketedPasteMode")
    seen["round"] = await round_it(main, "#term", IN_TERM)
    seen["round, typed"] = await typed_after(person, read, "r")

    seen["lines"] = await empty_places(main, {"topbar", "tabs", "tab-row", "keymenu"})
    seen["lines, typed"] = await typed_after(person, read, "l")
    await double_press_on(person, NAME_THERE)                                # the name over the session, typed anew
    await until(main, f"!!document.querySelector('{FIELD}')", 5.0)
    await main.mouse(*(await main.eval(EMPTY % LINES))["tabs"])              # beside it
    seen["a name"] = await main.eval(f"!document.querySelector('{FIELD}')")
    await main.eval("document.querySelector('#term textarea').focus()")

    await click(person, SHELL_TAB)                                           # the shell beside it
    await until(main, IN_TAB_SHELL, 15.0)
    seen["shell"] = await round_it(main, "#shell-tab .shell-box", IN_TAB_SHELL)
    await click(person, "#tab-row .tab")                                     # the session again
    seen["its tab"] = await until(main, IN_TERM)

    await main.mouse(*await until(main, middle(FOLD)))                       # the session alone
    await until(main, ALONE)
    seen["alone"] = [await main.eval(IN_TERM), await typed_after(person, read, "a")]
    seen["alone, lines"] = await empty_places(main, {"topbar"})              # the one line there is
    await main.mouse(*await main.eval(middle(".tb-name")))                   # the name HAIDES in it
    await main.mouse(*await until(main, middle(BACK)))                       # and back
    await until(main, f"!{ALONE}")
    seen["back"] = [await main.eval(IN_TERM), await typed_after(person, read, "b")]

    own = await own_page(person, GUIDE)                                      # in its own window
    await until(own, DRAWN)
    await person.front(own)
    await own.eval("document.getElementById('sessions').tabIndex = -1")      # hidden there: nobody has the keys then
    seen["own"] = await round_it(own, "#term", IN_TERM)
    read.new()
    await person.type("o", page=own)
    seen["own, typed"] = await read.until(b"o")
    await person.chrome.close_page(own)
    return seen


def middle(selector: str) -> str:
    """A script: the middle of the one that is drawn of a selector's elements, else null."""
    return f"""(() => {{
  const e = [...document.querySelectorAll({selector!r})].find((one) => one.getClientRects().length);
  if (!e) return null; const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; }})()"""


def test_a_press_that_means_nothing_takes_no_keys(tmp_path, request):
    # Catches: a session that takes no more letters after a press beside its text, or in the main window the list that
    # takes them; the same after a press on an empty place of a line, or on the control that shows the session alone.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()
    seen = run_pair(tmp_path, request, SCENES, lambda person, app: checks_of(person, Read(tmp)), tmp=tmp)
    assert seen["round"] == seen["shell"] == seen["own"] == []
    assert seen["round, typed"].endswith(b"r") and seen["own, typed"].endswith(b"o")
    assert all(seen["lines"].values()) and all(seen["alone, lines"].values()), (seen["lines"], seen["alone, lines"])
    assert seen["lines, typed"].endswith(b"l") and seen["a name"] and seen["its tab"]
    assert seen["alone"][0] and seen["alone"][1].endswith(b"a")
    assert seen["back"][0] and seen["back"][1].endswith(b"b")
