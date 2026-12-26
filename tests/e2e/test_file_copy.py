"""The file pane's copy control, on the fake app with the scenes `files` and `file_copy` in headless Chrome at
1440×900, row 00000002 selected, the clipboard granted and its writes recorded (headless Chrome keeps its own
clipboard: the desktop's is never touched). No session is started.

- One press puts the open file's whole text in the clipboard: its lines joined with `\\n`, so a file ending in one
  newline copies without it, one with none copies whole, a tab and a `\\r` stay; the control answers on itself: its
  icon is `check`, in the accent, and the message line says nothing.
- A changed file and an untracked one, shown as their diff, copy their text on disk, never the diff.
- A file longer than the backend's cap is copied up to the cap: the check, and the line says so in words built here
  from `FILE_MAX_BYTES` (a change of the cap fails this check).
- An empty file, a file that is not text and a deleted one write nothing; no check, the line says why, beginning
  `copy:`.
- A second press while the first waits for its answer does nothing.
- The check's life: a press clears it at its start (a refusal pressed while it shows leaves `copy`); a success clears
  the line an earlier refusal left; a second press while it shows starts its time again; `copy` comes back by itself
  (one wait of at most 3 s, on the control's icon, never on the line).
- The control sits between the path and «file alone», its hint and name `Copy the file`, a 16 px icon in the head's
  own step, dim like its neighbours at rest and under the pointer; the peek's look draws none; the narrow rule keeps it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_file_copy.py [--shots DIR]
"""
import asyncio                                                               # a pause after the answer
import json                                                                  # values written into page scripts
import time                                                                  # how long the check lasted

import pytest                                                                # the `browser` marker

from ade.model.settings import FILE_MAX_BYTES                                # the backend's cap
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.files_menu_page import ready                                  # the row, its tree, the clipboard
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import gone, move, peeked                           # the right edge's peek
from tests.e2e.sign_sizes import BAR                                         # how large a sign is, by its place
from tests.e2e.test_look import ROLE                                         # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.file_copy import BINARY, CRLF, EMPTY, ENDS, LONG, NO_END, TABBED, TEXTS  # the cases

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("files", "file_copy")                                              # the checkout, then the copy's files
LOADER = "billing/config/loader.py"                                          # modified: shown as its diff
PARSER = "billing/config/parser.py"                                          # untracked: shown as its diff
GHOST = "billing/config/legacy.py"                                           # deleted: on no disk
CUT = f"first {FILE_MAX_BYTES // 2 ** 20} MB copied: the file is longer"     # the words of a copy cut at the cap
COPY = "#filepane .file-copy"                                                # the control
MIDDLE = "(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector({}).getBoundingClientRect())"
RESET = ("(() => { window.__writes = []; document.querySelector('#keymenu .said').textContent = ''; "
         "return 1; })()")                                                   # no write and no words yet
WRITTEN = "window.__writes.map((w) => w.length > 200 ? [w.length, w.slice(-60)] : w)"  # a long one by its end
TWICE = f"(c => {{ c.click(); c.click(); return 1; }})(document.querySelector({json.dumps(COPY)}))"  # one tick
PLACE = """(() => { const h = document.querySelector('#filepane .file-head'), box = (e) => e.getBoundingClientRect();
  const name = (e) => e.classList.contains('file-icon') ? 'kind' : e.classList.contains('path') ? 'path'
    : e.classList.contains('file-copy') ? 'copy' : e.classList.contains('file-alone') ? 'alone'
    : e.classList.contains('file-close') ? 'close' : e.className.baseVal || e.className;
  const c = h.querySelector('.file-copy'), a = h.querySelector('.file-alone'), i = c.querySelector('.icon');
  return {order: [...h.children].filter((e) => !e.hidden).map(name), title: c.title,
    label: c.getAttribute('aria-label'), role: c.getAttribute('role'), icon: [i.dataset.icon, box(i).width, box(i).height],
    step: Math.round(box(a).left - box(c).right), gap: parseFloat(getComputedStyle(h).columnGap),
    centres: Math.round((box(a).left + box(a).width / 2) - (box(c).left + box(c).width / 2)),
    tone: [getComputedStyle(i).color, getComputedStyle(a.querySelector('.icon')).color],
    border: getComputedStyle(c).borderTopWidth, words: c.textContent}; })()"""  # the control as drawn
