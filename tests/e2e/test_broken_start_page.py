"""What a person sees when a CLI does not answer, in headless Chrome on the real backend with stand-in CLIs.

S1. A Claude Code that hangs: the page is there, and its first screen says that no answer came yet, never an empty list.
S2. A Codex that hangs, added in the form: the form answers in words within 5 s, and the account is there.
S3. A session asked of it: after 10 s the wait is said though the list is folded away and New session is over the window;
    no row and no empty terminal comes of it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_broken_start_page.py
"""
import asyncio                                                               # a start that is not waited for
import json                                                                  # a word in a page's script
import time                                                                  # how long a person waits

import pytest                                                                # the `browser` marker

from tests.api.broken_start_rig import Computer                              # the person's computer
from tests.e2e.person import AutoPerson                                      # the page, as they use it

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SEEN = """(() => { const words = %s; return [...document.querySelectorAll('body *')].some((el) =>
  el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && el.getBoundingClientRect().width > 9
  && el.getBoundingClientRect().height < 60 && el.textContent.includes(words)
  && el.contains(document.elementFromPoint(el.getBoundingClientRect().x + 4, el.getBoundingClientRect().y + 8))); })()"""


async def seen(person: AutoPerson, words: str, seconds: float) -> bool:
    """Whether these words are on the screen within `seconds`, with nothing over them."""
    end = time.monotonic() + seconds
    while not await person.page.eval(SEEN % json.dumps(words)):
        if time.monotonic() >= end:
            await person.shot("not-there")                                   # what is
            return False
        await asyncio.sleep(0.1)
    return True


def looked(computer: Computer, tmp_path, look) -> None:
    """The app started, its page open for `look(person)`, and all of it ended."""
    try:
        computer.typed("--no-window")

        async def body():
            person = AutoPerson(computer.address(), tmp_path / "pictures", tmp_path / "chrome")
            await person.start()
            try:
                assert await person.wait_ready()
                await look(person)
            finally:
                await person.stop()
        asyncio.run(body())
    finally:
        computer.typed("--stop")


def test_a_cli_that_hangs_at_the_start_is_said_on_the_first_screen(tmp_path):
    # Catches: a window that comes up only when the CLI is given up; an empty list told as «no session».
    async def look(person):
        assert await seen(person, "No answer from Claude Code yet", 3)
        assert await seen(person, "What you had is kept.", 0)
    looked(Computer(tmp_path, "exec sleep 97"), tmp_path, look)


def test_a_session_asked_of_a_cli_that_hangs_is_waited_for_in_words(tmp_path):
    # Catches: «adding…» for 22 s; «starting…» for minutes with nothing else on the screen; the wait said only in a list
    # that is folded away.
    computer = Computer(tmp_path)
    computer.program("codex", "exec sleep 97")

    async def look(person):
        send = await asyncio.to_thread(computer.window)
        began = time.monotonic()
        added = (await asyncio.to_thread(send, "account-add", cli="codex", name=""))["result"]
        assert time.monotonic() - began < 5 and "no answer from Codex" in added["problem"], added
        asked = asyncio.create_task(asyncio.to_thread(
            send, "start", folder=str(computer.home / "work"), prompt="x", source="codex"))
        await person.key("n")                                                # New session, over the whole window
        assert await seen(person, "Codex has not answered for 10 s", 14)
        await person.key("Escape")                                           # the message goes with a key
        assert not asked.done() and [row["name"] for row in computer.ask("state")["rows"]] == []  # no empty terminal
        await asyncio.to_thread(computer.typed, "--stop")                    # it is not waited for: `tests/usecases`
        await asyncio.wait([asked])                                          # its answer, or none
        assert asked.exception() is not None or not asked.result()["ok"]
    looked(computer, tmp_path, look)
