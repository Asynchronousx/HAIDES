"""The update line at the key menu's left (chosen on
pictures), in headless Chrome on the fake app with the scene `whole`, a stand-in host window put on the page before
its scripts (`tests/e2e/update_page.py`: it counts every call and holds each answer until the check gives it).

No call without leave: no host window, nothing asked and nothing drawn; a host and the setting `updates` `off`, zero
calls; `on`, exactly one check for the page's life whatever the pushes; `off` then `on`, one check at that push. Every
row of the table by its words and the control's presence; the version drawn as text. The install: one press, one
call; the line keeps «available» without its control until the first progress event, then «downloading» and a whole
percent; progress before the press, after the answer, or not a number, draws nothing; `error` says its words once and
brings the control back; `installed` leaves no control; `none` draws the line as after the check. The control's word and
hint, by what its press does: «install», or «download» where the host says that it opens a page. What is kept across
`off` and `on`, with no further call; the control's node kept across pushes. With the menu `asked` in `quick_commands`, an
answer that arrives is said once on the message line alone; hiding it after the answer says nothing; the peeked menu
draws the line. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_update_line.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, press, release                     # a command; a press held apart
from tests.e2e.peek_page import gone, move, peeked, settled                  # the bottom edge's peek
from tests.e2e.test_menu_clicks import TO_LIST, WHERE                         # the focus to the list; where it is
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.update_page import (INSTALL, WATCH_SAID, again, answer_install, checked, line, progress, pushes,
                                   setting, with_host)                       # the stand-in and the line's readings

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OFFERED = {"state": "available", "version": "0.1.1"}                         # a newer version offered
BY_PAGE = {**OFFERED, "page": True}                                          # by a package that only opens its page
INSTALLS = ("install", "Install this version: it runs from the next start")  # the control's word, its hint
DOWNLOADS = ("download", "Open the page to download it from")                # where the press opens the release's page
OPENS_AGAIN = ("download", "Open its page in the browser again")             # once it was opened
AVAILABLE = "0.1.1 is available"                                             # its words
INSTALLED = "0.1.1 is installed: it runs from the next start"                # after the install
PAGE = "0.1.1 is available: its page was opened in the browser"             # where the package cannot install
SILENT = {"nodes": 0, "said": ""}                                            # nothing drawn, nothing said


async def manager(page) -> None:
    """The manager with the guide's row selected (the scene `whole` starts with every wing hidden)."""
    await command(page, "unfold")                                            # the wings
    await until(page, "!document.getElementById('bar').hidden")              # shown
    key = await page.eval("window.__ade.state().rows[2].key")                # «write the api guide»
    await command(page, "select", {"session": key})                          # selected
    await until(page, f"window.__ade.state().view.selected === {json.dumps(key)}")


def quiet(seen: dict) -> dict:
    """The parts of a reading that say whether anything was drawn or said."""
    return {"nodes": seen["nodes"], "said": seen["said"]}                    # for an equality


async def leave(person, _app) -> dict:
    """No host; a host with `off`; then `on`; a new page life with `on`: the calls counted, the cell read."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await manager(page); await pushes(page)                                  # ten pushes with no host window
    seen["no-host"] = await line(page)                                       # nothing asked, nothing drawn
    await setting(page, "updates", "off")                                    # the person's setting, before a host
    await with_host(page); await manager(page); await pushes(page)           # a host, `off`, ten pushes
    seen["off"] = await line(page)                                           # zero calls
    await setting(page, "updates", "on")                                     # turned on later
    await pushes(page)                                                       # ten more pushes
    seen["on-later"] = await line(page)                                      # exactly one check
    seen["answered"] = await checked(page, OFFERED)                          # drawn once answered
    await again(page); await manager(page); await pushes(page)               # a new page life, `on` from its start
    seen["new-life"] = await line(page)                                      # one check for this life
    return seen                                                              # for the assertions


def test_no_call_without_leave_and_one_check_for_a_page_life(tmp_path, request):
    """No host window: nothing; a host and `off`: no call; `on`: one check whatever the pushes."""
    seen = run_pair(tmp_path, request, ("whole",), leave)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a node added to the menu's left cell, or a call made, in a browser with no host window.
    assert quiet(seen["no-host"]) == SILENT and seen["no-host"]["calls"] is None
    # Catches: a check made while the person's setting is `off`, or a node drawn for it.
    assert quiet(seen["off"]) == SILENT and seen["off"]["calls"] == [0, 0]
    # Catches: no check once the setting is turned on, or a check at every push (a timer, a check per state).
    assert seen["on-later"]["calls"] == [1, 0] and quiet(seen["on-later"]) == SILENT
    assert (seen["answered"]["words"], seen["answered"]["control"], seen["answered"]["calls"]) == (AVAILABLE, "install", [1, 0])
    # Catches: a reload (a new page life) with no check of its own, or more than one.
    assert seen["new-life"]["calls"] == [1, 0]


CHECKS = [("off", {"state": "off"}), ("none", {"state": "none"}),            # the shell's answers that draw nothing
          ("error", {"state": "error", "error": "the feed did not answer"}),
          ("page", {"state": "page", "url": "https://x.example.org/"}), ("unknown", {"state": "later"}),
          ("available", OFFERED), ("installed", {"state": "installed", "version": "0.1.1"}),
          ("markup", {"state": "available", "version": "<b>1</b>"})]


async def table(person, _app) -> dict:
    """One page life per answer of the check, the line read once it is drawn."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await with_host(page)                                                    # the stand-in from now on
    for name, answer in CHECKS:                                              # each answer
        await again(page); await manager(page)                               # a new page life, the manager
        seen[name] = await checked(page, answer)                             # answered, drawn
        if name == "available":                                              # the picture of the offer
            await person.shot("update-line-offered")
    return seen                                                              # for the assertions


