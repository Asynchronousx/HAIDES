"""A session in a window of its own, both pages of it, on the fake app with the scenes `whole`, `file_pane` and `apart`
(a parent that writes down what it was asked) in headless Chrome: the own window is a second page at the address with
`?apart=<id>`. No session is started.

- Out: the main pane's card, its two actions; the own page draws the session alone; each key where it was typed; ↵ under
  the card asks for the window in front, `b` brings the session back.
- Its keys: the reserved chord gives them to the way back, Esc returns them, the window's other chords do nothing, the
  scale's change both pages; ↵ on the way back brings the session back, and the page says so.
- Nothing reaches another session: a file dropped on a window whose session waits for an approval, another selected.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_apart_page.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import ATTACHED, asked, own_page, raised           # its page; what the parent was asked
from tests.e2e.cdp import CTRL                                               # a modifier bit
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.test_drop_file import HOST, WATCH, drag                       # a file dropped
from tests.e2e.test_line_ref import DRAWN, GUIDE, IN_TERM, Read              # the guide's row; what a stand-in read
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.file_pane import APPROVAL                            # the row that waits

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "file_pane", "apart")                                     # the rows, their input, a parent
CARD = """(() => { const c = document.querySelector('.pane-card'); 
  if (c.hidden || c.dataset.kind !== 'apart') return null;
  const [first, second] = [...c.querySelectorAll('.apart-acts .start-act')]
    .map((e) => getComputedStyle(e).backgroundColor);
  return { words: c.innerText.split('\\n').filter(Boolean), lit: first !== second,
    icon: getComputedStyle(c.querySelector('.apart-icon')).display !== 'none' }; })()"""  # as drawn
BAR = "document.getElementById('topbar').innerText.split('\\n').map((t) => t.trim()).filter(Boolean)"  # its words
SHOWN = """['bar', 'tabs', 'strip', 'filepane', 'keymenu', 'panel', 'shell'].filter((id) =>
  document.getElementById(id).getClientRects().length)"""                    # the main window's, drawn
ON_BACK = "document.activeElement.classList.contains('own-back')"            # the way back has the keys
OUT = "(window.__ade.state().apart || []).map((one) => one.key)"             # which are out, as pushed


async def both_sides(person, read: Read, tmp, seen: dict) -> None:
    """Out, the two pages, the keys of each, and back by the card's key."""
    main = person.page                                                       # the main window
    await unfolded(person, GUIDE)                                            # selected, attached
    await until(main, f"{DRAWN} && window.__ade.widget().modes.bracketedPasteMode")  # its input
    own = await own_page(person, GUIDE)                                      # out
    await until(own, DRAWN)                                                  # its screen, there
    seen["card"] = await until(main, CARD)                                   # in its place here
    seen["bar"], seen["regions"], seen["keys"] = await own.eval(BAR), await own.eval(SHOWN), await own.eval(IN_TERM)
    await person.shot("apart-01-own", page=own)
    await person.shot("apart-02-main", page=main)
    read.new()                                                               # nothing of before
    await person.type("there", page=own)                                     # typed in its window
    seen["typed"] = await read.until(b"there")
    await person.front(main)                                                 # the main window again
    await main.eval("document.getElementById('sessions').focus()")           # the list's keys
    await person.key("Enter", page=main)                                     # «Show its window»
    seen["raised"], seen["still"] = await raised(tmp, GUIDE), await main.eval(OUT)  # raised, and still out
    seen["leaked"] = read.new()                                              # ↵ reached no session
    await person.key("b", page=main)                                         # «Bring it back»
    await until(main, f"!({OUT}).length && {ATTACHED}", 15.0)                # its terminal here
    seen["back"] = [asked(tmp)["apart"], await own.eval("document.documentElement.dataset.apart"), await own.eval(BAR)]
    await person.chrome.close_page(own)                                      # as the shell closes it


