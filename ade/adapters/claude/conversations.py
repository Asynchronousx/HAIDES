"""Claude Code's history behind the port: its transcripts, its subagents' and its job files, reduced to the model's
facts. Read only.

A transcript is read piece by piece from where the last answer stopped, each piece parsed in a worker thread
(`model/claude/reading`); a file that shrank, or a conversation now written in another project folder, is read again
from its start. Nothing is kept here: what was said so far travels in the answer's cursor, moved on by one reader at a
time.
"""
from __future__ import annotations

import asyncio                                                               # threads; one reader at a time
from dataclasses import dataclass, field                                     # the cursor
from pathlib import Path                                                     # a transcript's place
from typing import Sequence                                                  # the rows of a read

from ade.adapters.claude.at_rest import AtRest                               # where one at rest stands
from ade.adapters.claude.fork_source import ForkSource                       # the job files
from ade.adapters.claude.transcript_reader import PROJECTS, TranscriptReader  # the transcripts, and where they are
from ade.adapters.env import Env                                             # the config folder
from ade.model.claude import reading, standing                               # what a piece says; how it was left
from ade.model.claude.subagent import from_meta, items                       # a helper, and the pieces of its view
from ade.model.claude.transcript import first_prompt, split_complete_lines   # a start's first prompt
from ade.model.conversation import Past, PastList, Said, Subagent            # the answers
from ade.model.fork import JobFile                                           # a fork's parent
from ade.model.path_form import LINUX, inner                                 # a path's written forms
from ade.model.resumable import Opening                                      # how a conversation began
from ade.model.row import Row                                                # a session
from ade.model.settings import TRANSCRIPT_PIECE_BYTES                        # a shorter piece is the end
from ade.model.subagent import Item                                          # a subagent's readable pieces


@dataclass(frozen=True)
class _Cursor:
    """Where an answer stopped: the file, and what it said so far, moved on under `lock` (two readers of one answer
    would count the same piece twice)."""
    path: Path                                                               # the transcript read
    facts: reading.Reading = field(default_factory=reading.Reading)          # with its offset and its cut last line
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)                 # one read at a time


