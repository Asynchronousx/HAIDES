"""The pane as a screen reader is given it (the browser's own tree: `tests/e2e/reader_page.py`), in headless Chrome on
the fake app: the diff and a file with the scene `diff_many`, a formatted file with `file_pane`, the subagents with
`strip`, a card with `pane`, the start card with `whole`, a shell with `shell` and `shell_ends`, the notice with
`notice_stack`.

- The diff: each group of its index named, each file a group with a head that says its counts in words and whether it
  is unfolded; the filter's field by a name, not by its sign.
- A file: the region says which one; the number Tab reaches says what a press does, then its line's own text, and the
  first line of a range that it waits for its second. A formatted file has no number: Tab stops at the whole of it.
- Subagents: a mark in a word, the shown one told apart, how many more, and the box that lists them by its name.
- A card: its title is what a press opens, where it opens anything, described by its lines.
- A shell that ended says so and what ↵ does; a notice is a button that says whom it names and why.
No session is started and no screen reader runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pane_read.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # a chord's modifier
from tests.e2e.notice_page import attach                                     # a row in the pane, its terminal drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.reader_page import heard, pointed                             # the page as a reader is given it
from tests.e2e.settings_page import click                                    # a real press
from tests.e2e.shell_page import attached                                    # a session whose shell can run
from tests.e2e.shell_tab_page import IN_TAB_SHELL, SHELL_TAB, TAB_RUNNING, TAB_WORDS, click as shell_click  # the tab
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_window import click_row, until                           # a row; a page condition
from tests.fakes.scenes.file_pane import DOC, LONG                           # two Markdown files
from tests.fakes.scenes.notice_stack import CALM                             # the row attached first
from tests.fakes.scenes.strip import MANY                                    # the row with 207 subagents

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the row of the guide, with a diff
INDEX, HEAD = "#diff-tab .diff-index", "#diff-tab .diff-head"                # the diff's index; a file's head
GROUP = "#diff-tab .diff-file"                                               # a file's group
STOP = "#filepane .gutter[tabindex='0']"                                     # the number Tab reaches
BLOCK = "#filepane .md-block"                                                # a formatted file's block of code
OWNED = f"""[...document.querySelectorAll('{GROUP}')].every((g) => {{ const own = g.getAttribute('aria-owns').split(' ')
  .map((id) => document.getElementById(id)); return own.length === 2 && own.every((e) => e && g.contains(e)); }})"""
TREE = "document.querySelectorAll('#files .tree-line').length > 0"           # the session's facts are drawn
ENTRIES, MORE = "#strip .entry", "#strip .more"                              # the strip's; «… n more»
ELSEWHERE = "sid:00000000-0000-4000-8000-0000000000b1"                       # a session open in another terminal
CARD, TITLE = "#session-tab .pane-card", "#session-tab .pane-card-title"     # the pane's card; its title


async def diff_and_file(person, _app) -> dict:
    """The Diff tab, a head folded, a file, the number Tab reaches, a range begun."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person, GUIDE); await until(page, TREE)                   # the manager, the guide's session
    await command(page, "tab", {"tab": "diff"})                              # its diff
    await until(page, f"!!document.querySelector('{HEAD}')"); await settle(0.6)  # drawn
    seen["index"], seen["entries"] = await heard(page, INDEX), await heard(page, f"{INDEX} [role=button]")  # its files
    seen["heads"], seen["groups"] = await heard(page, HEAD), await heard(page, GROUP)  # each file
    seen["owned"] = await page.eval(OWNED)                                   # its control and its lines, in the group
    await click(person, HEAD); await settle()                                # the other way
    seen["folded"] = (await heard(page, HEAD))[0]                            # said
    seen["filter"] = await heard(page, "#diff-tab input")                    # the field
    await command(page, "tab", {"tab": "session"})                           # the session again
    await command(page, "open-file", {"path": "guide/pages.py"})             # a file beside it
    await until(page, f"!!document.querySelector(\"{STOP}\")"); await settle(0.6)  # its lines
    seen["file"], seen["stop"] = (await heard(page, "#filepane"))[0], (await heard(page, STOP))[0]  # which; its number
    await page.eval(f"(document.querySelector(\"{STOP}\").focus(), 1)")      # reached
    await page.key("Enter", 8); await settle()                               # Shift+↵: a range begins
    seen["range"] = (await heard(page, STOP))[0]                             # it waits for its second line
    return seen


