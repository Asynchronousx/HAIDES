"""The key line while a field, a menu, a list opened over the page or a panel has the focus, in headless Chrome on the
fake app: the keys that work there, and none of the list's, which do nothing then. No session is started.

1. (scenes `waits`, `account`) The filter's field: `↵ open esc close help`; a rename: `↵ save esc cancel`; a
   row's menu, the account's menu and the session switcher: `esc close`; a panel: `esc close help`. Each of those keys
   and a press on its entry do the same from the same place: the same commands sent, the same things left open, the
   focus in the same place. `help` in a panel opens the help panel.
2. (scenes `strip`; `worktrees`) The list of the subagents behind the strip, and the worktrees': `esc close`; a press on
   it closes the list and does nothing else.

The Diff tab's filter, whose line is the terminal's: `test_diff_filter.py`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_key_line_kept.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import right_press                                  # a right press at a point
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, row_centre, settle                  # a command; a row's middle; a pause
from tests.e2e.switcher_page import chord                                    # Ctrl+Tab, as the page receives it
from tests.e2e.test_account_menu import opened                               # the account's menu, by its icon
from tests.e2e.test_edit_mode import FIELD_OPEN, SENT, TAKE, to_list         # a rename; every command sent; the list
from tests.e2e.test_key_menu import LIST_WAITS, TERMINAL                     # the list's own line, the terminal's
from tests.e2e.test_menu_clicks import click_entry                           # a real press on an entry
from tests.e2e.test_strip import MANY, rows_on                               # a row with many subagents
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.test_worktree_control import press as press_part, ready       # a press on a part; the Files head drawn
from tests.fakes.scenes.waits import DONE                                    # a calm row of the scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WORDS = r"document.querySelector('#keymenu .menu-keys').innerText.replace(/\s+/g, ' ').trim()"  # the line as drawn
HERE = """(a => ['.filter-field', '.rename-field', '#tb-menu', '.popup-menu', '.switcher', '.strip-list', '.wt-list',
  '#panel', '#term', '#sessions'].find((sel) => a && a.closest(sel)) || 'page')(document.activeElement)"""  # the focus
OPEN = """['.filter-field', '.rename-field', '#tb-menu', '.popup-menu', '.switcher', '.strip-list', '.wt-list',
  '#panel'].filter((sel) => {
  const e = document.querySelector(sel); return !!e && e.getClientRects().length > 0; })"""  # drawn
MODE_ON = "document.getElementById('sessions').classList.contains('editing')"  # the edit mode
FILTER, RENAME, CLOSE, PANEL = "↵ open esc close help", "↵ save esc cancel", "esc close", "esc close help"


async def both(person, reach, key: str, entry: str) -> dict:
    """What `key` does where `reach(how)` brings the person, then what a press on the line's `entry` does there: the
    line's words before, the commands sent, what is still open and where the focus is after."""
    page, out = person.page, {}                                              # page 1; per way
    for how in ("key", "press"):                                             # the key, then the press
        await reach(how); await settle(0.4)                                  # there, the line drawn
        words = await page.eval(WORDS)                                       # what it shows
        await page.eval(TAKE)                                                # nothing sent yet
        if how == "key":
            await person.key(key)                                            # on the keyboard
        else:
            await click_entry(person, entry)                                 # on the line
        await settle(0.8)                                                    # its answer drawn
        out[how] = {"words": words, "sent": await page.eval(TAKE), "open": await page.eval(OPEN),
                    "here": await page.eval(HERE)}
    return out


async def fields(person) -> dict:
    """The filter's field and a rename: each key, by itself and by its entry."""
    page = person.page                                                       # page 1

    async def filtered(_how) -> None:
        """The filter's line open from the list, one word typed: one row is left, another than the selected."""
        await command(page, "filter", {}); await command(page, "select", {"session": DONE})
        await to_list(page); await person.key("/")                           # opened by its key
        await until(page, f"{HERE} === '.filter-field'", 5.0)                # the field has the focus
        await person.type("works"); await until(page, "window.__ade.state().search.keys.length === 1", 5.0)

    async def renaming(how) -> None:
        """The edit mode, the selected row's name open in its field, a name typed over it."""
        await command(page, "filter", {}); await command(page, "select", {"session": DONE})
        await to_list(page)                                                  # the list's keys
        if not await page.eval(MODE_ON):                                     # left by nothing below
            await person.key("m"); await until(page, MODE_ON, 5.0)
        await person.key("Enter"); await until(page, FIELD_OPEN, 5.0)        # the field
        await person.type(f"made-up {how}")                                  # typed over the name
    seen = {"filter close": await both(person, filtered, "Escape", "esc close"),
            "filter open": await both(person, filtered, "Enter", "↵ open"),
            "rename cancel": await both(person, renaming, "Escape", "esc cancel"),
            "rename save": await both(person, renaming, "Enter", "↵ save")}
    await to_list(page); await person.key("Escape")                          # the mode left
    await until(page, f"!{MODE_ON}", 5.0)
    return seen


