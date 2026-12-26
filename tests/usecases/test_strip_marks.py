"""`Transcripts.subagents` with the clock: each subagent's file time read with the listing, its mark
by `model.subagent.strip_entry` against `clock.now()`, the strip in `strip_order`; a mark that turns «ended» with time
is pushed by the next read like any other change. Every expected value is written out here.
"""
import asyncio                                                               # the use case is async
import json                                                                  # lines as written

from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.usecases.transcripts import Transcripts                             # under test
from ade.usecases.view import ViewHub                                        # where the strip is pushed
from tests.fakes.clock import FakeClock                                      # the wall clock, moved by the test
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.rig import entry                                         # made-up entries

SID = "00000000-0000-4000-8000-00000000000a"                                 # the row's conversation (rig.entry)
ROW = row_from_entry(entry("0000000a"))                                      # running: its process lives
PROMPT = json.dumps({"type": "user", "message": {"role": "user", "content": "made-up"}}).encode() + b"\n"


def strip_of(pushed) -> list:
    """The last pushed strip: (agent, mark) in order."""
    return [(s["agent"], s["mark"]) for s in pushed[-1]["panels"]["strip"]]  # as a page receives it


def test_marks_by_time_and_the_order_and_a_mark_that_ends_with_time_is_pushed():
    # Catches: subagents read running for days because no flag was written, a strip whose running entries
    # move at every poll, or a mark that never turns «ended» while the window stays open.
    async def body():
        clock, reader = FakeClock(), FakeTranscriptReader()                  # wall 1.8e9; in memory
        hub = ViewHub(clock, FakeSettingsStore(), FakeLog())                 # one page's tree
        pushed = []                                                          # what the page received
        hub.subscribe(pushed.append)
        use = Transcripts(over(reader), hub, FakeLog(), clock)               # with the clock, as the launcher builds it
        now = clock.now()                                                    # the made-up instant
        path = reader.write(SID, PROMPT)                                     # the session's conversation
        meta = lambda n, **more: {"agentType": "Explore", "description": f"made-up {n}", **more}
        reader.add_subagent(path, "a1", PROMPT, meta(1), now - 7200)         # ended two hours ago, no flag
        reader.add_subagent(path, "a2", PROMPT, meta(2), now - 60)           # written a minute ago
        reader.add_subagent(path, "a3", PROMPT, meta(3, finished=True), now - 30)  # ✓
        reader.add_subagent(path, "a4", PROMPT, meta(4), now - 600)          # written ten minutes ago
        reader.add_subagent(path, "a5", PROMPT, meta(5), now - 3600)         # an hour ago, no flag
        await use.follow(ROW)                                                # rooted, read, pushed
        first = strip_of(pushed)
        await clock.advance(400)                                             # a4 now 1,000 s old; a2 460 s
        await use.refresh(ROW)                                               # the next poll's read
        return first, strip_of(pushed)
    first, later = asyncio.run(body())
    assert first == [("a2", "◐"), ("a4", "◐"), ("a3", "✓"), ("a5", "ended"), ("a1", "ended")]
    assert later == [("a2", "◐"), ("a3", "✓"), ("a4", "ended"), ("a5", "ended"), ("a1", "ended")]


def test_with_no_clock_the_marks_are_the_rule_before_and_the_order_is_new():
    # Catches: a use case built without the clock (five construction sites of the tests) whose marks change.
    async def body():
        reader, hub = FakeTranscriptReader(), ViewHub(FakeClock(), FakeSettingsStore(), FakeLog())
        use = Transcripts(over(reader), hub, FakeLog())                      # as before: no clock
        path = reader.write(SID, PROMPT)
        reader.add_subagent(path, "a1", PROMPT, {"agentType": "Explore", "finished": True}, 0.0)  # ✓, long ago
        reader.add_subagent(path, "a2", PROMPT, {"agentType": "Explore"}, 0.0)  # no flag, long ago: still ◐
        return [(s.agent, s.mark.value) for s in await use.subagents(ROW)]
    assert asyncio.run(body()) == [("a2", "◐"), ("a1", "✓")]                 # running first
