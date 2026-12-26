"""The key menu can be clicked and follows the focus; help gives the focus back («No new key»), in headless
Chrome on the fake app with the scene `waits`. After a click on a row the focus is in
the terminal and the menu holds `ctrl+q quick commands` and `help` alone; `?` typed there goes to
the session; a click on `help` opens the help panel and Esc gives the focus back to the terminal, or to the list when
help was asked from it; a click on `ctrl+q quick commands` from the terminal sends `unfold` once and puts the focus in the
list; from the list a click on each entry does what its key does, and the press does not move the focus; `tab` and
`ctrl+q`, which left the list's menu, still do what they did from the list. With help open, a push leaves its
twenty-three chords all shown. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_clicks.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, command, press, release, settle       # commands; a press held apart
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.waits import BUSY, NEW                               # a running row of the scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ENTRIES = """[...document.querySelectorAll('.menu-keys > *')]
  .map((e) => [e.textContent, e.classList.contains('ctl')])"""  # each entry
WHERE = """(() => { const a = document.activeElement; if (!a) return null; if (a.closest('#term')) return 'terminal';
  if (a.closest('#sessions')) return 'list'; if (a.closest('#panel')) return 'panel'; return a.id || a.tagName; })()"""
PANEL = "(p => p.hidden ? null : document.getElementById('pane').dataset.panel || null)(document.getElementById('panel'))"
ENTRY = """(t => { const e = [...document.querySelectorAll('.menu-keys .ctl')].find((x) => x.textContent === t);
  if (!e) return null; const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })"""
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # as the reserved chord does
CLEAR = "(window.__sent.length = 0, 1)"                                      # the record emptied
KEY_ROWS = """(() => { const k = document.querySelector('.help-keys'); const more = k.querySelector('.list-more');
  return {rows: [...k.querySelectorAll('.help-row')].filter((e) => e.offsetParent).length,
          more: !!more && !more.hidden && more.textContent !== ''}; })()"""  # the help panel's key list as drawn


async def click_entry(person, text: str) -> "str | None":
    """A real click on the menu's entry `text`; where the focus is while the button is down."""
    x, y = await until(person.page, f"{ENTRY}({json.dumps(text)})", 5.0)      # its middle
    await press(person.page, x, y)                                           # down
    held = await person.page.eval(WHERE)                                     # the focus at the press
    await release(person.page, x, y)                                         # up: a click
    return held


async def from_terminal(person, seen) -> None:
    """A click on a running row, then the menu there, `?`, `help` and Esc, `ctrl+q quick commands`."""
    page = person.page                                                       # page 1
    await click_row(person, BUSY)                                            # a click: its terminal
    seen["focus"] = await until(page, f"(w => w === 'terminal' && w)({WHERE})", 10.0)
    seen["terminal"] = await until(page, f"(e => e.length === 2 && e)({ENTRIES})", 5.0)  # the menu there
    await person.type("?")                                                   # typed in the terminal
    seen["typed"] = await person.wait_screen(lambda s: "?" in s, 5.0)        # the session got it
    seen["typed_panel"] = await page.eval(PANEL)                             # and nothing opened
    seen["help_held"] = await click_entry(person, "help")                    # help, with no key drawn
    seen["help"] = await until(page, f"(p => p === 'help' && p)({PANEL})", 5.0)
    await person.key("Escape")                                               # the panel's own Esc
    seen["back"] = await until(page, f"(w => w === 'terminal' && w)({WHERE})", 5.0)  # the terminal again
    await page.eval(SENT)                                                    # every command from now on
    await page.eval(CLEAR)
    seen["list_held"] = await click_entry(person, "ctrl+q quick commands")         # the reserved chord's entry
    seen["list_focus"] = await until(page, f"(w => w === 'list' && w)({WHERE})", 5.0)
    await settle(0.5)
    seen["list_sent"] = await page.eval("window.__sent.slice()")             # `unfold`, once


async def same_as_key(person, key: str, text: str, mods: int = 0) -> dict:
    """What a key does and what a click on its entry does, from the list, each from the same place."""
    page, out = person.page, {}                                              # the page; what each did
    for how in ("key", "click"):                                             # the key, then the click
        await page.eval(TO_LIST); await settle(0.3)                          # the focus in the list
        await page.eval(CLEAR)                                               # nothing sent yet
        if how == "key":
            await person.key(key, mods)                                      # the key
            held = "list"                                                    # a key moves no pointer
        else:
            held = await click_entry(person, text)                           # the click; the focus at its press
        await settle(0.6)                                                    # its answer drawn
        out[how] = {"sent": await page.eval("window.__sent.slice()"), "panel": await page.eval(PANEL),
                    "held": held}                                            # what it did
        if out[how]["panel"]:                                                # a panel it opened: closed again
            await person.key("Escape"); await settle(0.3)
        for name, args in (("unfold", {}), ("tab", {"tab": "session"}), ("select", {"session": NEW})):
            await command(page, name, args)                                  # back to where it started
        await settle(0.4)
    return out


