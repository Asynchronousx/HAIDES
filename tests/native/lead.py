"""One session leads the others (`docs/sessions.md`), as a person has it in the packaged app, on any system: allowed in
Settings at the second press, given by a press on the sign, which puts the first words in its input and sends nothing;
then the session runs `haides` by the shells that a coding CLI may use there, gives an order, reads the answer, sends it
back and reads the better one. Another session that runs the same command is no lead. The person's own session of Claude Code takes an order while it stands in
the pane, where one terminal alone can show it. Nobody may lead any more, and it ends.

What a run on a machine of the lab says and no other check does: whether a session's own shell finds the packaged app's
`haides` there, and whether its call is told apart by the variable that its CLI sets.

The CLI is the one of `tests/contract/test_lead_whole.py` (`tests/programs/made_up_talker.py`). `person` is the one of
`story_macos.py` or `story_windows.py`."""
from __future__ import annotations

import asyncio                                                               # a moment in which nothing may be typed
import json                                                                  # its record, its commands; a key in the page's own words
from pathlib import Path                                                     # folders

from tests.e2e.cdp import CTRL                                               # a key held
from tests.e2e.lead_page import LEAD, SETTING, press_sign                    # who leads, as pushed; the setting; the sign pressed
from tests.e2e.pane_page import command                                      # an account added, a session started: as a click sends them
from tests.e2e.settings_page import click, into_view                         # a press on a value of a setting
from tests.e2e.test_window import until                                      # a page condition
from tests.native import steps, world                                        # the page's controls; the program put among the person's
from tests.native.apart import ATTACHES_S, home                              # keys typed too early are lost; none out
from tests.native.said import NotSo                                          # something is not as it should be
from tests.windows.fake_claude import KICKED                                 # what a terminal says that was pushed out

NAME, LABEL = "talker", "Talker"                                             # as its file says
FILE = world.TESTS / "programs" / f"{NAME}.toml"                             # what its person writes for the app
SETTINGS, BOX = ".tb-settings", ".settings-box-control"                      # the menu's control; the setting's group
VALUES, NOBODY, PICKED = f"{SETTING} .settings-btn", "nobody", "one you pick"  # its line's; two of them, as worded
ASKED = f"document.querySelector('{BOX} .settings-asked').textContent"       # what the first press says
ALLOWS = "window.__ade.state().settings.values.control"                      # `off`, `on` or `any`, as pushed
SIGNS = "[...document.querySelectorAll('.lead-ctl')].filter((e) => e.getClientRects().length)"  # drawn ones
LIT = f"{SIGNS}.filter((e) => e.classList.contains('on')).length"            # of one that leads
GREY = f"{SIGNS}.length > 0 && {LIT} === 0"                                  # he stays, for the next time
ORDER, TYPED = "tell me a better answer", "typed there afterwards"           # to the person's own session; what they type then
PANE = "(() => { const t = window.__ade.state().terminal; return [t.session, t.alive, t.card]; })()"  # what is in it
READ = f"({LEAD} || {{ given: [] }}).given.some((one) => one.state === 'read' && one.order === 2)"  # the better answer
ROUND = ("lead", "tell", "read 1", "lead", "tell", "read 2")                 # its commands, in their order


async def lived(person) -> None:
    """The setting, the sign, a whole round, a session that is no lead, the end."""
    story, page = person.story, person.page                                  # as each part has them
    await home(person)                                                       # a step failed before: the pane shows all
    with story.step("Settings lets the session that is picked lead the others at the second press, not at the first"):
        first, second = await two(person)                                    # with their answers
        await allowed(person)                                                # as a person does it
    with story.step("a press on the sign over a session gives it the control and sends nothing"):
        before = said(person, first)                                         # its CLI's own record
        await steps.session_shown(page, first), await press_sign(page.page)  # the one in the pane
        await until(page.page, f"({LEAD} || {{}}).session === {json.dumps(first)}", 10.0)  # it leads
        await asyncio.sleep(1.5)                                             # long enough for a line that would come
        if (now := said(person, first)) != before:                           # something was sent
            raise NotSo(f"the press sent: {now[len(before):]}")
        await person.both("leads")                                           # the sign
    with story.step("the session runs `haides` itself: an order, its answer, sent back, the better one read"):
        try:
            words = "the work done"                                          # the first words stand there already
            story.fact("what its person adds to the first words", words), await say(person, first, words)
            await until(page.page, READ, 90.0), await rests(person, first)    # nobody at the keys; its last command has ended
        finally:
            ran = commands(person, first)                                    # which shell, what it found
            story.fact("the commands of the session that leads", ran)
            await person.both("a-round")
        orders = [text.splitlines()[-1] for kind, text in said(person, second) if kind == "asked"][1:]  # after its first
        if orders != ["write it", "send back: not good enough"] or [one["code"] for one in ran] != [0] * len(ROUND):
            raise NotSo(f"the orders: {orders}; the commands: {ran}")        # one twice, or one that failed
    with story.step("another session that runs the same command is not taken for it"):
        await refused(person, second)                                        # its own id
        if await page.page.eval(f"{LEAD}.session") != first:                 # unchanged
            raise NotSo("the control went to the session that asked")
    if person.key:                                                           # its CLI is there
        with story.step("the person's own session takes an order while it stands in the pane, and is shown there again"):
            await in_the_pane(person, first)
    with story.step("nobody in Settings is one press, and ends it: the sign is grey, the session's command is refused"):
        await chosen(person, NOBODY)
        await until(page.page, f"{ALLOWS} === 'off' && {LEAD} === null && {GREY}", 10.0)  # all of it
        await closed(person), await refused(person, first)                   # it knows the words, and has no control
    if person.key:
        await steps.session_shown(page, person.key)                          # as the next part expects


