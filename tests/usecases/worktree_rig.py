"""The rig of the worktree switch's use-case tests (the last push, W): the real wiring of `launcher.build` over the
fakes, with a git that answers per folder (`tests/fakes/worktree_git.py`) and a disk in memory holding a repository
of three worktrees: the main one, a side one beside it and an agent's under `.claude/worktrees/` (detached). On this
made-up machine `/home` is a link to `/var/home`, as on the person's: git prints `/var/home/…`. Every value is made up.
"""
from __future__ import annotations

import asyncio                                                               # turns of the loop
from pathlib import Path                                                     # the test's folder

from ade import launcher                                                     # the real composition
from ade.usecases.commands.table import PAGE_CALLER                          # a page's commands
from tests.fakes.app import fake_adapters                                    # a fake for every adapter
from tests.fakes.fs_reader import FakeFsReader                               # a disk in memory
from tests.fakes.worktree_git import LIST, WorktreeGit, porcelain            # git per folder
from tests.usecases.changes_rig import (NUMSTAT, REV_PARSE, STATUS, edit, jsonl, located,  # C's lines, as it runs
                                        status)                              # them; transcript lines
from tests.usecases.rig import entry                                         # made-up entries

MAIN = "/var/home/u/repo"                                                    # the session's own checkout
SIDE = "/var/home/u/repo-side"                                               # another worktree, beside it
AGENT = "/var/home/u/repo/.claude/worktrees/agent-1"                         # an agent's, inside it, detached
C1, C2, C3 = b"1" * 40, b"2" * 40, b"3" * 40                                 # made-up commits
A, B = "0000000a", "0000000b"                                                # two rows: A in the repository, B elsewhere
ELSEWHERE = "/var/home/u/other"                                              # B's folder: a checkout of its own
TREES = ((MAIN, f"HEAD {C1.decode()}", "branch refs/heads/main"),            # git's order
         (SIDE, f"HEAD {C2.decode()}", "branch refs/heads/fix/side"),
         (AGENT, f"HEAD {C3.decode()}", "detached"))


