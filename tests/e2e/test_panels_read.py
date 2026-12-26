"""The panels as a screen reader is given them (the browser's own tree: `tests/e2e/reader_page.py`), in headless Chrome
on the fake app: New session, Settings, Help and About with the scene `whole`; the history with `hidden`; what New
session offers to go on with, with `resume`; the folder's field with `field`.

- An open panel is a dialog named by its title; its parts have headings, its lists say what they hold.
- New session: a value is a button that says its word and what it has, and whether its list is open; its boxes are one
  choice; the prompt says where and with whom the session will start, and so does the start; a refusal is said with it.
- Settings: a row's values are one choice, the chosen one told apart; a push writes nothing again.
- The history's rows hold controls: a grid; the keys' one is named, and a pending press is said with it.
- The folder's field names the folder of its list that the arrows reach, and says why a folder is none.
No session is started and no screen reader runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panels_read.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import holds, press_line                     # New session, as it is drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.reader_page import WRITES, WRITTEN, heard, pointed            # the page as a reader is given it
from tests.e2e.resume_page import said, to_line                              # its last line
from tests.e2e.settings_page import click, into_view, unfold                 # a real press; a fold opened
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PANEL, PROMPT, OTHER = "#panel", ".first-prompt", ".other-folder"            # the panel; New session's two fields
FOLDERS, FOLDER = "#panel .folder-names", "#panel .folder-name"              # the known folders; its rows
FOLD, CHOICES = "#panel .choice-fold", "#panel [role=radiogroup]"            # New session's values; every row of boxes
CHOSEN = "#panel [role=radio].chosen"                                        # what is drawn as chosen
BAR = "window.__ade.state().view.branch_shown"                               # a fact of the view, as pushed
WHY = f"document.getElementById(document.querySelector('{PROMPT}').getAttribute('aria-errormessage')).textContent"


async def begin(person, page, seen: dict) -> None:
    """New session: its values, the folder's list and a folder reached, the model's list, the prompt, the start."""
    await to_list(page); await person.key("n")                               # the panel
    await until(page, f"document.activeElement === document.querySelector('{PROMPT}')"); await settle(0.5)  # typed in
    seen["new"] = [(await heard(page, PANEL))[0], (await heard(page, PROMPT))[0], (await heard(page, ".act.start"))[0]]
    seen["own"] = await heard(page, FOLD)                                    # all closed
    await press_line(person, "in"); await holds(page, "p.open === 'in'"); await settle()
    seen["list"] = [(await heard(page, OTHER))[0], (await heard(page, FOLDERS))[0], await heard(page, FOLDER)]
    seen["reached"] = [await pointed(page, OTHER)]                           # none yet
    await person.key("ArrowDown"); await person.key("ArrowDown"); await settle()
    seen["reached"].append(await pointed(page, OTHER))                       # the second one
    await person.key("Enter"); await holds(page, "p.open === null"); await settle()  # taken
    seen["taken"] = [(await heard(page, FOLD))[0], (await heard(page, PROMPT))[0]]
    await press_line(person, "model"); await settle()                        # its boxes
    seen["model"] = [await heard(page, f"{FOLD}[data-row=model]"), await heard(page, CHOICES), await heard(page, CHOSEN)]
    await person.key("Escape"); await person.key("Escape"); await settle()   # the list, the panel


async def settings(person, page, seen: dict) -> None:
    """Settings: its rows, one value pressed, the lists, a push that changes none of it."""
    await to_list(page); await person.key(","); await until(page, f"!!document.querySelector('{CHOICES}')")  # the panel
    await unfold(person, "Theme", "Font", "More"); await settle(0.5)         # every row drawn
    seen["settings"] = [(await heard(page, PANEL))[0], [h["name"] for h in await heard(page, "#panel [role=heading]")]]
    seen["rows"] = [r["name"] for r in await heard(page, CHOICES)]           # each row of values
    seen["values"] = [r["name"] for r in await heard(page, CHOSEN) if r["checked"]]  # what each has chosen
    seen["steps"] = await heard(page, "#panel .settings-step")               # each with the value it changes
    await click(person, "#panel [aria-label=Sound] [role=radio]", "off"); await settle()  # another value
    seen["sound"] = await heard(page, "#panel [aria-label=Sound] [role=radio]")  # told apart
    await page.eval(WRITES); shown = await page.eval(BAR)                    # from here every write is kept
    await command(page, "toggle-branch"); await until(page, f"{BAR} !== {json.dumps(shown)}"); await settle()  # a push
    seen["pushed"] = [w for w in await page.eval(WRITTEN) if "settings" in w[1]]  # what was written again
    more = ".settings-box-more .settings-import"                             # the Accounts part ends on a line drawn alike
    await into_view(page, more); await click(person, more); await settle()   # what it takes
    seen["import"] = [(await heard(page, one))[0] for one in (more, "#panel .settings-imports input")]
    await person.key("Escape"); await settle()                               # closed


async def help_and_about(person, page, seen: dict) -> None:
    """Help: what it is, its heads, a key's sign. About: its link."""
    await to_list(page); await person.key("?")                               # the panel
    await until(page, "document.querySelectorAll('.help-commands .help-row').length > 0"); await settle()  # every row
    seen["help"] = [(await heard(page, PANEL))[0], (await heard(page, "#panel > div"))[0],
                    [h["name"] for h in await heard(page, "#panel [role=heading]")]]  # its parts
    seen["signs"] = [i["name"] for i in await heard(page, ".help-keys [role=img]")]  # the keys drawn as signs
    seen["dots"] = [d["role"] for d in await heard(page, ".help-legend .dot")]  # what the words beside them say
    await click(person, ".help-about"); await until(page, "!!document.querySelector('.about-notice')")  # About
    seen["about"] = [(await heard(page, PANEL))[0], await heard(page, ".about-link")]  # its link
    await person.key("Escape"); await settle()                               # closed


