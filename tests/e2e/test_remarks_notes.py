"""What a note and a refusal say on the page, on the fake app with the scene
`whole` in headless Chrome. The row «split the config reader», whose folder is gone, says so in the app's words in
Files, the Diff tab and the pane's note (no `Errno`, no `/home/`), the system's text on hover; its Diff tab says «not
a git repository» once. A handle dragged by a fractional distance is kept as a whole number and nothing is said. The
page's one helper says a refusal's command name once, whether or not the error already begins with it. The Files
label is the same element after two pushes (a click between press and release is not lost). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_remarks_notes.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_layout import drag                                       # real pointer events on a handle
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GONE_ROW = "0000000c"                                                        # «split the config reader», /home/user/books
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
TEXT = "document.querySelector({!r}).innerText"                              # a region's words as drawn
HELPER = """import('./js/keymenu.js').then((m) => typeof m.refused !== 'function' ? 'no helper' : [
  m.refused('widths', "widths: argument 'bar' must be an integer, not 365.8"),
  m.refused('size', 'must be from 9 to 32, not 99'),
  m.refused('size', 'size: must be from 9 to 32, not 99'),
  m.refused('open', "open-file: argument 'path' must be text", 'open-file'),
  m.refused('open', 'a.py: no such file or folder in the checkout', 'open-file'),
])"""                                                                        # a made-up answer of each kind


async def gone_folder(person, seen: dict) -> None:
    """The row whose folder is gone: Files, the pane's note, then its Diff tab."""
    page = person.page                                                       # the page
    await unfolded(person, GONE_ROW)                                         # selected, the wings shown
    seen["files"] = await until(page, "(() => { const p = document.querySelector('#files .problem'); "
                                      "return p && p.innerText.trim() && [p.innerText, p.title]; })()")  # said, on hover
    seen["note"] = await page.eval(TEXT.format(".term-note"))                # the pane's own words
    await person.shot("remarks-notes-01-files")
    await page.eval(COMMAND.format("tab", '{tab: "diff"}'))                  # the Diff tab
    seen["diff"] = await until(page, "(() => { const t = document.getElementById('diff-tab').innerText; "
                                     "return t.includes('nothing to compare') && t; })()")  # its summary drawn
    await person.shot("remarks-notes-02-diff")
    await page.eval(COMMAND.format("tab", '{tab: "session"}'))               # back


async def fractional_drag(person, seen: dict) -> None:
    """The bar's handle dragged by 10.37 px: the width kept is a whole number, and nothing is said."""
    page = person.page                                                       # the page
    seen["bar-before"] = await page.eval("window.__ade.state().view.widths.bar")  # never dragged
    await drag(page, "handle-bar", 10.37)                                    # a fraction of a pixel too
    seen["bar-after"] = await until(page, "(() => { const w = window.__ade.state().view.widths.bar; "
                                          "const said = document.querySelector('#keymenu .said').textContent; "
                                          "return (w !== null || said) && [w, said]; })()")  # kept, or refused


async def files_head(person, seen: dict) -> None:
    """The Files label is built once: the same element after two pushes."""
    page = person.page                                                       # the page
    await page.eval("(window.__label = document.querySelector('#files .label'), 1)")  # the element now
    for _ in range(2):                                                       # two pushes of the shared view
        before = await page.eval("window.__ade.state().view.branch_shown")   # as pushed
        await page.eval(COMMAND.format("toggle-branch", "{}"))               # the other way
        await until(page, f"window.__ade.state().view.branch_shown !== {str(before).lower()}")  # pushed and drawn
    seen["same-label"] = await page.eval("document.querySelector('#files .label') === window.__label")


async def notes_checks(person, app) -> dict:
    """The checks in the order a person meets them."""
    seen = {}                                                                # what was found
    await gone_folder(person, seen)                                          # the folder gone; no repository
    await fractional_drag(person, seen)                                      # a fractional drag
    seen["helper"] = await person.page.eval(HELPER)                          # the name said once
    await files_head(person, seen)                                           # a lost click
    return seen                                                              # for the assertions


def test_notes_say_the_apps_words_and_a_drag_is_kept(tmp_path, request):
    """The notes on the page, the helper, the Files head."""
    seen = run_pair(tmp_path, request, ("whole",), notes_checks)             # one run
    files, files_raw = seen["files"]                                         # the note; its hover
    # Catches: `the session's folder is gone: [Errno 2] No such file or directory: '/home/user/books'`.
    assert files == "the session's folder is gone"                          # the app's words alone
    assert files_raw == "[Errno 2] No such file or directory: '/home/user/books'"  # the system's, on hover
    for region in (seen["note"], seen["diff"]):                              # the pane's note, the Diff tab
        assert "Errno" not in region and "/home/" not in region, region      # neither the error nor the path
    # Catches: `not a git repository: nothing to compare /home/user/books: not a git repository`.
    assert seen["diff"].count("not a git repository") == 1, seen["diff"]     # said once
    # Catches: `widths: widths: argument 'bar' must be an integer, not 370.37…` and the drag not kept.
    assert seen["bar-before"] is None and seen["bar-after"] == [370, ""]     # 360 + 10.37, rounded; nothing said
    assert seen["helper"] == ["widths: argument 'bar' must be an integer, not 365.8",  # as it is: named already
                              "size: must be from 9 to 32, not 99",          # the page's word before it
                              "size: must be from 9 to 32, not 99",          # named already: not twice
                              "open-file: argument 'path' must be text",     # the command's own name
                              "open: a.py: no such file or folder in the checkout"]  # the page's word
    # Catches a click lost between press and release: the label rebuilt at every push.
    assert seen["same-label"] is True
