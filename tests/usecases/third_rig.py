"""The whole backend with the third system's paths, over the fakes: the real wiring of `launcher.build`, told the
system as the launcher tells it (`Adapters.host`), a disk in memory that finds a name whatever its case, and
around it each program writing a path in its own way: Claude Code's list and transcripts with `\\`, git with `/`, the
environment and the person as they please. Every value is made up; nothing here runs on that system.
"""
from __future__ import annotations

import asyncio                                                               # turns of the loop
import posixpath                                                             # the fake disk's own arithmetic
from pathlib import Path                                                     # the test's folder

from ade import launcher                                                     # the real composition
from ade.adapters.git_reader import GitResult                                # what git answers
from ade.model.path_form import WINDOWS, folded, is_absolute                 # the system, its names, its places
from ade.usecases.commands.table import PAGE_CALLER                          # a page's commands
from tests.fakes.app import fake_adapters                                    # a fake for every adapter
from tests.fakes.env import FakeEnv                                          # the environment it stands for
from tests.fakes.fs_reader import FakeFsReader                               # a disk in memory
from tests.fakes.pty_bridge import FakePty                                   # records its line and its folder
from tests.fakes.worktree_git import LIST, WorktreeGit, porcelain            # git per folder
from tests.usecases.changes_rig import (NUMSTAT, REV_PARSE, STATUS, edit, jsonl, located,  # git's lines, a
                                        status)                              # transcript's
from tests.usecases.rig import entry                                         # made-up entries

HOME = "C:/Users/made"                                                       # the home, in the inner form
APP = f"{HOME}/app"                                                          # the session's checkout
SIDE = f"{HOME}/app-side"                                                    # another worktree of it
OTHER = "D:/work/other"                                                      # another repository, on another drive
A, B = "0000000a", "0000000b"                                                # two rows: A in the checkout, B in OTHER
SID = f"00000000-0000-4000-8000-{int(A, 16):012x}"                           # A's conversation


def back(path: str) -> str:
    """A path of this module as the system's own programs write it."""
    return path.replace("/", "\\")                                           # its other slash


class ThirdEnv(FakeEnv):
    """The made-up environment, its home and Claude Code's config folder as that system's variables write them."""

    def config_dir(self) -> Path:
        """The config folder, in the home."""
        return Path(back(f"{HOME}/.claude"))                                 # never under the test's own folder


def placed(path: str) -> str:
    """Where the disk below keeps a whole path: `C:/a` as `/C:/a`, a network folder's `//server/share/a` under `/UNC`."""
    return "/UNC" + path[1:] if path.startswith("//") else "/" + path        # one tree for all of them


def spelled(place: str) -> str:
    """The whole path of a place in the disk below (`placed`, back)."""
    return "/" + place[4:] if place.startswith("/UNC/") else place[1:]       # its two slashes, or its drive


class ThirdFs(FakeFsReader):
    """A disk with drives and network folders (`placed`), a name found whatever its case and given back as the disk
    spells it. `asked` holds every path the backend handed over, in order. The disk takes whole paths in the inner form
    only: anything else is a conversion the backend forgot (`AssertionError`)."""

    def __init__(self, root: str):
        """An empty checkout at `root`."""
        super().__init__(placed(root))                                       # under the drive's own name
        self.asked: list[str] = []                                           # nothing yet

    def _told(self, path: str) -> str:
        """The place in this disk of a path the backend hands over."""
        assert is_absolute(path, WINDOWS) and "\\" not in path, f"the disk was asked about {path!r}"  # never as printed
        self.asked.append(path)                                              # in order
        return placed(path)                                                  # under its drive

    def _abs(self, path: str) -> str:
        """A test's own path, absolute or relative to the checkout."""
        return posixpath.normpath(placed(path)) if is_absolute(path, WINDOWS) else super()._abs(path)  # its place

    def _down(self, folder: str, name: str) -> str:
        """`name` in `folder` as the disk spells it, whatever the case asked."""
        asked = folded(posixpath.join(folder, name), WINDOWS)                # as names compare
        known = (p for p in (*self.files, *self.dirs, *self.links) if folded(p, WINDOWS) == asked)  # as stored
        return next(known, posixpath.join(folder, name))                     # not there: as asked

    async def list_dir(self, path: str, root: str):
        """As the fake, of a whole path."""
        return await super().list_dir(self._told(path), self._told(root))    # both places

    async def list_folders(self, path: str) -> list[str]:
        """As the fake, of a whole path."""
        return await super().list_folders(self._told(path))                  # its place

    async def folders_holding(self, folder: str, path: str, most: int):
        """As the fake, of a whole folder; where each leads in the inner form."""
        found = await super().folders_holding(self._told(folder), path, most)  # looked one folder down
        return None if found is None else [(name, spelled(real)) for name, real in found]  # as whole paths

    async def read_text(self, path: str, max_bytes: int):
        """As the fake, of a whole path."""
        return await super().read_text(self._told(path), max_bytes)          # its text

    async def read_bytes(self, path: str, max_bytes: int):
        """As the fake, of a whole path."""
        return await super().read_bytes(self._told(path), max_bytes)         # its bytes

    async def kind_of(self, path: str) -> str | None:
        """As the fake, of a whole path."""
        return await super().kind_of(self._told(path))                       # what the name is

    async def resolve_shared(self, path: str) -> str:
        """As the real one there: `resolve`."""
        return await self.resolve(path)                                      # the same for every program

    async def resolve(self, path: str) -> str:
        """As the fake, of a whole path; the answer in the inner form, spelled as the disk spells it."""
        real = spelled(await super().resolve(self._told(path)))              # as a whole path
        return real if "/" in real else real + "/"                           # a drive's root keeps its slash


