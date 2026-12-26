"""The left bar's other sections as a screen reader is given them (the browser's own tree: `tests/e2e/reader_page.py`),
and the pages a session published, on the line over it, in headless Chrome on the fake app with the scenes `whole` and `worktrees` (the list of worktrees).

- Files is a tree: a folder says whether it is open, a file its mark in a word and whether the file pane shows it, each
  its level. The branch says its name and how far it is ahead; its icon opens a list and says when others exist.
- The published pages are a button with a menu, named with their number, which says whether it is open; each page an
  entry that says where it opens, with no address.
- A section's label folds it and says so.
- The list of worktrees is a list of choices: each folder with its branch and its word, the keys' one named, and a push
  that Files draws again writes nothing in it.
No session is started and no screen reader runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_bar_read.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.pages_menu import LINE, MENU, WORD, open_pages, pages_drawn   # the pages over the session
from tests.e2e.reader_page import WRITES, WRITTEN, heard, pointed            # the page as a reader is given it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE, OTHER = "0000000d", "00000002"                                        # each scene's row with a checkout
TREE, LINES = "#files .tree .list-body", "#files .tree-line"                 # Files' tree; its lines
FOLDER = "#files .tree-line:nth-child(3)"                                    # the third line: the folder of the guide
HEADS = "#sessions .label-sessions, #files .label-files"                     # what folds each section
BRANCH = "#files .branch-icon, #files .branch > [role=button]:not(svg)"      # the branch's icon, and its name
LIST, CHOICES = "#files .wt-list", "#files .wt-list [role=option]"           # the worktrees' list; its choices
SHOWN = "window.__ade.state().view.file"                                     # the file pane's file, as pushed


async def click(page, selector: str) -> None:
    """A press on the first element of `selector`, as the browser makes one for a reader too."""
    press = "e.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}))"  # an SVG has no `click()`
    await page.eval(f"((e) => {{ {press}; return 1; }})(document.querySelector({json.dumps(selector)}))")
    await settle()                                                           # and what it draws


async def sections(person, _app) -> dict:
    """Files and the pages as drawn, their menu open, a file open, a folder and both sections folded."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person, GUIDE)                                            # the manager, a session with files
    await pages_drawn(page, 7); await settle(0.6)                            # all drawn
    seen["tree"], seen["lines"] = await heard(page, TREE), await heard(page, LINES)  # what it is; each line
    seen["branch"], seen["word"] = await heard(page, BRANCH), await heard(page, WORD)  # the head; the pages' word
    await open_pages(person)                                                 # its menu
    seen["open"] = await heard(page, WORD)                                   # and said so
    seen["menu"], seen["pages"] = await heard(page, MENU), await heard(page, LINE)  # what holds them; each one
    await person.key("Escape"); await settle()                               # closed
    await click(page, FOLDER)                                                # unfolded
    await until(page, f"document.querySelectorAll('{LINES}').length > 5"); await settle()  # listed
    seen["folder"] = (await heard(page, LINES))[2:5]                         # itself, and what it holds
    await command(page, "open-file", {"path": "guide/build.py"}); await settle(0.6)  # in the file pane
    seen["shown"] = [line["name"] for line in await heard(page, LINES) if line.get("selected")]  # told apart
    seen["heads"] = [await heard(page, HEADS)]                               # both sections open
    for label in HEADS.split(", "):                                          # each label pressed
        await click(page, label)                                             # its section folded
    seen["heads"].append(await heard(page, HEADS))                           # and said so
    return seen


