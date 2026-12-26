"""A file with two views and the three ways from one to the other, on the fake app with the scenes `whole` and
`file_pane` in headless Chrome at 1440×900: one act, whatever asks for it. No session is started, no file is written.

- A right press on the open file, on its head too: one entry, the view not shown; none on a file with one view.
- A right press on a row of Files: one entry more after «Open»; it opens that file in the other view.
- Ctrl+Shift+V: only while the open file has the keys (a press in it, Shift+Tab in the list); in the session, in the
  list and in a field it is left alone, so that a paste goes on being one. The keys stay in the file over a switch, on
  the page or on a number, and the keys that scroll go on scrolling it. The key line and Help name it.
- A file that cannot be formatted stays text, under a line that says why; its switch is fainter and changes nothing.
- What a reader is given of each view, and of the switch.
- The same from a session of another coding CLI: the made-up one, its own program in a real terminal
  (`tests/fakes/clis/described.py`), whose paste stays one too.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_two_views.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # Shift+Tab
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.files_menu_page import (FILE_MENU, MENU, OPEN_MENU, OPEN_PAGE_MENU, PAGE_MENU, esc,  # the rows' menu
                                       unfold)                               # and an open file's
from tests.e2e.files_menu_page import press as row_menu                      # a right press on a row
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a page's command; a pause
from tests.e2e.test_edit_mode import SENT, TAKE, to_list                     # each command sent; the keys in the list
from tests.e2e.test_markdown_pane import drawn, opened                       # a file open, its answer drawn
from tests.e2e.test_menu_clicks import click_entry                           # a press on the key line
from tests.e2e.test_reader_cli import OPEN, TITLE                            # its program rests; what opens it
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.two_views_page import (BODY, CHORDS, GUIDE, HERE, LINE, NOTE, SCENES, SETTINGS, SWITCH, by_menu, chord,
                                      menu_on, press, said)                  # the three ways, and what is seen
from tests.fakes.clis.described import KEY as OTHERS                         # the session of another CLI
from tests.fakes.clis.described_page import PAGE                             # a file of its folder
from tests.fakes.scenes.file_pane import CODE, DOC, HUGE, PASTED             # the files

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PANE, HEAD = "#filepane .file-body", "#filepane .path"                       # its two parts
FILE = "window.__ade.state().view.file"                                      # the open file
CHOSEN = f"{SETTINGS}.markdown"                                              # the view of every Markdown file
HELP = """[...document.querySelectorAll('#panel .help-row')].map((e) => [...e.children].map((c) => c.textContent))
  .filter((words) => words[0].toLowerCase().includes('shift+v'))"""          # the key's row in Help
GONE = "docs/not-there.md"                                                   # no such file
ITS_SCENES = ("tests.fakes.clis.described", "tests.fakes.clis.described_page")  # the made-up CLI; a file of its folder


async def by_right_press(person, seen: dict) -> None:
    """On the open file and its head, on a file with one view, on two rows of Files."""
    page = person.page                                                       # the page
    await opened(person, DOC, ".md")                                         # formatted, as at a first start
    seen["on page"] = await menu_on(person, PANE); await person.shot("two-views-01-right-press"); await esc(person)
    await by_menu(person, PANE, "Show as text"); await drawn(person, DOC, ".dline")  # the text
    seen["text"] = [await page.eval(CHOSEN), await page.eval(SWITCH), await page.eval(MENU)]  # for every such file
    seen["on head"] = await menu_on(person, HEAD); await esc(person)         # the way back
    await opened(person, CODE, ".dline"); seen["one view"] = [await menu_on(person, PANE), await page.eval(SWITCH)]
    await esc(person)                                                        # closed
    await unfold(person, "docs", "guide")                                    # its rows
    seen["row"] = [await row_menu(person, DOC)]; await esc(person)           # a page's, while they are shown as text
    seen["row"].append(await row_menu(person, CODE)); await esc(person)      # a program's
    await by_menu(person, f"#files .tree-line[data-path='{DOC}']", "Show formatted")  # not open: opened so
    await drawn(person, DOC, ".md")                                          # as asked
    seen["row opens"] = [await page.eval(FILE), await page.eval(CHOSEN)]     # it, and the choice


async def by_the_key(person, seen: dict) -> None:
    """The chord where the keys are not in the file, then where they are: the page, a number, a field."""
    page = person.page                                                       # the page
    await page.eval(CHORDS)                                                  # each one recorded from now on
    await page.eval("(document.querySelector('#term textarea').focus(), 1)")  # the session's
    await chord(person); await to_list(page); await chord(person)            # there, then in the list
    await person.key("/"); await settle(0.3); await chord(person)            # in the filter's field
    await person.key("Escape"); await person.key("Escape"); await settle(0.3)  # out of it
    seen["elsewhere"] = [await page.eval("window.__chords.splice(0)"), await page.eval(CHOSEN), await page.eval(LINE)]
    await to_list(page); await person.key("Tab", SHIFT)                      # from the list, by keys
    seen["by keys"] = [await page.eval(HERE), await said(page)]              # the page itself: it has no numbers
    await to_list(page); await press(person, PANE)                           # a press in it
    seen["pressed"] = [await page.eval(HERE), await page.eval(LINE)]         # the keys, and what the line says
    await person.shot("two-views-02-key-line")
    await chord(person); await drawn(person, DOC, ".dline")                  # the text
    seen["key"] = [await page.eval(HERE), await page.eval(LINE), await page.eval("window.__chords.splice(0)")]
    await to_list(page); await person.key("Tab", SHIFT)                      # to its numbers
    seen["number"] = [await page.eval(HERE), await page.eval(LINE), await said(page)]  # one of them; the line there
    await chord(person); await drawn(person, DOC, ".md")                     # formatted: the number goes
    seen["from number"] = await page.eval(HERE)                              # the keys stay in the file
    await click_entry(person, "ctrl+shift+v show as text"); await drawn(person, DOC, ".dline")  # the line pressed
    seen["line pressed"] = await page.eval(HERE)                             # as its key
    await press(person, "#filepane .file-view"); await drawn(person, DOC, ".md")  # the switch pressed
    seen["switch"] = await page.eval(HERE)                                   # the keys in the file too


async def goes_on(person, seen: dict) -> None:
    """What worked in the pane before works still: the keys that scroll, the list's own keys; Help."""
    page = person.page                                                       # the page
    await opened(person, PASTED, ".md"); await press(person, PANE)           # eighty lines and more
    before = await page.eval(f"{BODY}.scrollTop")                            # where it stands
    await person.key("PageDown"); await settle(0.5)                          # one page down
    seen["scrolled"] = await page.eval(f"{BODY}.scrollTop") - before         # the file, not the page
    await person.key("?"); await until(page, f"{HELP}.length > 0", 10)       # the list's own key, from the file
    seen["help"] = await page.eval(HELP); await person.key("Escape")         # its words