# ---- the person's own session ----
async def in_the_pane(person, first: str) -> None:
    """The one that leads gives it an order at its person's word; it works for another account, which is asked first: the
    yes comes when the session is in the pane, as nobody else can show it. Answered once, by its own record; the pane
    has it again by itself, and a line typed there is answered."""
    page, key = person.page, person.key                                      # as each line has them
    (person.world.folder.parent / "led" / "order.txt").write_text(ORDER, encoding="utf-8")  # in the folder of the one that leads
    before = len(commands(person, first))                                    # so many so far
    await say(person, first, f"Run `haides tell {key} --file order.txt`")
    await until(page.page, f"(({LEAD} || {{}}).needs || {{}}).session === {json.dumps(key)}", 40.0)  # the question
    person.story.fact("the command that gives it", commands(person, first)[before:])
    await steps.session_shown(page, key), await asyncio.sleep(ATTACHES_S)    # its one terminal is the pane's
    asked = await page.page.eval(f"{LEAD}.needs")                            # as the menu has it
    await done(person, "lead-yes", {"session": key, "kind": asked["kind"]})  # and as its first line sends it
    try:
        await until(page.page, f"{LEAD}.given.some((one) => one.session === {json.dumps(key)} && "
                               "['answered', 'read'].includes(one.state))", 60.0)  # by its CLI's own record
        if not await page.wait_screen(lambda text: ORDER in text, 20.0):     # drawn again, without a press
            raise NotSo("the pane does not show the order")
        await until(page.page, f"JSON.stringify({PANE}) === {json.dumps(json.dumps([key, True, None], separators=(',', ':')))}", 20.0)
    finally:
        person.story.fact("the pane after the order", [await page.page.eval(f"({LEAD} || {{}}).given"), await page.page.eval(PANE), (await page.screen())[-200:]])
        await person.both("an-order-in-the-pane")
    if KICKED in await page.screen():                                        # the words of the terminal that was pushed out
        raise NotSo("the pane shows the session as one that was opened elsewhere")
    await steps.line_answered(page, TYPED)                                   # it has the keys
    asked_there = asked_of(person, key)
    if [sum(one.endswith(line) for one in asked_there) for line in (ORDER, TYPED)] != [1, 1]:       # twice, or never
        raise NotSo(f"what was asked there: {asked_there}")
    await until(page.page, f"!{LEAD}.given.some((one) => one.session === {json.dumps(key)} && one.state !== 'read')", 60.0)
    await rests(person, first)                                               # it has read the answer, and said so


def asked_of(person, key: str) -> "list[str]":
    """What the made-up Claude Code was asked in a session, by its own record."""
    talks = (person.world.home / ".claude" / "projects").glob(f"*/{key.rpartition('/')[2]}*.jsonl")  # under any folder's name
    entries = [json.loads(line) for file in talks for line in file.read_text(encoding="utf-8").splitlines()]
    return [one["message"]["content"] for one in entries if one.get("type") == "user"]


# ---- the CLI ----
async def two(person) -> "tuple[str, str]":
    """The CLI put on the machine, described by its person and added as an account; two sessions of it, answered."""
    person.talks = {}                                                        # what each was asked first
    made, clis = world.talker(person.world.other.parent), person.world.settings / "clis"  # beside the others
    clis.mkdir(parents=True, exist_ok=True)
    (clis / f"{NAME}.toml").write_text(FILE.read_text(encoding="utf-8"), encoding="utf-8")  # as it comes with the source
    record(person).mkdir(exist_ok=True)                                      # its own folder, as its first start makes it
    person.story.fact("the CLI", str(made))
    await done(person, "account-add", {"name": LABEL, "cli": NAME})
    return await started(person, "plan"), await started(person, "wait")      # the one that will lead, the one that works