def test_every_answer_of_the_check_draws_its_row_of_the_table(tmp_path, request):
    """off, none, error, page, unknown: nothing; available: the words and «install»; installed: the words alone;
    a version that looks like markup drawn as its characters."""
    seen = run_pair(tmp_path, request, ("whole",), table)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name in ("off", "none", "error", "page", "unknown"):                 # a failed or empty check
        # Catches: a failed check that says or draws something (the person did not ask for it).
        assert quiet(seen[name]) == SILENT and seen[name]["calls"] == [1, 0], name
    a, i, m = seen["available"], seen["installed"], seen["markup"]           # the three drawn rows
    # Catches: words or a control other than the table's, a sign between them, or the whole words not in the title.
    assert (a["words"], a["parts"], a["control"], a["title"], a["drawn"]) == (AVAILABLE, 2, "install", AVAILABLE, True)
    assert (i["words"], i["parts"], i["control"], i["title"]) == (INSTALLED, 1, None, INSTALLED)
    # Catches: a version drawn as markup (an element made of what the shell sent).
    assert (m["words"], m["markup"], m["control"]) == ("<b>1</b> is available", 0, "install")


async def press_install(person) -> str:
    """A real press on «install», held apart from its release; where the focus is while the button is down."""
    page = person.page                                                       # page 1
    x, y = await until(page, f"(e => e && (r => [r.left + r.width / 2, r.top + r.height / 2])(e.getBoundingClientRect()))({INSTALL})")
    await press(page, x, y)                                                  # down
    held = await page.eval(WHERE)                                            # the focus while it is down
    await release(page, x, y)                                                # up: a click
    return held


