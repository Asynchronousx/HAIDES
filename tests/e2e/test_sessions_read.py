"""The session list as a screen reader is given it (the browser's own tree: `tests/e2e/reader_page.py`), in headless
Chrome on the fake app with the scene `working_only` (a session in each state) and, for the hidden entries, `hidden`.

- The list is a `listbox` «Sessions»; each row an `option` with its place among the sessions, its name first, then its
  state (one that draws no word too), then its folder. The number, the dot and the `… n more` are left to the eye.
- The row in front is selected, and the element that holds the keys names it: ↓ moves both.
- In the edit mode, and while a name is a field, the rows hold controls: a `grid` of `row`s, each line a `gridcell`.
- In the filter the field names a line once ↑ or ↓ reached it, and none while the person types; the folders offered and
  the hidden entries are counted by themselves, so that a session's place stays the number it draws.
- A folded list names no row; the switcher's entries say what the rows say.
- A push that changes no row writes nothing: a name written again is read again.
No session is started and no screen reader runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sessions_read.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.reader_page import WRITES, WRITTEN, heard, pointed            # the page as a reader is given it
from tests.e2e.test_edit_mode import FIELD_OPEN, to_list                     # a name is a field; the keys in the list
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.working_only import NEEDS, TURN                      # two rows of the scene
from tests.fakes.scenes.hidden import LISTED                                 # a row of the other scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
KEYS, LIST, ROWS = "#sessions", "#sessions .list-body", "#sessions .row"     # what holds the keys; the list; its rows
FIELD, OFFER = "#sessions .filter-field", "#sessions .filter-folder"         # the filter's field, the folders under it
IN_FIELD = f"document.activeElement === document.querySelector('{FIELD}')"   # the filter's field has the keys
FOUND = "#sessions .filter-hidden"                                           # the hidden entries it finds
MARKS = "#sessions .row .pin-mark, #sessions .row .dot, #sessions .list-more"     # what the words already say
LINES = f"#sessions .row[data-key='{NEEDS}'] > .line"                        # a row's two lines
FRONT = "window.__ade.state().view.selected"                                 # the row in front, as pushed
NOTIFY = "window.__ade.state().settings.values.notify"                       # a setting, as pushed
SWITCHER = "import(new URL('js/switcher.js', document.baseURI)).then((m) => m.open(1))"  # the switcher, opened
FOLD = "(document.querySelector('#sessions .label-sessions').click(), 1)"    # the head's label folds the list
SAID = ["write the api guide, your turn, folder guide", "tidy the retry test, needs approval, folder shop",
        "round the invoice totals, stopped, folder books", "split the config reader, working, folder shop",
        "add the missing tests, ready, folder books", "update the lint rules, failed, folder shop",
        "name the new endpoint, asks a question, folder guide",
        "check the old links, open in another terminal, folder guide"]       # every row, in the list's order


async def shape(page) -> list:
    """What the list is, what its second row is and says, its place, what that row's lines are."""
    row = (await heard(page, ROWS))[1]                                       # the row of `NEEDS`
    return [(await heard(page, LIST))[0]["role"], row["role"], row["name"], row.get("place"),
            [line["role"] for line in await heard(page, LINES)]]             # its two lines


async def in_list(person, page, seen: dict) -> None:
    """The list as it opens, and after ↓."""
    seen["list"], seen["rows"] = await heard(page, LIST), await heard(page, ROWS)  # what it is; each row
    seen["marks"] = [mark["role"] for mark in await heard(page, MARKS)]      # what the eye alone gets
    seen["keys"] = [(await heard(page, KEYS))[0], await pointed(page, KEYS)]  # what holds the keys; the row it names
    seen["by_tab"] = await pointed(page, LIST)                               # and the list's own, a stop as it scrolls
    await person.key("ArrowDown")                                            # onto the next row
    await until(page, f"{FRONT} === {NEEDS!r}"); await settle()              # in front, and drawn
    seen["down"] = [await pointed(page, KEYS), [r["name"] for r in await heard(page, ROWS) if r.get("selected")]]


async def with_controls(person, page, seen: dict) -> None:
    """The list plain, in the edit mode, plain again, while a name is a field with no mode, and after it."""
    seen["plain"] = await shape(page)                                        # choices
    await person.key("m"); await settle()                                    # the edit mode
    seen["edit"] = await shape(page)                                         # its rows hold controls
    await person.key("Escape"); await settle()                               # out of it
    await double_press_on(person, f"#sessions .row[data-key='{NEEDS}'] .name")  # the name becomes a field
    await until(page, FIELD_OPEN); await settle()                            # with no mode
    seen["rename"] = await shape(page)                                       # a control in a row
    await person.key("Escape"); await settle()                               # a name again
    seen["after"] = await shape(page)                                        # choices again


async def in_filter(person, page, seen: dict) -> None:
    """The filter's field as it opens, after ↓, while typing, and after ↓ again."""
    await to_list(page); await person.key("/")                               # its field takes the keys
    await until(page, IN_FIELD); await settle()                              # and its lines are drawn
    seen["offer"] = await heard(page, OFFER)                                 # the lines under it
    seen["field"] = [(await heard(page, FIELD))[0]["role"], await pointed(page, FIELD)]  # nothing named yet
    await person.key("ArrowDown"); await settle()                            # onto the first line
    seen["line"] = [await pointed(page, FIELD), (await heard(page, ROWS))[0]["place"]]  # named; a session's place
    await person.type("the"); await settle(0.5)                              # the text again
    seen["typed"] = await pointed(page, FIELD)                               # no line is named
    await person.key("Escape"); await settle()                               # the whole list


