"""The sessions that run elsewhere, under New session's line «or resume one», and the empty list, in headless Chrome at
1440×900 on the fake app with the scenes `elsewhere`, `elsewhere_many` and `elsewhere_only`: the line says how many
there are; opened, the sessions outside the app stand under it, never in the list; ↓ from the line enters them and ↑ from
the first row comes back to it; ↵ adopts the highlighted row (no start) and the panel closes, the row in the list and selected; a
click adopts too; Esc closes the panel; five rows in sight, `… n more`; with none, the section is not drawn; a list
with no own session says one dim line. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_elsewhere_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.resume_page import OPEN_NEW, said, to_line, unfold_resume     # the line, pressed open
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.elsewhere import INVOICES, NIGHTLY, SHOP             # the scene's strangers

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = """[...document.querySelectorAll('#panel .elsewhere-row')].map((r) => [r.dataset.key,
  r.querySelector('.line').innerText.replace(/\\s+/g, ' ').trim(), r.querySelector('.elsewhere-words').textContent,
  r.querySelector('.elsewhere-open').textContent, r.classList.contains('chosen')])"""  # each row as drawn
HEAD = """[...document.querySelectorAll('#panel .panel-elsewhere .field-head > *')].map((e) => e.textContent)"""
IN_SIGHT = """(l => { const b = l.getBoundingClientRect(); return [...l.querySelectorAll('.elsewhere-row')].filter((r) => {
  const x = r.getBoundingClientRect(); return x.height > 0 && x.top >= b.top - 0.5 && x.bottom <= b.bottom + 0.5;
}).length; })(document.querySelector('#panel .elsewhere-list'))"""       # the rows wholly in sight in the box
MORE = "document.querySelector('#panel .elsewhere-list .list-more').textContent"  # `… n more`
FOCUS = "(a => a ? a.className : null)(document.activeElement)"              # where the keys go
LIST = "window.__ade.state().rows.map((r) => r.key)"                         # the list as pushed
DRAWN = "!document.querySelector('#panel .panel-elsewhere').hidden"          # the section drawn
READS = ("elsewhere", "history", "folders", "resumable", "start-choice")     # what the panel asks to draw itself


async def open_panel(person, count: int) -> str:
    """New session, its line pressed open once it counts `count` elsewhere; what it says."""
    await person.page.eval(OPEN_NEW)                                         # opened
    words = await said(person.page, f"{count} elsewhere")                    # answered
    await unfold_resume(person)
    return words


async def checks(person, _app) -> dict:
    """The panel with the scene's three strangers: drawn, keys in and out, ↵ adopts, a click adopts, Esc closes."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, 1440×900
    await page.eval(SENT)                                                    # every command and its arguments
    seen["list"] = await page.eval(LIST)                                     # the own rows only
    seen["line"] = await open_panel(person, 3)
    seen["head"], seen["rows"] = await page.eval(HEAD), await page.eval(ROWS)  # as drawn
    await person.shot("elsewhere-01-panel")
    seen["tabs"] = await to_line(person)
    await person.key("ArrowDown"); await settle(0.3)                         # into the section
    seen["entered"] = [await page.eval(FOCUS), [r[4] for r in await page.eval(ROWS)]]
    await person.shot("elsewhere-02-entered")
    await person.key("ArrowUp"); await settle(0.3)                           # its first row: back
    seen["back"] = await page.eval(FOCUS)
    await person.key("ArrowDown"); await settle(0.3)                         # in again
    await person.key("ArrowDown"); await settle(0.2)                         # the second row
    await page.eval(TAKE)                                                    # nothing recorded before; the open panel's
    await person.key("Enter")                                                # own clock asks too. Adopt it
    await until(page, "document.getElementById('panel').hidden", 10.0)      # the panel closes
    await until(page, f"{LIST}.includes({json.dumps(INVOICES)})", 10.0)      # in the list
    seen["adopted"] = [[n for n, _a in await page.eval(TAKE) if n != "elsewhere"], await page.eval("window.__ade.state().view.selected"),
                       await page.eval(LIST)]
    await open_panel(person, 2)                                              # again: two left
    seen["left"] = [r[0] for r in await page.eval(ROWS)]
    await page.eval(f"document.querySelector('#panel .elsewhere-row[data-key=\"{NIGHTLY}\"]').click()")
    await until(page, "document.getElementById('panel').hidden", 10.0)      # a click adopts and closes
    await until(page, f"{LIST}.includes({json.dumps(NIGHTLY)})", 10.0)
    seen["clicked"] = [await page.eval("window.__ade.state().view.selected"), await page.eval(LIST)]
    await open_panel(person, 1)                                              # one left
    await page.eval(TAKE)                                                    # nothing recorded before
    await to_line(person); await person.key("ArrowDown"); await settle(0.3)
    await person.key("Escape"); await settle(0.3)                            # Esc in the section
    seen["esc"] = [await page.eval("document.getElementById('panel').hidden"),
                   [n for n, _a in await page.eval(TAKE) if n not in READS]]  # what it did
    return seen


