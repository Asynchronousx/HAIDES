"""«Working» in the filter's line, in headless Chrome at 1440×900 on the fake app. No session is started.

1. Scene `working_only` (eight sessions in three folders, four of them active): the lens pressed draws «Working» as
   the offer's first line, in the folder lines' own look (the icon `activity`, a dim ` · 4 sessions`, nothing in the
   accent, a hover that says what active means). A press on it draws it in the line (no placeholder, no caret), its four
   rows alone in the list's order, numbered from 1, the head `4 of 8`; a word narrows inside it; ⌫ in the empty field
   lets it go and the offer is back; a press on it in the line does the same; Esc closes all.
2. Keys: from the field ↓ ↵ chooses it, ↓ ↓ ↵ the first folder; ↑ from the first line stays on it.
3. The «ready» row pressed under it turns grey and stays drawn; another row pressed, it leaves. Let go with the same
   rows drawn (a word that finds one active session), it cancels an armed hide-all. Every active session stopped, the
   selected one stays drawn, alone, and the line keeps «Working»; let go then, it is offered no more.
4. Scene `waits` (one folder, some sessions active): «Working» is the whole offer.
5. `js/whole_order`, what a drag asks: the rows drawn are the whole order with the line closed, or open with nothing
   typed and nothing chosen, and not under a word, a folder or «Working».

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_working.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager; a head press
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_edit_hide_all import armed, press                        # the head's hide-all, pressed; armed
from tests.e2e.test_edit_mode import PENCIL, SENT, TAKE                      # the mode; every command sent
from tests.e2e.test_filter_caret import CARET, NONE                          # the caret's colour; the transparent one
from tests.e2e.test_filter_folders import DRAWN, LENS, LOOK                  # the offer and the line, as drawn
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.working_only import ACTIVE, ASKS, NEEDS, READY, WORKS  # the scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = "!!document.querySelector('#sessions .filter-folder')"                # the offer drawn
ON = "window.__ade.state().view.only_working === true"                       # chosen, as pushed
OFF = "window.__ade.state().view.only_working === false"                     # let go, as pushed
FIRST = """(() => { const [a, b] = document.querySelectorAll('#sessions .filter-folder'), c = (e) => getComputedStyle(e);
  const look = (e) => e && [c(e).color, c(e).fontSize, c(e).padding, e.getBoundingClientRect().height,
    c(e.querySelector('.where')).color, c(e.querySelector('.icon')).color, e.querySelector('.icon').getBoundingClientRect().width];
  return {title: a.title, first: look(a), folder: look(b)}; })()"""          # the line beside a folder's
WHOLE = "import('./js/whole_order.js').then((m) => m.wholeOrder(window.__ade.state()))"  # what a drag asks, now
TONE = """(k => { const r = document.querySelector(`#sessions .row[data-key="${k}"]`);
  return r ? [...r.querySelector('.dot').classList].filter((n) => n !== 'dot').join(' ') : null; })(%s)"""  # a row's dot


async def drawn(page) -> dict:
    """The list and the line as drawn."""
    return await page.eval(DRAWN)                                            # one read


async def by_press(person) -> dict:
    """The lens; the line pressed; a word inside it; ⌫; pressed again and let go in the line; Esc."""
    page, seen = person.page, {"whole": [await person.page.eval(WHOLE)]}      # the page; per case; the line closed
    await press_head(person, LENS); await until(page, OPEN, 5.0); await settle(0.4)
    seen["whole"].append(await page.eval(WHOLE))                             # open, nothing typed
    seen["offer"], seen["look"], seen["line"] = await drawn(page), await page.eval(LOOK), await page.eval(FIRST)
    await person.shot("active-01-offer")
    await page.eval(TAKE)                                                    # what was sent before
    await click(person, "#sessions .filter-folder", "Working"); await until(page, ON, 5.0); await settle(0.4)
    seen["chosen"], seen["caret"] = await drawn(page), await page.eval(CARET)
    seen["whole"].append(await page.eval(WHOLE))                             # «Working»
    await person.shot("active-02-chosen")
    await person.type("ready"); await settle(0.8)                            # a word, literal, inside it
    seen["inside"] = await drawn(page)
    for _ in range(5):                                                       # the word taken back
        await person.key("Backspace")
    await settle(0.6); seen["emptied"] = await page.eval(ON)                 # still chosen
    await person.key("Backspace"); await until(page, OFF, 5.0); await settle(0.4)  # in the empty field
    seen["let_go"] = await drawn(page)
    await click(person, "#sessions .filter-folder", "Working"); await until(page, ON, 5.0); await settle(0.4)
    await click(person, "#sessions .filter-chip"); await until(page, OFF, 5.0); await settle(0.4)
    seen["chip"] = await drawn(page)
    await click(person, "#sessions .filter-folder", "Working"); await until(page, ON, 5.0)
    await person.key("Escape"); await until(page, OFF, 5.0); await settle(0.4)  # all of it closed
    seen["esc"] = await drawn(page)
    seen["sent"] = [c for c in await page.eval(TAKE) if c[0] == "filter-working"]  # what reached the backend
    return seen


async def by_keys(person) -> dict:
    """/ ↓ ↵; / ↓ ↓ ↵; / ↓ ↑."""
    page, seen = person.page, {}                                             # the page; per case
    await person.key("/"); await until(page, OPEN, 5.0)
    await person.key("ArrowDown"); await person.key("ArrowUp"); await settle(0.2)  # stays on the first line
    seen["first"] = [line[3] for line in (await drawn(page))["lines"]]
    await person.key("Enter"); await until(page, ON, 5.0); await settle(0.4)
    seen["entered"] = (await drawn(page))["rows"]
    await person.key("Escape"); await until(page, OFF, 5.0); await settle(0.4)
    await person.key("/"); await until(page, OPEN, 5.0)
    await person.key("ArrowDown"); await person.key("ArrowDown"); await person.key("Enter")  # the first folder
    await until(page, "!!window.__ade.state().view.only_folder", 5.0); await settle(0.4)
    seen["folder"], seen["whole_folder"] = await drawn(page), await page.eval(WHOLE)
    await person.key("Escape"); await settle(0.6)
    assert (await command(page, "filter", {"text": "the"}))["ok"]; await settle(0.6)  # in every name
    seen["whole_word"] = [len((await drawn(page))["rows"]), await page.eval(WHOLE)]
    assert (await command(page, "filter"))["ok"]; await settle(0.4)          # closed
    return seen


async def by_rows(person) -> dict:
    """The «ready» row pressed, then another; an armed hide-all; every active session stopped."""
    page, seen = person.page, {}                                             # the page; per case
    await person.key("/"); await until(page, OPEN, 5.0)
    await person.key("ArrowDown"); await person.key("Enter"); await until(page, ON, 5.0); await settle(0.4)
    before = await page.eval(TONE % json.dumps(READY))
    await click_row(person, READY); await until(page, f"window.__ade.state().view.selected === {READY!r}")
    await settle(2.4)                                                        # attached, looked at, read twice more
    seen["opened"] = [before, await page.eval(TONE % json.dumps(READY)), (await drawn(page))["rows"]]
    await click_row(person, WORKS); await until(page, f"window.__ade.state().view.selected === {WORKS!r}"); await settle(0.6)
    seen["left"] = await drawn(page)
    assert (await command(page, "filter", {"text": "split"}))["ok"]; await settle(0.6)  # one active session's name
    await page.eval(PENCIL); await settle(0.4)                               # the edit mode
    await press(person); seen["armed"] = [await armed(page), (await drawn(page))["rows"]]
    assert (await command(page, "filter-working", {"on": False}))["ok"]; await settle(0.6)  # the same row drawn
    seen["disarmed"] = [await armed(page), (await drawn(page))["rows"]]
    await page.eval(PENCIL); await settle(0.3)                               # the mode left
    assert (await command(page, "filter", {"text": ""}))["ok"]
    assert (await command(page, "filter-working", {"on": True}))["ok"]; await until(page, ON, 5.0)
    for key in (NEEDS, ASKS, WORKS):                                         # none active any more
        assert (await command(page, "stop", {"session": key}))["ok"]
    await until(page, "document.querySelectorAll('#sessions .row').length === 1", 8.0); await settle(0.4)  # after a read
    seen["last"] = [await page.eval(ON), await drawn(page)]                  # the selected one, which has just stopped
    assert (await command(page, "filter-working", {"on": False}))["ok"]; await until(page, OFF, 5.0); await settle(0.4)
    seen["none"] = await drawn(page)
    return seen


async def checks(person, _app) -> dict:
    """By press, by keys, then over the rows."""
    await unfolded(person)                                                   # the manager, the focus in the list
    await person.page.eval(SENT)                                             # every command and its arguments
    return {**await by_press(person), **await by_keys(person), **await by_rows(person)}


def test_working_is_offered_first_chosen_and_let_go_by_press_and_keys(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("working_only",), checks)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    rows = [[key, str(n)] for n, key in enumerate(ACTIVE, 1)]               # in the list's order, from 1
    o = seen["offer"]                                                        # the lens pressed
    # Catches: no line, one after the folders, a number that is not the rows it draws, its own look, the accent.
    assert [line[:3] for line in o["lines"]] == [["Working", " · 4 sessions", "activity"], ["guide", " · 3 sessions", "folder"],
                                                 ["shop", " · 3 sessions", "folder"], ["books", " · 2 sessions", "folder"]]
    assert o["order"] == ["filter-folder", "filter-folders-gap", "row"] and o["count"] == "8 of 8" and o["chip"] is None
    assert seen["line"]["title"] == "The sessions that work, need you, or are ready and not looked at yet"
    assert seen["line"]["first"] == seen["line"]["folder"] and seen["look"]["accent"] == 0 and seen["look"]["icon"] == [16, 16]
    # Catches: an offer still under it, the folder's icon or words on it, a caret that blinks beside it.
    c = seen["chosen"]                                                       # pressed
    assert c["chip"] == ["activity", "Working", "Show every session"] and c["placeholder"] == "" and c["lines"] == []
    assert c["rows"] == rows and c["count"] == "4 of 8" and seen["caret"] == [NONE, True]
    # Catches: a word that no longer is a word there; ⌫ in a word that lets it go, or ⌫ and the press that close the line.
    assert seen["inside"]["rows"] == [[READY, "1"]] and seen["inside"]["count"] == "1 of 8" and seen["emptied"] is True
    for case in ("let_go", "chip"):
        assert (seen[case]["chip"], seen[case]["line"], len(seen[case]["lines"]), len(seen[case]["rows"])) == (
            None, True, 4, 8), case
    assert (seen["esc"]["line"], seen["esc"]["chip"], len(seen["esc"]["rows"])) == (False, None, 8)
    assert seen["sent"] == [["filter-working", {"on": on}] for on in (True, False, True, False, True)]  # Esc: `filter`
    # Catches: keys that skip the line or never leave it, ↵ that opens a row.
    assert seen["first"] == [True, False, False, False] and seen["entered"] == rows
    assert seen["folder"]["folder"] == "~/guide" and seen["folder"]["chip"][:2] == ["folder", "guide"]
    # Catches: a row moved in a list that does not draw its neighbours; one that never moves again.
    assert seen["whole"] == [True, True, False] and seen["whole_folder"] is False and seen["whole_word"] == [8, False]
    # Catches: the row the person opens gone from under the pointer, kept once left, a press that hides rows not red.
    assert seen["opened"] == ["ready", "dim", rows] and seen["left"]["rows"] == [
        [key, str(n)] for n, key in enumerate([k for k in ACTIVE if k != READY], 1)] and seen["left"]["count"] == "3 of 8"
    assert seen["armed"] == [True, [[WORKS, None]]] and seen["disarmed"] == [False, [[WORKS, None]]]  # controls in
    # Catches: the session the person watches gone as it stops, a line offered that would draw nothing.
    assert seen["last"][0] is True and seen["last"][1]["rows"] == [[WORKS, "1"]] and seen["last"][1]["count"] == "1 of 8"
    n = seen["none"]                                                         # every active session stopped, let go
    assert (n["line"], n["chip"], len(n["rows"])) == (True, None, 8) and [line[0] for line in n["lines"]] == [
        "guide", "shop", "books"]


async def alone(person, _app) -> dict:
    """One folder: the lens pressed, the one line chosen by the keys."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await person.key("/"); await until(page, OPEN, 5.0); await settle(0.4)
    seen["offer"] = await drawn(page)
    await person.key("ArrowDown"); await person.key("Enter"); await until(page, ON, 5.0); await settle(0.4)
    seen["chosen"] = await drawn(page)
    seen["tones"] = await page.eval("window.__ade.state().rows.filter((r) => r.tone !== 'dim').map((r) => r.key)")
    return seen


def test_in_one_folder_it_is_the_whole_offer(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), alone)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line offered only beside folders, a folder of one offered with it.
    lit = seen["tones"]                                                      # the sessions whose dot is lit
    assert lit and [line[:3] for line in seen["offer"]["lines"]] == [["Working", f" · {len(lit)} sessions", "activity"]]
    assert seen["offer"]["order"] == ["filter-folder", "filter-folders-gap", "row"]
    assert [row[0] for row in seen["chosen"]["rows"]] == lit
