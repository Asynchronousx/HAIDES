"""Finds and reads a session's transcript and its subagent files under Claude Code's config directory. Reads
only; these files are not a documented interface, so every failure is raised, never hidden.

Lines are not parsed here: `read_from` hands on raw bytes, at most `TRANSCRIPT_PIECE_BYTES` at once (one
real conversation was 292 MB, read whole), and `model.claude.transcript.split_complete_lines` keeps a cut last line for
the next read. The disk is read in a worker thread, so a large transcript never stalls the loop. `newest_transcripts`
lists the conversations' files, the newest first and bounded: the new-session panel's past conversations.

A path given out here is given back here: on a host that takes only short ones it carries that host's mark for a long
one (`Env.extended`), which is no text for a person. There the mark also has a file called `CON.jsonl` read as a file,
never as the console, whose read would not end.
"""
from __future__ import annotations

import asyncio                                                               # reads off the loop
import errno                                                                 # a missing config directory
import json                                                                  # a subagent's meta file
import os                                                                    # the size of an open file
from dataclasses import dataclass                                            # a subagent's two files
from pathlib import Path                                                     # files

from ade.adapters.env import Env                                             # where the config directory is
from ade.model.claude.transcript import END_READ_BYTES, START_READ_BYTES     # a cover's bound; the history's
from ade.model.settings import TRANSCRIPT_PIECE_BYTES                        # one read's bound

PROJECTS = "projects"                                                        # `<config>/projects/<project>/…`
BELOW = 5 * 256                                                              # five names, the deepest file's
_AGENT_PREFIX, _TRANSCRIPT_SUFFIX, _META_SUFFIX = "agent-", ".jsonl", ".meta.json"  # a subagent's file names


@dataclass(frozen=True)
class SubagentFiles:
    """`<project>/<sessionId>/subagents/agent-<agentId>.jsonl` and its `.meta.json`."""
    agent: str                                                               # the `agentId` of the file names
    transcript: Path                                                         # the `.jsonl`
    meta: dict[str, object] | None                                           # the meta file, parsed; None when missing or unreadable
    written_at: float | None = None                                          # the `.jsonl`'s modification time, wall-clock
                                                                             # seconds, read with the listing


@dataclass(frozen=True)
class TranscriptFile:
    """A conversation's transcript, directly in a project folder: `<config>/projects/<project>/<sessionId>.jsonl`."""
    session_id: str                                                          # the file's name without `.jsonl`
    path: Path                                                               # the file
    written_at: float | None                                                 # its modification time, wall-clock seconds


@dataclass(frozen=True)
class TranscriptFiles:
    """The answer of `newest_transcripts`: the newest files, how many older ones were left out, how many could not be
    looked at (a project folder or a file the system refused)."""
    files: list[TranscriptFile]                                              # the most recently written first
    older: int                                                               # files past the bound, never returned
    unreadable: int                                                          # folders or files refused


def _file_name(session_id: str) -> str:
    """`<session_id>.jsonl`; an id that could name another folder or file is refused."""
    if not session_id or session_id in (".", "..") or any(c in session_id for c in "/\\\0"):  # not one name
        raise ValueError(f"not a session id: {session_id!r}")                # refused before the disk is read
    return session_id + _TRANSCRIPT_SUFFIX                                   # the transcript's name


def _start(offset: int, size: int) -> int:
    """Where a read begins: the offset, or 0 when the file is now shorter (it was replaced)."""
    if offset < 0:                                                           # a caller's mistake
        raise ValueError(f"an offset is never negative: {offset}")           # refused
    return offset if offset <= size else 0                                   # read again from the start


def _newest(paths: list[Path]) -> Path | None:
    """The most recently written of `paths` (the folder the session writes in now), or None."""
    dated = []                                                               # (mtime, path)
    for path in paths:                                                       # each candidate
        try:
            dated.append((path.stat().st_mtime_ns, str(path), path))         # when it was last written
        except FileNotFoundError:                                            # gone meanwhile
            continue                                                         # not a candidate
    return max(dated)[2] if dated else None                                  # ties: the later path, stably


