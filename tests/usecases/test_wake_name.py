"""A session that is opened again here keeps its name and asks for nobody: brought over from another terminal, or woken.
Claude Code calls one that it resumes without `--name` by its id from then on, and lists it as `blocked` until it is
given a line (both seen with 2.1.358 on 25 December 2026). Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
from datetime import datetime, timezone                                      # when a line was written

import pytest                                                                # a table of names

from ade.model.row import Row                                                # a session, for the rule alone
from ade.model.session_name import kept_name                                 # the rule
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import interactive                                   # a session of another terminal
from tests.usecases.test_recorded_rows import L, SID_L                       # a lost row, and its conversation
from tests.usecases.test_seen import ANSWER, PROMPT, jsonl                   # lines of a conversation
from tests.usecases.test_wake_recorded import WOKEN_L, woken                 # a click on it, and what it becomes
from tests.usecases.test_wake_recorded import ready as asleep                # the app started again
from tests.usecases.wake_rig import BG, BROUGHT, DARK, HERE, KEY, MID, OLD, PID, S, UNREAD, bring, ready, resumed, \
    until_done                                                               # a bring's shared pieces

TITLE = "Plum word request"                                                  # what Claude Code calls it


def row(**fields) -> Row:
    """A listed row with `fields`."""
    base = dict(key="0000000c", kind="background", cwd="/home/user/project-1", started_at=1, id="0000000c",
                session_id=SID_L, name=None, pid=None, state="done", status=None, waiting_for=None, raw={})
    return Row(**{**base, **fields})


@pytest.mark.parametrize("fields, name", [
    ({"name": TITLE}, TITLE),                                                # its CLI's name
    ({"name": TITLE, "label": "mine"}, "mine"),                              # the person's own first
    ({"name": None}, None),                                                  # nobody named it
    ({"name": "0000000c"}, None),                                            # an id is no name
    ({"name": SID_L}, None),                                                 # nor is the whole one
    ({"name": "-x"}, None),                                                  # a line would read it as an option
    ({"name": "a\x1b[31mb"}, None),                                          # nor anything a terminal acts on
    ({"name": " two\n  lines "}, "two lines"),                               # one line of it
    ({"name": TITLE, "said_name": True}, None),                              # words of its terminal are not kept
], ids=["title", "label", "none", "short id", "whole id", "dash", "escape", "lines", "said"])
def test_the_name_that_goes_along(fields, name):
    # Catches: a name lost, an id kept as a name for good, a line that Claude Code would refuse or misread.
    assert kept_name(row(**fields)) == name


def named(argv: list) -> "str | None":
    """What a resume's line calls its session."""
    return argv[argv.index("--name") + 1] if "--name" in argv else None


def test_a_session_brought_here_keeps_its_name(tmp_path):
    # Catches: a row that said «Plum word request» and says `000000b1` once it was brought here (finding A11).
    async def case():
        rig = await ready(tmp_path, [interactive(pid=PID, cwd=HERE, name=TITLE), MID, OLD])
        rig.cli.outcomes["resume"] = (0, "backgrounded · 000000b1\n", "", BROUGHT)
        await until_done(rig, bring(rig))
        return resumed(rig)
    assert asyncio.run(case()) == [(["claude", "--resume", S, "--bg", "--name", TITLE, "--settings", DARK], HERE)]


def test_its_name_goes_along_when_it_is_tried_again(tmp_path):
    # Catches: a name lost where the list could not be read after the session ended there, and a key tried again.
    async def case():
        rig = await ready(tmp_path, [interactive(pid=PID, cwd=HERE, name=TITLE), MID, OLD])
        original = rig.adapters.process_end.hang_up
        async def then_unread(pid, key):                                     # it ends, and the list fails from now on
            sent_now = await original(pid, key)
            rig.cli.list_error = UNREAD
            return sent_now
        rig.adapters.process_end.hang_up = then_unread
        await until_done(rig, bring(rig))                                    # its bound: nothing could be read
        assert resumed(rig) == []                                            # nothing was run blindly
        rig.cli.list_error = None                                            # read again
        rig.cli.outcomes["resume"] = (0, "backgrounded · 000000b1\n", "", BROUGHT)
        await until_done(rig, asyncio.ensure_future(
            rig.table.call("select", {"session": KEY, "now": True}, PAGE_CALLER)))  # a click on its card
        for _ in range(12):
            await rig.settle()
            await rig.clock.advance(0.5)
        return [named(argv) for argv, _ in resumed(rig)]
    assert asyncio.run(case()) == [TITLE]