TONE = "getComputedStyle(document.querySelector({} + ' .icon')).color"       # an icon's colour now
ICON = f"(e => e ? e.dataset.icon : null)(document.querySelector({json.dumps(COPY + ' .icon')}))"  # its icon's name
ANSWERED = f"(({SAID}) || ({ICON}) === 'check')"                            # the line said, or the check shown
SHOWN = "(e => !!e && getComputedStyle(e).display !== 'none' && !!e.offsetParent)(document.querySelector({}))"


def joined(text: str) -> str:
    """The file's text as the pane shows it: one final newline left out (the lines' split drops it)."""
    return text[:-1] if text.endswith("\n") else text                        # `a\nb\n` and `a\nb` alike


async def opened(page, path: str) -> str:
    """Open `path` in the file pane, as the Files row's click does; its mode once its head says it."""
    await command(page, "open-file", {"path": path})                         # the shared view's file
    return await until(page, f"(f => f && f.path === {json.dumps(path)} && document.querySelector('#filepane "
                              f".path').textContent === f.path && f.mode)(window.__ade.state().panels.file)", 15)


async def press(person) -> None:
    """One real press on the control's middle."""
    x, y = await person.page.eval(MIDDLE.format(json.dumps(COPY)))           # the control's middle
    await (await person.front()).mouse(x, y)                                 # one real press


async def pressed(person, path: str) -> dict:
    """`path` opened, the control pressed once; its mode, the clipboard's writes, the line's words and the control's
    icon once the answer was handled (the check shown or the line said)."""
    page = person.page                                                       # page 1
    mode = await opened(page, path)                                          # shown, diff or text
    await until(page, f"{ICON} === 'copy'", 3)                               # the last press's check gone by itself
    await page.eval(RESET)                                                   # nothing written or said yet
    await press(person)                                                      # one real press
    await until(page, ANSWERED, 20)                                          # its answer handled
    await asyncio.sleep(0.3)                                                 # a late second write would be here
    return {"mode": mode, "writes": await page.eval(WRITTEN), "said": await page.eval(SAID),
            "icon": await page.eval(ICON)}                                   # for the assertions


async def answer_checks(person) -> dict:
    """The check's life on one control: a success; another file opened while it shows and a refusal pressed; a
    success after the refusal, its line left standing; a second press while the check shows; `copy` back by itself."""
    page, seen = person.page, {}                                             # page 1; what was found
    await opened(page, ENDS)                                                 # a plain file
    await until(page, f"{ICON} === 'copy'", 3)                               # no check left from before
    await page.eval(RESET)                                                   # nothing written or said yet
    await press(person)                                                      # a success
    await until(page, f"{ICON} === 'check'", 20)                             # answered on the control
    await move(page, 720, 450)                                               # the pointer away: the check's own tone
    seen["first"] = [await page.eval(ICON), await page.eval(SAID), await page.eval(TONE.format(json.dumps(COPY))),
                     await page.eval(f"{ROLE}('accent')")]                   # check, no words, in the accent
    await opened(page, EMPTY)                                                # another file while the check shows
    seen["moved"] = await page.eval(ICON)                                    # the control as it is
    await press(person)                                                      # a refusal
    await until(page, SAID, 20)                                              # its words said
    await asyncio.sleep(0.3)                                                 # a late check would be here
    seen["refused"] = [await page.eval(ICON), await page.eval(SAID)]         # cleared at the press, no check
    await opened(page, ENDS)                                                 # a plain file again, the line standing
    await press(person)                                                      # a success after the refusal
    await until(page, f"{ICON} === 'check'", 20)                             # answered on the control
    seen["after"] = await page.eval(SAID)                                    # the refusal's line cleared
    began = time.monotonic()                                                 # the second check seen
    await asyncio.sleep(1.0)                                                 # inside its 1.5 s
    await press(person)                                                      # again while it shows
    await until(page, "window.__writes.length === 3", 20)                    # the third write
    await asyncio.sleep(0.9)                                                 # past the first 1.5 s, inside the new
    seen["still"] = await page.eval(ICON)                                    # its time started again
    seen["back"] = await until(page, f"{ICON} === 'copy'", 3)                # the one wait for the return
    seen["took"] = round(time.monotonic() - began, 1)                        # from the second check to `copy`
    seen["writes"] = await page.eval("window.__writes.length")               # the refusal wrote nothing
    return seen                                                              # for the assertions


