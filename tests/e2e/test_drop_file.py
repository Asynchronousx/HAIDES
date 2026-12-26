"""Files dropped on the session's terminal, on the fake app with the scenes `whole` and `file_pane` in headless Chrome
at 1440×900: their paths go into the session's own input, each as a paste of its own, never sent. What the stand-in
read is what counts: its recording, byte by byte. The files are real, dropped by the browser itself
(`Input.dispatchDragEvent`); where each lies is said by a stand-in `adeHost`, as the host window says it. No session is
started.

- Two files, one with a space in its name: both paths, in quotes, two pastes; the keys in the session; no page left
  for the file.
- On a session that has just come into the pane the file waits until its screen has stood for two seconds: a CLI that
  was just woken takes the path of a picture for words. It is typed then.
- Refused, not one byte read: a session that waits for an approval, a name that holds a line's end, a file the desktop
  gives no path for.
- A session of a CLI that does not tell each of its questions, as Codex and Pi: the path goes in as well, and is refused
  only while it says that it waits.
- Not taken, so that the pointer shows it: a file over the rest of the page, a text dragged over the terminal, any file
  without a host window that says where it lies.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_drop_file.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press
from tests.e2e.test_line_ref import DRAWN, GUIDE, IN_TERM, SCENES, Read      # the stand-in's screen; what it read
from tests.e2e.test_reader_cli import OPEN, STATE, TITLE                     # another CLI's session: its row, what opens it
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.clis.described import KEY                                   # that session
from tests.fakes.scenes.file_pane import APPROVAL                            # the row that waits

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOST = """window.adeHost = {chooseFolder: () => Promise.resolve({path: null}),
  filePath: (file) => file.name === 'nowhere.png' ? '' : '/home/user/' + file.name.replace('-end', '\\n')}"""  # as shell/preload.js
SCREEN = "window.__ade.screen()"                                             # what the terminal shows
WATCH = """(() => { window.__over = []; window.addEventListener('dragover', (e) => window.__over.push(e.defaultPrevented)); })()"""
AT = "((id) => { const r = document.getElementById(id).getBoundingClientRect(); return [r.left + r.width / 2, r.top + 60]; })"


async def drag(person, over: str, files: list, text: str = "") -> bool:
    """`files` (or a text) dragged over the region `over` and let go there; whether the page would take them."""
    page = await person.front()                                              # in front
    x, y = await page.eval(f"{AT}({json.dumps(over)})")                      # inside the region
    items = [{"mimeType": "text/plain", "data": text}] if text else []       # a text's drag
    data = {"items": items, "files": [str(f) for f in files], "dragOperationsMask": 1}  # a copy
    for kind in ("dragEnter", "dragOver"):                                   # onto it, over it
        await page.send("Input.dispatchDragEvent", {"type": kind, "x": x, "y": y, "data": data})
    taken = await until(page, "window.__over.length > 0") and await page.eval("window.__over.splice(0).at(-1)")
    await page.send("Input.dispatchDragEvent", {"type": "drop" if taken else "dragCancel", "x": x, "y": y, "data": data})
    return taken                                                             # what the pointer shows


async def checks_of(person, read: Read, folder) -> dict:
    """Every step in one window."""
    seen, page = {}, person.page                                             # what was found; the page
    files = {name: folder / name for name in ("a plan.pdf", "1.png", "two-end.txt", "nowhere.png")}  # on the disk
    for path in files.values():                                              # each
        path.write_text("made-up")                                           # never read
    await unfolded(person, GUIDE)                                            # the guide selected, attached
    await until(page, f"{DRAWN} && window.__ade.widget().modes.bracketedPasteMode")  # its input
    await page.eval(WATCH)                                                   # what each drag is told
    seen["no-host"] = await drag(person, "term", [files["1.png"]])           # the page in a browser
    await page.eval(f"(() => {{ {HOST}; }})()")                              # the host window's bridge from now on
    seen["list"] = await drag(person, "sessions", [files["1.png"]])          # not the terminal
    seen["text"] = await drag(person, "term", [], text="made-up")            # not a file
    await page.eval("document.getElementById('sessions').focus()")           # the keys elsewhere
    read.new()                                                               # nothing of before
    seen["taken"] = await drag(person, "term", [files["a plan.pdf"], files["1.png"]])  # two at once
    seen["typed"] = await read.until(b"1.png' \x1b[201~")                    # the last one
    seen["after"] = [await page.eval(IN_TERM), await page.eval(SAID), await page.eval("document.documentElement.dataset.state")]
    await person.shot("drop-01-typed")
    await drag(person, "term", [files["two-end.txt"]])                       # a line's end in its name
    seen["name"] = [await until(page, SAID), (await read.until(b"two")) or None]  # said, not a byte
    await drag(person, "term", [files["1.png"], files["nowhere.png"]])       # one of them lies nowhere
    seen["nowhere"] = [await until(page, f"{SAID}.includes('path') && {SAID}"), (await read.until(b"1.png")) or None]
    await click_row(person, APPROVAL)                                        # the session that waits
    await until(page, f"window.__ade.state().terminal.session === {json.dumps(APPROVAL)} && {DRAWN}")
    read.new()                                                               # nothing of before
    await drag(person, "term", [files["1.png"]])                             # a digit could approve
    seen["approval"] = [await until(page, f"{SAID}.includes('approval') && {SAID}"), (await read.until(b"1")) or None]
    await click_row(person, GUIDE)                                           # the guide again: its screen is new
    await until(page, f"window.__ade.state().terminal.session === {json.dumps(GUIDE)} && {DRAWN}"
                      " && window.__ade.widget().modes.bracketedPasteMode && !window.__ade.state().terminal.card")
    read.new()                                                               # nothing of before
    await drag(person, "term", [files["1.png"]]); await settle(0.8)          # at once
    seen["just there"] = [b"1.png" in read.new(), b"'/home/user/1.png' " in await read.until(b"1.png' \x1b[201~")]
    return seen                                                              # for the assertions


async def on_another(person, file) -> dict:
    """A session of the made-up CLI, whose file has no `waits`: while it asks for an approval, then at rest."""
    seen, page = {}, person.page                                             # what was found; the page
    await unfolded(person, GUIDE)
    await command(page, "select", {"session": KEY}); await click(person, TITLE); await until(page, OPEN, 20)
    await until(page, "window.__ade.widget().modes.bracketedPasteMode")      # its input takes a paste as one piece
    await page.eval(WATCH); await page.eval(f"(() => {{ {HOST}; }})()")      # what each drag is told; the host window
    await person.click_cell(3, 3); await person.type("permission 1"); await person.key("Enter")
    await until(page, f"{STATE}.waiting_for === 'permission prompt'", 10)    # it says so
    await drag(person, "term", [file])
    seen["asks"] = [await until(page, f"{SAID}.includes('approval') && {SAID}"), await page.eval(SCREEN)]
    await person.click_cell(3, 3); await person.key("y"); await until(page, f"{STATE}.status === 'idle'", 10)  # it rests
    await drag(person, "term", [file])
    seen["rests"] = await until(page, f"{SCREEN}.includes('1.png') && {SCREEN}")
    await settle(0.8)                                                        # a line that was sent would be at work
    seen["said"] = [await page.eval(SAID), await page.eval(IN_TERM), await page.eval(f"{STATE}.status")]
    await person.shot("drop-02-another-cli")
    return seen                                                              # for the assertions


def test_a_cli_that_does_not_tell_every_question_is_given_the_path(tmp_path, request):
    # Catches: a file dropped on a session of Codex's or Pi's refused at rest too; one typed into the approval it shows.
    file = tmp_path / "1.png"
    file.write_text("made-up")                                               # never read
    seen = run_pair(tmp_path, request, (*SCENES, "tests.fakes.clis.described"), lambda person, app: on_another(person, file))
    print(f"seen: {seen!r}")                                                 # every value, before any is judged
    assert seen["asks"][0] == "not typed: this session needs approval: answer it first" and "1.png" not in seen["asks"][1]
    assert "'/home/user/1.png'" in seen["rests"] and seen["said"] == ["", True, "idle"], seen  # there, and not sent


def test_a_dropped_file_puts_its_path_in_the_sessions_input_and_sends_nothing(tmp_path, request):
    # Catches: a file opened in place of the page, a path typed as keys or with a line's end, two files in one paste,
    # in which some CLIs see no picture, a
    # drop that goes past the rule and answers an approval, a pointer that promises what the drop does not do.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()                                                              # made first
    seen = run_pair(tmp_path, request, SCENES, lambda person, app: checks_of(person, Read(tmp), tmp_path), tmp=tmp)
    print(f"seen: {seen!r}")                                                 # every value, before any is judged
    assert [seen["no-host"], seen["list"], seen["text"]] == [False] * 3      # the pointer says no
    assert seen["taken"] is True                                             # and here yes
    assert seen["typed"] == (b"\x1b[200~'/home/user/a plan.pdf' \x1b[201~"
                             b"\x1b[200~'/home/user/1.png' \x1b[201~")      # a paste each, in order; nothing after
    assert seen["after"] == [True, "", "ready"]                               # the keys there; nothing said; the page still here
    assert seen["name"] == ["not typed: the file's name holds a control character", None]
    assert seen["nowhere"] == ["not typed: the desktop gives no path for what was dropped", None]
    assert seen["approval"] == ["not typed: this session needs approval: answer it first", None]
    # Catches: a picture that Codex, just woken, takes for a text; one that is lost while it waits.
    assert seen["just there"] == [False, True], seen
