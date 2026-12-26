"""Contract of `TranscriptReader.subagent_files`' new field: each subagent's file time, read with the
listing, in wall-clock seconds; only inside `tmp_path`, with a made-up config directory. The fake keeps the time it
was given (None: written now). Every expected value is written out here.
"""
import asyncio                                                               # the reader's coroutines
import os                                                                    # file times

from ade.adapters.claude.transcript_reader import TranscriptReader           # under test
from ade.adapters.env import Env                                             # a made-up environment
from tests.fakes.transcript_reader import FakeTranscriptReader               # the fake's side

SID = "00000000-0000-4000-8000-000000000001"                                 # a made-up session id
LINE = b'{"type":"user","n":1}\n'                                            # one complete line


def test_each_subagent_comes_with_its_files_time(tmp_path):
    # Catches: a subagent's mark judged with no time (every old file read as running), or the meta file's time read
    # instead of its transcript's (a meta is written once; the transcript while it works).
    config = tmp_path / "config"                                             # the made-up config directory
    transcript = config / "projects" / "-home-user-project-1" / f"{SID}.jsonl"
    folder = transcript.with_suffix("") / "subagents"                        # the real layout
    folder.mkdir(parents=True)
    transcript.write_bytes(LINE)
    for agent, seconds in (("b2", 1_790_000_000), ("a1", 1_790_000_500)):    # two subagents, two times
        path = folder / f"agent-{agent}.jsonl"
        path.write_bytes(LINE)
        os.utime(path, (seconds, seconds))                                   # its transcript's time
        meta = folder / f"agent-{agent}.meta.json"
        meta.write_text('{"agentType": "Explore"}', encoding="utf-8")
        os.utime(meta, (1_000_000_000, 1_000_000_000))                       # the meta's, much older
    reader = TranscriptReader(Env({"HOME": str(tmp_path), "CLAUDE_CONFIG_DIR": str(config)}))
    found = asyncio.run(reader.subagent_files(transcript))
    assert [(f.agent, f.written_at) for f in found] == [("a1", 1_790_000_500.0), ("b2", 1_790_000_000.0)]


def test_the_fake_keeps_the_time_it_was_given(tmp_path):
    # Catches: a fake that drops the time, so that no test of the strip's marks could give one.
    reader = FakeTranscriptReader()
    path = reader.write(SID, LINE)
    reader.add_subagent(path, "a1", LINE, {}, 1_790_000_000.0)               # a time given
    reader.add_subagent(path, "a2", LINE, {})                                # written now
    found = asyncio.run(reader.subagent_files(path))
    assert [(f.agent, f.written_at) for f in found] == [("a1", 1_790_000_000.0), ("a2", None)]
