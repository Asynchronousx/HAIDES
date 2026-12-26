"""Whether Claude Code's transcript says, from its end, that the last turn is over (`model.claude.turns.closed`), and the
small read of that end (`adapters.claude.turns.ClaudeTurns.closed`). The lines are shaped as 2.1.358 writes them, the
words are made up; every expected value is written out here.
"""
import asyncio                                                               # the adapter answers on the loop
import dataclasses                                                           # a row that began later
import json                                                                  # a transcript's lines
import os                                                                    # a file's time

import pytest                                                                # tables of cases

from ade.adapters.claude import turns as adapter                             # the read
from ade.adapters.claude.turns import END_BYTES, ClaudeTurns
from ade.model.claude.turns import closed                                    # the rule
from ade.model.row import Row

BEGAN = 1766689200000                                                        # the process: 25 December 2025, 19:00:00 UTC


def line(kind: str, at: str = "2025-12-25T19:05:00.000Z", **more) -> dict:
    """One line, five minutes after the process began."""
    return {"type": kind, "timestamp": at, **more}


def user(content, **more) -> dict:
    """What a person, a tool or Claude Code itself gave the model."""
    return line("user", message={"role": "user", "content": content}, **more)


def model(stop: "str | None" = "end_turn", **more) -> dict:
    """A message of the model's."""
    return line("assistant", message={"role": "assistant", "stop_reason": stop,
                                      "content": [{"type": "text", "text": "The build runs."}]}, **more)


ASKED = user("build it", origin={"kind": "human"})
HOOKS = line("system", subtype="stop_hook_summary", hookCount=1)
OVER = line("system", subtype="turn_duration", durationMs=9000)
FAILED = model("stop_sequence", isApiErrorMessage=True)
CUT = user([{"type": "text", "text": "[Request interrupted by user]"}])
CUT_IN_A_TOOL = user([{"type": "text", "text": "[Request interrupted by user for tool use]"}])
TASK = user("<task-notification>it ended</task-notification>", origin={"kind": "task-notification"})
RESULT = user([{"type": "tool_result", "content": "[Request interrupted by user"}])
SNAPSHOT, TITLE = {"type": "file-history-snapshot"}, {"type": "ai-title", "title": "made up"}
HELPER = model("tool_use", isSidechain=True)
CAVEAT = user("<local-command-caveat>made up</local-command-caveat>", isMeta=True)
CONTEXT = user("<command-name>/context</command-name>\n<command-message>context</command-message>")
PRINTED = user("<local-command-stdout>made up</local-command-stdout>")
FOR_LATER = user("## Context Usage", isMeta=True, rowSource="local")         # what it printed, for the model
SHELL = [user("<bash-input>ls</bash-input>"), user("<bash-stdout>made up</bash-stdout><bash-stderr></bash-stderr>")]
SKILL = user("<command-message>release</command-message>\n<command-name>/release</command-name>", origin={"kind": "human"})
LETTER = user("a session says: go on", isMeta=True)                         # another session's, or a scheduled prompt
WORDS = line("assistant", message={"role": "assistant", "model": "<synthetic>", "stop_reason": "stop_sequence",
                                   "content": [{"type": "text", "text": "No response requested."}]})
TAKEN = {**ASKED, "uuid": "u-2"}
LONG_AGO = {**TAKEN, "timestamp": "2025-12-25T18:59:00.000Z"}
BACK = {"type": "last-prompt", "explicit": True, "rewound": True, "cutUuid": "u-2", "leafUuid": "u-1"}
USUAL = {"type": "last-prompt", "lastPrompt": "build it", "leafUuid": "u-2"}
CASES = {
    "its own commands": [([OVER, FOR_LATER], True), ([ASKED, FOR_LATER], None), ([OVER, {**LETTER, "rowSource": "recorded"}], None),
                         ([OVER, CAVEAT, CONTEXT, PRINTED], True), ([CUT, CONTEXT, PRINTED], False), ([OVER, *SHELL], True),
                         ([ASKED, CONTEXT, PRINTED], None), ([CONTEXT, PRINTED], None)],
    "what begins a turn, though it looks like them": [([OVER, SKILL], None), ([OVER, LETTER], None)],
    "its own words": [([OVER, WORDS], True), ([CUT, WORDS], False), ([ASKED, WORDS], None),
                      ([ASKED, {**WORDS, "isApiErrorMessage": True}], True)],
    "a prompt taken back before the first word": [
        ([OVER, TAKEN, SNAPSHOT, BACK], False), ([OVER, TAKEN, BACK, USUAL, CONTEXT, PRINTED], False),
        ([OVER, TAKEN, BACK, ASKED], None), ([OVER, TAKEN, USUAL], None), ([OVER, LONG_AGO, BACK], None),
        ([OVER, ASKED, {**BACK, "cutUuid": None}], None),
        ([OVER, TAKEN, {**BACK, "rewound": False}], None), ([OVER, TAKEN, BACK, ASKED, OVER], True)],
    "the four that tell": [([ASKED, model(), HOOKS, OVER], True), ([ASKED, FAILED], True), ([ASKED, CUT], False),
                           ([ASKED], None)],
    "its last words alone: a hook may still run": [([ASKED, model()], None), ([ASKED, model(), HOOKS], None)],
    "lines that say nothing of a turn": [([OVER, SNAPSHOT, TITLE], True), ([CUT, SNAPSHOT], False),
                                         ([FAILED, TITLE], True), ([ASKED, SNAPSHOT], None), ([SNAPSHOT], None), ([], None)],
    "the next turn": [([OVER, TASK], None), ([CUT, ASKED], None), ([FAILED, ASKED], None), ([OVER, model("tool_use")], None)],
    "a helper behind it": [([OVER, HELPER, user("made up", isSidechain=True)], True), ([ASKED, HELPER], None)],
    "a tool's result that quotes the mark": [([ASKED, RESULT], None)],
    "Escape in a tool": [([ASKED, RESULT, CUT_IN_A_TOOL], False)],
    "a line that nobody can read": [([OVER, None], None), ([OVER, "text"], None)],
    "of the process before": [([line("system", "2025-12-25T18:59:00.000Z", subtype="turn_duration")], None)],
    "no time, or none that can be read": [([{"type": "system", "subtype": "turn_duration"}], None),
                                          ([line("system", "yesterday", subtype="turn_duration")], None)],
}


