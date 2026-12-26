"""One conversation under two accounts of a CLI (`docs/sessions.md`), as a person moves it in the packaged app, on any
system: the CLI's name in the session's line pressed, the other account chosen, there and back. It is one row all the
time and the same conversation: what was said before is on the screen, and what is said there is on it here again. On
the disk it is one text with a name in each account's folder.

What a run on a machine of the lab says and no other check does: whether that system gives a file a second name, and
what a move does while a program still has the text open. The made-up Claude Code (`tests/windows/fake_claude.py`) finds
a conversation in its own account's folder alone. `person` is the one of `story_macos.py` or `story_windows.py`."""
from __future__ import annotations

import asyncio                                                               # a program that has the text open meanwhile
import json                                                                  # a key in the page's own words; the text's lines
import time                                                                  # how long a move took
from pathlib import Path                                                     # the two names

from tests.e2e.pane_page import command                                      # an account added, as a click adds it
from tests.e2e.test_window import until                                      # a page condition
from tests.native import apart, other_cli, steps                             # a session's name and state; its words on the screen; the page's steps
from tests.native.said import NotSo                                          # something is not as it should be

ACCOUNT = "second"                                                           # what its person calls it, and its folder
WHOSE, LINES = "#whose", "[...document.querySelectorAll('.popup-menu.accounts .popup-line')]"  # the control; its accounts
OTHER = LINES + ".findIndex((e) => !e.querySelector('.popup-end .icon')) + 1"  # the first that is not in use, from 1
MOVE_S = 40.0                                                                # a slow machine's; a person's takes about five
OPEN_S = 3.0                                                                 # longer than a move waits after the end of a session
COUNTS = """((id) => { window.__rows = []; clearInterval(window.__counts); window.__counts = setInterval(() => {
  const n = window.__ade.state().rows.filter((row) => row.key.split('/').pop() === id).length;
  if (window.__rows.at(-1) !== n) window.__rows.push(n); }, 20); return 1; })"""  # how many rows it has, each change
DRAWN = "document.querySelectorAll('#sessions .row').length"                 # on the page


async def lived(person) -> None:
    """There, back, and there and back once more while the text is open."""
    story, page, home = person.story, person.page, person.key                # as each part has them
    with story.step("a second account of the CLI is there"):
        said = await command(page.page, "account-add", {"name": ACCOUNT, "cli": "claude", "folder": str(there(person))})
        if not said["ok"]:
            raise NotSo(said["error"])
        await steps.session_shown(page, home), await asyncio.sleep(apart.ATTACHES_S)  # keys typed while it attaches are lost
        await steps.line_answered(page, "said before")  # in the first account
        await until(page.page, f"document.querySelector('{WHOSE}').classList.contains('opens')", 20.0)  # it can go
    with story.step("the session goes on under the other account: one row, the same conversation"):
        await goes(person), one_text(person, home)
        if person.key == home:
            raise NotSo("it is where it was")
        await steps.reply_read(page, "said before"), await steps.line_answered(page, "said there")  # its words; one more
        await person.both("moved-there")
    with story.step("and back: what was said there is here"):
        await goes(person), one_text(person, home)
        if person.key != home:
            raise NotSo(f"it is {person.key}, and was {home}")
        await steps.reply_read(page, "said there"), await steps.line_answered(page, "said here again")
        await person.both("moved-back")
    with story.step("there and back while a program still has the text open: whole, or taken back in words"):
        for last, line in (("said here again", "while it was open"), ("while it was open", "and once more")):
            holds = asyncio.create_task(held(person, home))                  # from before the press
            await goes(person, may_refuse=True), await holds
            one_text(person, home), await steps.reply_read(page, last)       # drawn: from now on it reads what is typed
            await steps.line_answered(page, line)                            # wherever it is
        if person.key != home:                                               # one of the two was refused
            await goes(person)
        one_text(person, home)
        for line in ("said before", "said there", "said here again", "while it was open", "and once more"):
            await other_cli.shows(page, steps.answered(line))                # nothing was cut
        await person.both("moved-while-open")


async def goes(person, may_refuse: bool = False) -> None:
    """The control pressed, the other account chosen: the session is in the pane under its new key, which `person.key` is
    from then on. It had one row at every look. `may_refuse`: a refusal in words is an answer too."""
    page, before = person.page, person.key
    await until(page.page, f"['done', 'idle'].includes({other_cli.state(before)})", 20.0)  # at rest: nothing is asked
    drawn = await page.page.eval(DRAWN)
    await page.page.eval(f"{COUNTS}({json.dumps(before.rpartition('/')[2])})")  # watched from now on
    await steps.pressed(page, WHOSE)
    line = await until(page.page, OTHER, 5.0)                                # of two, the one it is not in
    begun = time.monotonic()
    await steps.pressed(page, f".popup-menu.accounts > :nth-child({line})")
    asked = await page.page.eval(f"({LINES}[{line - 1}] || {{}}).innerText")  # it closed, or it says what is cut short
    if asked:                                                                # its last turn was still ending
        person.story.fact("the first press says", asked)
        await steps.pressed(page, f".popup-menu.accounts > :nth-child({line})")
    here = f"(k => k && k.split('/').pop() === {json.dumps(before.rpartition('/')[2])} && k)({steps.ATTACHED})"  # its key
    try:
        person.key = await until(page.page, f"((k) => k && k !== {json.dumps(before)} && k)({here})", MOVE_S)
    except AssertionError:
        if not may_refuse:
            raise
        await steps.session_shown(page, before)                              # it is as it was, or it cannot be shown
    words = await page.page.eval("[document.querySelector('#marks').innerText, document.querySelector('#keymenu').innerText]")
    person.story.fact(f"{before} is {person.key}, in seconds", [round(time.monotonic() - begun, 1), words])  # and what is said
    rows, now = await page.page.eval("(clearInterval(window.__counts), window.__rows)"), await page.page.eval(DRAWN)
    if rows != [1] or now != drawn:
        raise NotSo(f"its rows, one look after the other: {rows}; the list had {drawn} and has {now}")


# ---- the disk ----
def there(person) -> Path:
    """The second account's folder."""
    return person.world.home / ACCOUNT


def names(person, home: str) -> "list[Path]":
    """The text of the session `home` in each account, the first one's first."""
    talk = f"{home.rpartition('/')[2]}-"                                     # its conversation begins so
    return [file for folder in (person.world.home / ".claude", there(person)) for file in folder.glob(f"projects/*/{talk}*")]


def one_text(person, home: str) -> None:
    """Two names, one file, nothing set aside beside it, and every line of it whole."""
    files = names(person, home)
    about = [file.stat() for file in files]
    person.story.fact("its text", [[file.name, one.st_ino, one.st_nlink, one.st_size] for file, one in zip(files, about)])
    if len(files) != 2 or any(file.name.count(".") != 1 for file in files):  # `<id>.orphaned-…` has more
        raise NotSo(f"its names are {files}")
    if len({(one.st_ino, one.st_dev) for one in about}) != 1 or {one.st_nlink for one in about} != {2}:
        raise NotSo(f"two texts: {about}")
    for line in files[0].read_text(encoding="utf-8").splitlines():
        json.loads(line)                                                     # one that is cut short is an error


async def held(person, home: str) -> None:
    """A program that has the text open while its session ends and for a while after, and then writes a line more."""
    with open(names(person, home)[0], "a", encoding="utf-8", newline="\n") as file:
        await until(person.page.page, f"!{steps.ATTACHED}", MOVE_S)          # the session has left the pane
        await asyncio.sleep(OPEN_S)
        file.write('{"type": "last-words"}\n')