async def started(person, prompt: str) -> str:
    """A session of it that has answered `prompt`; its key."""
    folder = person.world.folder.parent / "led"                              # apart from the checkout: an order is a file there
    folder.mkdir(exist_ok=True)
    key = (await done(person, "start", {"folder": str(folder), "prompt": prompt, "source": LABEL, "select": True}))["key"]
    await until(person.page.page, f"{steps.ATTACHED} === {json.dumps(key)}", 30.0)  # its terminal
    await rests(person, key)
    person.talks[key] = prompt                                               # no other session of it began so
    return key


async def done(person, name: str, args: dict) -> dict:
    """A command as a click sends it, which must work: what it gives."""
    said = await command(person.page.page, name, args)                       # the table's answer
    if not said["ok"]:
        raise NotSo(said["error"])
    return said["result"]


async def rests(person, key: str) -> None:
    """Its turn is over."""
    await until(person.page.page, f"window.__ade.state().rows.some((row) => row.key === {json.dumps(key)} && "
                                  "row.state === 'done')", 40.0)             # as pushed


def record(person) -> Path:
    """Where that CLI keeps what was said."""
    return person.world.home / ".talker"                                     # its usual folder


def lines(person, key: str, kind: str) -> "list[dict]":
    """One of its files of a session, which is known there by the CLI's own id: found by its first line."""
    for file in record(person).glob("*.jsonl"):                              # each session's record
        if json.loads(file.read_text(encoding="utf-8").partition("\n")[0])["text"] == person.talks[key]:  # this one
            wanted = file.with_suffix(kind)                                  # beside it
            return [json.loads(line) for line in wanted.read_text(encoding="utf-8").splitlines()] if wanted.exists() else []
    raise NotSo(f"no record of the session that was asked {person.talks[key]!r}")  # it was never answered


def said(person, key: str) -> "list[tuple[str, str]]":
    """What was asked and said in a session, by its CLI's own record."""
    return [(one["type"], one["text"]) for one in lines(person, key, ".jsonl")]


def commands(person, key: str) -> "list[dict]":
    """The commands that a session ran: by which shell, with which code, what they said first."""
    return lines(person, key, ".ran")


async def say(person, key: str, words: str) -> None:
    """Its person's own line in a session."""
    page = person.page
    await steps.session_shown(page, key), await steps.pressed(page, "#term")  # its keys
    await page.type(words), await page.key("Enter")


async def refused(person, key: str) -> None:
    """The session runs `haides lead` at its person's word, and is told no."""
    before = len(commands(person, key))                                      # so many so far
    await say(person, key, "Run `haides lead`")
    for _ in range(100):                                                     # its shell takes a moment
        if len(ran := commands(person, key)) > before:
            break
        await asyncio.sleep(0.2)
    person.story.fact("haides lead of a session that does not lead", ran[before:])  # its words
    if len(ran) != before + 1 or ran[-1]["code"] == 0:                       # it did not run, or it was answered
        raise NotSo(f"it is not refused: {ran[before:]}")
    await rests(person, key)


# ---- the setting ----
async def allowed(person) -> None:
    """The one that is picked may, at the second press: the first one says what it allows, and changes nothing."""
    page = person.page.page                                                  # the setting as pushed, as drawn
    await chosen(person, PICKED)
    words = await until(page, ASKED, 5.0)                                    # said under the line
    person.story.fact("the first press says", words)
    if (now := await page.eval(ALLOWS)) != "off" or await page.eval(LIT):  # it is on already
        raise NotSo(f"one press sets it: {now}")
    await person.both("asked-twice")
    await click(person.page, VALUES, PICKED)
    await until(page, f"{ALLOWS} === 'on'", 5.0), await closed(person)


async def chosen(person, value: str) -> None:
    """Settings opened by its control in the menu, a value of the setting pressed."""
    page = person.page
    if not await page.page.eval(f"!!document.querySelector({json.dumps(SETTINGS)}).getClientRects().length"):
        await page.key("q", CTRL)                                            # the menu comes when it is asked for
    await steps.pressed(page, SETTINGS)
    await into_view(page.page, VALUES, value)
    await click(page, VALUES, value)


async def closed(person) -> None:
    """The panel closed by Esc."""
    await person.page.key("Escape"), await until(person.page.page, steps.CLOSED, 5.0)
