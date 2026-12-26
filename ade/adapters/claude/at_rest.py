"""Where a background session at rest stands. Once its process has ended, Claude Code's list names the folder the
session was started in, also for one that had moved into a Git worktree of its own (measured on 2.1.356); started again,
it goes on in that worktree, and its conversation is kept under it. Its job file names the worktree (`fork_source`), so
its row, its Files, its Diff and the line that takes it up again stay with the folder its work is in.

The list also names the conversation a session was started with, once it rests, for one whose person began another by
`/clear` (measured on 2.1.358); woken, it goes on in the later one. Its job file names that one too, and so does its
row.
"""
from __future__ import annotations

from dataclasses import replace                                              # a row, in its own folder
from pathlib import Path                                                     # whether the worktree is there
from typing import Sequence                                                  # the rows of a read

from ade.adapters.claude.fork_source import ForkSource                       # the job files
from ade.model.path_form import inner                                        # a path's written forms
from ade.model.row import Row                                                # a session


class AtRest:
    """What one account's sessions at rest go on with: each job file is read once for as long as its session rests."""

    def __init__(self, jobs: ForkSource):
        """Nothing is read yet."""
        self._jobs = jobs                                                    # one account's
        # short id → the worktree its file names, and
        self._known: dict[str, tuple[str | None, str | None]] = {}
        #                                                                      its conversation, if the list names
        # another

    def wanted(self, rows: Sequence[Row]) -> bool:
        """Whether a read of the list needs the disk: for a session that came to rest since the last one, or for one
        that has something of the two. Most reads need nothing. What is known of a session that runs is dropped: it may
        move."""
        resting = {row.id for row in rows if _rests(row)}                    # those without a process
        self._known = {short: said for short, said in self._known.items() if short in resting}  # the others may move
        return any(self._known.get(short) != (None, None) for short in resting)  # not read yet, or with one of them

    def placed(self, rows: Sequence[Row], host: str) -> list[Row]:
        """`rows` in the order given: each background one with no process in the worktree its job file names, while that
        folder is there, and with the conversation it goes on in; every other as listed. `host`: whose paths these are.
        A plain function: the caller takes it off the event loop."""
        return [self._placed(row, host) if _rests(row) else row for row in rows]  # the others untouched

    def _placed(self, row: Row, host: str) -> Row:
        """One session at rest, where its work is."""
        if row.id not in self._known:                                        # it came to rest
            later = self._jobs.resumes(row.id)                               # its file does not change while it rests
            self._known[row.id] = self._jobs.worktree(row.id), later if later != row.session_id else None
        tree, later = self._known[row.id]                                    # None: it never moved; as the list says
        row = replace(row, session_id=later) if later else row               # after a `/clear`
        there = tree is not None and Path(tree).is_absolute() and Path(tree).is_dir()  # removed since: gone
        return replace(row, cwd=inner(tree, host)) if there else row         # its worktree, or as listed


def _rests(row: Row) -> bool:
    """Whether it is a background session without a process, by the short id its job file is kept under."""
    return row.kind == "background" and row.pid is None and row.id is not None  # as Claude Code lists it