async def installs(person, _app) -> dict:
    """The install's paths, one page life each: installed with progress, error, page, none."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await with_host(page); await manager(page)                               # the stand-in, the manager
    await checked(page, OFFERED)                                             # offered
    seen["early"] = await progress(page, "{percent: 10}")                    # before any press
    await page.eval(f"(e => (e.click(), e.click(), 1))({INSTALL})")          # two quick presses on the one control
    seen["asked"] = await line(page)                                         # one call, the control gone
    seen["junk"] = [await progress(page, e) for e in ("{percent: 'x'}", "{percent: NaN}", "{percent: Infinity}", "{}")]
    seen["first"] = await progress(page, "{percent: 42.7}")                  # the first progress event
    await person.shot("update-line-downloading")
    seen["full"] = await progress(page, "{percent: 100}")                    # the last
    seen["installed"] = await answer_install(page, {"state": "installed", "version": "0.1.1"})
    await person.shot("update-line-installed")
    seen["late"] = await progress(page, "{percent: 50}")                     # after the answer
    await again(page); await manager(page); await checked(page, OFFERED)     # a new page life, offered
    await page.eval(TO_LIST); await until(page, f"{WHERE} === 'list'")       # the keys in the list
    await page.eval(WATCH_SAID)                                              # every message from now on
    seen["held"] = await press_install(person)                               # a real press
    seen["error"] = await answer_install(page, {"state": "error", "error": "the download stalled"})
    await asyncio.sleep(0.5)                                                 # any second message
    seen["error-said"] = await page.eval("window.__said")                    # said once
    await again(page); await manager(page)                                   # a new page life
    seen["by-page"] = await checked(page, BY_PAGE)                           # offered by such a package
    await person.shot("update-line-download")
    await page.eval(f"({INSTALL}.click(), 1)")                               # pressed
    seen["page-error"] = await answer_install(page, {"state": "error", "error": "no page"})  # nothing to open
    await page.eval(f"({INSTALL}.click(), 1)")                               # pressed again
    seen["by-page-opened"] = await answer_install(page, {"state": "page", "url": "https://x.example.org/release"})
    await again(page); await manager(page); await checked(page, OFFERED)     # a new page life, offered
    await page.eval(f"({INSTALL}.click(), 1)")                               # pressed
    seen["page"] = await answer_install(page, {"state": "page", "url": "https://x.example.org/release"})
    seen["page-url"] = await page.eval("document.body.innerHTML.includes('x.example.org')")  # never drawn
    await page.eval(f"({INSTALL}.click(), 1)")                               # its page again
    seen["page-again"] = await line(page)                                    # a second call
    await again(page); await manager(page); await checked(page, OFFERED)     # a new page life, offered
    await page.eval(f"({INSTALL}.click(), 1)")                               # pressed
    seen["none"] = await answer_install(page, {"state": "none"})             # an answer the table does not name
    return seen                                                              # for the assertions


def test_the_install_one_call_progress_and_each_answer(tmp_path, request):
    """One press, one call; «available» without the control until the first progress; whole percents; the answers."""
    seen = run_pair(tmp_path, request, ("whole",), installs)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a progress event drawn before any press (the listener is the check's).
    assert (seen["early"]["words"], seen["early"]["control"]) == (AVAILABLE, "install")
    # Catches: two installs from two quick presses, or the control left while one runs, or «downloading» too early.
    assert (seen["asked"]["calls"], seen["asked"]["words"], seen["asked"]["control"]) == ([1, 1], AVAILABLE, None)
    # Catches: a percent that is no finite number drawn.
    assert all((j["words"], j["control"]) == (AVAILABLE, None) for j in seen["junk"])
    # Catches: no percent, or one drawn with its fraction, or past 100.
    assert seen["first"]["words"] == "0.1.1: downloading 42 %" and seen["full"]["words"] == "0.1.1: downloading 100 %"
    # Catches: a control after the version is installed, or a progress event after the answer drawn.
    assert (seen["installed"]["words"], seen["installed"]["control"]) == (INSTALLED, None)
    assert (seen["late"]["words"], seen["late"]["control"]) == (INSTALLED, None)
    # Catches: a press that takes the focus from the list.
    assert seen["held"] == "list"
    # Catches: an error not said, said twice, or the control not brought back.
    assert (seen["error"]["words"], seen["error"]["control"], seen["error"]["said"]) == (AVAILABLE, "install", "the download stalled")
    assert seen["error-said"] == ["the download stalled"]
    # Catches: the `page` answer's words missing, its control gone, its address drawn, or a press that asks nothing.
    assert (seen["page"]["words"], seen["page-url"]) == (PAGE, False)
    assert seen["page-again"]["calls"] == [1, 2]
    # Catches: «install» on a control whose press opens a page: before it (the host says so), after a failure, or after
    # it, where it opens the page again, also for an AppImage whose folder can no longer be written.
    words = {name: (seen[name]["words"], seen[name]["control"], seen[name]["hint"]) for name in
             ("early", "by-page", "page-error", "by-page-opened", "page")}   # what is read, what is offered, the hint
    assert words == {"early": (AVAILABLE, *INSTALLS), "by-page": (AVAILABLE, *DOWNLOADS), "page-error": (AVAILABLE, *DOWNLOADS),
                     "by-page-opened": (PAGE, *OPENS_AGAIN), "page": (PAGE, *OPENS_AGAIN)}
    # Catches: an answer the table does not name drawn otherwise than the line after the check, or said.
    assert (seen["none"]["words"], seen["none"]["control"], seen["none"]["said"]) == (AVAILABLE, "install", "")


async def kept(person, _app) -> dict:
    """The control's node across ten pushes; `off` and `on` again; `off` while an install is pending."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await with_host(page); await manager(page); await checked(page, OFFERED)  # offered
    await page.eval(f"(window.__node = {INSTALL}, 1)")                       # the control's node
    await pushes(page)                                                       # ten pushes
    seen["same"] = await page.eval(f"window.__node === {INSTALL} && window.__node.isConnected")
    await setting(page, "updates", "off"); await asyncio.sleep(0.3)          # the person turns it off
    seen["off"] = await line(page)                                           # removed
    await setting(page, "updates", "on"); await asyncio.sleep(0.3)           # and on again
    seen["on"] = await line(page)                                            # the kept answer, no call
    await again(page); await manager(page); await checked(page, OFFERED)     # a new page life, offered
    await page.eval(f"({INSTALL}.click(), 1)")                               # an install pending
    await setting(page, "updates", "off"); await asyncio.sleep(0.3)          # off meanwhile
    seen["pending-off"] = await answer_install(page, {"state": "installed", "version": "0.1.1"})  # kept, not drawn
    await setting(page, "updates", "on"); await asyncio.sleep(0.3)           # on again
    seen["pending-on"] = await line(page)                                    # the installed line
    return seen                                                              # for the assertions