async def stays_text(person, seen: dict) -> None:
    """A file longer than what is read; one that is not there; the next file as chosen."""
    page = person.page                                                       # the page
    await opened(person, HUGE, ".dline")                                     # asked formatted, shown as text
    seen["stays"] = [await page.eval(NOTE), await page.eval(SWITCH), await page.eval(CHOSEN)]  # why; the switch out
    seen["stays read"] = await said(page)                                    # to a reader
    await person.shot("two-views-03-stays-text")
    await page.eval(SENT); await press(person, "#filepane .file-view"); await settle(0.3)  # pressed all the same
    seen["stays pressed"] = [await page.eval(SAID), await page.eval(CHOSEN), await page.eval(TAKE)]  # why, again
    seen["stays menu"] = await menu_on(person, PANE); await esc(person)      # the other view, by its name
    await opened(person, DOC, ".md")                                         # the next one, as chosen
    seen["next"] = [await page.eval(SWITCH), await page.eval(NOTE)]          # its switch as ever
    await command(page, "open-file", {"path": GONE})                         # no such file
    seen["gone"] = await until(page, f"document.querySelector('{HEAD}').textContent === {json.dumps(GONE)} && "
                                     f"!{BODY}.querySelector('.md') && [...{BODY}.children].map((e) => e.innerText)")


async def checks(person, _app) -> dict:
    """Every step in one window."""
    seen: dict = {}                                                          # what was found
    await unfolded(person, GUIDE)                                            # the guide selected, attached
    await by_right_press(person, seen); await by_the_key(person, seen)       # the ways
    await goes_on(person, seen); await stays_text(person, seen)              # what is around them
    return seen                                                              # for the assertions


