"""A right press on an opened file, on the fake app with the scenes `whole`, `file_pane` and `views`, in headless Chrome.
The menu of each kind of file (a picture, a program's text, a Markdown page, a table, one that cannot be shown, one too
long, one deleted, one gone meanwhile), by a right press and by the two keys, on the file and on its name, and on a head
of the Diff tab: the entries of its line in Files. Then what they do, «Copy» with text marked, Ctrl+click on the name,
and the same in a session of another coding CLI. Nothing is opened and nothing shown: the fake app prints what it would do.

A file outside the session's folder is never opened in the pane (its address on the screen shows its place), so it has no
case here.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pane_menu.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # the modifier bits
from tests.e2e.clip_page import WRITES, clipboard_on                         # the clipboard
from tests.e2e.files_menu_page import (GHOST_MENU, LIT, MENU, OPEN_MENU, OPEN_PAGE_MENU, PAGE_MENU, SAID, WRITTEN,
                                       choose, esc, move, unfold)            # the entries; one chosen; a folder of Files
from tests.e2e.files_menu_page import press as row_menu                      # a right press on a row of Files
from tests.e2e.files_menu_page import told                                   # what would be opened, or shown
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a page's command; a pause
from tests.e2e.test_line_ref import DRAWN                                    # the stand-in's screen
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.two_views_page import menu_on, middle                         # a right press
from tests.e2e.views_page import GUIDE, SCENES, shown                        # a file opened and drawn
from tests.fakes.clis.described import KEY as OTHERS                         # the session of another CLI
from tests.fakes.scenes.file_pane import CODE, DOC, PICTURE                  # the files
from tests.fakes.scenes.views import FAKED, LONG, TABLE

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOME, GHOST, GONE = "/home/user/guide/", "guide/old_menu.py", "docs/none.txt"  # the folder; one deleted; one not there
KINDS = {PICTURE: "img", CODE: ".dline", DOC: ".md", TABLE: ".sheet td", FAKED: ".file-offers", LONG: ".dline", GHOST: ".dline",
         GONE: ".problem"}                                                   # each kind, and how it is drawn
BODY, NAME, FOCUS = "#filepane .file-body", "#filepane .path", "document.querySelector('#filepane .file-body').focus()"
CHANGED = "docs/style.md"                                                    # a changed page
HEAD = f".diff-file[data-path='{CHANGED}'] .diff-head"                       # its head in the Diff tab
MARK = """(() => { const e = document.querySelectorAll('#filepane .dline')[2], r = e.getBoundingClientRect();
  getSelection().selectAllChildren(e); return getSelection().toString(); })()"""  # one line of the text marked
ITS_SCENES = ("tests.fakes.clis.described", "tests.fakes.clis.described_page")  # the made-up CLI; its folder's files


async def by_key(person, key: str, modifiers: int = 0) -> "tuple[object, int]":
    """The menu that a key opens, and which entry is lit; closed again."""
    await (await person.front()).key(key, modifiers); await settle(0.2)      # pressed
    found = await person.page.eval(MENU), await person.page.eval(LIT)        # as drawn
    if found[0]:                                                             # one opened
        await esc(person)                                                    # closed
    return found


async def each(person, seen: dict) -> None:
    """Every kind of file: the menu on it, on its name and by the two keys."""
    for path, mark in KINDS.items():                                         # one after the other
        await shown(person, path, mark)                                      # open and drawn
        menus = [await menu_on(person, BODY)]; await esc(person)             # on what is drawn
        menus.append(await menu_on(person, NAME)); await esc(person)         # on the name
        await move(person, 5, 5); await person.page.eval(FOCUS)              # the pointer elsewhere, the keys in the file
        keys = [await by_key(person, "ContextMenu"), await by_key(person, "F10", SHIFT)]  # each key
        seen[path] = {"same": all(menu == menus[0] for menu in [*menus, *(k[0] for k in keys)]), "menu": menus[0],
                      "lit": [k[1] for k in keys]}                           # one list, whoever opens it


async def chosen(person, app, entry: str) -> list:
    """An entry of the open file's menu: what would be opened or shown, the clipboard, the message line."""
    await person.page.eval("(window.__writes.length = 0, 1)")                # counted from here
    assert entry in (await menu_on(person, BODY) or []), entry               # offered
    await choose(person, entry); await settle(0.4)                           # answered, said
    return [await told(app, 0.5), await person.page.eval(WRITTEN), await person.page.eval(SAID)]