def test_a_diff_and_a_file_as_a_reader_is_given_them(tmp_path, request):
    """Catches: counts read as signs; a head that does not say it is folded, or a control lost inside it; a field
    named `/`; a number that says nothing before it is reached, or not that a range began on it."""
    seen = run_pair(tmp_path, request, ("diff_many",), diff_and_file)        # one page for all
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert (seen["index"][0]["role"], seen["index"][0]["name"]) == ("group", "Changed files")  # what the index is of
    said = [e["name"] for e in seen["entries"]]                              # each file of the index
    assert "guide/old_menu.py, deleted, 41 lines removed" in said and "guide/long.py, 450 lines added" in said  # words
    assert [h["name"] for h in seen["heads"]] == said[:len(seen["heads"])]   # one word for one file
    assert all(h["role"] == "button" and "expanded" in h for h in seen["heads"]) and seen["owned"] is True  # each
    assert seen["heads"][0]["expanded"] is not seen["folded"]["expanded"]    # a press, told
    assert [f["name"] for f in seen["filter"]] == ["Filter the files by path"]  # a name, no sign
    assert seen["file"]["name"] == "File guide/pages.py"                     # which one
    assert seen["stop"]["name"].startswith("Put line 1 in the session's input") and seen["stop"]["more"]  # and its text
    assert seen["range"]["pressed"] is True and "pressed" not in seen["stop"]  # waiting for the other line


async def subagents(person, _app) -> dict:
    """The strip, its list opened and closed, one subagent shown."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person); await click_row(person, MANY)                    # the manager, the row with many
    await until(page, f"document.querySelectorAll('{ENTRIES}').length > 2"); await settle(0.8)  # drawn
    seen["strip"] = (await heard(page, "#strip [role=group]"))[0]            # whose they are
    seen["entries"], seen["more"] = await heard(page, f"{ENTRIES}:not([hidden])"), await heard(page, MORE)  # the drawn
    await click(person, MORE); await settle()                                # the list
    seen["more"] += await heard(page, MORE)                                  # open, and said so
    seen["list"] = (await heard(page, "#strip .strip-list, #strip .strip-row"))[:3]  # the box, its first rows
    await person.key("Escape"); await settle()                               # closed
    await click(person, f"{ENTRIES}:nth-child(2)"); await settle(0.8)        # one shown
    seen["shown"] = [e["name"] for e in await heard(page, f"{ENTRIES}[aria-current]")]  # told apart
    seen["view"] = (await heard(page, "#session-tab .agent-view"))[0]        # what stands in the pane
    seen["items"] = await heard(page, "#session-tab .agent-view .items")     # what scrolls in it: a stop of Tab then
    return seen


def test_the_subagents_as_a_reader_is_given_them(tmp_path, request):
    """Catches: `◐` and `✓` read as signs or not at all; the shown one told by a ground alone; a box with no name."""
    seen = run_pair(tmp_path, request, ("strip",), subagents)                # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    shown = "general-purpose: made-up subtask 50"                            # the one pressed
    assert seen["strip"] == {"role": "group", "name": "Subagents"}           # whose they are
    assert [e["name"] for e in seen["entries"]] == [
        "main", f"{shown}, running", "general-purpose: made-up subtask 120, running"]  # its mark in a word
    assert [(m["name"], m["expanded"]) for m in seen["more"]] == [
        ("205 more subagents", False), ("205 more subagents", True)]         # how many, and that they are open
    assert [(one["role"], one["name"]) for one in seen["list"]] == [
        ("dialog", "More subagents"), ("button", "general-purpose: made-up subtask 200, running"),
        ("button", "general-purpose: made-up subtask 0, ended")]             # what the box holds
    assert seen["shown"] == [f"{shown}, running"] and seen["view"]["name"] == shown  # which one, in both places
    assert seen["items"] == [{"role": "document", "name": "Transcript"}]     # what it wrote


async def formatted(person, _app) -> dict:
    """A Markdown file shown formatted: what scrolls sideways in one; what Shift+Tab reaches in a long one."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person, GUIDE); await until(page, TREE)                   # the manager, the guide's session
    await command(page, "open-file", {"path": DOC})                          # one with a block of code and a table
    await until(page, f"!!document.querySelector('{BLOCK}')"); await settle(0.4)  # drawn
    seen["parts"] = await heard(page, f"{BLOCK}, #filepane .md-table")       # each as wide as the file made it
    await command(page, "open-file", {"path": LONG}); await until(page, f"!document.querySelector('{BLOCK}')")
    await settle(0.8); await to_list(page)                                   # one that scrolls; the keys in the list
    for _ in range(4):                                                       # past the window's own end
        await page.key("Tab", SHIFT); await settle(0.15)                     # the stop before
        if await page.eval("document.activeElement.matches('.file-body')"): break  # the file
    seen["stop"] = await heard(page, ":focus")                               # what has the keys
    return seen