async def checks(person, _app) -> dict:
    """The list, its modes, its filter, a push with no change, the switcher, the fold."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person, TURN); await settle(0.6)                          # the manager; the first row in front
    await to_list(page)                                                      # the keys in the list
    await in_list(person, page, seen); await with_controls(person, page, seen); await in_filter(person, page, seen)
    await page.eval(WRITES)                                                  # from here every write is kept
    for value in ("off", "needs", "all"):                                    # three pushes that change no row
        await command(page, "setting", {"name": "notify", "value": value})   # of no row
        await until(page, f"{NOTIFY} === {value!r}"); await settle()         # drawn
    seen["pushed"] = await page.eval(WRITTEN)                                # what was written again
    await page.eval(SWITCHER); await settle()                                # opened over the page
    seen["switcher"] = [e["name"] for e in await heard(page, ".switcher .switch-entry")]  # its entries
    seen["marked"] = await pointed(page, ".switcher")                        # the one ↵ chooses
    await person.key("Escape"); await settle()                               # closed
    await page.eval(FOLD); await until(page, "document.querySelector('#sessions .rows').hidden")  # the list folded
    seen["folded"] = await pointed(page, KEYS)                               # nothing to name
    return seen


def test_the_list_as_a_reader_is_given_it(tmp_path, request):
    """Catches: a row with no role, no name, or its folder first; a state that only a dot tells; the number and the dot
    read too; a selection that no reader follows; controls inside a list of choices; a line named while the person
    types; a folder counted as a session; a row named in a folded list; every push read again."""
    seen = run_pair(tmp_path, request, ("working_only",), checks)            # one page for all
    print(json.dumps(seen, indent=1))                                        # every value
    assert [(one["role"], one["name"]) for one in seen["list"]] == [("listbox", "Sessions")]  # one list, named
    assert [r["name"] for r in seen["rows"]] == SAID                         # the words, in one order
    assert [r["place"] for r in seen["rows"]] == [f"{n} of 8" for n in range(1, 9)]  # the number each draws
    assert {r["role"] for r in seen["rows"]} == {"option"}                   # each a choice
    assert set(seen["marks"]) == {None}                                      # the eye's alone
    holder, named = seen["keys"]                                             # what holds the keys
    assert (holder["role"], holder["name"], named) == ("group", "Sessions", SAID[0])  # it names the row in front
    assert seen["by_tab"] == SAID[0]                                         # the same, where Tab stops at the list
    assert seen["down"] == [SAID[1], [SAID[1]]]                              # both moved
    choices = ["listbox", "option", SAID[1], "2 of 8"]                       # a list of choices
    assert [seen["plain"][:4], seen["after"][:4]] == [choices, choices]      # before, and after
    controls = ["grid", "row", SAID[1], None, ["gridcell", "gridcell"]]      # a table with controls
    assert [seen["edit"], seen["rename"]] == [controls, controls]            # in the mode, and with a field
    assert [o["name"] for o in seen["offer"]] == ["Working, 4 sessions", "folder guide, 3 sessions",
                                                  "folder shop, 3 sessions", "folder books, 2 sessions"]
    assert [o["place"] for o in seen["offer"]] == [f"{n} of 4" for n in range(1, 5)]  # by themselves
    assert seen["field"] == ["combobox", None] and seen["typed"] is None     # the text, while it is typed
    assert seen["line"] == ["Working, 4 sessions", "1 of 8"]                 # the line; a session's place stays
    assert seen["pushed"] == []                                              # nothing changed, nothing written
    assert seen["switcher"] == SAID and seen["marked"] in SAID               # the same words
    assert seen["folded"] is None                                            # no row on a folded list


async def hidden_checks(person, _app) -> dict:
    """The filter with hidden entries: what each says, and the field on one of them."""
    page = person.page                                                       # page 1
    await unfolded(person, LISTED); await to_list(page)                      # the manager
    await person.key("/"); await until(page, IN_FIELD)                       # its field has the keys
    await person.type("made-up"); await settle(0.8)                          # rows and hidden entries match
    seen = {"found": await heard(page, FOUND), "rows": await heard(page, ROWS)}  # two kinds
    seen["title"] = [t["role"] for t in await heard(page, "#sessions .filter-history")]  # the dim word over them
    for _ in range(len(seen["rows"]) + 2):                                   # past the last row
        await person.key("ArrowDown"); await settle(0.2)                     # one line at a time
    seen["on"] = await pointed(page, FIELD)                                  # the entry reached
    return seen


def test_a_hidden_entry_is_said_as_one(tmp_path, request):
    """Catches: a hidden entry of the filter with no role, read as a session of the list, or counted among them."""
    seen = run_pair(tmp_path, request, ("hidden",), hidden_checks)           # one page
    print(json.dumps(seen, indent=1))                                        # every value
    count = len(seen["found"])                                               # how many it found
    assert count and {f["role"] for f in seen["found"]} == {"option"}        # each a choice
    assert [f["place"] for f in seen["found"]] == [f"{n} of {count}" for n in range(1, count + 1)]  # by themselves
    assert all(", hidden " in f["name"] and f["name"].endswith(", folder garden") for f in seen["found"])  # said
    assert seen["title"] == [None] and seen["on"] in [f["name"] for f in seen["found"]]  # once each; followed
