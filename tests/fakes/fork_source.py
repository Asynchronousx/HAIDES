"""Job files that are a mapping: short id → the parent's `sessionId` its file names (None: a file read whole that
names none); a short id the mapping does not hold has no file. Every id asked is kept, in order. The worktrees they name
are a second mapping. Nothing is read."""
from __future__ import annotations

from typing import Mapping                                                   # the files given

from ade.adapters.claude.fork_source import ForkSource                       # the adapter it stands for
from ade.model.fork import JobFile                                           # what a file read whole says


class FakeForkSource:
    """`parents` and `trees` may be changed by a test or a scene at any time; `asked` holds every `parent` call's id,
    `looked` every `worktree` call's."""
    ADAPTER = ForkSource                                                     # checked against it

    def __init__(self, parents: Mapping[str, str | None] | None = None):
        """`parents`: short id → the parent's `sessionId` (None: a job file with no such field)."""
        self.parents: dict[str, str | None] = dict(parents or {})            # the job files there are
        self.asked: list[str] = []                                           # every id asked, in order
        self.trees: dict[str, str] = {}                                      # short id → the worktree its file names
        # short id → the conversation it is woken with
        self.later: dict[str, str] = {}
        self.keeps: dict[str, tuple[object, bool, bool]] = {}                # short id → its options, scratch, worktree
        self.looked: list[str] = []                                          # every id whose worktree was asked

    def parent(self, short_id: str) -> JobFile | None:
        """The file of `short_id` read whole, or None when there is none."""
        self.asked.append(short_id)                                          # counted
        return JobFile(self.parents[short_id]) if short_id in self.parents else None  # as given

    def worktree(self, short_id: str) -> str | None:
        """The worktree the file of `short_id` names; None when no test gave it one."""
        self.looked.append(short_id)                                         # counted
        return self.trees.get(short_id)                                      # as given

    def resumes(self, short_id: str) -> str | None:
        """The conversation the file of `short_id` is woken with; None when no test gave it one."""
        return self.later.get(short_id)                                      # as given

    def kept(self, short_id: str) -> tuple[object, bool, bool] | None:
        """What a test says of its options, its scratch folder and its worktree; None: its file is not read."""
        return self.keeps.get(short_id)                                      # as given
