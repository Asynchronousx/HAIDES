"""The numbers of the Diff tab's lines, pressed: the place goes into the session's own input, on both sides of the change,
on the fake app with the scenes `whole` and `file_pane` (its stand-in records every byte it reads), then in a session of
another coding CLI. No session is started.

- An added or an unchanged line gives `path:line`, a removed one its old number and «(before the change)»; the head of the
  file is not folded by it, and the session is back in sight with the keys, nothing sent.
- A range has both its ends in one file and on one side: another file's line, or the other side's, starts it again.
- By keys: one stop of Tab after the heads; the arrows go through every unfolded file; ↵ presses. A push of the panel keeps
  the keys and the mark.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_diff_ref.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # a range's modifier
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a page's command; a pause
from tests.e2e.test_line_ref import CHANGED, DRAWN, GUIDE, IN_TERM, SCENES, Read, pasted  # what the program reads
from tests.e2e.test_reader_cli import OPEN, TITLE                            # another CLI's program rests; what opens it
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.two_views_page import press as press_on                       # a real press on an element
from tests.fakes.clis.described import KEY as OTHERS                         # the session of another CLI

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OTHER = "docs/style.md"                                                      # another changed file
ITS_SCENES = ("tests.fakes.clis.described", "tests.fakes.clis.described_diff")  # the made-up CLI; its folder's changes
NUMBER = """((path, line, old) => { const s = [...document.querySelectorAll('.diff-file')].find((e) => e.dataset.path === path);
  const g = s && [...s.querySelectorAll('.gutter[data-line]')].find((e) => e.dataset.line === String(line) && Boolean(e.dataset.old) === old);
  if (!g) return null; g.scrollIntoView({block: 'center'}); const r = g.querySelector('.line-no').getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                 # where a line's number stands, in view
HERE = "(e => e.matches('.gutter') ? [e.dataset.file, e.dataset.line, Boolean(e.dataset.old), e.title] : [e.className || e.id])(document.activeElement)"
MARKED = "[...document.querySelectorAll('.gutter.marked')].map((e) => [e.dataset.file, e.dataset.line])"  # the first of a range
GROUP = ("(e => [e.innerText.trim(), e.getAttribute('aria-expanded'), document.querySelectorAll('#diff-tab .diff-files .diff-head').length])"
         "(document.querySelector('#diff-tab .diff-other'))")               # the group's line, whether it is open, the files below
LINES = """((path) => { const s = [...document.querySelectorAll('.diff-file')].find((e) => e.dataset.path === path);
  return !s ? [] : [...s.querySelectorAll('.dline')].map((e) => { const g = e.querySelector('.gutter'); return [g.dataset.line || null, Boolean(g.dataset.old),
    e.classList.contains('del') ? '-' : e.classList.contains('add') ? '+' : ' ', g.textContent]; }); })"""  # each line's number


async def diff_of(page, *paths: str) -> None:
    """The Diff tab, these files unfolded, their lines drawn."""
    assert (await command(page, "tab", {"tab": "diff"}))["ok"]               # the tab
    for path in paths:                                                       # each
        assert (await command(page, "diff-unfold", {"path": path, "unfolded": True}))["ok"], path
        await until(page, f"{LINES}({json.dumps(path)}).length > 0")         # drawn


async def press(person, path: str, line: int, old: bool = False, shift: bool = False) -> None:
    """A real press on a line's number."""
    place = await until(person.page, f"{NUMBER}({json.dumps(path)}, {line}, {json.dumps(old)})")  # in view
    await (await person.front()).mouse(*place, modifiers=SHIFT if shift else 0)  # pressed


async def by_pointer(person, read: Read, seen: dict) -> None:
    """Both sides, a range, one that begins again in another file or on the other side."""
    page = person.page                                                       # the page
    await diff_of(page, CHANGED, OTHER)                                      # two files
    lines = seen["lines"] = await page.eval(f"{LINES}({json.dumps(CHANGED)})")  # what is drawn
    new = [int(n) for n, _old, kind, _text in lines if kind != "-"]; gone = [int(n) for n, _old, kind, _text in lines if kind == "-"]
    seen["numbers"] = [new, gone]                                            # each side's
    for name, line, old in (("new", new[0], False), ("old", gone[0], True)):  # each side
        await diff_of(page, CHANGED, OTHER); read.new()                      # back from the session; nothing of before
        await press(person, CHANGED, line, old)                              # one press
        seen[name] = [await read.until(b"\x1b[201~"), await page.eval(IN_TERM), await page.eval(SAID)]  # typed, in sight
    await diff_of(page, CHANGED, OTHER); read.new()                          # once more
    await press(person, CHANGED, new[0], shift=True); seen["marked"] = await page.eval(MARKED)  # lit
    await person.shot("diff-ref-01-marked")
    first = await page.eval(f"Number({LINES}({json.dumps(OTHER)}).find(([n, old]) => n && !old)[0])")  # another file's line
    await press(person, OTHER, first, shift=True); seen["other file"] = [await page.eval(MARKED), read.new()]  # begun again there
    await press(person, CHANGED, gone[0], old=True, shift=True); seen["other side"] = await page.eval(MARKED)  # and here
    await press(person, CHANGED, gone[-1], old=True, shift=True); seen["old range"] = await read.until(b"\x1b[201~")
    await diff_of(page, CHANGED, OTHER); read.new()                          # a range of the new side
    await press(person, CHANGED, new[-1], shift=True); await press(person, CHANGED, new[0], shift=True)
    seen["range"] = await read.until(b"\x1b[201~")                           # in order


async def by_keys(person, read: Read, seen: dict) -> None:
    """The keys on a number: the arrows over the files, a push, ↵."""
    page = person.page                                                       # the page
    await diff_of(page, CHANGED, OTHER)                                      # two files
    await page.eval("(document.querySelector('.gutter[data-line][tabindex]').closest('.diff-file').nextElementSibling.firstChild.focus(), 1)")
    await person.key("Tab", SHIFT); seen["tab"] = await page.eval(HERE)      # back from the next file's head: one stop
    await person.key("End"); seen["end"] = await page.eval(HERE)             # the last file's last line
    await person.key("Home"); await person.key("ArrowDown"); seen["down"] = await page.eval(HERE)  # the second line
    await person.key("Enter", SHIFT); seen["key mark"] = await page.eval(MARKED)  # marked
    await page.eval("(document.querySelector('#diff-tab .diff-files').wasThere = true)")  # this drawing
    await page.eval("window.__ade.widget().input('\\x05', true)"); await settle(1.2)  # a file written on the disk
    seen["redrawn"] = [await page.eval("!document.querySelector('#diff-tab .diff-files').wasThere"), await page.eval(HERE), await page.eval(MARKED)]
    await person.key("Escape"); await person.key("ArrowDown"); read.new()    # the mark goes; the next line
    at = await page.eval(HERE); await person.key("Enter")                    # pressed
    seen["enter"] = [at, await read.until(b"\x1b[201~"), await page.eval(IN_TERM)]


def test_a_number_of_the_diff_puts_its_place_in_the_sessions_input(tmp_path, request):
    """Every value read once, then judged."""
    tmp = tmp_path / "app-tmp"; tmp.mkdir()                                  # the app's own folder goes there
    read = Read(tmp)                                                         # what its stand-ins read

    async def checks(person, _app) -> dict:
        """Every step in one window."""
        seen: dict = {}                                                      # what was found
        await unfolded(person, GUIDE); await until(person.page, DRAWN)       # the guide selected, attached
        await by_pointer(person, read, seen); await by_keys(person, read, seen)  # both ways
        return seen                                                          # for the assertions
    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False, default=repr)}")     # every value, before any is judged
    new, gone = seen["numbers"]                                              # each side's numbers
    # Catches: a line with no number to press, a removed line's number taken for one of the file as it is, a gutter whose
    # text moved.
    assert all(n and old == (kind == "-") and text.strip().split()[0] == n for n, old, kind, text in seen["lines"])
    # Catches: a press that types nothing, sends, folds the file or leaves the session out of sight; an old line told as a
    # new one.
    assert seen["new"] == [pasted(f"{CHANGED}:{new[0]} "), True, ""]         # as in the file pane
    assert seen["old"] == [pasted(f"{CHANGED}:{gone[0]} (before the change) "), True, ""]  # said
    # Catches: a range over two files or two sides, one written backwards.
    assert seen["marked"] == [[CHANGED, str(new[0])]] and seen["other file"][0][0][0] == OTHER and seen["other file"][1] == b""
    assert len(seen["other file"][0]) == 1 and seen["other side"] == [[CHANGED, str(gone[0])]]
    assert seen["old range"] == pasted(f"{CHANGED}:{gone[0]}-{gone[-1]} (before the change) ")
    assert seen["range"] == pasted(f"{CHANGED}:{new[0]}-{new[-1]} ")
    # Catches: numbers that no key reaches, arrows that stop at a file's end, the keys or the mark lost at a push.
    assert len(seen["tab"]) == 4 and "in the session's input" in seen["tab"][3]  # a number, with its hint
    assert len(seen["end"]) == 4 and seen["end"][0] != seen["down"][0] and len(seen["key mark"]) == 1  # another file's
    assert seen["redrawn"][0] is True and seen["redrawn"][1][:3] == seen["down"][:3] and seen["redrawn"][2] == seen["key mark"]
    (path, line, old, _hint), typed, there = seen["enter"]                   # by ↵
    assert typed == pasted(f"{path}:{line} " + ("(before the change) " if old else "")) and there is True


