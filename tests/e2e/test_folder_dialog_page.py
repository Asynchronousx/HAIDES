"""The folder button in the list of `in` opens the system's folder dialog (in the person's words: «the folder button
should open the explorer to select it»). On the fake app in headless Chrome at 1440×900, the dialog made up
(`tests/fakes/folder_dialog.py`; no helper runs, no window opens). With the scene `folders` (a dialog there): the
control's hint is «Choose a folder…»; a press says «choosing a folder…» and asks with the field's text, a second press
meanwhile says «the folder dialog is already open», the chosen folder is taken at once, as the person reads it, and
reaches `start` as absolute; a cancel says nothing and leaves the list as it was; a failure says «the folder dialog could
not open». With no scene (no dialog): no control is drawn.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_dialog_page.py [--shots DIR]
"""
import asyncio                                                               # pauses

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import choose                                     # a press in each choice row
from tests.e2e.new_session_page import NEW, holds                            # the panel as drawn
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_folder_complete import FIELD                             # what the field holds
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition
from tests.start_choice import CHOICE                                        # every start's model and effort

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SENT = """(() => { window.__sent = []; const f = window.fetch; window.fetch = (url, opts) => {
  try { const b = JSON.parse((opts && opts.body) || 'null');
    if (b && (b.name === 'pick-folder' || b.name === 'start')) window.__sent.push([b.name, b.args]); }
  catch (e) {} return f(url, opts); }; return 1; })()"""                     # what the page sends, kept
NOTE = "document.querySelector('.folder-said').dataset.line"                 # the words under the field
CONTROL = """(() => { const c = document.querySelector('.panel-new .other-box .browse');
  return c && !c.hidden && c.offsetParent ? [c.title, c.getAttribute('aria-label')] : null; })()"""  # drawn, or not


async def open_panel(page) -> None:
    """The new-session panel, as `+` opens it, with the list of `in` open."""
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    now = await holds(page, "p.lines.length > 1")                            # open
    if now["open"] != "in":
        await page.eval("(document.querySelector('#panel .choice-fold[data-row=in]').click(), 1)")
    await holds(page, "p.open === 'in'"); await asyncio.sleep(0.3)           # drawn


async def with_dialog(person, app) -> dict:
    """Chosen (held a second, pressed twice), started; then a cancel; then a failure."""
    page, seen, browse = person.page, {}, ".panel-new .other-box .browse"    # the page; what was found; the control
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, "window.__ade.state().settings.folder_dialog === true")  # the start's check, pushed
    await open_panel(page); seen["control"] = await page.eval(CONTROL)
    await page.eval(SENT)                                                    # from here
    await click(person, ".other-folder"); await person.type("~/work/")       # where the dialog opens
    await click(person, browse)                                              # opened: held a second
    seen["choosing"] = await until(page, f"{NOTE} === 'choosing a folder…' && {NOTE}", 3.0)
    await click(person, browse)                                              # a second press meanwhile
    seen["again"] = await until(page, f"{NOTE} === 'the folder dialog is already open' && {NOTE}", 3.0)
    now = await holds(page, "p.open === null"); seen["chosen"] = [now["folder"], now["focus"]]
    await person.shot("folder-dialog-chosen")
    await choose(person, CHOICE["model"], CHOICE["effort"])                  # a start says both
    await person.key("Enter")                                                # start there
    seen["started"] = await until(page, "window.__sent.find((s) => s[0] === 'start')", 5.0)
    seen["asked"] = await page.eval("window.__sent.filter((s) => s[0] === 'pick-folder').map((s) => s[1])")
    await until(page, "document.getElementById('panel').hidden", 15.0)       # the launch shows: the panel closes
    await open_panel(page); before = await page.eval(NOTE)                   # again
    await click(person, browse)                                              # an empty field: a cancel
    await until(page, f"{NOTE} === 'choosing a folder…'", 3.0)
    await until(page, f"{NOTE} !== 'choosing a folder…'", 5.0)
    seen["cancel"] = [await page.eval(NOTE) == before, await page.eval(FIELD), (await page.eval(NEW))["open"]]
    await click(person, browse)                                              # a failure
    seen["failed"] = await until(page, f"{NOTE} === 'the folder dialog could not open' && {NOTE}", 5.0)
    seen["asked-empty"] = await page.eval("window.__sent.filter((s) => s[0] === 'pick-folder').map((s) => s[1])")
    return seen                                                              # for the assertions


async def without_dialog(person, app) -> dict:
    """No dialog on this machine: no control."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await open_panel(page); await person.shot("folder-dialog-none")
    return {"control": await page.eval(CONTROL), "state": await page.eval("window.__ade.state().settings.folder_dialog")}


def test_the_folder_button_opens_the_systems_dialog(tmp_path, request):
    """The folder button, with a dialog."""
    seen = run_pair(tmp_path, request, ("folders",), with_dialog)            # one run
    assert seen["control"] == ["Choose a folder…"] * 2                       # catches: the control without its hint
    # Catches: a press that says nothing while the dialog is open, a second dialog opened meanwhile, or its words.
    assert (seen["choosing"], seen["again"]) == ("choosing a folder…", "the folder dialog is already open")
    # Catches: the chosen folder drawn absolute (`in` shows folders as read), or a second press asked for to take it.
    assert seen["chosen"] == ["~/work/zephyr", "new-first-prompt"]
    # Catches: a start sent `~/…` (start takes an absolute folder), or the field's text not given to the dialog.
    assert seen["started"] == ["start", {"folder": "/home/user/work/zephyr", **CHOICE}]  # the two chosen
    assert seen["asked"] == [{"start": "~/work/"}, {"start": "~/work/"}]
    # Catches: a cancel that says something, takes something or closes the list; a failure in raw words; an empty field
    # sent as a folder to open at (the dialog opens in the home).
    assert seen["cancel"] == [True, "", "in"] and seen["failed"] == "the folder dialog could not open"
    assert seen["asked-empty"][-2:] == [{}, {}]


def test_no_control_where_there_is_no_dialog(tmp_path, request):
    """The folder button, with no dialog (no greyed control)."""
    seen = run_pair(tmp_path, request, (), without_dialog)                   # the default fakes: none
    assert seen == {"control": None, "state": False}                         # catches: a dead control where none exists
