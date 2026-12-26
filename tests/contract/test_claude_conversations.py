"""Claude Code's history behind the port (`adapters/claude/conversations`): from the same recorded lines it says, fact
by fact, what `usecases/transcripts` reads today.

Would catch: a fact lost or renamed on the way, a conversation read again from its start at every poll or cut between
two pieces, a line counted twice by two readers, words of a file that was replaced, or a file that cannot be read passed
off as an empty conversation.
"""
import asyncio                                                               # the port's coroutines
import dataclasses                                                           # a helper whose file went
import json                                                                  # the recorded lines

import pytest                                                                # what is refused

from ade.adapters.claude.transcript_reader import TranscriptReader           # the real reader, for real files
from ade.model.claude.entry import row_from_entry                            # a session
from ade.model.settings import TRANSCRIPT_PIECE_BYTES                        # the size of a piece
from ade.usecases.transcripts import Transcripts                             # what is read today
from tests.fakes.env import FakeEnv                                          # a made-up config folder
from tests.fakes.fork_source import FakeForkSource                           # job files
from tests.fakes.log import FakeLog                                          # today's log, in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.unit.model.test_worked_paths import call, result                  # a file tool's call, and its answer
from tests.usecases.history_rig import history as behind, over               # under test, as the launcher builds it
from tests.usecases.test_transcripts import FIXTURES, ROW, SID, TOOLS, jsonl   # recorded lines, and their session

OTHERS = [d["line"] for d in json.loads((FIXTURES / "transcript-lines.json").read_text(encoding="utf-8"))["data"]]
READ = [call("made-up", "Read", file_path="/p/one/a.py"), result("made-up")]  # a file read: none is recorded
LINES = [*TOOLS, *OTHERS, *READ]                                             # a prompt, tools and results, pages, modes
NOBODY = "00000000-0000-4000-8000-00000000dead"                              # a conversation never written


def both(reader):
    """The history behind the port, and the use case of today, over one reader."""
    return behind(reader), Transcripts(over(reader), None, FakeLog())        # neither has read anything


def pieces(reader) -> list[tuple[int, int]]:
    """Every piece read of a transcript from now on: where it began and how long it was."""
    seen, read = [], reader.read_from                                        # the fake's own read

    async def recorded(path, offset):
        """The same read, kept."""
        data, end = await read(path, offset)                                 # one piece
        seen.append((end - len(data), len(data)))                            # where, and how much
        return data, end                                                     # unchanged
    reader.read_from = recorded                                              # for this reader
    return seen                                                              # filled as the test reads


def test_the_port_says_what_the_use_case_reads_today():
    """Every fact of a transcript, a line that does not parse included."""
    reader = FakeTranscriptReader()                                          # in memory
    reader.write(SID, jsonl(*LINES) + b"{not json\n")                        # recorded lines, then a bad one
    history, today = both(reader)                                            # the two sides

    async def go():
        """The same file, read by each."""
        said = await history.read(SID)                                       # the port's answer
        assert (said.prompt, said.turns, said.mode) == (await today.has_prompt(ROW), await today.turns(ROW),
                                                        await today.permission_mode(ROW))
        assert frozenset(said.edited) == await today.touched_paths(ROW, ROW.cwd)  # the paths of the Diff tab
        assert said.worked == await today.worked(ROW) and said.pages == await today.artifacts(ROW)  # and the others
        assert said.problem == today.problem(ROW)                            # the line as written
        assert all((said.prompt, said.turns, said.mode, said.edited, said.worked, said.pages, said.problem)), said
    asyncio.run(go())                                                        # one loop


def test_an_answer_given_back_is_gone_on_from():
    """What was added is read alone and counted once; a file replaced by a shorter one, or a conversation that moved to
    another project folder, is read from its start, and what it said before is gone."""
    reader = FakeTranscriptReader()                                          # in memory
    path = reader.write(SID, jsonl(*LINES))                                  # a session's first turns
    history, _today = both(reader)                                           # the port's side

    async def go():
        """Read, go on, go on from an old answer, start again twice."""
        first = await history.read(SID)                                      # from the start
        reader.append(path, jsonl(*LINES))                                   # the session went on
        seen = pieces(reader)                                                # the next reads alone
        more = await history.read(SID, first)                                # from there
        assert more.turns == 2 * first.turns and more.edited == first.edited   # added once; the same paths
        assert seen == [(len(jsonl(*LINES)), len(jsonl(*LINES)))]            # one read, from where it stopped
        assert await history.read(SID, first) == more                        # an older answer loses nothing
        reader.write(SID, jsonl(TOOLS[0]))                                   # replaced by a shorter file
        again = await history.read(SID, more)                                # from its start
        assert (again.turns, again.edited, again.pages) == (1, (), ())       # only what it says now
        reader.write(SID, jsonl(*LINES), project="-another-folder")          # the session's folder moved
        assert await history.read(SID, again) == first                       # the new file, whole
    asyncio.run(go())                                                        # one loop


def test_two_readers_of_one_answer_count_each_line_once():
    """Both go on from the same answer at the same time: the second waits for the first and finds nothing to add."""
    reader = FakeTranscriptReader()                                          # in memory
    path = reader.write(SID, jsonl(*LINES))                                  # a session's first turns
    history, _today = both(reader)                                           # the port's side

    async def go():
        """Two reads begun together."""
        first = await history.read(SID)                                      # from the start
        reader.append(path, jsonl(*LINES))                                   # the session went on
        answers = await asyncio.gather(history.read(SID, first), history.read(SID, first))  # together
        assert [a.turns for a in answers] == [2 * first.turns] * 2           # each line once, in both
    asyncio.run(go())                                                        # one loop


