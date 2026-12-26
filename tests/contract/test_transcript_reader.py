"""Contract of `adapters.claude.transcript_reader`, only inside `tmp_path`: a made-up config directory laid out as
Claude Code 2.1.322 lays it out. The fake answers the same assertions from memory.

`read_from` returns at most one piece (`TRANSCRIPT_PIECE_BYTES`), never the whole rest of a file; a caller that
wants the end reads again."""
import asyncio                                                               # the reader's coroutines
import json                                                                  # meta files
import os                                                                    # file times
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised sides

from ade.adapters.claude.transcript_reader import TranscriptReader           # under test
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.settings import TRANSCRIPT_PIECE_BYTES                        # one read's bound: 8 MiB
from tests.fakes.transcript_reader import FakeTranscriptReader               # the same contract, in memory

SID = "00000000-0000-4000-8000-000000000001"                                 # a made-up session id
LINE_1, LINE_2 = b'{"type":"user","n":1}\n', b'{"type":"assistant","n":2}\n'  # two complete lines


class Side:
    """One side of the contract: the real reader over files in `tmp_path`, or the fake; written the same way."""

    def __init__(self, which: str, root: Path):
        """`root/config` is the real side's config directory."""
        self.which, self.config = which, root / "config"                     # the side; its config directory
        self.fake = FakeTranscriptReader() if which == "fake" else None      # the fake keeps its own files
        self.reader = self.fake or TranscriptReader(Env({"HOME": str(root), "CLAUDE_CONFIG_DIR": str(self.config)}))
        self._age = 0                                                        # file times, older first

    def write(self, session_id: str, data: bytes, project: str = "-home-user-project-1") -> Path:
        """A transcript in `project`'s folder, written after every earlier one."""
        if self.fake:                                                        # in memory
            return self.fake.write(session_id, data, project)                # the fake's own writer
        path = self.config / "projects" / project / f"{session_id}.jsonl"    # the real layout
        path.parent.mkdir(parents=True, exist_ok=True)                       # its folder
        path.write_bytes(data)                                               # the content
        self._age += 1                                                       # later than the last one
        os.utime(path, ns=(10**18 + self._age, 10**18 + self._age))          # a made-up, increasing time
        return path                                                          # for appends

    def append(self, path: Path, data: bytes) -> None:
        """Bytes added at the end, as a running session adds them."""
        if self.fake:                                                        # in memory
            return self.fake.append(path, data)                              # the fake's own
        with open(path, "ab") as handle:                                     # append-only
            handle.write(data)                                               # added

    def subagent(self, transcript: Path, agent: str, meta: object) -> None:
        """A subagent's transcript, with its meta file: a dict, None (missing) or bytes (damaged)."""
        if self.fake:                                                        # in memory
            self.fake.add_subagent(transcript, agent, LINE_1, meta if isinstance(meta, dict) else None)
            return                                                           # done
        folder = transcript.with_suffix("") / "subagents"                    # the real layout
        folder.mkdir(parents=True, exist_ok=True)                            # its folder
        (folder / f"agent-{agent}.jsonl").write_bytes(LINE_1)                # its transcript
        if meta is not None:                                                 # a meta file was written
            data = json.dumps(meta).encode() if isinstance(meta, dict) else meta  # good or damaged
            (folder / f"agent-{agent}.meta.json").write_bytes(data)          # beside it


@pytest.fixture(params=["real", "fake"])
def side(request, tmp_path):
    """Each test runs on both sides."""
    side = Side(request.param, tmp_path)                                     # the side
    if request.param == "real":                                              # the config directory exists
        side.config.mkdir()                                                  # as on a machine with Claude Code
    return side                                                              # for the test


def test_find_transcript_by_file_name_in_any_project_folder(side):
    """None before the session wrote anything; then `<config>/projects/<any>/<id>.jsonl`; when the folder moved
    (`/cd`), the most recently written one. Would catch: a transcript looked for under the session's cwd only."""
    run = lambda coro: asyncio.run(coro)                                     # one coroutine at a time
    assert run(side.reader.find_transcript(SID)) is None                     # none yet: no prompt
    side.write(SID, LINE_1, project="-home-user-project-1")                  # first folder
    side.write(SID, LINE_2, project="-home-user-project-1-src")              # the folder after a `/cd`
    side.write("00000000-0000-4000-8000-000000000002", LINE_1)               # another session
    found = run(side.reader.find_transcript(SID))                            # where it writes now
    assert (found.name, found.parent.name) == (f"{SID}.jsonl", "-home-user-project-1-src")


