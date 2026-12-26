"""Conversation files are read in pieces and parsed off the loop (one real session's file held 292 MB, too much to
read whole and parse on the loop under one lock for the whole backend). On the scene
`crowd`'s 64 MiB conversation beside 207 subagents: no read returns more than `TRANSCRIPT_PIECE_BYTES`, every
`digest` runs in a worker thread, the loop's 10 ms heartbeat is never 100 ms late (a test marked `timing`, run alone:
`.venv/bin/python -m pytest -q -m timing tests/usecases/test_transcripts_pieces.py -s`), and the facts
are the one-pass read's. One lock per file: a small row's panels never wait behind a large row's read.
"""
import asyncio                                                               # the use case is async
import json                                                                  # made-up lines
import threading                                                             # which thread ran a parse

import pytest                                                                # the `timing` marker

from ade.model.settings import TRANSCRIPT_PIECE_BYTES                        # the new bound: 8 MiB
from ade.model.claude import reading as module                               # its `digest`, `parse_line`, spied on
from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.usecases.transcripts import Transcripts                             # under test
from ade.usecases.view import ViewHub                                        # where the panels go
from tests.contract.test_watch_helper import Heartbeat                       # the loop's 10 ms beat
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fake app's adapters
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.scenes import crowd                                         # the 64 MiB conversation
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.usecases.changes_rig import edit, jsonl                           # a recorded edit line, re-aimed
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader

LATE_MAX_S = 0.100                                                           # the gate of the parse
SMALL_SID = "00000000-0000-4000-8000-0000000000aa"                           # a small conversation
ATLAS_ROW = {"pid": 5101, "cwd": crowd.ATLAS, "kind": "interactive", "startedAt": 1794600000001,
             "sessionId": crowd.ATLAS_SID, "status": "idle"}                 # the large row, written out
SMALL_ROW = {"pid": 5199, "cwd": "/home/user/small", "kind": "interactive", "startedAt": 1794600000099,
             "sessionId": SMALL_SID, "status": "idle"}                       # a small row


def crowd_reader(tmp_path) -> FakeTranscriptReader:
    """The scene's transcripts: the 64 MiB conversation and its 207 subagents, the other rows'."""
    adapters = fake_adapters(tmp_path, home=FIXTURE_HOME)                    # the fake app's defaults
    crowd.prepare(adapters, tmp_path)                                        # the scene
    return adapters.transcripts                                              # its reader


def built(reader) -> tuple[Transcripts, list, FakeLog]:
    """The use case over `reader`, what a page receives, and the log."""
    log = FakeLog()                                                          # in memory
    hub = ViewHub(FakeClock(), FakeSettingsStore(), log)                     # the one view state
    pushed: list = []                                                        # every tree pushed
    hub.subscribe(pushed.append)                                             # one page
    return Transcripts(over(reader), hub, log), pushed, log                  # under test


def spied(reader, monkeypatch) -> tuple[list, list]:
    """Every read's length, and the thread every `digest` and `parse_line` of a transcript's reading ran in."""
    sizes, threads, read, digest, parse = [], [], reader.read_from, module.digest, module.parse_line  # the originals

    async def read_from(path, offset):
        """The fake's read, its length kept."""
        data, end = await read(path, offset)                                 # as served
        sizes.append(len(data))                                              # how much at once
        return data, end
    reader.read_from = read_from                                             # the use case calls it by attribute
    monkeypatch.setattr(module, "digest", lambda lines: threads.append(threading.get_ident()) or digest(lines))
    monkeypatch.setattr(module, "parse_line", lambda raw: threads.append(threading.get_ident()) or parse(raw))
    return sizes, threads                                                    # filled as the reads go


def read_64_mib(tmp_path, monkeypatch, beat: bool):
    """The large row's conversation and its 207 subagents read once: (the reads' sizes, the parses' threads, the loop's
    thread, the touched paths, has_prompt, the pages, the problem, the worst lateness or None without a heartbeat)."""
    reader = crowd_reader(tmp_path)
    sizes, threads = spied(reader, monkeypatch)
    use, _pushed, _log = built(reader)
    row = row_from_entry(ATLAS_ROW)                                          # the large row

    async def body():
        heart = await Heartbeat.beating() if beat else None                  # on the loop from now on
        touched = await use.touched_paths(row, crowd.ATLAS)                  # the conversation and its subagents
        worst = await heart.stop() if heart else None                        # the worst beat during the read
        return threading.get_ident(), touched, await use.has_prompt(row), await use.artifacts(row), worst
    loop_thread, touched, prompt, pages, worst = asyncio.run(body())
    return sizes, threads, loop_thread, touched, prompt, pages, use.problem(row), worst