def test_a_conversation_longer_than_a_piece_is_whole():
    """A line cut between two pieces is one line, and the last piece ends the read."""
    reader, block = FakeTranscriptReader(), jsonl(*LINES)                    # a block of recorded lines
    reader.write_repeated(SID, block, 2 * TRANSCRIPT_PIECE_BYTES + len(block))  # more than two pieces
    times = (2 * TRANSCRIPT_PIECE_BYTES + len(block)) // len(block)          # how often it is repeated
    history, _today = both(reader)                                           # the port's side

    async def go():
        """The whole file, against one block of it."""
        seen = pieces(reader)                                                # every read
        whole = await history.read(SID)                                      # in pieces
        assert [size for _at, size in seen[:2]] == [TRANSCRIPT_PIECE_BYTES] * 2 and len(seen) == 3  # and an end
        reader.write(NOBODY, block)                                          # one block alone
        assert whole.turns == times * (await history.read(NOBODY)).turns and whole.problem is None  # no line lost
    asyncio.run(go())                                                        # one loop


def test_nothing_written_is_told_from_nothing_said():
    """No file is None, never an empty conversation; an id that names no file is refused; a file that cannot be read is
    an error."""
    reader = FakeTranscriptReader()                                          # nothing written
    history, _today = both(reader)                                           # the port's side

    async def go():
        """Each way of having nothing."""
        assert await history.read(NOBODY) is None and not await history.exists(NOBODY)  # not written yet
        assert (await history.cover(NOBODY), await history.first_prompt(NOBODY), await history.subagents(NOBODY)) \
            == ([], None, ())                                                # nothing to show
        reader.write(SID, b"")                                               # a file with nothing in it
        said = await history.read(SID)                                       # an answer all the same
        assert await history.exists(SID) and (said.prompt, said.turns) == (False, 0)  # written, and silent
        with pytest.raises(ValueError, match="not a session id"):            # it could name another file
            await history.read("../elsewhere")
    asyncio.run(go())                                                        # one loop


def history_on_disk(tmp_path):
    """The real reader over a made-up config folder: one conversation with one subagent, the same words in both."""
    env = FakeEnv(tmp_path)                                                  # its config folder is under `tmp_path`
    folder = env.config_dir() / "projects" / "-p-one"                        # one project
    (folder / SID / "subagents").mkdir(parents=True)                         # with one helper's folder
    said = {"type": "user", "cwd": "/p/one", "message": {"role": "user", "content": "a made-up prompt"}}  # one line
    (folder / f"{SID}.jsonl").write_bytes(jsonl(said))                       # the conversation
    (folder / SID / "subagents" / "agent-a1.jsonl").write_bytes(jsonl(said))   # its helper
    (folder / SID / "subagents" / "agent-a1.meta.json").write_text('{"agentType": "Explore", "finished": true}')
    return TranscriptReader(env), folder                                     # and where it is


def test_the_past_and_a_conversation_s_own_words(tmp_path):
    """The newest conversations with what was left out, how one began, its first prompt and its last lines."""
    reader, folder = history_on_disk(tmp_path)                               # real files
    history = behind(reader, env=FakeEnv(tmp_path))                          # the port's side
    config = FakeEnv(tmp_path).config_dir()                                  # the account's own folder
    assert (history.folder(), history.own_folders()) == (str(config), (str(config / "projects"),))  # and what is its own

    async def go():
        """Each answer once."""
        past = await history.past(5)                                         # the one there is: no helper's file
        assert [(p.conversation, p.place) for p in past.found] == [(SID, str(folder / f"{SID}.jsonl"))]  # and its place
        assert (past.older, past.unreadable) == (0, 0) and past.found[0].written_at  # nothing left out
        assert ((await history.past(0)).found, (await history.past(0)).older) == ((), 1)  # the bound is said
        began = await history.opening(past.found[0])                         # from its start
        assert (began.session_id, began.cwd, began.prompt) == (SID, "/p/one", "a made-up prompt")  # where, and what
        assert await history.first_prompt(SID) == "a made-up prompt"         # the same words
        assert any("a made-up prompt" in line for line in await history.cover(SID))  # its last lines
    asyncio.run(go())                                                        # one loop


def test_a_subagent_s_words_and_a_fork_s_parent(tmp_path):
    """What a helper's meta file says, what it said and where it ran; the job file of a session, off the loop."""
    reader, folder = history_on_disk(tmp_path)                               # real files
    history = behind(reader, FakeForkSource({"0000000a": "a-parent"}))       # with the job files
    listed = row_from_entry({"kind": "interactive", "cwd": "/p/one", "startedAt": 1, "sessionId": SID})  # no short id

    async def go():
        """Each answer once."""
        (helper,) = await history.subagents(SID)                             # the one there is
        assert (helper.agent, helper.type, helper.description, helper.finished) == ("a1", "Explore", "", True)
        assert helper.written_at and (await history.read(SID, agent=helper)).folders == ("/p/one",)  # when, and where
        assert [item.text for item in await history.items(SID, helper)] == ["a made-up prompt"]  # its words
        gone = dataclasses.replace(helper, place=str(folder / "gone.jsonl"))   # its file went since it was listed
        for read in (history.read(SID, agent=gone), history.items(SID, gone)):  # each way to its words
            with pytest.raises(OSError):                                     # said, never «nothing»
                await read
        assert (await history.fork_parent(ROW)).parent == "a-parent"         # the job file's word
        assert await history.fork_parent(listed) is None                     # a row with no job file
        assert await behind(reader).fork_parent(ROW) is None                 # no reader of them
        assert history.names_parents and not behind(reader).names_parents    # and it says so
    asyncio.run(go())                                                        # one loop