async def its_keys(person, read: Read, seen: dict) -> None:
    """The own window's chords, and the way back pressed there."""
    main, own = person.page, await own_page(person, GUIDE)                   # out again
    await until(own, DRAWN)
    read.new()                                                               # nothing of before
    await person.key("q", CTRL, page=own)                                    # the reserved chord
    seen["on_back"] = await until(own, ON_BACK)
    await person.key("x", page=own)                                          # no key of the way back
    await person.key("Escape", page=own)                                     # the keys to the session again
    seen["again"] = await until(own, IN_TERM)
    await person.key("Tab", CTRL, page=own)                                  # the switcher's: the main window's
    size = await own.eval("window.__ade.state().settings.values.zoom")       # the scale now
    await person.key("+", CTRL, page=own)                                    # one step larger
    seen["zoom"] = await until(main, f"window.__ade.state().settings.values.zoom !== {json.dumps(size)}")
    await person.key("0", CTRL, page=own)                                    # as it was
    await until(main, f"window.__ade.state().settings.values.zoom === {json.dumps(size)}")
    await person.type("k", page=own)                                         # to know what came before it
    seen["kept"] = await read.until(b"k")
    await person.key("q", CTRL, page=own)
    await until(own, ON_BACK)
    await person.key("Enter", page=own)                                      # brought back
    seen["home"] = await until(own, "document.documentElement.dataset.apart === 'gone'")
    await until(main, ATTACHED, 15.0)
    await person.chrome.close_page(own)


async def nothing_elsewhere(person, read: Read, folder, seen: dict) -> None:
    """A window whose session waits for an approval, the guide selected in the main one: a drop, a lost terminal."""
    main = person.page
    await click_row(person, APPROVAL)                                        # seen first: it asks
    await until(main, f"window.__ade.state().terminal.session === {json.dumps(APPROVAL)} && {DRAWN}")
    own = await own_page(person, APPROVAL)                                   # out
    await until(own, DRAWN)
    await click_row(person, GUIDE)                                           # another one here
    await until(main, f"window.__ade.state().terminal.session === {json.dumps(GUIDE)} && {ATTACHED} && {DRAWN}")
    await own.eval(f"(() => {{ {HOST}; }})()")                               # the host window's bridge
    await own.eval(WATCH)                                                    # what each drag is told
    picture = folder / "1.png"                                               # a digit could approve
    picture.write_text("made-up")                                            # never read
    read.new()
    kept, person.page = person.page, own                                     # `drag` drops on the person's page
    try:
        await drag(person, "term", [picture])
        seen["refused"] = await until(own, f"{SAID}.includes('approval') && {SAID}")  # why, where it was dropped
    finally:
        person.page = kept
    await asyncio.sleep(0.5)                                                 # a paste would be here
    seen["dropped"] = read.new()                                             # by no session at all
    ask = ("fetch('command?of=%s', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
           "body: JSON.stringify("
           "{name: '%s', args: {session: '%s'}})}).then((r) => r.json()).then((a) => a.ok)")  # as that page sends it
    seen["pages"] = [await own.eval(ask % (APPROVAL, name, key))             # the main window's own; another session
                     for name, key in (("stop", APPROVAL), ("back", GUIDE))]
    await command(main, "back", {"session": APPROVAL})
    await person.chrome.close_page(own)


async def checks_of(person, read: Read, tmp, folder) -> dict:
    """Every step in one browser."""
    seen: dict = {}                                                          # what was found
    await both_sides(person, read, tmp, seen)
    await its_keys(person, read, seen)
    await nothing_elsewhere(person, read, folder, seen)
    return seen


def test_a_session_out_and_back_in_two_pages(tmp_path, request):
    # Catches: a main pane that shows the session twice or nothing; a page of one session that draws the manager; a key,
    # a chord or a file that reaches another session; a way back that needs a mouse; a page left with a dead terminal.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()
    seen = run_pair(tmp_path, request, SCENES, lambda person, app: checks_of(person, Read(tmp), tmp, tmp_path), tmp=tmp)
    assert seen["card"] == {"words": ["Open in its own window", "Diff, Shell and Files stay here.",
                                      "↵", "Show its window",
                                      "b", "Bring it back"], "lit": True, "icon": True}
    assert seen["regions"] == [] and seen["keys"] is True and seen["bar"][0] # its name, and nothing of the manager
    assert seen["typed"].endswith(b"there") and seen["leaked"] == b""        # where they were typed
    assert seen["raised"] == [GUIDE] and seen["still"] == [GUIDE]
    assert seen["back"] == [[], "gone", ["This session is in the main window."]]
    assert seen["on_back"] and seen["again"] and seen["zoom"] and seen["home"]
    assert seen["kept"] == b"k"                                              # no chord reached it
    assert "approval" in seen["refused"] and seen["dropped"] == b""
    assert seen["pages"] == [False, False]                            # refused to such a page