def test_a_formatted_file_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a stop of Tab with no name, which the browser makes of whatever scrolls and holds no other stop."""
    seen = run_pair(tmp_path, request, ("whole", "file_pane"), formatted)    # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert {(one["role"], one["name"]) for one in seen["parts"]} == {("group", "Code"), ("group", "Table")}  # each
    assert seen["stop"] == [{"role": "document", "name": "Contents, formatted", "focused": True}]  # the region's file


async def cards(person, _app) -> dict:
    """A sleeping session's card, and one of a session open in another terminal."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person)                                                   # the manager
    for name, key in (("asleep", "0000000b"), ("elsewhere", ELSEWHERE)):     # one a press wakes; one it cannot
        await command(page, "select", {"session": key})                      # in front, opened by nothing
        await until(page, f"!!document.querySelector('{CARD}:not([hidden])')"); await settle(0.8)  # drawn
        seen[name] = [(await heard(page, CARD))[0], (await heard(page, TITLE))[0]]  # what it is; what a press opens
    return seen


def test_a_card_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a card that a press opens and nothing says so; one that opens nothing and says it is a button."""
    seen = run_pair(tmp_path, request, ("pane",), cards)                     # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    asleep, title = seen["asleep"]                                           # a press wakes it
    assert (asleep["role"], asleep["name"], title["role"], title["name"]) == ("group", "Asleep", "button", "Asleep")
    assert title["more"].startswith("enter or a click wakes it.")            # what the press does, in words
    elsewhere, title = seen["elsewhere"]                                     # nothing to open
    assert (elsewhere["name"], title["role"]) == ("Open in another terminal", "generic")  # and no button


async def start(person, _app) -> dict:
    """The card with no session: its lines."""
    await unfolded(person); await until(person.page, "document.querySelectorAll('.start-act').length > 1")  # drawn
    await until(person.page, "!!document.querySelector('.start-act-name')")  # and what a new one begins with
    return {"card": (await heard(person.page, CARD))[0], "acts": await heard(person.page, ".start-act")}  # each one


def test_the_start_card_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a line of the start card that no reader can press, or its key read as a sign."""
    seen = run_pair(tmp_path, request, ("whole",), start)                    # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert (seen["card"]["role"], seen["card"]["name"]) == ("group", "No session selected")  # what it is
    assert [(a["role"], a["name"], a["more"]) for a in seen["acts"]] == [    # the folder, the CLI; no dot read
        ("button", "New session, ~/shop, Claude Code", "n"), ("button", "Settings", ",")]         # each act, then its key


async def shell(person, _app) -> dict:
    """The Shell tab whose shell ended by itself."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await attached(person, "00000002")                                       # a session in front
    await shell_click(person, SHELL_TAB)                                     # its Shell tab, its shell started
    await until(page, f"{TAB_RUNNING} && {IN_TAB_SHELL}", 15)                # drawn, the keys in it
    await person.type("abcd")                                                # four bytes: the stand-in ends
    await until(page, f"!{TAB_RUNNING} && {TAB_WORDS}", 10); await settle()  # said in the tab
    seen["ended"] = await heard(page, "#shell-tab .tab-words")               # what it says, what a press does
    return seen


def test_a_shell_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a shell that ended with the keys on words no reader is given."""
    seen = run_pair(tmp_path, request, ("shell", "shell_ends"), shell)       # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert seen["ended"] == [{"role": "button", "focused": True,             # the keys are on it
        "name": "shell: made-up-shell ended (exit code 0). no shell here: enter or a click starts one"}]


async def notice(person, _app) -> dict:
    """The line at the top of the window, for a session that starts to need the person."""
    page = person.page                                                       # page 1
    await unfolded(person); await attach(page, CALM)                         # another session in front
    await command(page, "restart", {"session": "00000062"})                  # moves on to needs approval
    await until(page, "document.querySelectorAll('#notice .notice-line').length > 0")  # drawn
    return {"line": (await heard(page, "#notice .notice-line"))[0]}          # whom it names, and why


def test_a_notice_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a line that opens a session at a press and does not say it is a button, or a name with no reason."""
    seen = run_pair(tmp_path, request, ("notice_stack",), notice)            # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert seen["line"] == {"role": "button", "name": "made-up first, needs you"}  # whom, and why