async def whole(person, _app) -> dict:
    """The four panels of the scene `whole`."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person, "0000000d"); await settle(0.6)                    # the manager, a session with files
    await begin(person, page, seen); await settings(person, page, seen); await help_and_about(person, page, seen)
    return seen


def test_the_panels_as_a_reader_is_given_them(tmp_path, request):
    """Catches: a panel with no name; a value of New session that hides what it has or that it opens; a folder reached
    and not said, or a wrong one; a value chosen that only an inverse ground tells; a list drawn, and so read, again at
    every push; a key read as a sign."""
    seen = run_pair(tmp_path, request, ("whole",), whole)                    # one page for all
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    panel, prompt, start = seen["new"]                                       # as it opens
    assert panel == {"role": "dialog", "name": "New session"}                # named
    where = "starts in ~/guide, with Claude Code"
    assert (prompt["name"], prompt["more"]) == ("First prompt", where) and (start["name"], start["more"]) == ("start", where)
    own = [(v["role"], v["name"], v["expanded"]) for v in seen["own"] if v["role"]]  # one that is not there: left out
    assert own == [("button", name, False) for name in ("in, ~/guide", "with, Claude Code", "model, Auto")], own
    field, box, rows = seen["list"]                                          # the open list of `in`
    assert (field["role"], field["name"], box["role"], box["name"]) == ("combobox", "Folder", "listbox", "Folders")
    assert (rows[0]["name"], rows[0]["place"]) == ("~/guide", "1 of 4"), rows  # the chosen one first
    assert seen["reached"] == [None, rows[1]["name"]], seen["reached"]       # named as the arrows reach it
    value, after = seen["taken"]
    assert value["name"] == f"in, {rows[1]['name']}" and after["more"] == f"starts in {rows[1]['name']}, with Claude Code"
    (fold,), rows, chosen = seen["model"]
    assert fold["expanded"] is True                                          # told
    given = [[one["name"] for one in some if one["role"]] for some in (rows, chosen)]  # a closed list's: left out
    assert given == [["Model", "Effort"], ["auto", "auto"]], given
    assert seen["settings"] == [{"role": "dialog", "name": "Settings"}, ["Look", "Alerts", "Session list",
                                                                                 "Remote typing and control", "Accounts"]]  # and its parts
    assert dict(zip(seen["rows"], seen["values"], strict=True)) == {         # each row, what it has
        "Theme": "Haides Ink and teal flame", "Style": "retro", "Font": "Hack Nerd Font Mono",
        "Notifications": "all", "Sound": "on", "Open on": "start screen", "Sessions": "logo", "Who leads the others": "nobody", "Corners": "square", "Quick commands": "always",
        "Edge peek": "on"}
    assert [(s["name"], s["more"]) for s in seen["steps"]] == [
        ("Smaller text", "13 px"), ("Larger text", "13 px"), ("Zoom out", "100 %"), ("Zoom in", "100 %")]  # of what
    assert [(s["name"], s["checked"]) for s in seen["sound"]] == [("on", False), ("off", True)]  # the other one now
    assert seen["pushed"] == []                                              # nothing changed, nothing written
    assert (seen["import"][0]["name"], seen["import"][0]["expanded"]) == ("Import a palette…", True)  # opened
    assert seen["import"][1]["name"] == "The file's absolute path"           # its field
    assert [h["name"] for h in seen["help"][:2]] == ["Help", "Help"] and seen["help"][0]["role"] == "dialog"
    assert seen["help"][2] == ["Keys", "Moving", "Sessions", "Beside a session", "The window", "The dot", "Limits", "Commands"]      # its parts
    assert seen["signs"] == ["up", "down", "enter", "left", "right", "alt+up", "alt+down"]  # in words
    assert set(seen["dots"]) == {None}                                       # a dot is nothing to read
    assert seen["about"][0] == {"role": "dialog", "name": "About"} and seen["about"][1][0]["role"] == "link"


async def past(person, _app) -> dict:
    """The history: its grid, after ↓, a first press on a row's trash."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person); await to_list(page); await person.key("h")       # the panel
    await until(page, "document.querySelectorAll('.history-row').length > 0"); await settle()  # its rows
    grid = "#panel .history-list"                                            # what holds the keys
    seen["grid"] = [(await heard(page, grid))[0], (await heard(page, "#panel .history-row"))[0]]  # what each is
    seen["lit"] = [await pointed(page, grid)]                                # the first row
    await person.key("ArrowDown"); await settle()                            # onto the next
    seen["lit"].append(await pointed(page, grid))                            # and named
    await click(person, "#panel .history-row.chosen .history-trash"); await settle()  # pressed once
    seen["armed"] = (await heard(page, "#panel .history-row.chosen"))[0]     # what a second press does
    await person.key("Escape"); await settle()                               # let go
    return seen