def test_the_64_mib_conversation_is_read_in_pieces_and_parsed_off_the_loop(tmp_path, monkeypatch):
    # The exact part. Catches: a read of the whole rest of a large file (292 MB held at once), its
    # parse on the loop (late by 0.1–1.6 s every few seconds at idle, measured on 20 Nov), or facts that differ from
    # one pass. The lateness itself is the `timing` test below.
    sizes, threads, loop_thread, touched, prompt, pages, problem, _late = read_64_mib(tmp_path, monkeypatch, False)
    assert sizes and max(sizes) <= TRANSCRIPT_PIECE_BYTES and sizes.count(TRANSCRIPT_PIECE_BYTES) >= 7  # in pieces
    assert threads and loop_thread not in threads                            # every parse in a worker thread
    subagents = {f"{crowd.ATLAS}/sub/made_up_{n}.py" for n in range(207)}    # each subagent's one edit
    assert touched == frozenset({f"{crowd.ATLAS}/src/made_up.py"} | subagents)  # the one-pass facts
    assert (prompt, pages, problem) == (True, (), None)


@pytest.mark.timing
def test_the_loop_is_never_100_ms_late_while_64_mib_are_parsed(tmp_path, monkeypatch):
    # Timed (run alone, `-m timing`). Catches: the loop held while a large
    # conversation is read and parsed.
    *_rest, worst = read_64_mib(tmp_path, monkeypatch, True)
    print(f"heartbeat worst lateness while reading 64 MiB: {worst * 1000:.1f} ms")
    assert worst < LATE_MAX_S, f"the loop was {worst * 1000:.0f} ms late"    # never stalled


def test_a_small_rows_panels_are_pushed_before_a_large_rows_read_ends(tmp_path):
    # Catches: one lock for the whole backend, so the selected row's small file waits behind another row's 64 MiB.
    reader = crowd_reader(tmp_path)
    path = reader.write(SMALL_SID, jsonl({"type": "frame-link", "frameUrl": "https://example.invalid/small",
                                          "title": "small page"}), project="-home-user-small")
    reader.add_subagent(path, "s1", b"", {"agentType": "Explore", "description": "small"})  # one subagent
    use, pushed, _log = built(reader)

    async def body():
        large = asyncio.ensure_future(use.touched_paths(row_from_entry(ATLAS_ROW), crowd.ATLAS))  # the counts' read
        await asyncio.sleep(0.02)                                            # under way
        await use.follow(row_from_entry(SMALL_ROW))                          # the selected small row
        done_then = large.done()                                             # the large read, at the small push
        await large                                                          # ends later
        return done_then, pushed[-1]["panels"]
    done_then, panels = asyncio.run(body())
    assert not done_then                                                     # the small one did not wait
    assert [a["title"] for a in panels["artifacts"]] == ["small page"] and [s["agent"] for s in panels["strip"]] == ["s1"]


def test_a_line_cut_between_two_pieces_is_one_line(tmp_path):
    # Catches: a line split at a piece's end read as two lines (two parse problems, a lost edit).
    reader, sid = FakeTranscriptReader(), "00000000-0000-4000-8000-0000000000bb"
    pad = TRANSCRIPT_PIECE_BYTES - 40                                        # the first line ends past the piece
    prompt = json.dumps({"type": "user", "message": {"role": "user", "content": "x" * pad}}).encode() + b"\n"
    data = prompt + jsonl(edit("/home/user/cut/after.py", "/home/user/cut"))  # an edit after it
    assert len(prompt) > TRANSCRIPT_PIECE_BYTES                              # the cut falls inside the first line
    reader.write(sid, data)
    use, _pushed, _log = built(reader)
    row = row_from_entry({**SMALL_ROW, "sessionId": sid, "cwd": "/home/user/cut"})

    async def body():
        return await use.touched_paths(row, "/home/user/cut"), await use.has_prompt(row)
    assert asyncio.run(body()) == (frozenset({"/home/user/cut/after.py"}), True) and use.problem(row) is None