async def acts(person, app, seen: dict) -> None:
    """What the entries do, the text marked, the name with Ctrl, a file that is not there."""
    page = person.page                                                       # the page
    await shown(person, LONG, ".dline")                                      # its place is known to the fake file manager
    for entry in OPEN_MENU:                                                  # each of them
        if entry != "|":                                                     # but the rule
            seen[entry] = await chosen(person, app, entry)                   # once
    await (await person.front()).mouse(*await middle(page, NAME), modifiers=CTRL)  # on the name
    seen["ctrl"] = await told(app, 0.5)                                      # its place
    marked = await page.eval(MARK); line = "#filepane .dline:nth-of-type(3)"  # a line of it marked
    seen["marked"] = [marked, await menu_on(person, line)]                   # its menu
    await person.shot("pane-menu-01-marked"); await page.eval("(window.__writes.length = 0, 1)")
    await choose(person, "Copy"); await settle(0.3)                          # the text
    seen["copied"] = [await page.eval(WRITTEN), await page.eval(SAID)]       # what the clipboard holds
    await page.eval("getSelection().removeAllRanges()"); await shown(person, GONE, ".problem")  # none marked; one that is gone
    seen["gone"] = [await chosen(person, app, entry) for entry in OPEN_MENU[:2]]  # refused, in words
    await menu_on(person, BODY); await command(page, "open-file", {"path": CODE}); await settle(0.4)  # another file meanwhile
    seen["stale"] = await page.eval(MENU)                                    # closed


async def in_diff(person, seen: dict) -> None:
    """The head of a changed file in the Diff tab, by a right press and by a key; its line in Files."""
    page = person.page                                                       # the page
    await command(page, "close-file"); await command(page, "tab", {"tab": "diff"})  # the tab
    await until(page, f"!!document.querySelector({json.dumps(HEAD)})")       # drawn
    seen["head"] = [await menu_on(person, HEAD)]; await person.shot("pane-menu-02-head"); await esc(person)
    await page.eval(f"document.querySelector({json.dumps(HEAD)}).focus()")   # it has the keys
    seen["head"].append((await by_key(person, "ContextMenu"))[0])            # the same
    await unfold(person, "docs"); seen["row"] = await row_menu(person, CHANGED); await esc(person)  # in Files
    seen["folded"] = await page.eval(f"document.querySelector({json.dumps(HEAD)}).getAttribute('aria-expanded')")  # untouched


async def checks_of(person, app) -> dict:
    """Every step in one window."""
    seen: dict = {"menus": {}}                                               # what was found
    await unfolded(person, GUIDE)                                            # the guide selected, attached
    await until(person.page, DRAWN)                                          # its screen
    await clipboard_on(person); await person.page.eval(WRITES)               # each write kept
    await each(person, seen["menus"]); await acts(person, app, seen); await in_diff(person, seen)
    return seen                                                              # for the assertions


def test_an_open_file_has_the_menu_of_its_line(tmp_path, request):
    # Catches: a kind of file with no menu or another one than in Files, a key that opens none, an entry that acts on another
    # path, a second «Open», the marked text that cannot be copied, a refusal that is not said, a menu of the last file.
    seen = run_pair(tmp_path, request, SCENES, checks_of)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for path, one in seen["menus"].items():                                  # each kind
        page = OPEN_PAGE_MENU if path in (DOC, TABLE) else GHOST_MENU[2:] if path == GHOST else OPEN_MENU  # its entries
        assert one == {"same": True, "menu": page, "lit": [0, 0]}, path      # everywhere the same
    assert seen["Show in the file manager"] == [[f"REVEALED {HOME}{LONG}"], [], ""]
    assert seen["Open with the default program"] == [[f"OPENED {HOME}{LONG}"], [], ""]
    assert seen["Copy path"] == [[], [HOME + LONG], "path copied"]
    assert seen["Copy relative path"] == [[], [LONG], "relative path copied"]
    assert seen["ctrl"] == [f"REVEALED {HOME}{LONG}"]                        # as Ctrl+click on its line
    marked, menu = seen["marked"]                                            # a line of the text
    assert "a made-up line of a long file" in marked and menu == ["Copy", "|", *OPEN_MENU]  # first
    assert seen["copied"] == [[marked], "text copied"]                       # as it was marked
    assert [one[0] for one in seen["gone"]] == [[], []]                      # nothing opened, nothing shown
    assert [one[2] for one in seen["gone"]] == [f"not {verb}: {GONE}: No such file or directory" for verb in ("shown", "opened")]
    assert seen["stale"] is None                                             # it went with its file
    assert seen["head"] == [PAGE_MENU, PAGE_MENU] and seen["row"] == PAGE_MENU  # one list
    assert seen["folded"] != "true"                                          # a right press folds and unfolds nothing


def test_the_same_in_a_session_of_another_cli(tmp_path, request):
    # Catches: a menu made for Claude Code's sessions alone.
    async def body(person, app) -> "list | None":
        """Its session selected, a file of its folder open, a right press on it."""
        page = person.page                                                   # the page
        await unfolded(person, GUIDE); await command(page, "select", {"session": OTHERS})  # its row
        await until(page, "(window.__ade.state().panels.files || {}).root")  # its folder known
        await command(page, "open-file", {"path": GONE})                     # one that is not there will do
        await until(page, "!!document.querySelector('#filepane .problem')")  # said
        return await menu_on(person, BODY)                                   # its menu
    assert run_pair(tmp_path, request, (*SCENES, *ITS_SCENES), body) == OPEN_MENU  # the same entries