def test_the_history_as_a_reader_is_given_it(tmp_path, request):
    """Catches: rows with controls inside a list of choices; a row reached and not said; a pending press that only the
    eye sees."""
    seen = run_pair(tmp_path, request, ("hidden",), past)                    # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    grid, row = seen["grid"]                                                 # the list, its first row
    assert (grid["role"], grid["name"], row["role"], row["selected"]) == ("grid", "Hidden sessions", "row", True)
    assert grid["more"] == "enter restore, esc close, forget, pressed twice, removes it for good"  # its foot, in words
    first, second = seen["lit"]                                              # before and after ↓
    assert first == row["name"] and second == "made-up hidden 00000001, hidden 1 hour ago, folder garden"  # followed
    assert (seen["armed"]["name"], seen["armed"]["more"]) == (second, "again to forget, esc cancel")  # and what is pending


async def fields(person, _app) -> dict:
    """The folder's field: a folder of the home reached, one that is none; then a start refused."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person); await to_list(page); await person.key("n")       # New session
    await holds(page, "p.focus === 'new-first-prompt'"); await press_line(person, "in"); await settle(0.5)
    await person.type("~/"); await holds(page, "p.dim !== ''"); await settle(0.5)  # the home's own
    await person.key("Tab"); await settle(0.5)                               # onto the first
    seen["field"], seen["on"] = (await heard(page, OTHER))[0], await pointed(page, OTHER)  # open; the one lit
    await person.key("Escape"); await settle(0.3); await press_line(person, "in"); await settle(0.3)
    await page.eval(f"(document.querySelector('{OTHER}').select(), 1)")
    await person.type("/nowhere/at/all"); await settle(0.8)                  # no such folder
    seen["refused"] = (await heard(page, OTHER))[0]                          # said with the field
    await person.key("Escape"); await settle(0.3)
    await page.eval("(import('./js/panel_new.js').then((m) => m.begin({folder: '/nowhere/at/all', source: null})), 1)")
    await holds(page, "p.folder === '/nowhere/at/all'"); await settle(0.5)   # as a row's menu hands one in
    await page.eval(f"(document.querySelector('{PROMPT}').focus(), 1)"); await person.key("Enter"); await settle(0.8)
    seen["start"] = (await heard(page, PROMPT))[0]                           # refused
    seen["why"] = await page.eval(WHY)                                       # in words
    return seen


def test_the_folders_field_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a list of folders that no field names; a refusal that stands apart from what it refuses."""
    seen = run_pair(tmp_path, request, ("table7", "field"), fields)          # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    field, refused, start = seen["field"], seen["refused"], seen["start"]    # open; refused; the start refused
    assert (field["role"], field["name"], field["expanded"], seen["on"]) == ("combobox", "Folder", True, "code")
    assert refused["more"] == "/nowhere/at/: no such folder"                 # the line under it
    assert start["invalid"] is True and "/nowhere/at/all" in seen["why"]     # the prompt's, and why