def test_what_is_kept_across_off_and_on_and_the_control_is_not_rebuilt(tmp_path, request):
    """The same control after ten pushes; `off` removes, `on` draws the kept answer with no call."""
    seen = run_pair(tmp_path, request, ("whole",), kept)                     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line rebuilt at every push (a pressed pointer would lose its element).
    assert seen["same"] is True
    # Catches: a line left with the setting off, lost when it is on again, or a second check asked for it.
    assert quiet(seen["off"]) == SILENT and seen["off"]["calls"] == [1, 0]
    assert (seen["on"]["words"], seen["on"]["control"], seen["on"]["calls"]) == (AVAILABLE, "install", [1, 0])
    # Catches: an install's answer drawn while off, or lost when the setting is on again.
    assert quiet(seen["pending-off"]) == SILENT
    assert (seen["pending-on"]["words"], seen["pending-on"]["control"], seen["pending-on"]["calls"]) == (INSTALLED, None, [1, 1])


ALONE = """(k => k.hidden && k.hasAttribute('data-said') && getComputedStyle(k).display !== 'none'
  && !k.classList.contains('peek'))(document.getElementById('keymenu'))"""   # the message line alone, drawn


async def hidden_menu(person, _app) -> dict:
    """The answer while the menu is hidden: said once; hiding the menu after it: nothing said; the peek draws it."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await with_host(page); await manager(page)                               # the stand-in, the manager
    await setting(page, "quick_commands", "asked")                                # the person hides the menu
    await page.eval(WATCH_SAID)                                              # every message from now on
    seen["arrived"] = await checked(page, OFFERED)                           # the answer arrives while hidden
    seen["alone"] = await until(page, ALONE)                                 # the message line alone
    await person.shot("update-line-said-hidden")
    await pushes(page)                                                       # pushes after it
    seen["said"] = await page.eval("window.__said")                          # once
    await move(page, 720, 450); await move(page, 300, 899)                   # a rest at the bottom edge, far
                                                                             # from the corner's arrow
    seen["peek"] = [await peeked(page, "bottom"), await settled(page, "bottom"), await line(page)]
    await person.shot("update-line-peek")
    await move(page, 720, 450); await gone(page, "bottom")                   # out of it
    await setting(page, "quick_commands", "always")                                 # shown again
    await again(page); await manager(page)                                   # a new page life, the menu shown
    await page.eval(WATCH_SAID)                                              # every message from now on
    seen["shown"] = await checked(page, OFFERED)                             # drawn in the menu
    await setting(page, "quick_commands", "asked"); await asyncio.sleep(0.5)      # hidden after the answer
    seen["hidden-after"] = [await page.eval("window.__said"),
                            await page.eval("document.getElementById('keymenu').hasAttribute('data-said')")]
    return seen                                                              # for the assertions


def test_an_answer_while_the_menu_is_hidden_is_said_once_and_peeked(tmp_path, request):
    """Hidden: said once on the message line alone, the line not drawn, the peek draws it; hidden later: nothing."""
    seen = run_pair(tmp_path, request, ("whole",), hidden_menu)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an answer lost while the menu is hidden, or the line drawn although the menu is not.
    assert (seen["arrived"]["said"], seen["arrived"]["drawn"], seen["alone"]) == (AVAILABLE, False, True)
    # Catches: the answer said again at a later push.
    assert seen["said"] == [AVAILABLE]
    # Catches: a peeked menu without the line or its control.
    found, _done, peek = seen["peek"]                                        # the peek's reading
    assert found is True and (peek["words"], peek["control"], peek["drawn"]) == (AVAILABLE, "install", True)
    # Catches: a message said when the menu is hidden after the answer (the line is in the menu; the peek shows it).
    assert seen["shown"]["said"] == "" and seen["hidden-after"] == [[], False]
