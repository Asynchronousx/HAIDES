"""`adapters/record_file`, `adapters/held_turns` and `adapters/claude/turns`: the end of a session's record as turns."""
import asyncio                                                               # the adapters answer on the loop
import json                                                                  # a record's lines

import pytest                                                                # one test for each case

from ade.adapters.claude.turns import ClaudeTurns
from ade.adapters.held_turns import HeldTurns
from ade.adapters.record_file import WINDOWS, FileMark, read_turns
from ade.adapters.source_port import BEGINNING
from ade.model.cli_answer import Answer
from ade.model.turns import Event, Told
from tests.usecases.lead_rig import row


def tells(line, fresh):
    """A made-up record: `{"p": words}`, `{"w": words}`, `{"e": 1}`."""
    if "p" in line:
        yield Event(Told.PROMPT, line["p"], fresh=fresh)
    if "w" in line:
        yield Event(Told.WORDS, line["w"])
    if "e" in line:
        yield Event(Told.ENDED)


def lines(*entries) -> bytes:
    """Each on its own line."""
    return b"".join(json.dumps(one).encode() + b"\n" for one in entries)


def test_only_what_is_written_after_the_mark_is_new(tmp_path):
    # Catches: an older order with the same words taken for the one that was typed now.
    path = tmp_path / "r.jsonl"
    path.write_bytes(lines({"p": "do it"}, {"w": "old"}, {"e": 1}))
    first = read_turns(path, tells)
    assert first.given("do it") is None and first.last.words == "old"
    with path.open("ab") as handle:
        handle.write(lines({"p": "do it"}, {"w": "new"}, {"e": 1}))
    assert read_turns(path, tells, first.mark).given("do it").words == "new"
    assert read_turns(path, tells, FileMark("/another", 0)).given("do it") is None  # another record's mark says nothing


@pytest.mark.parametrize("end", [b'{"e"', b'{"p": "half'])
def test_a_line_that_is_being_written_counts_as_work(tmp_path, end):
    # Catches: a session taken for one at rest while its next line is on its way to the disk.
    path = tmp_path / "r.jsonl"
    whole = lines({"p": "a"}, {"w": "b"}, {"e": 1})
    path.write_bytes(whole + end)
    found = read_turns(path, tells)
    assert found.last.open and found.mark.size == len(whole)                 # read again from there


def test_a_long_record_is_read_from_its_end_and_the_last_turn_is_whole(tmp_path):
    # Catches: a whole conversation read at each look; a last turn cut at the window's edge.
    path, filler = tmp_path / "r.jsonl", {"x": "y" * 4000}
    path.write_bytes(lines(*[filler] * 200, {"p": "first"}, {"w": "a"}, {"e": 1}, {"p": "second"}, *[filler] * 100,
                           {"w": "the end"}, {"e": 1}))
    found = read_turns(path, tells)
    assert path.stat().st_size > WINDOWS[0] and found.last.prompts[0].text == "second" and found.last.words == "the end"


DESCRIBED = Answer(file="s/*/r-{id}.jsonl", prompt=(("t", ("p",)),), prompt_text="w", words=(("t", ("w",)),),
                   words_text="w", ended=(("t", ("e",)),), untold=("ext/*",), untold_here=(".x/*",))


def test_a_described_cli_is_read_from_its_file_by_the_sessions_id(tmp_path):
    # Catches: another session's record; an id read as a pattern; a session that has none yet read as one at rest.
    folder = tmp_path / "s" / "a"
    folder.mkdir(parents=True)
    (folder / "r-c-one.jsonl").write_bytes(lines({"t": "p", "w": "q"}, {"t": "w", "w": "a"}, {"t": "e"}))

    async def body():
        turns = HeldTurns(DESCRIBED, lambda: str(tmp_path), None)
        there = await turns.read(row("one"))
        return (there.last.words, there.given("q"), (await turns.read(row("one"), BEGINNING)).given("q").words,
                await turns.read(row("one", raw={"id": "*"})), await turns.read(row("one", raw={"id": None})))
    assert asyncio.run(body()) == ("a", None, "a", None, None)


def test_a_described_cli_that_prints_its_record_is_read_newest_first():
    # Catches: turns told backwards; an entry from before the mark taken for new.
    listed = [{"id": "3", "t": "e"}, {"id": "2", "t": "w", "w": "a"}, {"id": "1", "t": "p", "w": "q"}]
    answer = Answer(listed=("say", "{id}", "{count}"), at="d", entry="id", prompt=DESCRIBED.prompt, prompt_text="w",
                    words=DESCRIBED.words, words_text="w", ended=DESCRIBED.ended)
    asked = []

    async def printed(words):
        asked.append(words)
        return json.dumps({"d": listed})

    async def body():
        turns = HeldTurns(answer, lambda: "/", printed)
        first = await turns.read(row("one"))
        listed[:0] = [{"id": "6", "t": "e"}, {"id": "5", "t": "w", "w": "b"}, {"id": "4", "t": "p", "w": "q"}]
        return first, await turns.read(row("one"), first.mark)
    first, second = asyncio.run(body())
    assert first.given("q") is None and first.last.words == "a" and second.given("q").words == "b"
    assert asked[0] == ("say", "c-one", "50")


@pytest.mark.parametrize("printed", [None, "no json", '{"d": 3}'])
def test_a_list_that_failed_is_no_record(printed):
    # Catches: a CLI that answers nothing read as a session with nothing asked.
    async def body():
        async def says(_words):
            return printed
        answer = Answer(listed=("say", "{id}", "{count}"), at="d", entry="id", prompt=DESCRIBED.prompt, ended=DESCRIBED.ended)
        return await HeldTurns(answer, lambda: "/", says).read(row("one"))
    assert asyncio.run(body()) is None


def test_a_file_of_the_persons_that_may_ask_is_seen_in_both_places(tmp_path):
    # Catches: an extension's question answered by a line of ours, for one is loaded and nobody looked.
    account, here = tmp_path / "account", tmp_path / "here"
    (here / ".x").mkdir(parents=True), account.mkdir()
    turns = HeldTurns(DESCRIBED, lambda: str(account), None)
    look = lambda: asyncio.run(turns.untold(row("one", cwd=str(here))))
    none = look()
    (here / ".x" / "ask.ts").write_text("")
    there = look()
    (here / ".x" / "ask.ts").unlink(), (account / "ext").mkdir(), (account / "ext" / "a.ts").write_text("")
    assert (none, there, look()) == (False, True, True)


def test_claude_codes_transcript_is_read_and_its_own_prompts_are_nobodys(tmp_path):
    # Catches: the end of a task of Claude Code's own read as a word of the person's, which would start the counts again.
    path = tmp_path / "c-one.jsonl"
    path.write_bytes(lines(
        {"type": "user", "origin": {"kind": "human"}, "permissionMode": "bypassPermissions", "message": {"content": "mine"}},
        {"type": "assistant", "message": {"id": "m", "stop_reason": "end_turn", "content": [{"type": "text", "text": "yes"}]}},
        {"type": "user", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification>done"}}))

    async def find(id):
        return path if id == "c-one" else None

    async def body():
        turns = ClaudeTurns(find)
        return await turns.read(row("one"), BEGINNING), await turns.read(row("two"))
    found, none = asyncio.run(body())
    assert (found.persons(), found.unasked, len(found.turns), none) == (("mine",), True, 2, None)