class ThirdGit(WorktreeGit):
    """Git per folder, a folder found whatever its case (the spelling asked first, when the test scripted it); it runs
    in whole folders in the inner form only."""

    async def run(self, cwd: str, subcommand: str, *args: str) -> GitResult:
        """The folder's scripted output."""
        assert is_absolute(cwd, WINDOWS) and "\\" not in cwd, f"git was run in {cwd!r}"  # never as printed
        alike = [f for f in self.folders if folded(f, WINDOWS) == folded(cwd, WINDOWS)]  # as scripted
        return await super().run(cwd if cwd in alike else [*alike, cwd][0], subcommand, *args)  # its answer


class ThirdRig:
    """The backend; its fakes and its use cases by name (`files` is the file manager, `reader` the transcripts',
    `ptys` every pty made)."""

    def __init__(self, root: Path, cwd: str = back(APP), claim=None, store=None):
        """Row A in `cwd` (as Claude Code's list writes it), row B in `OTHER`; a repository of two worktrees, a clean
        one elsewhere; one file or two in each. `claim` replaces the fakes' claim policy (`model.own.claimed`: the real
        rule), `store` the stored settings (two starts over one)."""
        adapters = fake_adapters(root)                                       # a fake for each
        adapters.claim = adapters.claim if claim is None else claim          # the real rule, when asked
        adapters.store = adapters.store if store is None else store          # what another start left
        adapters.env = ThirdEnv(root, home=Path(back(HOME)))                 # the home as the environment gives it
        self.git, self.fs = ThirdGit(), ThirdFs(APP)                         # per folder; the disk
        for path in ("src/a.py", "README.md", f"{SIDE}/side.py", f"{OTHER}/other.py", f"{HOME}/notes.txt"):
            self.fs.add_file(path, f"made-up text of {path}\n")              # on disk
        adapters.git, adapters.fs = self.git, self.fs                        # replaced before the build
        adapters.cli.entries = [entry(A, cwd=cwd), entry(B, cwd=back(OTHER))]  # what the next list returns
        adapters.file_manager.home = back(HOME)                              # as the launcher gives it
        self.ptys: list[FakePty] = []                                        # every pty made, in order
        adapters.new_pty = self._new_pty                                     # each one kept
        adapters.host = WINDOWS                                              # the one place that says the system
        self.adapters, self.backend = adapters, launcher.build(adapters)     # the real wiring
        b, self.cli, self.clock = self.backend, adapters.cli, adapters.clock  # the use cases; two fakes
        self.hub, self.table, self.sessions, self.lifecycle = b.hub, b.table, b.sessions, b.lifecycle  # by name
        self.files, self.reader = adapters.file_manager, adapters.transcripts  # what a click shows; the conversations
        self.trees = ((APP, "HEAD " + "1" * 40, "branch refs/heads/main"),   # git's order
                      (SIDE, "HEAD " + "2" * 40, "branch refs/heads/side"))
        for folder, listed in ((APP, self.trees), (SIDE, self.trees), (OTHER, ())):  # each its own checkout
            self.checkout(folder, listed)                                    # git's answers there
        self.fs.add_worktree(SIDE, self.fs.add_checkout(APP)), self.fs.add_checkout(OTHER)  # two repositories, on disk

    def checkout(self, folder: str, trees: tuple, *records: bytes) -> None:
        """`folder` the top of a checkout with these status `records`; `trees` its worktrees (none: itself alone)."""
        self.git.answer_in(folder, *REV_PARSE, stdout=located(folder))       # git writes `/`
        self.git.answer_in(folder, *STATUS, stdout=status(*records))         # what changed
        self.git.answer_in(folder, *NUMSTAT, stdout=b"")                     # no numbers
        alone = ((folder, "HEAD " + "4" * 40, "branch refs/heads/main"),)    # one worktree
        self.git.answer_in(folder, *LIST, stdout=porcelain(*(trees or alone)))  # its list

    def _new_pty(self) -> FakePty:
        """One more pty that runs nothing, kept."""
        self.ptys.append(FakePty())                                          # in order
        return self.ptys[-1]                                                 # the terminal's

    def wrote(self, *paths: str, cwd: str = back(APP)) -> None:
        """A's transcript: one recorded Write call per path as given, run in `cwd`."""
        self.reader.write(SID, jsonl(*(edit(p, cwd) for p in paths)))        # as Claude Code writes them

    async def start(self, select: str = A) -> None:
        """One poll, then a row selected and followed."""
        await self.sessions.poll_once()                                      # the rows
        await self.done("select", session=select)                            # the selection
        await self.settled()                                                 # what it started

    async def settled(self) -> None:
        """The follow rule awaited, then the tasks the loop holds."""
        await self.sessions.follow()                                         # re-rooted
        for _ in range(20):                                                  # enough for a chain of awaits
            await asyncio.sleep(0)                                           # one turn

    async def call(self, name: str, **args) -> dict:
        """One command as a page sends it: `{ok, result}` or `{ok: false, error}`."""
        return await self.table.call(name, args, PAGE_CALLER)                # through the table

    async def done(self, name: str, **args):
        """One command that must succeed; its result."""
        answer = await self.call(name, **args)                               # sent
        assert answer["ok"], answer                                          # its error, in the test's output
        return answer["result"]                                              # what it answers

    @property
    def panels(self) -> dict:
        """The panels as last pushed."""
        return self.hub.state()["panels"]                                    # what a page draws