class WorktreeRig:
    """The backend over the fakes; `git`, `fs`, `hub`, `table`, `sessions`, `changes`, `tree` by name."""

    def __init__(self, root: Path, cwd: str = MAIN, trees=TREES):
        """Row A in `cwd` (inside the repository), row B in a checkout of its own; `trees` listed by git in every
        folder of the repository; each worktree clean on its branch."""
        adapters = fake_adapters(root, home=Path("/home/u"))                 # the home as the environment gives it
        self.git, self.fs = WorktreeGit(), FakeFsReader(MAIN)                # per folder; the disk
        self.fs.add_link("/home", "var/home")                                # `/home` → `/var/home`, as here
        for folder in (MAIN, SIDE, AGENT, ELSEWHERE):                        # each on disk, one file each
            self.fs.add_file(f"{folder}/README.md", f"made-up readme of {folder}\n")
        adapters.git, adapters.fs = self.git, self.fs                        # replaced before the build
        adapters.cli.entries = [entry(A, cwd=cwd), entry(B, cwd=ELSEWHERE)]  # what the next list returns
        self.backend = launcher.build(adapters)                              # the real wiring
        b = self.backend                                                     # the use cases by name
        self.hub, self.table, self.sessions, self.changes, self.tree = b.hub, b.table, b.sessions, b.changes, b.tree
        self.watch, self.reader = adapters.watch, adapters.transcripts       # the watcher; the transcripts
        self.repository(cwd, trees)                                          # git's answers
        self.checkout(ELSEWHERE, ())                                         # B's checkout: one worktree
        self.fs.add_checkout(ELSEWHERE)                                      # and its repository on the disk

    def repository(self, cwd: str, trees) -> None:
        """Every worktree of `trees` a clean checkout of its own, on the disk as git makes them (the first one holds the
        repository); `cwd` located in MAIN; the list in each."""
        common = self.fs.add_checkout(trees[0][0])                           # the repository's own directory
        for folder, *_fields in trees[1:]:                                   # each other worktree
            self.fs.add_worktree(folder, common, folder.rsplit("/", 1)[1])   # one of it, and it says so
        listed = porcelain(*trees)                                           # what `worktree list` prints
        for folder, *_fields in trees:                                       # each worktree
            self.checkout(folder, trees)                                     # its own top
        if cwd != MAIN:                                                      # the session's folder below the top
            prefix = cwd.split("/repo/", 1)[1] + "/"                         # its place under the top
            self.git.answer_in(cwd, *REV_PARSE, stdout=located(MAIN, prefix))  # git prints the resolved top
            self.git.answer_in(cwd, *LIST, stdout=listed)                    # and the same list

    def checkout(self, folder: str, trees, branch: bytes = b"main") -> None:
        """`folder` the top of a clean checkout on `branch`; `trees` its worktree list (none: one worktree)."""
        self.git.answer_in(folder, *REV_PARSE, stdout=located(folder))       # its own top
        self.git.answer_in(folder, *STATUS, stdout=status(branch=branch))    # nothing changed
        self.git.answer_in(folder, *NUMSTAT, stdout=b"")                     # no numbers
        self.git.answer_in(folder, *LIST, stdout=porcelain(*(trees or ((folder, "HEAD " + "4" * 40,
                                                                        "branch refs/heads/main"),))))

    def take_away(self, folder: str) -> None:
        """A worktree removed in a terminal: the folder and everything in it is off the disk, and git can say nothing in
        it."""
        gone = lambda path: path == folder or path.startswith(folder + "/")  # it and below
        self.fs.dirs = {path for path in self.fs.dirs if not gone(path)}
        self.fs.files = {path: data for path, data in self.fs.files.items() if not gone(path)}

    async def start(self) -> None:
        """One poll, then row A selected and followed (as a click on it, without the attach)."""
        await self.sessions.poll_once()                                      # the rows
        await self.call("select", session=A)                                 # the selection
        await self.followed()                                                # re-rooted

    def changed(self, folder: str, *records: bytes, numstat: bytes = b"") -> None:
        """`folder`'s status holds `records` (on `main`) and its numstat is `numstat`."""
        self.git.answer_in(folder, *STATUS, stdout=status(*records))         # every change there
        self.git.answer_in(folder, *NUMSTAT, stdout=numstat)                 # their numbers

    def wrote(self, *paths: str, cwd: str = MAIN) -> Path:
        """Row A's transcript: one recorded Write call per path, run in `cwd`; its made-up path."""
        return self.reader.write(f"00000000-0000-4000-8000-{int(A, 16):012x}", jsonl(*(edit(p, cwd) for p in paths)))

    def subagent(self, transcript: Path, cwd: str, *paths: str) -> None:
        """A subagent of row A that ran in `cwd` and wrote `paths`."""
        self.reader.add_subagent(transcript, "a1b2c3", jsonl(*(edit(p, cwd) for p in paths)), {"agentType": "general"})

    async def pick(self, folder: str | None) -> dict:
        """`worktree` as the list's pick sends it (None: the own), then its re-root awaited; the answer."""
        answer = await (self.call("worktree", path=folder) if folder else self.call("worktree"))  # one command
        await self.followed()                                                # re-rooted
        await self.settle()                                                  # the tasks it started
        return answer                                                        # for the test

    async def select(self, key: str) -> None:
        """`select` of another row as an arrow sends it, then its re-root awaited."""
        await self.call("select", session=key)                               # the selection
        await self.followed()                                                # re-rooted
        await self.settle()                                                  # the tasks it started

    def row(self, key: str):
        """The row of the last poll with this key."""
        return next(r for r in self.sessions.rows() if r.key == key)         # raises when absent: a test error

    @staticmethod
    async def settle() -> None:
        """Let the tasks the loop holds run (a few turns)."""
        for _ in range(10):                                                  # enough for a chain of awaits
            await asyncio.sleep(0)                                           # one turn

    async def followed(self) -> None:
        """The re-root a command started, awaited to its end."""
        await self.sessions.follow()                                         # the follow rule, now

    async def call(self, name: str, **args) -> dict:
        """One command as a page sends it; its `{ok, result}` or `{ok: false, error}`."""
        return await self.table.call(name, args, PAGE_CALLER)                # through the table

    def files(self):
        """`panels.files` as last pushed."""
        return self.hub.state()["panels"]["files"]                           # None when nothing is selected

    def where(self, line: tuple[str, ...]) -> list[str]:
        """The folders `line` ran in, in order."""
        return [cwd for cwd, sub, args in self.git.calls if (sub, *args) == line]  # where git was asked it