def test_the_section_lists_the_sessions_elsewhere_and_adopts_with_its_own_keys(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("elsewhere",), checks)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a session outside the app in the list.
    assert seen["list"] == ["00000003", "00000002", "00000001"]
    # Catches: the section's words, its rows' order, a made-up word, a folder not as the list writes it, or a session
    # that nobody has named called by its folder.
    assert seen["head"] == ["Or open a session that runs elsewhere", "not in the list until opened"]
    assert seen["rows"] == [
        [SHOP, f"{SHOP[4:12]} · ~/shop", "open in another terminal", "↵ open it here", False],
        [INVOICES, "review the invoices · ~/books", "open in another terminal", "↵ open it here", False],
        [NIGHTLY, "nightly numbers · ~/books", "started outside the app", "↵ open it here", False]]  # at rest
    # Catches: a line that counts others than the rows under it, or one that Tab reaches past the start only by chance.
    assert seen["line"] == "or resume one3 elsewhere" and seen["tabs"][-2:] == ["act", "resume-line"], seen["tabs"]
    # Catches: ↓ that cannot reach the section, ↑ that cannot leave it.
    assert seen["entered"][1] == [True, False, False] and seen["entered"][0].split(" ")[0] == "elsewhere-list"
    assert seen["back"].split(" ")[0] == "resume-line"
    # Catches: ↵ on a row starting a session, or the adopted one not in the list and selected.
    assert seen["adopted"][0] == ["adopt"] and seen["adopted"][1] == INVOICES and INVOICES in seen["adopted"][2]
    assert seen["left"] == [SHOP, NIGHTLY]                                   # asked again: the adopted one gone
    assert seen["clicked"][0] == NIGHTLY and NIGHTLY in seen["clicked"][1]
    # Catches: Esc in the section doing anything but closing the panel.
    assert seen["esc"] == [True, []]


async def many(person, _app) -> dict:
    """Seven sessions elsewhere: five in sight, the hint under them."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager
    await open_panel(person, 7)
    await person.shot("elsewhere-03-many")
    return {"rows": len(await page.eval(ROWS)), "in_sight": await page.eval(IN_SIGHT), "more": await page.eval(MORE)}


def test_five_rows_are_in_sight_and_the_rest_under_n_more(tmp_path, request):
    """The scene `elsewhere_many`: seven strangers."""
    seen = run_pair(tmp_path, request, ("elsewhere_many",), many)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: a section that pushes the panel's other blocks away, shows fewer rows, or a native scroll bar.
    assert seen == {"rows": 7, "in_sight": 5, "more": "… 2 more"}


async def none_elsewhere(person, _app) -> dict:
    """The default fixture: every row the app's own."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager
    await page.eval(OPEN_NEW)                                                # the panel
    await until(page, "document.querySelector('#panel .panel-elsewhere') !== null", 10.0)  # the panel built (the
                                                                             # history is a panel of its own)
    await said(page, "agent view"); await unfold_resume(person)              # the answers too: the view alone
    return {"drawn": await page.eval(DRAWN), "empty": await page.eval(
        "document.querySelector('#sessions .empty-own').hidden")}


def test_with_no_session_elsewhere_the_section_is_not_drawn(tmp_path, request):
    """The scene `waits`: every row own."""
    seen = run_pair(tmp_path, request, ("waits",), none_elsewhere)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: an empty box or a head with nothing under it; the empty list's line drawn beside rows.
    assert seen == {"drawn": False, "empty": True}


async def only_elsewhere(person, _app) -> dict:
    """No own session: the empty list's line; the section lists the three."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager
    await until(page, "!document.querySelector('#sessions .empty-own').hidden", 10.0)
    await person.shot("elsewhere-04-empty-list")
    seen = {"line": await page.eval("document.querySelector('#sessions .empty-own').textContent"),
            "count": await page.eval("document.querySelector('#sessions .section-head .dim').textContent"),
            "rows": await page.eval(LIST)}
    await open_panel(person, 3)
    seen["elsewhere"] = [r[0] for r in await page.eval(ROWS)]
    return seen


def test_a_list_with_no_own_session_says_one_dim_line(tmp_path, request):
    """The scene `elsewhere_only`: every listed row runs outside the app."""
    seen = run_pair(tmp_path, request, ("elsewhere_only",), only_elsewhere)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: an empty list drawn as nothing, a count that is not 0, a stranger shown.
    assert seen["line"] == "no session here yet: n starts one, or opens one that runs elsewhere"
    assert seen["count"] == "0" and seen["rows"] == [] and seen["elsewhere"] == ["00000003", "00000002", "00000001"]
