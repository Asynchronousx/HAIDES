"""The first words that a press puts in the input of the session that leads (`js/lead`, `begins`), in headless Chrome on the
fake app with the scenes `whole`, `file_pane` and `leading`: what the stand-in of Claude Code read is what counts, byte by
byte. Over a CLI that a file describes: `test_lead_whole_page.py`.

- A press on the sign: the words stand there as one paste, not sent, the keys right behind them; the message says what
  to do. «Tell it again that it leads»: the same words, a space before them.
- With the setting off, the press twice on the line that says what leading means does the same.
- A question open there: it leads, not one byte is read, the reason is said, and the menu has the way.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_lead_words.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.lead_page import LEAD, MENU, allows, in_front, line, menu, named, press_sign
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.test_line_ref import DRAWN, GUIDE, IN_TERM, Read              # the stand-in, and what it read
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.file_pane import APPROVAL                            # a row that waits for a yes

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WORDS = f"You lead my other sessions now, `{named()} lead` says how. I want: ".encode()
PASTE = b"\x1b[200~%s\x1b[201~"
SAYS = "it leads: say what you want done, then ↵"
AGAIN = "Tell it again that it leads"
LED = f"({LEAD} || {{session: null}}).session"


async def written(person, read: Read, seen: dict, name: str) -> None:
    """What a press has just written, the message, and where the keys go then."""
    page = person.page
    seen[name] = [await read.until(b"\x1b[201~"), await until(page, f"{SAID}.startsWith('it leads') && {SAID}"),
                  await page.eval(IN_TERM)]
    await person.type("tests")
    seen[f"{name}, typed"] = await read.until(b"tests")


def test_the_first_words_stand_in_its_input_and_are_not_sent(tmp_path, request):
    async def checks(person, _app):
        await unfolded(person)
        page, seen, read = person.page, {}, Read(tmp_path)
        await in_front(page, GUIDE)
        await until(page, DRAWN)
        read.new()
        await press_sign(page)                                               # the setting is off: what leading means
        await until(page, MENU)
        for _ in range(2):
            await line(page, 2)
            await settle(0.2)
        await until(page, f"{LED} === {json.dumps(GUIDE)}")
        await written(person, read, seen, "first")
        await person.shot("lead-31-words")
        lines = await menu(page)
        await line(page, lines.index(AGAIN))
        await written(person, read, seen, "again")
        await in_front(page, APPROVAL)
        await until(page, DRAWN)
        read.new()
        await press_sign(page)                                               # the lead moves: asked twice
        await press_sign(page)
        await until(page, f"{LED} === {json.dumps(APPROVAL)}")
        seen["asked"] = [await until(page, f"{SAID}.includes('not typed') && {SAID}"), (await read.until(b"You")) or None,
                         AGAIN in await menu(page)]
        await person.shot("lead-32-asked")
        await person.key("Escape")
        await in_front(page, GUIDE)
        await until(page, DRAWN)
        await allows(page, "off"), await allows(page)
        read.new()
        await press_sign(page)                                               # allowed, nobody leads: one press
        await written(person, read, seen, "allowed")
        return seen
    seen = run_pair(tmp_path, request, ("whole", "file_pane", "leading"), checks, tmp=tmp_path)
    print(f"seen: {seen}")
    # Catches: words that are sent, typed twice or as keys; a message that does not say what to do; keys that go elsewhere.
    assert seen["first"] == [PASTE % WORDS, SAYS, True] and seen["first, typed"] == b"tests"
    assert seen["again"] == [PASTE % (b" " + WORDS), SAYS, True] and seen["again, typed"] == b"tests"
    assert seen["allowed"][0].strip(b"\x1b[I").endswith((PASTE % (b" " + WORDS)).strip(b"\x1b[I")), seen["allowed"]
    # Catches: words typed into a question, where a key is an answer; a lead refused for it.
    said, typed, way = seen["asked"]
    assert "answer it first" in said and typed is None and way