class ClaudeConversations:
    """`ConversationSource` over the transcripts and the job files."""

    def __init__(self, env: Env, reader: TranscriptReader, forks: ForkSource | None):
        """Every file is under `env`'s config folder. `forks` None: no fork's parent is known. Nothing is read yet."""
        self._env, self._reader, self._forks = env, reader, forks            # one account's
        self._rest = None if forks is None else AtRest(forks)                # the worktrees of those at rest
        self._host = LINUX                                                   # whose paths, until told: today's

    def use_host(self, host: str) -> None:
        """The system whose paths the transcripts hold: every path given from now on is in its inner form
        (`model.path_form`), whichever way Claude Code wrote it. Told once, before any read."""
        self._host = host                                                    # asked at each read

    @property
    def names_parents(self) -> bool:
        """Whether a fork's parent can be known here."""
        return self._forks is not None                                       # with a reader of the job files

    def folder(self) -> str:
        """The config folder: `$CLAUDE_CONFIG_DIR`, else `~/.claude`."""
        return str(self._env.config_dir())                                   # read at each call

    def own_folders(self) -> tuple[str, ...]:
        """`<config>/projects`: the transcripts and the memory Claude Code keeps of each folder; never the whole config
        folder, where a person may keep a checkout."""
        return (inner(str(self._env.config_dir() / PROJECTS), self._host),)  # one

    async def read(self, conversation: str, since: Said | None = None, agent: Subagent | None = None) -> Said | None:
        """The transcript's facts, or a subagent's, from `since` on when it is of the same file."""
        path = await self._place(conversation, agent)                        # where it is written now
        if path is None:                                                     # nothing written yet
            return None                                                      # not an empty conversation
        cursor = since.cursor if since is not None else None                 # where the caller stopped
        same = isinstance(cursor, _Cursor) and cursor.path == path           # this file, not another folder's
        return _said(await self._read_on(cursor if same else _Cursor(path)))  # from there, or from the start

    async def subagents(self, conversation: str) -> tuple[Subagent, ...]:
        """One for each subagent's transcript, with what its meta file says."""
        path = await self._place(conversation)                               # the conversation's own
        found = [] if path is None else await self._reader.subagent_files(path)  # beside it
        return tuple(from_meta(f.agent, f.meta, f.written_at, str(f.transcript)) for f in found)  # by id

    async def items(self, conversation: str, agent: Subagent) -> tuple[Item, ...]:
        """The subagent's transcript read whole, piece by piece, for its read-only view."""
        path = Path(agent.place)                                             # its file, as listed
        lines, tail, offset = [], b"", 0                                     # a view is opened, not followed
        while True:                                                          # until a piece comes short
            data, end = await self._reader.read_from(path, offset)           # one piece
            if end - len(data) != offset:                                    # the file shrank: from its start again
                lines, tail = [], b""                                        # what it said is gone
            more, tail = await asyncio.to_thread(reading.parsed, tail, data, path.name)  # off the loop
            lines, offset = lines + more, end                                # in order
            if len(data) < TRANSCRIPT_PIECE_BYTES:                           # the end seen at this read
                return await asyncio.to_thread(items, lines)                 # the readable pieces

    async def cover(self, conversation: str) -> list[str]:
        """The last lines, from a bounded read of the file's end; none with no file yet."""
        path = await self._place(conversation)                               # its file
        if path is None:                                                     # nothing written yet
            return []                                                        # no cover
        return await asyncio.to_thread(reading.cover, *await self._reader.read_end(path))  # off the loop

    async def exists(self, conversation: str) -> bool:
        """Whether its transcript is there."""
        return await self._place(conversation) is not None                   # in any project folder

    async def first_prompt(self, conversation: str) -> str | None:
        """From a bounded read of the file's start, its cut last line dropped."""
        path = await self._place(conversation)                               # its file
        start = b"" if path is None else await self._reader.read_start(path)  # the start only
        return first_prompt(split_complete_lines(start)[0])                  # its opening words, or None

    async def past(self, limit: int) -> PastList:
        """The newest transcripts of every project folder; a conversation written in two of them is given twice."""
        found = await self._reader.newest_transcripts(limit)                 # bounded
        files = tuple(Past(f.session_id, f.written_at, str(f.path)) for f in found.files)  # the newest first
        return PastList(files, found.older, found.unreadable)                # and what was left out, counted

    async def opening(self, past: Past) -> Opening:
        """The folder and the first prompt, from a bounded read of that file's start."""
        start = await self._reader.read_start(Path(past.place))              # the start only
        return await asyncio.to_thread(reading.opening, past.conversation, start, past.written_at, self._host)  # off it

    async def fork_parent(self, row: Row) -> JobFile | None:
        """What the session's job file says; None with no reader, no short id or no file."""
        if self._forks is None or row.id is None:                            # nothing to read
            return None                                                      # not known
        return await asyncio.to_thread(self._forks.parent, row.id)           # a plain read, off the loop

    async def where_left(self, rows: Sequence[Row]) -> Sequence[Row]:
        """The rows of a read, one at rest in the worktree it had moved into (`at_rest`); as they are with no reader of
        the job files. Off the loop, and only when there is something to look at."""
        if self._rest is None or not self._rest.wanted(rows):                # most reads
            return rows                                                      # no hop at all
        return await asyncio.to_thread(self._rest.placed, rows, self._host)  # the files, and the folders

    async def find(self, conversation: str) -> Path | None:
        """The conversation's transcript, or None when there is none yet."""
        return await self._reader.find_transcript(conversation)

    async def file_of(self, conversation: str) -> str | None:
        """Where the conversation is written, for another account to go on with; None: nothing of it is yet."""
        found = await self._reader.find_transcript(conversation)             # by its name alone
        return None if found is None else str(found)                         # as this system writes it

    @property
    def jobs(self) -> ForkSource | None:
        """The reader of the account's job files; None: there is none."""
        return self._forks

    async def stands(self, file: str) -> tuple[str | None, str | None]:
        """The permission mode and the effort that a copy of the conversation in `file` is started with
        (`model.claude.standing`)."""
        return standing.started_with(await self._told(file))

    async def stood(self, file: str) -> tuple[str | None, str | None]:
        """The two as they are, for the conversation itself: the mode that skips every question is named too.
        None: the text says nothing of it."""
        told = await self._told(file)
        return None if told.mode is None else standing.mode_of(told), standing.started_with(told)[1]

    async def _told(self, file: str) -> standing.Told:
        """The last word of each in `file`. Every piece of it is looked at, the last word wins: a mode is said once
        and may stand megabytes before the end. One that cannot be read says neither: the copy then asks before it
        does anything."""
        told, tail, offset = standing.Told(), b"", 0
        try:
            while True:                                                      # until a piece comes short
                data, end = await self._reader.read_from(Path(file), offset)  # one piece
                told, tail = await asyncio.to_thread(standing.told, told, tail + data)  # off the loop
                if len(data) < TRANSCRIPT_PIECE_BYTES or end <= offset:      # the end, or a file that shrank
                    return told
                offset = end                                                 # the next one
        except OSError:                                                      # gone, or refused
            return standing.Told()

    async def _place(self, conversation: str, agent: Subagent | None = None) -> Path | None:
        """The conversation's transcript, wherever its folder put it (None: none yet), or the subagent's, as listed: a
        session may have hundreds of them, and none is looked for again."""
        return await self._reader.find_transcript(conversation) if agent is None else Path(agent.place)  # its own

    async def _read_on(self, cursor: _Cursor) -> _Cursor:
        """The cursor with what the file added since, piece by piece; a new one when the file shrank, read again from
        its start. What was read before a failure or a cancel stays: the next read goes on from it."""
        async with cursor.lock:                                              # one reader at a time
            facts = cursor.facts                                             # what it said so far
            while True:                                                      # until a piece comes short
                data, offset = await self._reader.read_from(cursor.path, facts.offset)  # one piece
                if offset - len(data) != facts.offset:                       # it began elsewhere: the file shrank
                    facts = reading.Reading()                                # what was learnt no longer holds
                if data:                                                     # something was added
                    found, tail = await asyncio.to_thread(reading.digested, facts.tail, data, self._host)  # off the loop
                    reading.merge(facts, found, cursor.path.name)            # each fact as its rule keeps it
                    facts.tail = tail                                        # the cut last line, for the next read
                facts.offset = offset                                        # where the next read begins
                if len(data) < TRANSCRIPT_PIECE_BYTES:                       # the end seen at this read
                    return cursor if facts is cursor.facts else _Cursor(cursor.path, facts)  # whole up to here


def _said(cursor: _Cursor) -> Said:
    """The facts as the port gives them, with the cursor to go on from."""
    facts = cursor.facts                                                     # copied: a later read moves them on
    return Said(facts.prompt, facts.turns, facts.edited, facts.worked, reading.pages(facts), facts.mode,
                tuple(facts.cwds), facts.problem, cursor, facts.last, facts.answer)