def _meta(path: Path) -> dict[str, object] | None:
    """A meta file parsed, or None when it is missing or unreadable (the contract's promise)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))                  # a small JSON object
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):              # missing, half-written, damaged
        return None                                                          # the strip shows what it can
    return data if isinstance(data, dict) else None                          # another shape counts as unreadable


def _transcripts_in(folder: Path) -> list[tuple[float, Path]]:
    """The `.jsonl` files directly in one project folder, each with its modification time; none in an entry of
    `projects` that is not a folder. A folder the system refuses raises its `OSError`."""
    if not folder.is_dir():                                                  # a stray file beside the folders
        return []                                                            # holds no conversation
    found = []                                                               # (mtime, path)
    with os.scandir(folder) as entries:                                      # one listing, with the types
        for entry in entries:                                                # each name in the folder
            if len(entry.name) > len(_TRANSCRIPT_SUFFIX) and entry.name.endswith(_TRANSCRIPT_SUFFIX) and entry.is_file():
                try:
                    found.append((entry.stat().st_mtime, Path(entry.path)))  # when it was last written
                except FileNotFoundError:                                    # gone meanwhile
                    continue                                                 # not counted
    return found                                                             # unsorted


def _written_at(path: Path) -> float | None:
    """A file's modification time in wall-clock seconds, or None when it went since it was listed."""
    try:
        return path.stat().st_mtime                                          # when it was last written
    except FileNotFoundError:                                                # gone meanwhile
        return None                                                          # not known


