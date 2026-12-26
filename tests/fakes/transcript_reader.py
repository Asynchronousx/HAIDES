"""Transcripts in memory: a test writes a session's lines (and its subagents') and appends to them as a session
would; nothing is read from disk. The paths look like the real ones under a made-up config directory, and the
real reader's own rules decide what a session id may be and where a read begins.

A large conversation (292 MB, measured on one real session) is a block of lines repeated to a size
(`write_repeated`): the fake keeps the block and the size, and builds only the bytes a read asks for."""
from __future__ import annotations

from pathlib import Path                                                     # the made-up paths

from ade.adapters.claude.transcript_reader import (SubagentFiles, TranscriptFile, TranscriptFiles,  # its shapes
                                                   TranscriptReader, _file_name, _start)  # the adapter; its two rules
from ade.model.claude.transcript import END_READ_BYTES, START_READ_BYTES     # the end's and the start's bounds
from ade.model.settings import TRANSCRIPT_PIECE_BYTES                        # one read's bound, as the real one's

CONFIG = Path("/made-up-config")                                             # never touched


class Repeated:
    """A file's content as `block` repeated `size // len(block)` times, never built whole: a slice is built from
    the block alone. Not appended to."""

    def __init__(self, block: bytes, size: int):
        """`size` is rounded down to whole blocks, so the file ends with a whole line."""
        if not block:                                                        # nothing to repeat
            raise ValueError("a repeated file needs a block")                # refused
        self.block, self.size = bytes(block), size - size % len(block)       # whole blocks only

    def __len__(self) -> int:
        """The file's size in bytes."""
        return self.size                                                     # as `stat` would say

    def __getitem__(self, cut: slice) -> bytes:
        """The bytes from `cut.start` to `cut.stop` (no step), built from the block alone."""
        start, stop, _step = cut.indices(self.size)                          # inside the file
        if stop <= start:                                                    # nothing asked
            return b""                                                       # empty
        n = len(self.block)                                                  # one block's length
        first, last = start // n, (stop - 1) // n                            # the blocks it touches
        if first == last:                                                    # inside one block
            return self.block[start - first * n:stop - first * n]            # its part
        head, tail = self.block[start - first * n:], self.block[:stop - last * n]  # the cut ends
        return b"".join([head, *([self.block] * (last - first - 1)), tail])  # one allocation: the answer


