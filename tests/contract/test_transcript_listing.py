"""Contract of `TranscriptReader.newest_transcripts`, the listing behind the new-session panel's past conversations:
the real reader over a made-up config folder in `tmp_path`, and the fake from memory, answering the same assertions.
Nothing outside `tmp_path` is read.
"""
import asyncio                                                               # the reader's coroutines
import os                                                                    # file times, a refused folder
from pathlib import Path                                                     # folders

import pytest                                                                # both sides

from ade.adapters.claude.transcript_reader import TranscriptReader           # under test
from ade.adapters.env import Env                                             # a made-up environment
from tests.fakes.transcript_reader import FakeTranscriptReader               # the same contract, in memory

LINE = b'{"type":"user","message":{"content":"made-up"}}\n'                  # one line


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                               # unique per n


class Side:
    """The real reader over `root/config`, or the fake; files written oldest first."""

    def __init__(self, which: str, root: Path):
        """The side and its config folder (made for the real side)."""
        self.config = root / "config"                                        # the real side's config folder
        self.fake = FakeTranscriptReader() if which == "fake" else None      # in memory
        self.reader = self.fake or TranscriptReader(Env({"HOME": str(root), "CLAUDE_CONFIG_DIR": str(self.config)}))
        self._age = 0                                                        # later writes, later times
        if not self.fake:                                                    # the config folder exists
            self.config.mkdir()                                              # as on a machine with Claude Code

    def write(self, session_id: str, project: str = "-home-user-garden") -> Path:
        """A conversation's transcript in `project`'s folder, written after every earlier one."""
        self._age += 1                                                       # later than the last one
        if self.fake:                                                        # in memory
            path = self.fake.write(session_id, LINE, project)                # the fake's own writer
            self.fake.written_at[path] = 1000.0 + self._age                  # its time, as a test sets it
            return path                                                      # where it is
        path = self.config / "projects" / project / f"{session_id}.jsonl"    # the real layout
        path.parent.mkdir(parents=True, exist_ok=True)                       # its folder
        path.write_bytes(LINE)                                               # the content
        os.utime(path, (1000.0 + self._age, 1000.0 + self._age))             # a made-up, increasing time
        return path                                                          # where it is

    def subagent(self, transcript: Path) -> None:
        """A subagent's transcript beside a conversation's, one folder deeper."""
        if self.fake:                                                        # in memory
            self.fake.add_subagent(transcript, "a1", LINE)                   # the fake's own
            return                                                           # done
        folder = transcript.with_suffix("") / "subagents"                    # the real layout
        folder.mkdir(parents=True)                                           # its folder
        (folder / "agent-a1.jsonl").write_bytes(LINE)                        # its transcript

    def listed(self, limit: int) -> tuple:
        """(session ids newest first, times, older, unreadable) of one listing."""
        found = asyncio.run(self.reader.newest_transcripts(limit))           # one listing
        return ([f.session_id for f in found.files], [f.written_at for f in found.files], found.older,
                found.unreadable)                                            # as answered


@pytest.fixture(params=["real", "fake"])
def side(request, tmp_path):
    """Each test runs on both sides."""
    return Side(request.param, tmp_path)                                     # the side


def test_the_newest_first_within_the_bound_and_the_older_counted(side):
    # Catches: files listed in another order than their last write, a bound not applied, or the files past it
    # dropped without a count (the panel's «n older files not searched» would be silent).
    for n in range(1, 6):                                                    # five conversations, oldest first
        side.write(sid(n), project=f"-home-user-p{n % 2}")                  # in two project folders
    assert side.listed(10) == ([sid(5), sid(4), sid(3), sid(2), sid(1)], [1005.0, 1004.0, 1003.0, 1002.0, 1001.0], 0, 0)
    assert side.listed(2) == ([sid(5), sid(4)], [1005.0, 1004.0], 3, 0)      # the two newest; three older
    assert side.listed(0) == ([], [], 5, 0)                                  # nothing read, all counted


def test_a_subagents_transcript_is_never_listed_and_a_copy_in_two_folders_is_listed_twice(side):
    # Catches: a subagent's file (one folder deeper) taken for a conversation; the reader deciding which copy of a
    # conversation counts (that is the model's rule: both files are listed, the newest first).
    first = side.write(sid(1), project="-home-user-garden")                  # a conversation
    side.subagent(first)                                                     # its subagent
    side.write(sid(1), project="-home-user-garden-sub")                      # the same, after a `/cd`
    assert side.listed(10)[0] == [sid(1), sid(1)]                            # two files, no subagent


def test_none_before_any_session_wrote_and_a_negative_bound_refused(side):
    # Catches: a missing `projects` folder raised as an error, or a negative bound read as «everything».
    assert side.listed(5) == ([], [], 0, 0)                                  # no projects folder yet
    with pytest.raises(ValueError):                                          # a caller's mistake
        asyncio.run(side.reader.newest_transcripts(-1))


def test_a_missing_config_folder_raises(tmp_path):
    # Catches: a wrong CLAUDE_CONFIG_DIR read as «no past conversation».
    reader = TranscriptReader(Env({"HOME": str(tmp_path), "CLAUDE_CONFIG_DIR": str(tmp_path / "absent")}))
    with pytest.raises(FileNotFoundError):                                   # said, never «none»
        asyncio.run(reader.newest_transcripts(5))


def test_a_refused_project_folder_is_counted_and_a_stray_file_ignored(tmp_path):
    # Catches: a folder the system refuses dropped in silence (the panel says «n could not be read»), or a file
    # lying beside the project folders counted as refused.
    side = Side("real", tmp_path)                                            # the real reader only: a mode bit
    side.write(sid(1), project="-home-user-garden")                          # one readable conversation
    shut = side.write(sid(2), project="-home-user-shut").parent              # a folder about to be refused
    (side.config / "projects" / "stray.txt").write_bytes(b"x")               # not a folder
    shut.chmod(0)                                                            # refused to list
    try:
        assert side.listed(10) == ([sid(1)], [1001.0], 0, 1)                 # one listed, one folder refused
    finally:
        shut.chmod(0o700)                                                    # given back for the clean-up