async def copy_checks(person, _app) -> dict:
    """Each case pressed in turn; then two presses in one tick."""
    await ready(person)                                                      # the row, its tree, the clipboard
    seen = {path: await pressed(person, path) for path in (ENDS, NO_END, TABBED, CRLF, LOADER, PARSER, GHOST,
                                                            LONG, BINARY, EMPTY)}  # every case, in order
    await person.shot("file-copy-01-pressed")
    page = person.page                                                       # page 1
    await opened(page, ENDS)                                                 # a plain file again
    await page.eval(RESET)                                                   # nothing written or said yet
    await page.eval(TWICE)                                                   # two presses before any answer
    await until(page, ANSWERED, 20)                                          # the first one's answer
    await asyncio.sleep(1.0)                                                 # a second answer would be written
    seen["twice"] = await page.eval("window.__writes.length")                # how many writes
    seen["answer"] = await answer_checks(person)                             # the check's life
    await person.shot("file-copy-03-check")
    return seen                                                              # for the assertions


async def peek_checks(page) -> list:
    """The file put away by `fold`, peeked at the right edge: the copy drawn or not; then back for real."""
    await command(page, "fold")                                              # put away
    await until(page, "window.__ade.state().view.file === null && document.getElementById('filepane').hidden")
    await move(page, 720, 450); await move(page, 1439, 450)                  # rest at the right edge
    await peeked(page, "right")                                              # the look
    look = await until(page, "document.querySelectorAll('#filepane .dline').length > 0 && "
                             f"[{SHOWN.format(json.dumps(COPY))}, {SHOWN.format(json.dumps('#filepane .path'))}]")
    await move(page, 720, 450)                                               # out of it
    await gone(page, "right")                                                # gone
    await command(page, "fold")                                              # the file back for real
    back = await until(page, "!document.getElementById('filepane').hidden && "
                             f"!document.getElementById('filepane').classList.contains('peek') && "
                             f"{SHOWN.format(json.dumps(COPY))}")            # drawn again with the pane
    return [look, back]                                                      # [[copy, path] in the look, back]


async def place_checks(person, _app) -> dict:
    """The head as drawn, its tone at rest and under the pointer, the narrow rule, the peek."""
    await ready(person)                                                      # the row, its tree, the clipboard
    page, seen = person.page, {}                                             # page 1; what was found
    await opened(page, ENDS)                                                 # a file open
    seen["place"] = await page.eval(PLACE)                                   # as drawn at rest
    await person.shot("file-copy-02-head")
    for name in ("copy", "alone"):                                           # each under the pointer
        x, y = await page.eval(MIDDLE.format(json.dumps(f"#filepane .file-{name}")))  # its middle
        await move(page, x, y)                                               # the pointer over it
        await asyncio.sleep(0.4)                                             # past the tone's change
        seen[f"hover-{name}"] = await page.eval(TONE.format(json.dumps(f"#filepane .file-{name}")))
    await move(page, 720, 450)                                               # away
    await page.viewport(1000, 900)                                           # under 1,100 px: the narrow rule
    seen["narrow"] = await until(page, f"document.getElementById('app').hasAttribute('data-file-narrow') && "
                                       f"[{SHOWN.format(json.dumps(COPY))}, "
                                       f"{SHOWN.format(json.dumps('#filepane .file-alone'))}]")
    await page.viewport(1440, 900)                                           # back
    await until(page, "!document.getElementById('app').hasAttribute('data-file-narrow')")
    seen["peek"] = await peek_checks(page)                                   # the look, then back
    return seen                                                              # for the assertions