class FakeTranscriptReader:
    """`files` maps a made-up path to its bytes; `metas` a subagent transcript's path to its parsed meta."""
    ADAPTER = TranscriptReader                                               # checked against it

    def __init__(self):
        """No transcript yet."""
        self.files: dict[Path, bytes | Repeated] = {}                        # every transcript, by path
        self.metas: dict[Path, dict[str, object] | None] = {}                # a subagent's meta, by its transcript
        self.written_at: dict[Path, float | None] = {}                       # a subagent file's time; None: written now
        self._written: dict[Path, int] = {}                                  # when each file was last written
        self._tick = 0                                                       # a counter of writes, for «newest»
        self.started: list[tuple[Path, int]] = []                            # each `read_start`: (path, bytes given)

    def write(self, session_id: str, data: bytes = b"", project: str = "-home-user-project-1") -> Path:
        """Create (or replace) a session's transcript in `project`'s folder; its path."""
        path = CONFIG / "projects" / project / _file_name(session_id)        # as the real layout has it
        self.files[path] = bytes(data)                                       # the whole content
        self._tick += 1                                                      # one more write
        self._written[path] = self._tick                                     # the latest write
        return path                                                          # for appends

    def write_repeated(self, session_id: str, block: bytes, size: int, project: str = "-home-user-project-1") -> Path:
        """A session's transcript of `size` bytes (rounded down to whole blocks), `block` repeated; its path."""
        path = CONFIG / "projects" / project / _file_name(session_id)        # as the real layout has it
        self.files[path] = Repeated(block, size)                             # kept as the block and the size
        self._tick += 1                                                      # one more write
        self._written[path] = self._tick                                     # the latest write
        return path                                                          # for the test

    def append(self, path: Path, data: bytes) -> None:
        """Add bytes at the end, as a running session does."""
        self.files[path] += bytes(data)                                      # append-only
        self._tick += 1                                                      # one more write
        self._written[path] = self._tick                                     # the latest write

    def add_subagent(self, transcript: Path, agent: str, data: bytes = b"",
                     meta: dict[str, object] | None = None, written_at: float | None = None) -> Path:
        """A subagent's transcript beside the session's, with its meta (None: missing or unreadable) and the wall-clock
        second its file was last written. Left out, the file is one being written now: the fake has no clock of its
        own to say «now» in the use case's terms, so it keeps None, which the strip's rule reads as today's rule
        (running while the session's process lives and the flag is absent: the mark of a file written now)."""
        path = transcript.with_suffix("") / "subagents" / f"agent-{agent}.jsonl"  # the real layout
        self.files[path], self.metas[path] = bytes(data), meta               # both files
        self.written_at[path] = written_at                                   # its time, or None: written now
        return path                                                          # for appends

    async def find_transcript(self, session_id: str) -> Path | None:
        """The session's transcript, the most recently written when several folders hold one; None when none."""
        name = _file_name(session_id)                                        # the real refusal
        found = [p for p in self.files if p.name == name and p.parent.parent.name == "projects"]  # not a subagent's
        return max(found, key=lambda p: self._written.get(p, 0), default=None)  # the newest

    async def read_from(self, path: Path, offset: int) -> tuple[bytes, int]:
        """At most one piece (`TRANSCRIPT_PIECE_BYTES`) from `offset` (from 0 when the file is now shorter), and the
        new offset."""
        if path not in self.files:                                           # as the real `open` fails
            raise FileNotFoundError(2, "No such file or directory", str(path))
        data = self.files[path]                                              # the whole file
        start = _start(offset, len(data))                                    # the real rule
        piece = data[start:start + TRANSCRIPT_PIECE_BYTES]                   # built alone for a repeated file
        return piece, start + len(piece)                                     # one piece

    async def read_end(self, path: Path) -> tuple[bytes, int]:
        """The last bytes, at most `END_READ_BYTES` (built alone for a repeated file), and where they begin."""
        if path not in self.files:                                           # as the real `open` fails
            raise FileNotFoundError(2, "No such file or directory", str(path))
        data = self.files[path]                                              # the whole file
        start = max(0, len(data) - END_READ_BYTES)                           # the real rule
        return data[start:len(data)], start                                  # the end only

    async def read_start(self, path: Path) -> bytes:
        """The first bytes, at most `START_READ_BYTES` (built alone for a repeated file), recorded in `started` with
        how many were given (the history's read)."""
        if path not in self.files:                                           # as the real `open` fails
            raise FileNotFoundError(2, "No such file or directory", str(path))
        data = self.files[path][0:START_READ_BYTES]                          # the start only
        self.started.append((path, len(data)))                               # what was asked, for the test
        return bytes(data)                                                   # as read

    async def subagent_files(self, transcript: Path) -> list[SubagentFiles]:
        """The subagents written beside `transcript`, sorted by agent id."""
        folder = transcript.with_suffix("") / "subagents"                    # the real layout
        found = [SubagentFiles(p.name[len("agent-"):-len(".jsonl")], p, self.metas.get(p), self.written_at.get(p))
                 for p in self.files if p.parent == folder]                  # each subagent's transcript, its time
        return sorted(found, key=lambda files: files.agent)                  # by agent id

    async def newest_transcripts(self, limit: int) -> TranscriptFiles:
        """The conversations' transcripts (directly in a project folder: never a subagent's), the most recently written
        first (by the order of the writes), at most `limit`, each with the time a test set in `written_at` (None
        otherwise); how many older ones were left out; none refused (nothing here can refuse)."""
        if limit < 0:                                                        # the real refusal
            raise ValueError(f"a limit is never negative: {limit}")          # the same message
        found = sorted((p for p in self.files if p.parent.parent.name == "projects"),  # not a subagent's
                       key=lambda p: (self._written.get(p, 0), str(p)), reverse=True)  # the newest first
        files = [TranscriptFile(p.name[:-len(".jsonl")], p, self.written_at.get(p)) for p in found[:limit]]
        return TranscriptFiles(files, max(0, len(found) - limit), 0)         # with what was left out
