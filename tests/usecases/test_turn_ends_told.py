"""A turn that ended is told once, whichever word its CLI has for it, and one that died with its program is told as failed:
the words of each CLI as they were recorded (`tests/fixtures/terminal-cuts.json`), given to a session nobody looks at.
"""
import asyncio                                                               # one loop a test
import json                                                                  # the recordings
import re                                                                    # a word among them
from pathlib import Path                                                     # where they are

import pytest                                                                # the tables

from tests.usecases.held_app_rig import HeldApp                              # the app over a made-up CLI

CUTS = json.loads((Path(__file__).parents[1] / "fixtures" / "terminal-cuts.json").read_text())["cuts"]
SAID = re.compile(r"\x1b\]7501;(state=[^\x07\x1b]*)(?:\x07|\x1b\\)")          # one word of a program
ASKED = ["needs", "finished"]                                                # an approval, then the turn's end


def told(app: HeldApp, key: str) -> "list[str]":
    """The kinds of the notices about one session, in their order."""
    return [event["kind"] for event in app.hub.state()["events"] if event["key"] == key]


def shown(app: HeldApp, key: str) -> "tuple[str, str]":
    """What its row says, and its dot."""
    return next((row["words"], row["tone"]) for row in app.rows() if row["key"] == key)


async def behind(app: HeldApp) -> str:
    """A session at work that nobody looks at, its key: another one is in front."""
    front = await app.started()
    app.says("state=done")
    await app.passes(1)
    key = await app.started()
    await app.do("select", session=front, open=True)
    await app.passes(1)
    return key


@pytest.mark.parametrize("name, kinds, tone", [
    ("codex-approval", [*ASKED, "finished"], "ready"), ("agy-approval", ASKED, "ready"),
    ("opencode-approval", ASKED, "ready"), ("pi-question", ASKED, "ready"),
    ("agy-opened-waiting", ["needs"], "dim"),                                # refused with Escape: no turn was seen since
    ("codex-quit", ["finished"], "dim"),                                     # its person left it in the end
], ids=lambda value: value if isinstance(value, str) else "")
def test_the_end_of_a_turn_is_told_once_in_each_clis_words(tmp_path, name, kinds, tone):
    """After every word that program sent, each read by the list."""
    # Catches: a CLI that says `idle` at the end of a turn and is told to nobody, or one told twice for two words.
    async def body():
        app = await HeldApp(tmp_path).begin()
        app.join()
        key, sent, last = await behind(app), CUTS[name]["sent"], 0
        app.says("state=idle")                                               # its start: what came before is over
        await app.passes(1)
        before = len(told(app, key))
        for end in [*(found.end() for found in SAID.finditer(sent)), len(sent)]:
            app.terminals[-1].emit(sent[last:end].encode())
            last = end
            await app.passes(1)
        result = told(app, key)[before:], shown(app, key)[1]
        await app.end()
        return result
    assert asyncio.run(body()) == (kinds, tone)


@pytest.mark.parametrize("word", ["state=idle", "state=done"])
def test_a_turn_that_ended_while_the_app_was_closed_is_told_at_the_next_start(tmp_path, word):
    """Its terminal is opened again, and its program says what is true by then."""
    # Catches: a session that went on in its CLI's server and is grey, and silent, in the morning.
    async def body():
        first = await HeldApp(tmp_path).begin()
        first.join()
        key = await behind(first)
        await first.end()
        await first.backend.ready.flush()
        again = HeldApp(tmp_path, first)
        again.adapters.ready.__dict__.update(first.adapters.ready.__dict__)  # the same file
        again.hub.apply(lambda view: first.hub.view)
        await again.backend.ready.load()
        await again.begin()
        again.join()
        start = told(again, key), shown(again, key)[1]
        await again.until(lambda: len(again.terminals) == 2 and again.terminals[-1].opened, 0.05)
        for one in again.terminals:
            again.says(word, one)
        await again.passes(2)
        result = start, told(again, key), shown(again, key)
        await again.end()
        return result
    assert asyncio.run(body()) == (([], "dim"), ["finished"], ("ready", "ready"))


@pytest.mark.parametrize("code, kinds, words", [
    (-9, ["failed"], "stopped on an error"), (1, ["failed"], "stopped on an error"),
    (0, [], "at rest"), (130, [], "at rest"),                                # its person left it, by its command or Ctrl+C
])
@pytest.mark.parametrize("word", ["state=working", "state=blocked:kind=permission"])
def test_a_program_that_dies_in_the_middle_of_a_turn_is_told(tmp_path, word, code, kinds, words):
    """At work, or while it asks: nobody else would say that the turn has no end."""
    # Catches: a session that reads «at rest» though its work was lost, or an error for one that its person left.
    async def body():
        app = await HeldApp(tmp_path).begin()
        app.join()
        key = await behind(app)
        app.says(word)
        await app.passes(1)
        before = len(told(app, key))
        app.terminals[-1].end(code)
        await app.passes(1)
        result = told(app, key)[before:], shown(app, key)
        await app.end()
        return result
    said, (row, tone) = asyncio.run(body())
    assert (said, row.partition(",")[0], tone) == (kinds, words, "dim")


@pytest.mark.parametrize("ends", ["state=idle", "state=done"])
def test_a_turn_that_its_person_ends_from_the_list_is_told_to_nobody(tmp_path, ends):
    """«Stop» on a row that is not in front; the next turn is told as any other."""
    # Catches: «ready» and a sound for what the person has just done by hand; one that is silent for good after it.
    async def body():
        app = await HeldApp(tmp_path).begin()
        app.join()
        key = await behind(app)
        app.terminals[-1].program = lambda data: app.says(ends, app.terminals[-1]) if data == b"\x1b" else None
        await app.ends("stop", session=key)
        await app.passes(1)
        stopped, front = (told(app, key), shown(app, key)[1]), app.hub.view.selected
        await app.do("select", session=key, open=True)
        await app.until(lambda: len(app.terminals) == 3 and app.terminals[-1].opened)
        app.says("state=working")
        await app.passes(1)
        await app.do("select", session=front, open=True)
        await app.passes(1)
        app.says(ends)
        await app.passes(1)
        result = stopped, (told(app, key), shown(app, key)[1])
        await app.end()
        return result
    assert asyncio.run(body()) == (([], "dim"), (["finished"], "ready"))