def test_a_file_that_shrank_between_two_pieces_is_read_again_from_its_start(tmp_path):
    # Catches: a replaced transcript (shorter than the offset reached) whose old facts stay mixed with the new ones.
    reader, sid = FakeTranscriptReader(), "00000000-0000-4000-8000-0000000000cc"
    big = jsonl(*[edit(f"/home/user/w/old_{n}.py", "/home/user/w") for n in range(3)])  # three old edits
    pad = jsonl({"type": "user", "message": {"role": "user", "content": "y" * TRANSCRIPT_PIECE_BYTES}})  # past a piece
    path = reader.write(sid, big + pad)                                      # two pieces long
    read = reader.read_from

    async def replacing(p, offset):
        """After the first piece, the session replaces its file with a short one."""
        answer = await read(p, offset)                                       # as served
        if offset == 0 and len(answer[0]) == TRANSCRIPT_PIECE_BYTES:         # the first piece of the long file
            reader.write(sid, jsonl(edit("/home/user/w/new.py", "/home/user/w")))  # replaced meanwhile
        return answer
    reader.read_from = replacing                                             # the use case calls it by attribute
    use, _pushed, _log = built(reader)
    row = row_from_entry({**SMALL_ROW, "sessionId": sid, "cwd": "/home/user/w"})
    assert asyncio.run(use.touched_paths(row, "/home/user/w")) == frozenset({"/home/user/w/new.py"}) and path


def test_a_subagents_view_is_read_in_pieces_and_parsed_off_the_loop(tmp_path, monkeypatch):
    # Catches: a subagent's whole file read at once and parsed on the loop when its view is opened.
    reader, sid = FakeTranscriptReader(), "00000000-0000-4000-8000-0000000000dd"
    path = reader.write(sid, jsonl({"type": "user", "message": {"role": "user", "content": "go"}}))
    text = {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "z" * 1000}]}}
    reader.add_subagent(path, "big", jsonl(text) * 9000, {"agentType": "Explore", "description": "big"})  # > 8 MiB
    sizes, threads = spied(reader, monkeypatch)
    use, _pushed, _log = built(reader)
    row = row_from_entry({**SMALL_ROW, "sessionId": sid})

    async def body():
        return threading.get_ident(), await use.subagent_items(row, "big")
    loop_thread, items = asyncio.run(body())
    assert len(items) == 9000 and max(sizes) <= TRANSCRIPT_PIECE_BYTES and len(sizes) >= 2  # in pieces, every line
    assert threads and loop_thread not in threads                            # parsed in a worker thread


def test_a_read_overtaken_between_two_pieces_pushes_and_logs_nothing_and_keeps_its_facts(tmp_path):
    # Catches: the old row's panels pushed after the selection moved (the selection's epoch), or a file read again
    # from its start because a read was overtaken (its facts are the file's, whoever asked).
    reader = crowd_reader(tmp_path)
    offsets, read, gate = [], reader.read_from, asyncio.Event()             # the offsets asked; the hold

    async def held(path, offset):
        """The large conversation's second piece waits for the gate."""
        if path.name == f"{crowd.ATLAS_SID}.jsonl":                          # the large one
            offsets.append(offset)                                           # where each read began
            if offset == TRANSCRIPT_PIECE_BYTES:                             # its second piece
                await gate.wait()                                            # held
        return await read(path, offset)
    reader.read_from = held                                                  # the use case calls it by attribute
    use, pushed, log = built(reader)
    row = row_from_entry(ATLAS_ROW)

    async def body():
        refresh = asyncio.ensure_future(use.refresh(row))                    # the selected row's panels
        while TRANSCRIPT_PIECE_BYTES not in offsets:                         # its first piece merged
            await asyncio.sleep(0.01)
        use.let_go()                                                         # the selection moves on
        mark = len(pushed)                                                   # from here on
        gate.set()                                                           # the read goes on
        await refresh                                                        # and ends
        after, asked = pushed[mark:], len(offsets)                           # what it pushed; reads so far
        await use.touched_paths(row, crowd.ATLAS)                            # read again later
        return after, offsets[asked:]
    after, later = asyncio.run(body())
    assert after == [] and log.events == []                                  # nothing pushed, nothing logged
    assert later and min(later) > TRANSCRIPT_PIECE_BYTES                     # its facts kept: never from 0 again
