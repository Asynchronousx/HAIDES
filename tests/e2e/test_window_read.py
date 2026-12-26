"""The window's frame as a screen reader is given it (the browser's own tree: `tests/e2e/reader_page.py`), in headless
Chrome on the fake app with the scenes `whole` and `account`: the regions, what drags them, the list's head, the tabs,
the top bar, the key menu, the row's menu and the account's.

- Each region is named, and each edge that a pointer drags says what it moves.
- A control is read by its hint once, never twice. The head's label folds the list and says whether it is folded; the
  edit mode's and the filter's controls say whether they are on.
- The tabs are tabs, the shown one selected; the Diff's says its counts in words; what each shows is named by it.
- A menu is named by what it acts on and says which entry the keys are on; its rules are no entries. The account's icon
  says that it opens one, and the menu's own lines are read with it.
- An entry of the key menu says its key in words.
No session is started and no screen reader runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_window_read.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the head
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.reader_page import heard, pointed                             # the page as a reader is given it
from tests.e2e.sessions_menu_page import point, row                          # a row, a point on it
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the row in front
HEAD = "#sessions .section-head"                                             # the list's head
REGIONS = "#bar, #sessions, #files, #pane, #keymenu, #topbar"    # what a reader goes through
EDGES = "#handle-bar, .bar-divider"                                          # what a pointer drags
CONTROLS = ".ctl:not([hidden])"                                              # every small control drawn
TABS, SHOWN = "#tabs [role=tab]", "#session-tab, #diff-tab"                  # the tabs; what they show
MENU, ENTRIES = ".popup-menu", ".popup-menu > *"                             # a row's menu; its entries and rules
ACCOUNT, OWN = "#topbar .tb-account", "#tb-menu"                             # the account's icon; its menu
AT_FOOT = "#keymenu .ctl"                                                    # the entries at the foot
REST = ["signed in claude.ai", "Each session keeps its own account."]  # the account's menu, what is no entry


async def frame(page, seen: dict) -> None:
    """The regions, the edges, every control, the head, the tabs and what they show."""
    seen["regions"], seen["edges"] = await heard(page, REGIONS), await heard(page, EDGES)  # each one
    seen["controls"] = await heard(page, CONTROLS)                           # those drawn, and those in hidden parts
    seen["head"] = await heard(page, f"{HEAD} .label-sessions, {HEAD} .pencil, {HEAD} .filter-ctl")  # with a state
    seen["tabs"], seen["shown"] = await heard(page, TABS), await heard(page, SHOWN)  # chosen, and what it shows
    seen["foot"] = await heard(page, AT_FOOT)                                # with their keys


async def head_states(person, page, seen: dict) -> None:
    """The head's states after a press on each: the edit mode on, the filter open, the list folded."""
    await press_head(person, ".pencil"); await settle()                      # the edit mode
    seen["pencil"] = (await heard(page, f"{HEAD} .pencil"))[0]               # on
    await press_head(person, ".pencil"); await settle()                      # off again
    await press_head(person, ".filter-ctl"); await settle()                  # the filter's line
    seen["lens"] = (await heard(page, f"{HEAD} .filter-ctl"))[0]             # open
    await person.key("Escape"); await settle()                               # closed
    await press_head(person, ".label-sessions"); await settle()              # the list folded
    seen["folded"] = (await heard(page, f"{HEAD} .label-sessions"))[0]       # and said so
    await press_head(person, ".label-sessions"); await settle()              # unfolded


async def menus(person, page, seen: dict) -> None:
    """A row's menu by the Menu key and the account's by a press, each before and after ↓."""
    x, y = await point(person, row(GUIDE))                                   # the row in front
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # the pointer over it
    await to_list(page); await settle(); await person.key("ContextMenu"); await settle()  # its menu
    seen["menu"] = [await heard(page, MENU), await heard(page, ENTRIES), await pointed(page, MENU)]  # as it opens
    await person.key("ArrowDown"); await settle()                            # onto the next
    seen["menu_down"] = await pointed(page, MENU)                            # and named
    await person.key("Escape"); await settle()                               # closed
    seen["icon"] = (await heard(page, ACCOUNT))[0]                           # closed too
    await page.eval(f"(document.querySelector('{ACCOUNT}').click(), 1)")     # the account's icon
    await until(page, f"!document.querySelector('{OWN}').hidden"); await settle()  # its menu
    seen["account"] = [(await heard(page, ACCOUNT))[0], (await heard(page, OWN))[0], await pointed(page, OWN)]
    await person.key("ArrowDown"); await settle()                            # onto its first line
    seen["account_down"] = await pointed(page, OWN)                          # and named
    await person.key("Escape"); await settle()                               # closed