async def key_left(person, key: str, chord: str, mods: int = 0) -> dict:
    """A key that left the list's menu, pressed in the list: what it sent, and whether an entry
    still draws its chord."""
    page = person.page                                                       # page 1
    await page.eval(TO_LIST); await until(page, f"(w => w === 'list' && w)({WHERE})", 5.0)  # the focus in the list
    await page.eval(CLEAR)                                                   # nothing sent yet
    await person.key(key, mods)                                              # the key
    out = {"sent": await until(page, "window.__sent.length > 0 && window.__sent.slice()", 5.0),  # its command
           "shown": await page.eval(f"[...document.querySelectorAll('.menu-keys .key')].some((e) => "
                                    f"e.textContent.startsWith({json.dumps(chord + ' ')}))")}  # an entry for it
    for name, args in (("unfold", {}), ("tab", {"tab": "session"}), ("select", {"session": NEW})):
        await command(page, name, args)                                      # back to where it started
    await settle(0.4)
    return out


async def checks(person, _app) -> dict:
    """The terminal's menu, then the list's: each entry against its key; help from the list; help's key list."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    seen["list"] = await until(page, f"(e => e.length > 2 && e)({ENTRIES})", 5.0)  # the list's menu
    await from_terminal(person, seen)                                        # the terminal's menu
    await command(page, "select", {"session": NEW})                          # a calm row selected
    seen["table"] = {text: await same_as_key(person, key, text, mods) for key, mods, text in (
        ("n", 0, "n new session"), ("f", 0, "f session alone"), ("?", 0, "? help"),
        ("w", 0, "w waiting"))}                                              # one table: key, modifiers, entry
    seen["left"] = {chord: await key_left(person, key, chord, mods) for key, mods, chord in (
        ("Tab", 0, "tab"), ("q", CTRL, "ctrl+q"))}                           # left the menu (task bbeabf): the key
    await page.eval(TO_LIST); await settle(0.3)                              # help asked from the list
    await click_entry(person, "? help")
    await until(page, f"(p => p === 'help' && p)({PANEL})", 5.0)
    await command(page, "toggle-branch")                                     # one more push while it is open
    await settle(0.6)
    seen["keys"] = await page.eval(KEY_ROWS)                                 # its key list after it
    await person.shot("menu-clicks-help-keys")
    await person.key("Escape")                                               # closed
    seen["help_back"] = await until(page, f"(w => w === 'list' && w)({WHERE})", 5.0)  # the list again
    return seen                                                              # for the assertions


def test_the_menu_is_clicked_follows_the_focus_and_help_gives_it_back(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a menu that shows keys the terminal never lets through (the person's measured defect).
    assert seen["focus"] == "terminal" and seen["terminal"] == [["ctrl+q quick commands", True], ["help", True]]
    # Catches: a key taken from the session (`?` is the session's in the terminal).
    assert seen["typed"] and seen["typed_panel"] is None
    # Catches: help out of reach once a row was clicked, or the focus not given back where it was.
    assert seen["help_held"] == "terminal" and seen["help"] == "help" and seen["back"] == "terminal"
    assert seen["list_held"] == "terminal" and seen["list_focus"] == "list" and seen["list_sent"] == ["unfold"]
    # Catches: an entry that is a plain label, or one that does something else than its key; a press that moves the
    # focus (help would then give it back to the wrong place). `o`, which needs the pointer on a file, left the menu
    # (task bbeabf): every entry is a control.
    assert [e for e in seen["list"] if not e[1]] == [] and all(not e[0].startswith("o ") for e in seen["list"])
    for text, did in seen["table"].items():
        assert did["key"] == {**did["click"], "held": "list"} and did["click"]["held"] == "list", text
    assert seen["table"]["w waiting"]["click"]["sent"] == ["next-waiting"] and seen["table"]["f session alone"]["click"][
        "sent"] == ["fold"]
    assert seen["table"]["n new session"]["click"]["panel"] == "new" and seen["table"]["? help"]["click"]["panel"] == "help"
    # Catches: `tab` or `ctrl+q` that stopped working from the list when its entry left the menu, or an entry still
    # drawn for it.
    assert seen["left"] == {"tab": {"sent": ["tab"], "shown": False}, "ctrl+q": {"sent": ["unfold"], "shown": False}}
    # Catches: the twenty-first chord under `… 1 more` after a push (the help panel's key list).
    assert seen["keys"] == {"rows": 32, "more": False} and seen["help_back"] == "list"  # each action once, in groups