def test_the_same_in_a_session_of_another_cli(tmp_path, request):
    """Would catch: a place that only Claude Code's sessions are given, or one that is sent."""
    async def body(person, _app) -> list:
        """Its program in a real terminal, its folder's changes, one press on each side."""
        page = person.page                                                   # the page
        await unfolded(person, GUIDE)                                        # the list, the panels
        await command(page, "select", {"session": OTHERS}); await press_on(person, TITLE); await until(page, OPEN, 20)
        await diff_of(page); await until(page, "!!document.querySelector('#diff-tab .diff-other')")  # its folder's changes
        out = [[await page.eval(GROUP)]]                                     # its CLI tells no file of its own
        for _ in range(2):                                                   # folded, and open again
            await press_on(person, "#diff-tab .diff-other"); out[0].append(await page.eval(GROUP))
        for old in (False, True):                                            # each side
            await diff_of(page, CHANGED)                                     # its Diff tab
            line = await page.eval(f"Number({LINES}({json.dumps(CHANGED)}).find(([n, old]) => old === {json.dumps(old)})[0])")
            await press(person, CHANGED, line, old); await settle(0.8)       # one press
            out.append([line, await page.eval("window.__ade.screen()"), await page.eval(IN_TERM), await page.eval(SAID)])
        return out                                                           # for the assertions
    group, new, old = run_pair(tmp_path, request, (*SCENES, *ITS_SCENES), body)  # one run
    print(json.dumps([group, new, old], ensure_ascii=False))                 # every value, before any is judged
    # Catches: what the session has just written called another's change and put out of sight, or a group that no press folds.
    assert group == [["changes in this folder (9 files)", "true", 9], ["changes in this folder (9 files)", "false", 0],
                     ["changes in this folder (9 files)", "true", 9]]
    assert f"{CHANGED}:{new[0]}" in new[1].replace("\n", "") and new[2:] == [True, ""]  # in its own input
    assert f"{CHANGED}:{old[0]} (before the change)" in old[1].replace("\n", "") and old[2:] == [True, ""]  # likewise