def test_read_from_returns_what_was_added_and_starts_again_after_a_replacement(side):
    """From the offset to the end (a file under one piece) with the new offset; nothing added gives `(b"", offset)`;
    a cut last line comes as it is (the model keeps it for the next read); a file now shorter than the offset is read
    from 0. Would catch: lines read twice or skipped, or a replaced transcript never read again."""
    run = lambda coro: asyncio.run(coro)                                     # one coroutine at a time
    path = side.write(SID, LINE_1 + b'{"type":"cu')                          # a line still being written
    assert run(side.reader.read_from(path, 0)) == (LINE_1 + b'{"type":"cu', 33)  # to the end, cut line included
    assert run(side.reader.read_from(path, 33)) == (b"", 33)                 # nothing added
    side.append(path, b't"}\n' + LINE_2)                                     # the line ends, another comes
    assert run(side.reader.read_from(path, 22)) == (b'{"type":"cut"}\n' + LINE_2, 64)  # from the cut line's start
    path = side.write(SID, LINE_2)                                           # replaced by a shorter file
    assert run(side.reader.read_from(path, 64)) == (LINE_2, 27)              # read again from 0


def test_read_from_returns_at_most_one_piece(side):
    """A file longer than one piece is read in pieces: the first `TRANSCRIPT_PIECE_BYTES`, then the rest from there.
    Would catch: the whole rest of a large file read at once (292 MB held for one real session)."""
    run = lambda coro: asyncio.run(coro)                                     # one coroutine at a time
    data = (LINE_1 * (TRANSCRIPT_PIECE_BYTES // len(LINE_1) + 10))           # a little over one piece
    path = side.write(SID, data)                                             # written once
    first, end = run(side.reader.read_from(path, 0))                         # one piece
    assert (len(first), end, first) == (TRANSCRIPT_PIECE_BYTES, TRANSCRIPT_PIECE_BYTES, data[:TRANSCRIPT_PIECE_BYTES])
    rest, end = run(side.reader.read_from(path, end))                        # the rest, from there
    assert (rest, end) == (data[TRANSCRIPT_PIECE_BYTES:], len(data))         # to the end: shorter than a piece


def test_subagents_are_listed_by_id_with_their_meta(side):
    """Each `agent-<id>.jsonl` with its meta parsed; a missing or damaged meta is None; sorted by id; `[]` when
    there are none. Would catch: a subagent dropped because its meta is half-written."""
    run = lambda coro: asyncio.run(coro)                                     # one coroutine at a time
    path = side.write(SID, LINE_1)                                           # the session's transcript
    assert run(side.reader.subagent_files(path)) == []                       # none yet
    side.subagent(path, "b2", {"agentType": "general-purpose", "finished": True})  # a finished one
    side.subagent(path, "a1", None)                                          # no meta file
    side.subagent(path, "c3", b"{half")                                      # a meta being written
    found = run(side.reader.subagent_files(path))                            # the strip's source
    assert [(f.agent, f.transcript.name, f.meta) for f in found] == [
        ("a1", "agent-a1.jsonl", None), ("b2", "agent-b2.jsonl", {"agentType": "general-purpose", "finished": True}),
        ("c3", "agent-c3.jsonl", None)]


@pytest.mark.parametrize("bad", ["", ".", "..", "../x", "a/b", "nul\0"])
def test_an_id_that_names_another_path_is_refused(side, bad):
    """An id that is empty or holds a path is refused before the disk is read.
    Would catch: `../../settings` read as a transcript."""
    with pytest.raises(ValueError, match="not a session id"):                # refused
        asyncio.run(side.reader.find_transcript(bad))


def test_a_vanished_transcript_and_a_negative_offset_are_errors(side):
    """Reading a file that is not there raises `FileNotFoundError`; a negative offset is a `ValueError`.
    Would catch: a deleted transcript read as an empty one."""
    path = side.write(SID, LINE_1)                                           # one transcript
    with pytest.raises(FileNotFoundError):                                   # never an empty read
        asyncio.run(side.reader.read_from(path.with_name("absent.jsonl"), 0))
    with pytest.raises(ValueError, match="never negative"):                  # a caller's mistake
        asyncio.run(side.reader.read_from(path, -1))


def test_a_missing_config_directory_is_an_error_not_none(tmp_path):
    """A `CLAUDE_CONFIG_DIR` that points nowhere raises; a config directory with no `projects` yet is None.
    Would catch: a wrong config directory shown as «no transcript» for every session."""
    reader = TranscriptReader(Env({"HOME": str(tmp_path), "CLAUDE_CONFIG_DIR": str(tmp_path / "absent")}))
    with pytest.raises(FileNotFoundError, match="config directory is missing"):  # named
        asyncio.run(reader.find_transcript(SID))
    (tmp_path / "absent").mkdir()                                            # exists now, still empty
    assert asyncio.run(reader.find_transcript(SID)) is None                  # none yet