def test_one_press_copies_the_whole_file(tmp_path, request):
    """Each case of the copy, and one press at a time."""
    seen = run_pair(tmp_path, request, SCENES, copy_checks)                  # one run
    print(f"seen: {json.dumps(seen['answer'], ensure_ascii=False)}")         # the check's life, before it is judged
    # Catches: the final newline added or doubled, a tab or a `\r` lost, the lines joined with no separator; a
    # success said at the bottom (the person: «"file copied" isn't that visible») instead of on the control.
    for path in (ENDS, NO_END, TABBED, CRLF):                                # the plain files
        assert seen[path] == {"mode": "text", "writes": [joined(TEXTS[path])], "said": "", "icon": "check"}, path
    # Catches: the diff copied in place of the file, or a changed or untracked file refused.
    for path in (LOADER, PARSER):                                            # shown as their diff
        assert seen[path] == {"mode": "diff", "writes": [f"made-up content of {path}"], "said": "",
                              "icon": "check"}, path
    # Catches: a deleted file's refusal dropped, said in other words than the page's refusals, or answered by a check.
    ghost = seen[GHOST]                                                      # on no disk
    assert ghost["mode"] == "diff" and ghost["writes"] == [] and ghost["icon"] == "copy"  # as its diff; nothing written
    assert ghost["said"].startswith("copy: ") and GHOST in ghost["said"]     # the refusal, said as the page says one
    # Catches: a cut file copied as if whole, its cut not said, or no check although it was written.
    cut = joined(TEXTS[LONG].encode()[:FILE_MAX_BYTES].decode())             # what the backend read, as shown
    assert seen[LONG] == {"mode": "text", "writes": [[len(cut), cut[-60:]]], "said": CUT, "icon": "check"}
    # Catches: a note or an empty file written as text (an empty clipboard), nothing said, or a check for no write.
    assert seen[BINARY] == {"mode": "text", "writes": [], "said": f"copy: {BINARY}: not text", "icon": "copy"}
    assert seen[EMPTY] == {"mode": "text", "writes": [], "said": "copy: the file is empty", "icon": "copy"}
    # Catches: a second press while the first waits writing a second time.
    assert seen["twice"] == 1
    life = seen["answer"]                                                    # the check's life
    # Catches: the check in another tone than the accent once the pointer left, or a success that still speaks.
    assert life["first"][:2] == ["check", ""] and life["first"][2] == life["first"][3], life["first"]
    # Catches: a check kept through a press that was refused (it would say «copied» over a refusal).
    assert life["moved"] == "check" and life["refused"] == ["copy", "copy: the file is empty"]
    # Catches: a refusal's line left standing beside the check of a later success.
    assert life["after"] == ""
    # Catches: a second press whose check ends with the first's 1.5 s (two timers), or a check that never goes.
    assert life["still"] == "check" and life["back"] is True and 1.5 <= life["took"] <= 4.0, life
    assert life["writes"] == 3                                               # two successes and the press again


def test_the_control_sits_in_the_head(tmp_path, request):
    """The control's place, its words, its look, the narrow rule and the peek."""
    seen = run_pair(tmp_path, request, SCENES, place_checks)                 # one run
    place = seen["place"]                                                    # as drawn at rest
    # Catches: the control placed elsewhere in the head, a second one, or the Markdown switch shown for a plain file.
    assert place["order"] == ["kind", "path", "copy", "alone", "close"]
    # Catches: a control with no name for a screen reader, or a hint that says something else.
    assert [place["title"], place["label"], place["role"]] == ["Copy the file", "Copy the file", "button"]
    # Catches: another icon, another size, a step of its own instead of the head's, a label or a border.
    assert place["icon"] == ["copy", BAR, BAR] and place["step"] == place["gap"] == 8 and place["centres"] == 32
    assert place["words"] == "" and place["border"] == "0px"
    # Catches: an accent or a tone of its own at rest or under the pointer.
    assert place["tone"][0] == place["tone"][1] and seen["hover-copy"] == seen["hover-alone"]
    # Catches: the copy hidden with «file alone» by the narrow rule.
    assert seen["narrow"] == [True, False]
    # Catches: the copy drawn on the peek's look, or not drawn again once the file is back.
    assert seen["peek"] == [[False, True], True]