def test_files_and_the_pages_as_a_reader_is_given_them(tmp_path, request):
    """Catches: a tree whose lines say no level, no state and a mark in one letter; a branch's arrow and number read as
    signs; an icon with no name; pages whose button says no number or no menu; an address read out; a fold that only the eye sees."""
    seen = run_pair(tmp_path, request, ("whole",), sections)                 # one page for all
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert seen["tree"] == [{"role": "tree", "name": "Files"}]               # one, named
    folded = {"role": "treeitem", "level": 1, "expanded": False}             # a folder's line, folded
    names = ("assets", "docs", "guide", "tests")                             # its folders, the file after them
    assert seen["lines"] == [{**folded, "name": f"{name}, modified"} for name in names] + [
        {"role": "treeitem", "name": "README.md, modified", "level": 1}]     # a file has nothing to unfold
    folder, *inside = seen["folder"]                                         # unfolded
    assert folder["expanded"] is True and {line["level"] for line in inside} == {2}  # and what it holds, one deeper
    assert seen["shown"] == ["build.py, modified"]                           # the file of the pane
    assert [b["name"] for b in seen["branch"]] == ["Worktrees, and folders this session worked in: the list",
                                                   "branch refactor/made-up-api, 2 ahead"]  # no arrow, no number alone
    assert [(p["role"], p["name"]) for p in seen["pages"]] == [
        ("menuitem", f"made-up page {n}, opens in your browser") for n in range(1, 8)]  # each, and where to
    assert [(h["role"], h["name"]) for h in seen["menu"]] == [("menu", "Artifacts")]  # named
    assert [(w["role"], w["name"], w.get("expanded")) for w in seen["word"] + seen["open"]] == [
        ("button", "Artifacts, 7", False), ("button", "Artifacts, 7", True)]  # shut, then open
    assert [[(h["name"], h["expanded"]) for h in heads] for heads in seen["heads"]] == [
        [("Sessions", True), ("Files", True)], [("Sessions", False), ("Files", False)]]  # as the eye sees them


async def worktrees(person, _app) -> dict:
    """The list of worktrees as it opens, after ↓, and what a push with no change writes in it."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person, OTHER)                                            # a session of the repository
    await until(page, "document.querySelectorAll('#files .tree-line').length > 0"); await settle(0.6)  # all drawn
    seen["icon"] = (await heard(page, BRANCH))[0]                            # what opens it
    await click(page, "#files .branch-icon")                                 # the list
    await until(page, f"document.querySelectorAll('{CHOICES}').length > 2"); await settle()  # read and drawn
    seen["list"], seen["choices"] = (await heard(page, LIST))[0], await heard(page, CHOICES)  # what it is; each one
    seen["lit"] = [await pointed(page, LIST)]                                # the one its keys are on
    await person.key("ArrowDown"); await settle()                            # onto the next
    seen["lit"].append(await pointed(page, LIST))                            # and named
    await page.eval(WRITES)                                                  # from here every write is kept
    for path in ("README.md", "src/app.py"):                                 # two pushes that Files draws, the list not
        await command(page, "open-file", {"path": path})                     # another file in the file pane
        await until(page, f"{SHOWN} === {path!r}"); await settle()           # drawn
    seen["pushed"] = [w for w in await page.eval(WRITTEN) if w[1].startswith("wt-")]  # what was written again in it
    seen["still"] = await pointed(page, LIST)                                # where the keys were
    return seen


def test_the_list_of_worktrees_as_a_reader_is_given_it(tmp_path, request):
    """Catches: rows that say they are buttons; a choice that only an inverse line tells; a list drawn, and so read,
    again at every push."""
    seen = run_pair(tmp_path, request, ("worktrees",), worktrees)            # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert (seen["icon"]["role"], seen["icon"]["more"]) == ("button", "others exist")  # its dot, in words
    assert (seen["list"]["role"], seen["list"]["name"]) == ("listbox", "Worktrees and folders")  # choices
    names = ["~/project-1, main, this session's", "~/project-1-side, fix/side",
             "~/project-1/.claude/worktrees/agent-1, 3333333"]               # the folder, its branch, its word
    assert [(c["name"], c["place"], c.get("selected", False)) for c in seen["choices"]] == [
        (name, f"{n} of 3", n == 1) for n, name in enumerate(names, 1)]      # each its place; the first is lit
    assert seen["lit"] == names[:2] and seen["still"] == names[1]            # followed, and kept
    assert seen["pushed"] == []                                              # nothing changed, nothing written