def test_one_act_three_ways(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, SCENES, checks)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a menu with no other view, with the one shown, on a file that has one view; a row's menu out of order; a
    # choice made for one file alone; a row that changes the choice and opens nothing.
    assert seen["on page"] == OPEN_PAGE_MENU and seen["on head"] == ["Show formatted", *OPEN_MENU]
    assert seen["one view"] == [OPEN_MENU, None]                             # no other view in the menu, no switch
    assert seen["text"] == ["text", ["book-open", "Show it formatted", False, "1"], None]
    assert seen["row"] == [["Open", "Show formatted", *PAGE_MENU[2:]], FILE_MENU]
    assert seen["row opens"] == [DOC, "formatted"]                           # both, from one press
    # Catches: a paste taken from the session or from a field, a key of the list's that switches a file, a key line that
    # names it there.
    taken, chosen, line = seen["elsewhere"]                                  # in the session, the list, the filter
    assert taken == [False, False, False] and chosen == "formatted" and "shift+v" not in line
    # Catches: a press in the file, or Shift+Tab, that gives it no keys; the keys lost at a switch; the line's words for
    # the view shown; a number's own keys gone from the line; the entry, or the switch, that takes the keys away.
    assert seen["by keys"][0] == "file" and seen["pressed"][0] == "file"
    assert "e file alone ctrl+shift+v show as text f session alone" in seen["pressed"][1]
    assert seen["key"][0] == "file" and "ctrl+shift+v show formatted" in seen["key"][1] and seen["key"][2] == [True]
    assert seen["number"][:2] == ["line 1", "↵ put in the session esc back ctrl+shift+v show formatted help"]
    assert seen["from number"] == seen["line pressed"] == seen["switch"] == "file"
    # Catches: a file that no key scrolls once it was pressed; the list's keys dead there; Help without the key.
    assert seen["scrolled"] > 100
    assert seen["help"] == [["ctrl+shift+v", "the open file formatted, or as text, while it has the keys (a click in "
                                             "it gives them)"]]
    # Catches: half a file drawn as a page, no reason given, a switch that changes every other file from here, one that
    # looks as if it worked, a reason that stays for the next file, one that is said twice.
    why = "shown as text: over 1 MB"                                         # one phrase, wherever it is said
    assert seen["stays"] == [[why], ["book-open", why, True, "0.55"], "formatted"]
    assert seen["stays pressed"] == [f"{HUGE}: {why}", "formatted", []]      # said; nothing changed, nothing asked
    assert seen["stays menu"][0] == "Show formatted"                         # by its name, to be told why there too
    assert seen["next"] == [["code", "Show the text", False, "1"], []]
    assert len(seen["gone"]) == 1 and "no such file" in seen["gone"][0]
    # Catches: two views that a reader cannot tell apart; a switch that is out and not read so.
    assert seen["by keys"][1] == {"file": {"role": "document", "name": "Contents, formatted", "focused": True},
                                  "switch": {"role": "button", "name": "Show the text"}}
    assert seen["number"][2] == {"file": {"role": "group", "name": "Contents, as text"},
                                 "switch": {"role": "button", "name": "Show it formatted"}}
    assert seen["stays read"] == {"file": {"role": "group", "name": "Contents, as text"},
                                  "switch": {"role": "button", "name": why, "disabled": True}}


async def from_another_cli(person, _app) -> dict:
    """The made-up CLI's own program in the pane, and a page of the folder it works in: the chord in both; the row."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the manager
    await command(page, "select", {"session": OTHERS}); await press(person, TITLE)  # its card: its program starts
    await until(page, OPEN, 20)                                              # it rests, in a real terminal
    await opened(person, PAGE, ".md"); await page.eval(CHORDS)               # formatted; each chord recorded
    await person.click_cell(3, 3); await chord(person)                       # in its terminal
    seen["terminal"] = [await page.eval(HERE), await page.eval("window.__chords.splice(0)"), await page.eval(CHOSEN)]
    await press(person, PANE); await chord(person); await drawn(person, PAGE, ".dline")  # in the file
    seen["file"] = [await page.eval(HERE), await page.eval("window.__chords.splice(0)"), await page.eval(CHOSEN)]
    seen["row"] = await row_menu(person, PAGE); await esc(person)            # its line in Files
    await person.shot("two-views-04-another-cli")
    return seen                                                              # for the assertions


def test_from_a_session_of_another_cli(tmp_path, request):
    """Catches: two views offered, or a chord read, for Claude Code's sessions alone; a paste taken from the program
    of another CLI."""
    seen = run_pair(tmp_path, request, (*SCENES, *ITS_SCENES), from_another_cli)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["terminal"] == ["session", [False], "formatted"]             # left alone: a paste
    assert seen["file"] == ["file", [True], "text"]                          # taken: the other view
    assert seen["row"] == ["Open", "Show formatted", *PAGE_MENU[2:]]         # as on any session's file