async def checks(person, _app) -> dict:
    """The frame at rest, the head's states, the menus, the Diff tab."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person, GUIDE)                                            # the manager, a session with files
    await until(page, "document.querySelectorAll('#files .tree-line').length > 0"); await settle(0.6)  # all drawn
    await to_list(page)                                                      # the keys in the list
    await frame(page, seen); await head_states(person, page, seen); await menus(person, page, seen)
    await command(page, "tab", {"tab": "diff"}); await settle(0.5)           # the Diff tab
    seen["diff"] = [await heard(page, TABS), await heard(page, SHOWN)]       # chosen, and what it shows
    return seen


def test_the_frame_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a region with no name; an edge that says nothing; a control read twice; a state that only a colour
    tells; a tab that is a word; a menu with no name, or whose lit entry no reader follows; a key in signs."""
    seen = run_pair(tmp_path, request, ("whole", "account"), checks)         # one page for all
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    names = [r.get("name") for r in seen["regions"]]                         # the top bar and the pane by their role
    assert names == [None, "Left bar", "Sessions", "Files", None, "Quick commands"]  # each of the others
    assert [r["role"] for r in seen["regions"][:1] + seen["regions"][4:5]] == ["banner", "main"]  # one of each
    assert {e["role"] for e in seen["edges"]} == {"separator"}               # each an edge between two parts
    assert [e["name"] for e in seen["edges"]] == ["Room between these two sections", "Width of the left bar"]
    drawn = [c for c in seen["controls"] if c["role"]]                       # the others stand in hidden parts
    assert {c["role"] for c in drawn} == {"button"} and all(c.get("name") for c in drawn)  # each named
    assert [c for c in drawn if "more" in c] == [f for f in seen["foot"] if "more" in f]  # none twice; keys at the foot
    assert {f["name"]: f.get("more") for f in seen["foot"]}["Type in the session, or open it"] == "enter"  # a word
    assert [(h["name"], h.get("expanded"), h.get("pressed")) for h in seen["head"]] == [
        ("Sessions", True, None), ("Edit the list: rename and hide (m)", None, False),
        ("Search the sessions (/)", False, None)]                            # each with its state
    assert [seen["pencil"]["pressed"], seen["lens"]["expanded"], seen["folded"]["expanded"]] == [True, True, False]
    assert [(t["name"], t.get("selected", False)) for t in seen["tabs"]] == [
        ("write the api guide", True), ("Diff, 80 lines added, 48 removed", False), ("Shell", False)]  # one shown
    assert seen["shown"] == [{"role": "tabpanel", "name": "Session"}, {"role": None}]  # what it shows
    assert [[t.get("selected", False) for t in seen["diff"][0]], seen["diff"][1]] == [
        [False, True, False], [{"role": None}, {"role": "tabpanel", "name": "Diff"}]]  # the other one
    [menu], entries, lit = seen["menu"]                                      # a row's menu, as it opens
    assert (menu["role"], menu["name"], lit, seen["menu_down"]) == ("menu", "write the api guide", "Pin", "Rename")
    assert [e["role"] for e in entries] == ["menuitem"] * 5 + ["separator"] + ["menuitem"] * 2  # the rule is none
    assert (seen["icon"]["name"], seen["icon"]["expanded"]) == ("CLIs and accounts (c)", False)  # it opens something
    icon, own, lit = seen["account"]                                         # with its menu open
    assert (icon["expanded"], own["role"], own["name"], lit) == (True, "menu", "Account", None)  # nothing lit yet
    assert all(words in own["more"] for words in REST)                       # its other lines, read with it
    assert seen["account_down"] == "show the address"                        # the first line, by its words
