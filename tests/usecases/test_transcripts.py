"""`usecases/transcripts` over the fake reader: incremental reads, the first-prompt fact, the touched paths over
every conversation a row carried and its subagents (a worktree subagent's left out), artifacts, the strip, a line
that does not parse kept as a problem. The lines are the recorded shapes of `tests/fixtures/` (2.1.322).
"""
import asyncio                                                               # the use case is async
import json                                                                  # lines as written
from pathlib import Path                                                     # the fixtures

from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.usecases.transcripts import Transcripts                             # under test
from ade.usecases.view import ViewHub                                        # where the panels go
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.usecases.changes_rig import jsonl                                 # a transcript's lines, as it holds them
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.rig import entry                                         # made-up entries

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"                  # recorded, not produced by the code
TOOLS = [d["line"] for d in json.loads((FIXTURES / "transcript-tools.json").read_text(encoding="utf-8"))["data"]]
PROMPT = TOOLS[0]                                                            # a prompt a person typed
RESULT = TOOLS[2]                                                            # a tool's result: not a prompt
WRITES = [line for line in TOOLS if line["type"] == "assistant"]             # two Write and two Edit calls


def edited(line) -> str:
    """The path a recorded Write or Edit line names (read here from the fixture, not by the code under test)."""
    return next(b["input"]["file_path"] for b in line["message"]["content"] if b.get("type") == "tool_use")


def with_path(line, path: str):
    """A copy of a recorded edit line that names another path."""
    copy = json.loads(json.dumps(line))                                      # a deep copy
    call = next(b for b in copy["message"]["content"] if b.get("type") == "tool_use")  # what it calls
    call["id"], call["input"]["file_path"] = f"toolu_{path}", path           # another call, another file
    return copy                                                              # the same shape


def setup():
    """A reader, the use case over it, and the trees pushed to one page."""
    reader, hub = FakeTranscriptReader(), ViewHub(FakeClock(), FakeSettingsStore(), FakeLog())  # in memory
    pushed = []                                                              # what a page received
    hub.subscribe(pushed.append)                                             # one page
    return reader, Transcripts(over(reader), hub, FakeLog()), pushed         # all a test needs


SID = "00000000-0000-4000-8000-00000000000a"                                 # the row's conversation (rig.entry)
ROW = row_from_entry(entry("0000000a", state="blocked", status="waiting"))   # blocked, nothing named


def test_has_prompt_none_yet_then_true_and_unknown_on_a_bad_line():
    """No transcript: False (no prompt yet). A tool result is no prompt. A typed one is. A line that does
    not parse makes «no prompt» unknown (None), never calm by mistake."""
    async def body():
        reader, use, _pushed = setup()                                       # nothing written
        assert await use.has_prompt(ROW) is False                            # no transcript yet
        path = reader.write(SID, jsonl(RESULT))                              # only a tool's result
        assert await use.has_prompt(ROW) is False                            # still no prompt
        reader.append(path, b"{not json\n")                                  # a line that does not parse
        assert await use.has_prompt(ROW) is None                             # unknown: reads «needs you»
        assert use.problem(ROW)["kind"] == "transcript" and use.problem(ROW)["raw"] == "{not json"
        reader.append(path, jsonl(PROMPT))                                   # a prompt arrives
        assert await use.has_prompt(ROW) is True                             # seen
        no_id = row_from_entry(entry("0000000b", sessionId=None))            # no conversation named
        assert await use.has_prompt(no_id) is None                           # nothing could be looked at
    asyncio.run(body())


def test_reads_only_what_was_added_and_starts_again_when_the_file_shrank():
    """A cut last line waits for its end; a file written anew is read from its start."""
    async def body():
        reader, use, _pushed = setup()                                       # empty
        whole = jsonl(WRITES[0])                                             # one Write line
        path = reader.write(SID, whole[:40])                                 # cut in the middle
        assert await use.touched_paths(ROW, "/") == frozenset()              # nothing complete yet
        reader.append(path, whole[40:])                                      # the rest of the line
        assert await use.touched_paths(ROW, "/") == {edited(WRITES[0])}      # now read
        short = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t", "name": "Edit",
                                                                "input": {"file_path": "/s"}}]}}  # the same shape
        assert len(jsonl(short)) < len(whole)                                # shorter than what was read
        reader.write(SID, jsonl(short))                                      # the file written anew
        assert await use.touched_paths(ROW, "/") == {"/s"}                   # read again from the start
    asyncio.run(body())


def test_touched_paths_union_over_conversations_and_subagents_not_a_worktree():
    """After `/clear` the row carries a new conversation: both count. A subagent in the checkout counts; one
    whose lines ran in `<checkout>/.claude/worktrees/…` does not."""
    async def body():
        reader, use, _pushed = setup()                                       # empty
        checkout = "/home/user/project-1"                                    # the row's checkout
        first = reader.write(SID, jsonl(WRITES[0]))                          # the first conversation
        assert await use.touched_paths(ROW, checkout) == {edited(WRITES[0])}
        new_sid = "00000000-0000-4000-8000-0000000000aa"                     # `/clear` gave a new conversation
        cleared = row_from_entry(entry("0000000a", sessionId=new_sid))       # the same row, re-read
        second = reader.write(new_sid, jsonl(WRITES[2]))                     # its own edit
        inside = {**WRITES[1], "cwd": checkout}                              # a subagent in the checkout
        away = {**with_path(WRITES[3], checkout + "/.claude/worktrees/x/made-up.md"),  # a subagent in a worktree
                "cwd": checkout + "/.claude/worktrees/x"}
        reader.add_subagent(second, "a1", jsonl(inside), {"agentType": "general-purpose"})
        reader.add_subagent(second, "a2", jsonl(away), {"agentType": "general-purpose"})
        got = await use.touched_paths(cleared, checkout)                     # the union
        assert got == {"/home/user/project-1/designs/made-up-design.md",     # the first
                       "/home/user/project-1/Task/made-up-notes.md",         # the second conversation's
                       "/home/user/project-1/records/made-up-questions.md"}  # the subagent's; not the worktree's
        assert first != second                                               # two transcripts were read
    asyncio.run(body())


def test_follow_pushes_artifacts_and_strip_and_none_empties_them():
    """The selected row's pages and subagents are pushed; with no row both panels are empty."""
    async def body():
        reader, use, pushed = setup()                                        # empty
        link = {"type": "frame-link", "frameUrl": "https://example.invalid/p", "title": "made-up page"}
        path = reader.write(SID, jsonl(PROMPT, link))                        # a prompt, then a page
        reader.add_subagent(path, "a1", jsonl(PROMPT), {"agentType": "Explore", "description": "made-up text"})
        await use.follow(ROW)                                                # rooted on the row
        assert pushed[-1]["panels"]["artifacts"] == [{"title": "made-up page", "url": "https://example.invalid/p"}]
        assert pushed[-1]["panels"]["strip"] == [{"agent": "a1", "type": "Explore", "description": "made-up text",
                                                  "mark": "◐", "elsewhere": False}]  # running: its session lives
        await use.follow(None)                                               # nothing selected
        assert pushed[-1]["panels"]["artifacts"] == [] and pushed[-1]["panels"]["strip"] == []
        assert [i.kind for i in await use.subagent_items(ROW, "a1")] == ["prompt"]  # its readable view
        assert await use.permission_mode(ROW) is None                        # no mode line written
    asyncio.run(body())