def test_a_session_woken_keeps_its_name(tmp_path):
    # Catches: every session without a name of the person's own called by its id after the computer was started again.
    async def case():
        rig = await asleep(tmp_path)
        rig.cli.outcomes["resume"] = (0, "backgrounded · 0000000c\n", "", WOKEN_L)
        _, _, lines_run, _, _ = await woken(rig, L, {"now": True})
        return [named(argv) for argv, _ in lines_run]
    assert asyncio.run(case()) == ["made-up text 0000000c"]


def said(what: dict, at: int) -> dict:
    """A line of a conversation, written at `at` (milliseconds)."""
    return {**what, "timestamp": datetime.fromtimestamp(at / 1000, timezone.utc).isoformat().replace("+00:00", "Z")}


BEFORE = [said(PROMPT, BROUGHT["startedAt"] - 9000), said(ANSWER, BROUGHT["startedAt"] - 5000)]  # said in its terminal
SINCE = [said(PROMPT, BROUGHT["startedAt"] + 5000), said(ANSWER, BROUGHT["startedAt"] + 9000)]  # and here


def shown(rig, key: str) -> list:
    """The row as pushed, if it is: (words, orange, group)."""
    return [(one["words"], one["orange"], one["group"]) for one in rig.hub.state()["rows"] if one["key"] == key]


def held_back(rig) -> asyncio.Event:
    """Every conversation is a long one from now on: it is read once the event is set."""
    read, gate = rig.transcripts_reader.read_from, asyncio.Event()

    async def late(path, offset):
        await gate.wait()
        return await read(path, offset)
    rig.transcripts_reader.read_from = late
    return gate


@pytest.mark.parametrize("long", (False, True), ids=("read at once", "a long one"))
def test_a_session_brought_here_asks_for_nobody_until_its_next_turn(tmp_path, long):
    # Catches: «needs you» in orange, with its sound, for a session that asked nothing (finding A12), also for the
    # seconds that a long conversation takes to be read; and a question of its next turn that stays unheard because the
    # session was calm once.
    async def case():
        rig = await ready(tmp_path)
        rig.transcripts_reader.write(S, jsonl(*BEFORE))
        rig.cli.outcomes["resume"] = (0, "backgrounded · 000000b1\n", "", BROUGHT)
        told, gate = [], held_back(rig)
        if not long:
            gate.set()
        rig.hub.subscribe(lambda *_: told.extend(shown(rig, BG)))            # everything that was ever pushed
        await until_done(rig, bring(rig))
        for _ in range(3):                                                   # reads of the list meanwhile
            await rig.clock.advance(2)
            await rig.settle()
        gate.set()                                                           # read now, whatever its size
        await rig.settle()
        await rig.sessions.poll_once()
        calm = {*told, *shown(rig, BG)}
        rig.transcripts_reader.write(S, jsonl(*BEFORE, *SINCE))              # its next turn ends with a question
        for _ in range(200):                                                 # the text is read beside the loop
            await rig.sessions.poll_once()
            if shown(rig, BG) != [("", False, "done")]:
                break
            await asyncio.sleep(0.01)                                        # as the app: looked at again
        return calm, shown(rig, BG)
    calm, after = asyncio.run(case())
    assert {(orange, group) for _, orange, group in calm} == {(False, "done")}  # from the first push on
    assert after == [("needs you", True, "needs_you")]                       # and heard when it asks


def test_a_session_woken_asks_for_nobody(tmp_path):
    # Catches: every session that a click woke after the computer was started again in orange, though none asked.
    async def case():
        rig = await asleep(tmp_path)
        rig.transcripts_reader.write(SID_L, jsonl(said(PROMPT, WOKEN_L["startedAt"] - 9000),
                                                  said(ANSWER, WOKEN_L["startedAt"] - 5000)))
        rig.cli.outcomes["resume"] = (0, "backgrounded · 0000000c\n", "", WOKEN_L)
        await woken(rig, L, {"now": True})
        return shown(rig, L)
    assert [one[1:] for one in asyncio.run(case())] == [(False, "done")]