async def boxes(person) -> dict:
    """A row's menu, the account's, the switcher and a panel: `esc`, by itself and by its entry."""
    page = person.page                                                       # page 1

    async def row_menu(_how) -> None:
        """A row's menu, by a right press on it."""
        await to_list(page); await right_press(person, *await row_centre(page, DONE))

    async def account(_how) -> None:
        """The account's menu, by its icon."""
        await to_list(page); await opened(person, "signed in")

    async def switcher(_how) -> None:
        """The session switcher, by its chord."""
        await to_list(page); await chord(page)

    async def history(_how) -> None:
        """The history's panel, by its control."""
        await to_list(page); await press_head(person, ".history-ctl")
        await until(page, f"{HERE} === '#panel'", 5.0)                       # it has the focus
    return {name: await both(person, reach, "Escape", "esc close") for name, reach in (
        ("row's menu", row_menu), ("account", account), ("switcher", switcher), ("panel", history))}


async def places(person, _app) -> dict:
    """1, in one run: the list's own line first, then each field and box, then `help` from a panel."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT); await settle(0.4)                                 # every command recorded from now on
    seen = {"list": await page.eval(WORDS), **await fields(person), **await boxes(person)}
    await press_head(person, ".history-ctl"); await until(page, f"{HERE} === '#panel'", 5.0)
    await click_entry(person, "help"); await settle(0.6)                     # help, from a panel
    seen["help"] = [await page.eval("document.getElementById('pane').dataset.panel"), await page.eval(WORDS)]
    await person.shot("key-line-in-a-panel")
    return seen                                                              # for the assertions


def test_the_key_line_shows_what_works_where_the_keys_are(tmp_path, request):
    """1: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits", "account"), places)         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["list"] == LIST_WAITS                                        # the list's own line, before any
    words = {"filter close": FILTER, "filter open": FILTER, "rename cancel": RENAME, "rename save": RENAME,
             "row's menu": CLOSE, "account": CLOSE, "switcher": CLOSE, "panel": PANEL}  # what works in each
    for name, line in words.items():                                         # each place
        key, press = seen[name]["key"], seen[name]["press"]                  # its two ways
        # Catches: the list's keys drawn while a field, a menu or a panel keeps them from the list.
        assert key["words"] == press["words"] == line, (name, key["words"], press["words"])
        # Catches: an entry that does nothing, less or more than its key, or that moves the focus elsewhere.
        assert [n for n, _args in key["sent"]] == [n for n, _args in press["sent"]], (name, key, press)
        assert (key["open"], key["here"]) == (press["open"], press["here"]), (name, key, press)
        # Catches: a key that leaves what it should close open.
        assert key["open"] == [] or name == "filter open", (name, key)
    # Catches: «close» that keeps the filter, «cancel» that saves, «save» that sends nothing or another name, a press
    # that opens nothing, a menu's `esc` that also acts on the list.
    assert [n for n, _args in seen["filter close"]["press"]["sent"]] == ["filter"]
    assert seen["filter open"]["press"]["here"] == "#term"                   # the row's terminal has the keys
    assert seen["rename cancel"]["press"]["sent"] == []
    assert seen["rename save"]["press"]["sent"] == [["rename", {"session": DONE, "label": "made-up press"}]]
    assert all(seen[name]["press"]["sent"] == [] for name in ("row's menu", "account", "switcher"))
    assert seen["help"] == ["help", PANEL]                                   # help's panel, whose keys are the same


async def behind_strip(person) -> str:
    """The list of the subagents behind «… n more», open; its selector."""
    await unfolded(person); await rows_on(person, MANY)                      # a row with many
    await press_part(person, "#strip .more", "left")                         # its last word
    return ".strip-list"                                                     # what is open


async def worktrees(person) -> str:
    """The worktrees' list, open; its selector."""
    await ready(person)                                                      # the Files head drawn
    await press_part(person, "#files .branch-icon", "left")                  # the branch's icon
    return ".wt-list"                                                        # what is open


@pytest.mark.parametrize("scene, reach", [("strip", behind_strip), ("worktrees", worktrees)])
def test_a_list_opened_over_the_page_says_how_it_closes(scene, reach, tmp_path, request):
    """2: every value read once, then judged."""
    async def checks(person, _app) -> dict:
        """The list open, the line, a press on its entry."""
        page, sel = person.page, await reach(person)                         # page 1; the list
        await until(page, f"{HERE} === {json.dumps(sel)}", 5.0)              # it has the focus
        await page.eval(SENT); await settle(0.4); await page.eval(TAKE)      # recorded from now on
        seen = {"words": await page.eval(WORDS), "open": await page.eval(OPEN), "sel": sel}
        await click_entry(person, "esc close"); await settle(0.8)            # the entry pressed
        return {**seen, "after": [await page.eval(OPEN), await page.eval(TAKE), await page.eval(WORDS)]}
    seen = run_pair(tmp_path, request, (scene,), checks)                     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the list's or the terminal's keys drawn while this list keeps them.
    assert seen["words"] == CLOSE and seen["open"] == [seen["sel"]], seen
    # Catches: a press that leaves it open, that sends something, or a line that stays the closed list's.
    assert seen["after"][:2] == [[], []] and seen["after"][2] == TERMINAL, seen["after"]