class TranscriptReader:
    """The files are append-only: a caller keeps the offset and reads only what was added."""

    def __init__(self, env: Env):
        """The config directory is `env.config_dir()`, read at each call."""
        self._env = env                                                      # never the default `~/.claude` assumed

    async def find_transcript(self, session_id: str) -> Path | None:
        """`<config>/projects/*/<session_id>.jsonl`, wherever the session's folder put it, or None when there is
        none yet (a session with no prompt has no transcript). When several project folders hold one
        (the folder moved with `/cd`), the most recently written. A missing config directory raises
        `FileNotFoundError`: it is a wrong `CLAUDE_CONFIG_DIR`, not «no transcript»."""
        return await asyncio.to_thread(self._find, _file_name(session_id))   # off the loop

    async def read_from(self, path: Path, offset: int) -> tuple[bytes, int]:
        """The bytes of `path` from `offset`, at most `model.settings.TRANSCRIPT_PIECE_BYTES` of them (a caller that
        wants the end reads again: a shorter piece is the end seen at that read), and the new offset; `(b"", offset)`
        when nothing was added. A file shorter than `offset` is read again from 0."""
        return await asyncio.to_thread(self._read, path, offset)             # off the loop

    async def read_end(self, path: Path) -> tuple[bytes, int]:
        """The last bytes of `path`, at most `model.claude.transcript.END_READ_BYTES` (one real conversation was 292 MB:
        never read whole), and the offset they begin at (above 0: its first line may be cut). A cover's read;
        `read_from` cannot give a file's end (an offset past it starts again at 0)."""
        return await asyncio.to_thread(self._end, path)                      # off the loop

    async def read_start(self, path: Path) -> bytes:
        """The first bytes of `path`, at most `model.claude.transcript.START_READ_BYTES` (for the history's first
        prompt; one real conversation was 292 MB: never read whole); its last line may be cut."""
        return await asyncio.to_thread(self._begin, path)                    # off the loop

    async def subagent_files(self, transcript: Path) -> list[SubagentFiles]:
        """The subagents of the session whose transcript this is, sorted by agent id, each with its file's
        modification time (`written_at`, read with the listing; None when it went meanwhile); `[]` when it has none."""
        return await asyncio.to_thread(self._subagents, transcript)          # off the loop

    async def newest_transcripts(self, limit: int) -> TranscriptFiles:
        """The transcript files directly in `<config>/projects/*/` (a subagent's sit deeper, in
        `<sessionId>/subagents/`, and are never listed), the most recently written first, at most `limit` of them; how
        many older ones were left out; how many project folders or files the system refused to look at (counted, never
        hidden). A file gone meanwhile is not counted. A missing config directory raises `FileNotFoundError`: it is a
        wrong `CLAUDE_CONFIG_DIR`, not «none»; no projects folder yet: none. A negative `limit` is refused."""
        if limit < 0:                                                        # a caller's mistake
            raise ValueError(f"a limit is never negative: {limit}")          # refused before the disk is read
        return await asyncio.to_thread(self._newest, limit)                  # off the loop

    def _projects(self) -> Path | None:
        """`<config>/projects`, as the disk is asked about it and about every file under it; None before the first
        session wrote. A missing config directory raises `FileNotFoundError`: a wrong variable, never «none yet»."""
        config = self._env.config_dir()                                      # `$CLAUDE_CONFIG_DIR`, else `~/.claude`
        there = self._env.extended(config, BELOW)                            # however deep the file, whatever its name
        if not there.is_dir():                                               # a wrong variable
            raise FileNotFoundError(errno.ENOENT, "Claude Code's config directory is missing", str(config))
        projects = there / PROJECTS                                          # one folder per working directory
        return projects if projects.is_dir() else None                       # made by the first session

    def _newest(self, limit: int) -> TranscriptFiles:
        """The listing itself, in a worker thread: every project folder's `.jsonl` files with their times."""
        projects = self._projects()                                          # one folder per working directory
        if projects is None:                                                 # no session has written yet
            return TranscriptFiles([], 0, 0)                                 # none
        found, refused = [], 0                                               # (mtime, path); what was refused
        for folder in projects.iterdir():                                    # each project folder
            try:
                found += _transcripts_in(folder)                             # its conversations' files
            except FileNotFoundError:                                        # gone meanwhile
                continue                                                     # not counted
            except OSError:                                                  # refused by the system
                refused += 1                                                 # said as «could not be read»
        found.sort(key=lambda item: (item[0], str(item[1])), reverse=True)   # newest first; ties stably
        files = [TranscriptFile(p.name[:-len(_TRANSCRIPT_SUFFIX)], p, t) for t, p in found[:limit]]  # the bound
        return TranscriptFiles(files, max(0, len(found) - limit), refused)   # with what was left out

    def _find(self, name: str) -> Path | None:
        """The search itself, in a worker thread."""
        projects = self._projects()                                          # one folder per working directory
        if projects is None:                                                 # no session has written yet
            return None                                                      # none yet
        return _newest([folder / name for folder in projects.iterdir() if (folder / name).is_file()])

    @staticmethod
    def _read(path: Path, offset: int) -> tuple[bytes, int]:
        """The read itself: one piece, up to the size seen at the open; what is appended later comes at the next
        read."""
        with open(path, "rb") as handle:                                     # read only
            size = os.fstat(handle.fileno()).st_size                         # the size now
            start = _start(offset, size)                                     # where to begin
            handle.seek(start)                                               # past what was read
            data = handle.read(min(size - start, TRANSCRIPT_PIECE_BYTES))    # one piece, within the size seen
        return data, start + len(data)                                       # the new offset

    @staticmethod
    def _end(path: Path) -> tuple[bytes, int]:
        """The end read itself: up to the size seen at the open."""
        with open(path, "rb") as handle:                                     # read only
            size = os.fstat(handle.fileno()).st_size                         # the size now
            start = max(0, size - END_READ_BYTES)                            # at most the bound from the end
            handle.seek(start)                                               # there
            return handle.read(size - start), start                          # the end, and where it began

    @staticmethod
    def _begin(path: Path) -> bytes:
        """The start read itself: one bounded read from offset 0."""
        with open(path, "rb") as handle:                                     # read only
            return handle.read(START_READ_BYTES)                             # at most the bound

    @staticmethod
    def _subagents(transcript: Path) -> list[SubagentFiles]:
        """The listing itself: `<sessionId>/subagents/agent-<id>.jsonl` beside the transcript, each with its meta."""
        folder = transcript.with_suffix("") / "subagents"                    # `<project>/<sessionId>/subagents`
        if not folder.is_dir():                                              # no subagent ever ran
            return []                                                        # none
        found = []                                                           # one per transcript file
        for path in folder.iterdir():                                        # every file of the folder
            name = path.name                                                 # e.g. agent-a10c4cbb094cbabc3.jsonl
            agent = name[len(_AGENT_PREFIX):-len(_TRANSCRIPT_SUFFIX)]        # the id between the two
            if name.startswith(_AGENT_PREFIX) and name.endswith(_TRANSCRIPT_SUFFIX) and agent and path.is_file():
                meta = _meta(folder / f"{_AGENT_PREFIX}{agent}{_META_SUFFIX}")  # its meta file
                found.append(SubagentFiles(agent, path, meta, _written_at(path)))  # with its file's time
        return sorted(found, key=lambda files: files.agent)                  # by agent id
