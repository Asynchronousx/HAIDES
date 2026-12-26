"""The page where the backend serves the third system's paths, in headless Chrome at 1440×900 on the fake app (the scene
`diff_listed`): a path is held with `/` everywhere and written with `\\` only where it leaves the page. The harness puts
the system's name into every pushed state as it arrives, with one listed path of another drive, and a stand-in for the
host window's folder dialog (`Page.addScriptToEvaluateOnNewDocument`, as `test_shell_bridge_page.py` does); no hook in
the page. The backend is the fake app's: what it does with such paths is `tests/usecases/test_third_paths.py`'s.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_third_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import WRITES, clipboard_on                         # the clipboard, its writes kept
from tests.e2e.files_menu_page import choose, press, unfold                  # a Files row's menu, its folder
from tests.e2e.new_session_page import press_line                            # a real press on a value
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.resume_page import OPEN_NEW                                   # `+`
from tests.e2e.shell_tab_page import SENT_ARGS                               # each command the page sends, kept
from tests.e2e.test_diff import guide_diff                                   # the guide's Diff tab, drawn
from tests.e2e.test_settings import click                                    # a real click on an element
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.update_page import again                                      # a new page life

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SERVED = """const parse = JSON.parse; JSON.parse = (text, ...more) => { const v = parse(text, ...more);
  if (v && v.type === 'state') { v.state.host = 'windows'; const diff = v.state.panels.diff;
    if (diff) diff.listed = diff.listed.map((p) => p.replace(/^\\/elsewhere/, 'D:/elsewhere')); } return v; };
window.__host = []; window.adeHost = { chooseFolder: (start) => { window.__host.push(start);
  return Promise.resolve({ path: null }); } };"""                            # and the host window's dialog: cancelled
FILE = "window.__ade.state().view.file"                                      # the file pane's path, as pushed
ROOT = "window.__ade.state().panels.files.root"                              # the folder Files shows, as pushed
ROWS = "document.querySelectorAll('.diff-entry.listed').length"              # the listed rows drawn
NESTED = "docs/style.md"                                                     # a file of the scene, one folder down
GUIDE = "0000000d"                                                           # the guide's row
IN_TERM = "document.querySelector('#term').contains(document.activeElement)"  # the keys are the session's
TAKEN = """[['F4', 115], [' ', 32]].map(([key, keyCode]) => { const event = new KeyboardEvent('keydown',
  { key, keyCode, altKey: true, bubbles: true, cancelable: true }); document.activeElement.dispatchEvent(event);
  return event.defaultPrevented; })"""                                       # Alt+F4, Alt+Space: taken by the page, or left
OPENED = "window.__sentArgs.filter(([name]) => name === 'open-file').map(([, args]) => args.path)"  # the files asked for


async def leaving(person, _app) -> dict:
    """Both copies of a file's path, a press on each listed row, the folder the dialog opens at."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": SERVED})  # every push names the third system
    await again(page)                                                        # from the page's first one
    await until(page, "window.__ade.state().host === 'windows'", 10)         # named
    await guide_diff(person)                                                 # the manager, the Diff tab drawn
    await clipboard_on(person)                                               # granted
    await page.eval(WRITES)                                                  # each write kept
    await page.eval(SENT_ARGS)                                               # and each command
    await until(page, "document.querySelectorAll('#files .tree-line').length > 0", 10)  # the tree drawn
    await unfold(person, "docs")                                             # its folder opened
    seen["root"] = await page.eval(ROOT)                                     # held with `/`
    for label in ("Copy path", "Copy relative path"):                        # the menu's two copies
        assert await press(person, NESTED), label                            # opened on the row
        await choose(person, label)                                          # chosen
    seen["copied"] = await until(page, "window.__writes.length === 2 && window.__writes", 5.0)  # both
    await click(person, ".diff-listed-line")                                 # the listed rows opened
    await until(page, f"{ROWS} === 2", 5.0)                                  # drawn
    await click(person, ".diff-entry.listed", "D:/elsewhere/x.py")           # on another drive
    await click(person, ".diff-entry.listed", "ignored.log")                 # in the checkout
    await until(page, f"{FILE} === 'ignored.log'", 5.0)                      # the file pane
    seen["opened"] = await page.eval(OPENED)                                 # what the two presses asked for
    await page.eval(OPEN_NEW); await until(page, "!!document.querySelector('.panel-new .choice-fold')")  # New session
    await press_line(person, "in")                                           # its list: the keys in its field
    await person.type("~/work/")                                             # where the dialog opens
    await click(person, ".panel-new .other-box .browse")                     # asked
    seen["asked"] = await until(page, "window.__host.length === 1 && window.__host", 5.0)  # the start it was given
    return seen                                                              # for the assertions


def test_a_path_is_written_the_systems_way_only_where_it_leaves_the_page(tmp_path, request):
    """The two copies, the listed rows and the folder dialog, in one run."""
    seen = run_pair(tmp_path, request, ("diff_listed",), leaving)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: a copied path with `/`, which a program there may refuse, or one turned inside the page too.
    assert seen["root"] == "/home/user/guide"                                # as the page holds it
    assert seen["copied"] == ["\\home\\user\\guide\\docs\\style.md", "docs\\style.md"]  # as it leaves
    # Catches: a file of another drive asked of the checkout (its row opened a pane that says «not there»).
    assert seen["opened"] == ["ignored.log"]                                 # the other press asked for nothing
    # Catches: the desktop's own dialog opened at a path it does not read.
    assert seen["asked"] == ["\\home\\user\\work\\"]


async def window_keys(person, _app) -> dict:
    """Alt+F4 and Alt+Space pressed in a session's terminal, on the first system, then on the third; there and here,
    whether the page's widget wraps the line of its cursor again."""
    page, seen = person.page, {}                                             # the page; what was found
    for name in ("first", "third"):                                          # the fake app's own; then every push names it
        await unfolded(person, GUIDE)                                        # a session attached
        await click(person, "#term")                                         # the keys are the session's
        await until(page, IN_TERM, 5.0)                                      # they are
        seen[name] = await page.eval(TAKEN)                                  # who took each
        seen[f"{name} wraps"] = await page.eval("window.__ade.widget().options.reflowCursorLine")  # as it was told
        await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": SERVED})  # the third from here
        await again(page)                                                    # a new life
        await until(page, "window.__ade.state().host === 'windows'", 10)     # named
    return seen                                                              # for the assertion


def test_the_keys_of_the_window_itself_are_left_to_the_system_in_a_session(tmp_path, request):
    # Catches: Alt+F4 sent to the session as bytes while its window stays open: that system closes a window only when
    # no one in it has taken the press. (On the first the desktop takes both before a program sees them.) Or a widget
    # that nobody told of the console that stands between, there: a command is drawn over a prompt longer than the pane.
    seen = run_pair(tmp_path, request, ("whole",), window_keys)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    assert seen == {"first": [True, True], "third": [False, False],          # the widget's; the system's
                    "first wraps": False, "third wraps": True}               # as xterm is; as it was told