async def tail(person, _app) -> dict:
    """What New session's line «or resume one» holds: it, opened; the past conversations, after ↓."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person); await to_list(page); await person.key("n")       # New session
    await said(page, "5 here"); await to_line(person)                        # offered; its line, by Tab
    seen["line"] = [(await heard(page, ".resume-line"))[0]]
    await person.key("Enter"); await settle(); seen["line"].append((await heard(page, ".resume-line"))[0])  # opened
    seen["list"], seen["rows"] = (await heard(page, ".resume-list"))[0], await heard(page, ".resume-list .history-row")
    seen["lit"] = [await pointed(page, ".resume-list")]                      # none yet
    await person.key("ArrowDown"); await settle()                            # onto the first
    seen["lit"].append(await pointed(page, ".resume-list"))                  # and named
    return seen


def test_what_new_session_offers_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a list with the keys and no name, or a conversation reached and not said."""
    seen = run_pair(tmp_path, request, ("resume",), tail)                    # one page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    first = {"role": "option", "name": "4a90d3e7, 2 hours ago, folder garden", "place": "1 of 5",  # its id, when, where
             "more": "made-up newest question about pruning the apple trees before the frost"}  # how it began
    assert [(one["role"], one["name"], one["expanded"]) for one in seen["line"]] == [
        ("button", "or resume one, 5 here", False), ("button", "or resume one, 5 here", True)], seen["line"]
    assert (seen["list"]["role"], seen["list"]["name"]) == ("listbox", "Resume a conversation")  # what it is
    assert seen["rows"][0] == first and seen["rows"][3]["name"] == (
        "made-up compost notes, hidden, 10 hours ago, folder garden")        # its name when it has one, and «hidden»
    assert seen["lit"] == [None, first["name"]]                              # none until an arrow
