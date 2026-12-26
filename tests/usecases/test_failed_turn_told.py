"""A turn that failed, of a CLI whose terminal says `idle` for it all the same: its own record tells it (`[answer]`, the
rule `failed`), and the row and the notice say so. The record has the form that OpenCode 2.6.6 prints.
"""
import asyncio                                                               # one loop a test
import json                                                                  # what the line prints
import tomllib                                                               # the shipped file
from pathlib import Path                                                     # where it is

import pytest                                                                # the tables

from ade.usecases import held_outcome                                        # how long it waits
from tests.usecases.held_app_rig import TEXT, HeldApp                        # the app over a made-up CLI
from tests.usecases.test_turn_ends_told import behind, shown, told           # a session behind; what is said of it

SHIPPED = Path(__file__).parents[2] / "ade" / "clis" / "opencode.toml"       # its rules, word for word
RULES = SHIPPED.read_text(encoding="utf-8").partition("[answer]")[2].partition("\n\n")[0]  # the table alone
FILE = f"{TEXT}[answer]{RULES}\n"                                            # the made-up CLI keeps such a record
FAILED, READY = ("stopped on an error", "dim"), ("ready", "ready")                        # a row's words and its dot


def printed(app: HeldApp, key: str, *outcomes: "str | None") -> None:
    """What the CLI's list of messages holds from now on: a turn for each outcome, None for one that is still open."""
    entries = []
    for n, outcome in enumerate(outcomes):                                   # the oldest first
        entries += [{"id": f"u{n}", "type": "user", "text": "go on"}]
        entries += [] if outcome is None else [{"id": f"i{n}", "type": "idle", "outcome": outcome}]
    id = app.source._entries[key.partition("/")[2]].id                       # as the CLI calls it
    line = tuple(word.replace("{id}", id).replace("{count}", "50") for word in tomllib.loads(FILE)["answer"]["list"])
    app.lines.prints[line] = (0, json.dumps({"data": entries[::-1]}))


async def ends(app: HeldApp, key: str) -> None:
    """Its program says that it is at rest, and the list hears what became of it."""
    app.says("state=idle")
    await app.until(lambda: shown(app, key)[0] != "working", 0.02)
    await app.passes(1)


@pytest.mark.parametrize("outcome, kind, says", [("failed", "failed", FAILED), ("succeeded", "finished", READY)])
def test_the_record_tells_a_turn_that_failed_from_one_that_ended(tmp_path, outcome, kind, says):
    """With the same word of the terminal for both; then the next turn ends well."""
    # Catches: a turn that its CLI's service refused and that reads «ready», or «at rest» with nothing told; one told
    # twice, first as ready; a failure that stays on the row once another turn has begun.
    async def body():
        app = await HeldApp(tmp_path, text=FILE).begin()
        app.join()
        key = await behind(app)
        printed(app, key, outcome)
        await ends(app, key)
        first = told(app, key), shown(app, key)
        app.says("state=idle")                                               # said again: nothing is another
        await app.passes(1)
        again = told(app, key), shown(app, key)
        app.says("state=working")
        await app.passes(1)
        printed(app, key, outcome, "succeeded")
        await ends(app, key)
        after = told(app, key), shown(app, key)
        await app.end()
        return first, again, after
    first, again, after = asyncio.run(body())
    assert first == ([kind], says) and again == first
    assert after == ([kind, "finished"], READY)


def test_a_record_that_lags_is_read_again_and_one_that_never_comes_leaves_the_programs_word(tmp_path, monkeypatch):
    """The word comes before the record has the end; and a line that fails."""
    # Catches: «ready» of a turn whose failure is written a moment later; a row that stays at work for ever because its
    # CLI's record cannot be read, or never has the end.
    monkeypatch.setattr(held_outcome, "LOOK_S", 0.01)
    monkeypatch.setattr(held_outcome, "MOST_S", 0.2)

    async def body():
        app = await HeldApp(tmp_path, text=FILE).begin()
        app.join()
        key, seen = await behind(app), []
        printed(app, key, None)
        app.says("state=idle")
        await app.passes(1)
        seen.append(shown(app, key)[0])                                      # nobody knows yet
        printed(app, key, "failed")
        await app.until(lambda: shown(app, key)[0] != "working", 0.02)
        seen.append(shown(app, key)[0])
        for record in (lambda: printed(app, key, "failed", None), app.lines.prints.clear):  # open for ever; no answer
            app.says("state=working")
            await app.passes(1)
            record()
            await ends(app, key)
            seen.append(shown(app, key)[0])
        await app.end()
        return seen, told(app, key)
    seen, kinds = asyncio.run(body())
    assert seen == ["working", FAILED[0], "ready", "ready"]
    assert kinds == ["failed", "finished", "finished"]


@pytest.mark.parametrize("asked", [True, False], ids=["asked", "told"])
def test_a_terminal_that_goes_leaves_the_end_of_the_turn(tmp_path, asked):
    """Its program ends while the record is still read; the app closes it once the failure is told."""
    # Catches: a turn that was over called failed, because its program ended while the record was read; a failure that
    # turns into «at rest» once the app closes the terminal.
    async def body():
        app = await HeldApp(tmp_path, text=FILE).begin()
        app.join()
        key = await behind(app)
        printed(app, key, None if asked else "failed")
        if asked:
            app.says("state=idle")
            await app.until(lambda: app.source._outcome._asked, 0.02)
            app.terminals[-1].end(1)                                         # by itself, with an error
        else:
            await ends(app, key)
            await app.source._parts.views.close(key)
        await app.passes(1)
        row = next(one for one in app.rows() if one["key"] == key)
        state = app.source._entries[key.partition("/")[2]].state
        await app.end()
        return row["words"], state
    words, state = asyncio.run(body())
    assert state == ("idle" if asked else "error"), words


def test_a_failure_stands_once_the_terminal_is_gone_and_an_interrupted_turn_is_none(tmp_path):
    """Its program ends by the person's hand after the failure; and a turn that the record calls interrupted."""
    # Catches: a failed turn that turns grey when its window closes; Escape told as a failure.
    async def body():
        app = await HeldApp(tmp_path, text=FILE).begin()
        app.join()
        key = await behind(app)
        printed(app, key, "interrupted")
        await ends(app, key)
        cut = shown(app, key)[0]
        app.says("state=working")
        await app.passes(1)
        printed(app, key, "interrupted", "failed")
        await ends(app, key)
        app.terminals[-1].end(0)
        await app.passes(1)
        gone = shown(app, key)[0]
        await app.end()
        return cut, gone, told(app, key).count("failed")
    cut, gone, failures = asyncio.run(body())
    assert cut != FAILED[0] and gone.startswith(FAILED[0]) and failures == 1


def test_an_app_that_ends_while_the_record_is_read_keeps_the_end_of_the_turn(tmp_path):
    """The person closes HAIDES a moment after a turn has ended."""
    # Catches: a session that rested, kept as one at work: at the next start nobody could hide it without its terminal.
    async def body():
        app = await HeldApp(tmp_path, text=FILE).begin()
        app.join()
        key = await behind(app)
        printed(app, key, None)                                              # the record has no end yet
        app.says("state=idle")
        await app.until(lambda: app.source._outcome._asked, 0.02)
        await app.end()
        return app.source._entries[key.partition("/")[2]].state
    assert asyncio.run(body()) == "idle"
