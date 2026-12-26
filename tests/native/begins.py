"""A session whose CLI still asks whether the folder is trusted when the app is closed: at the next start its row says «not
begun yet», a press on it asks the same again, a yes sends the first prompt, once. And the size that a CLI's program is
told: the made-up one (`tests/programs/made_up_asker.py`) reads it early in its start and hears of no other for a moment, as
real ones do, so its first page is whole only when it was told the page's own.

Told around the end of the app in the story of each system: `asks` before it, `again` after it."""
from __future__ import annotations

import asyncio                                                               # a pause between two looks
import json                                                                  # a key in an expression; what happened to the CLI
import re                                                                    # the size in its last row
import time                                                                  # a bound

from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.test_window import until                                      # a page's condition
from tests.native import other_cli, steps, world                             # the page's controls; the program put on the machine
from tests.native.said import NotSo                                          # something is not as it should be

NAME, LABEL, PROMPT = "asker", "Asker", "mend the bill"                      # as its file has them; its person's first words
FILE = world.TESTS / "programs" / f"{NAME}.toml"                             # what its person writes for the app
ASKS, SAID = "Do you trust the contents", f"You said {PROMPT}"               # its question; its answer
FILES_S = 8.0                                                                # a slow machine's git; a person's takes a part of one
NOT_BEGUN = "not begun yet"                                                  # the row's words
SIZE = "(() => { const s = window.__ade.size(); return [s.cols, s.rows]; })()"  # the page's
WHOLE_S = 1.0                                                                # well within the app's own bound for a second try, 2 s
DRAWN_AT = re.compile(r"drawn at (\d+)x(\d+)")                               # its last row


async def asks(person) -> None:
    """The CLI put on the machine; a session of it that asks. The first session is shown again."""
    person.asks = ""                                                         # none yet
    with person.story.step("a session is started whose CLI asks whether the folder is trusted; its first page is whole"):
        world.put(person.world.other.parent, NAME, world.TESTS / "programs" / "made_up_asker.py")  # beside the others
        clis, folder = person.world.settings / "clis", person.world.folder.parent / "new here"
        for one in (clis, folder, person.world.home / f".{NAME}"):           # its own folder, as its first start makes it
            one.mkdir(parents=True, exist_ok=True)
        (clis / f"{NAME}.toml").write_text(FILE.read_text(encoding="utf-8"), encoding="utf-8")
        for name, args in (("account-add", {"name": LABEL, "cli": NAME}),
                           ("start", {"folder": str(folder), "prompt": PROMPT, "source": LABEL, "select": True})):
            said = await command(person.page.page, name, args)     # as a click sends it
            if not said["ok"]:
                raise NotSo(said["error"])
        person.asks = said["result"]["key"]
        await waits(person)
        await person.both("asks-for-trust")
        await steps.session_shown(person.page, person.key)


async def again(person) -> None:
    """In a later life of the app: not begun, begun by a press and a yes. The first session is shown again."""
    if not person.asks:                                                      # said above
        return
    with person.story.step("after the app was closed its row says «not begun yet»; a press asks again, a yes begins it"):
        page = person.page.page
        await steps.list_shown(person.page)
        words = await until(page, f"(({row(person)} || {{}}).words || '').startsWith({json.dumps(NOT_BEGUN)}) && "
                                  f"document.querySelector({json.dumps(steps.row(person.asks))}).innerText", 15.0)
        person.story.fact("the row of the session that had not begun", words)
        if (now := happened(person, "start")) != [["--", PROMPT]]:           # the app started it by itself
            raise NotSo(f"it was started before anybody pressed it: {now}")
        await person.both("not-begun-yet")
        await steps.session_shown(person.page, person.asks), await waits(person)  # by its row
        if happened(person, "sent"):
            raise NotSo("the prompt was sent before the yes")
        await steps.pressed(person.page, "#term"), await person.page.key("Enter")  # yes
        await other_cli.shows(person.page, SAID)
        await until(page, f"{other_cli.state(person.asks)} === 'done'", 20.0)
        await whole(person), await person.both("begun")
        if happened(person, "sent") != [PROMPT]:
            raise NotSo(f"sent: {happened(person, 'sent')}")
        await steps.session_shown(person.page, person.key)
        await files_read(person)


async def files_read(person) -> None:
    """The files of the first session's folder are listed again soon after another folder was looked at."""
    begun = time.monotonic()
    try:
        await until(person.page.page, f"/notes\\.txt\\s+M/.test({steps.FILES})", FILES_S)
    finally:
        person.story.fact("the files of the first session's folder were read after, in seconds", round(time.monotonic() - begun, 1))


async def waits(person) -> None:
    """Its question is on the screen, drawn for this page's size, and its row calls the person."""
    await other_cli.shows(person.page, ASKS)
    await until(person.page.page, f"{other_cli.state(person.asks)} === 'blocked'", 20.0)
    await whole(person)


async def whole(person) -> None:
    """What it drew has the page's size, to the last row."""
    begun = time.monotonic()
    while True:
        text, size = await person.page.screen(), await person.page.page.eval(SIZE)
        found, took = DRAWN_AT.findall(text), round(time.monotonic() - begun, 2)
        if (right := found == [tuple(map(str, size))] and text.count("a row") == size[1] - 2) or took > WHOLE_S:
            break
        await asyncio.sleep(0.05)
    person.story.fact("its screen was drawn at, the page is, after so many seconds", [found, size, took])
    if not right:
        raise NotSo(f"its page is not whole: {text!r}, for {size}")


def row(person) -> str:
    """Its row, as pushed to the page."""
    return f"window.__ade.state().rows.find((row) => row.key === {json.dumps(person.asks)})"


def happened(person, what: str) -> list:
    """Each thing of that kind that the program wrote down, in every run of it."""
    lines = (person.world.home / f".{NAME}" / "happened").read_text(encoding="utf-8").splitlines()
    return [one[what] for one in map(json.loads, lines) if what in one]