@pytest.mark.parametrize("lines, over", [one for cases in CASES.values() for one in cases])
def test_the_first_line_from_the_end_that_tells_decides(lines, over):
    # Catches: «waiting» while a hook still runs, while the next turn is under way, or for a session just woken; one that
    # says «working» for as long as a program of a turn that is over, failed or cut short runs on.
    assert closed(list(reversed(lines)), BEGAN) is over


def row(**more) -> Row:
    """A session at work, as listed."""
    given = dict(key="0000000a", kind="background", cwd="/home/user/shop", started_at=BEGAN, id="0000000a",
                 session_id="c-1", name="made up", pid=7, state="working", status="busy", waiting_for=None, raw={})
    return Row(**{**given, **more})


def written(path, *lines, end: bytes = b"") -> None:
    """The transcript, a line each; `end` is the beginning of one more."""
    path.write_bytes(b"".join(json.dumps(one).encode() + b"\n" for one in lines) + end)


def turns_of(paths: dict) -> ClaudeTurns:
    """The adapter over the transcripts of `paths`, by conversation; how often one was looked for is `finds`."""
    async def find(conversation):
        turns.finds += 1
        if not conversation:
            raise ValueError("no conversation")
        return paths.get(conversation)
    turns = ClaudeTurns(find)
    turns.finds = 0
    return turns


def test_the_end_of_the_file_is_read_and_a_line_that_is_cut_is_not_known(tmp_path):
    # Catches: a start of a next prompt passed over; a window that cuts a line and stops at it; a missing file that raises.
    path = tmp_path / "c-1.jsonl"
    turns, long = turns_of({"c-1": path}), user("x" * 2 * END_BYTES)
    ask = lambda **more: asyncio.run(turns.closed(row(**more)))              # noqa: E731
    assert ask() is None                                                     # not there
    for lines, end, over in [([ASKED, OVER], b"", True), ([ASKED, OVER], b'{"type":"us', None),
                             ([ASKED, OVER, TASK], b"", None), ([long, OVER], b"", True),
                             ([OVER, {**SNAPSHOT, "of": "x" * 2 * END_BYTES}], b"", None), ([long], b"", None),
                             ([ASKED, CUT], b"", False)]:
        written(path, *lines, end=end)
        assert ask() is over, (lines[-1]["type"], end)
    assert (ask(session_id=None), ask(session_id="c-2")) == (None, None)     # no conversation; nothing written yet
    path.unlink()
    assert ask() is None


def test_a_file_that_was_not_written_is_not_read_again_and_a_moved_one_is_found(tmp_path, monkeypatch):
    # Catches: sixteen kilobytes for each waiting session at each read of the list; an answer kept for a process that is
    # gone; a session that moved to another folder and is judged by the file it left.
    one, two, reads = tmp_path / "one.jsonl", tmp_path / "two.jsonl", []
    real = adapter.newest_lines
    monkeypatch.setattr(adapter, "newest_lines", lambda path, window: reads.append(path) or real(path, window))
    written(one, ASKED, OVER)
    paths = {"c-1": one}
    turns = turns_of(paths)
    ask = lambda asked=row(): asyncio.run(turns.closed(asked))               # noqa: E731
    assert [ask(), ask(), ask()] == [True] * 3 and reads == [one]
    assert ask(dataclasses.replace(row(), started_at=BEGAN + 3_600_000)) is None  # woken since: of the process before
    assert ask() is True
    written(two, ASKED, OVER, TASK)
    paths["c-1"] = two                                                       # the same bytes stay behind
    assert ask(row(cwd="/home/user/docs")) is None and reads[-1] == two      # its folder is another: at once
    assert [ask() for _ in range(adapter.FIND_AGAIN + 1)][-1] is None        # and in time where nothing says so
    before = turns.finds
    written(two, ASKED, OVER, TASK, OVER)
    os.utime(two, ns=(1, 1))
    assert ask() is True and turns.finds == before                           # it is written: nothing is looked for


def test_still_transcripts_are_not_all_looked_for_at_one_read(tmp_path):
    # Catches: ten sessions that wait, each looked for in every project folder at the same read of the list.
    rows, paths = [row(session_id=f"c-{n}") for n in range(10)], {f"c-{n}": tmp_path / f"{n}.jsonl" for n in range(10)}
    for path in paths.values():
        written(path, ASKED, OVER)
    turns, finds = turns_of(paths), []

    async def reads() -> None:
        for _ in range(3 * adapter.FIND_AGAIN):
            before = turns.finds
            for one in rows:
                assert await turns.closed(one) is True
            finds.append(turns.finds - before)
    asyncio.run(reads())
    assert finds[0] == 10 and max(finds[1:]) <= 2 and sum(finds[1:]) >= 20
