"""A session's folder on this machine's disk, its Files section followed as the app follows it: the watcher's helper,
the reader, git, `Changes` and `Tree`, joined as the launcher joins them; the conversation and the settings are made up.
What stands in the tree is what a page would draw. The moves are the ways a name changes on a disk, each done as the
person, an editor or git does it."""
from __future__ import annotations

import asyncio                                                               # the watcher's turn
import os                                                                    # what the disk holds
import subprocess                                                            # git's own rename, and `mv`
import time                                                                  # how long the tree took
from pathlib import Path                                                     # the folders

from ade.adapters import host, hosted                                        # this system; how it starts a helper
from ade.adapters.clock import Clock                                         # the real one: the slow poll would run on it
from ade.adapters.fs_watch import FsWatch                                    # its watcher
from ade.adapters.git_reader import GitReader                                # the marks
from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.model.settings import HIDDEN_FOLDERS                                # what no tree shows
from ade.model.tree import DELETED                                           # the mark of a file git still knows
from ade.model.view import select                                            # the person's selection
from ade.usecases.changes import Changes                                     # who starts the watcher
from ade.usecases.transcripts import Transcripts                             # no conversation: nothing touched
from ade.usecases.tree import Tree                                           # under test
from ade.usecases.view import ViewHub                                        # what is pushed
from tests.fakes.highlighter import FakeHighlighter                          # no colours
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # no transcript
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.rig import entry                                         # a made-up entry

BOUND_S = 10.0                                                               # generous: never a speed check
NO_CONFIG = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}    # the person's git settings kept out


def git(folder: Path, *words: str) -> None:
    """The test's own git in `folder`."""
    subprocess.run(["git", "-c", "user.name=made-up", "-c", "user.email=made-up@example.org", *words], cwd=folder,
                   env={**os.environ, **NO_CONFIG}, check=True, capture_output=True)  # it fails loudly


def checkout(folder: Path) -> Path:
    """A made-up checkout: two folders with files, one commit; its place."""
    for name in ("a.txt", "Readme.md", "src/old.txt", "src/deep/one.txt", "docs/page.md"):  # what is renamed
        (folder / name).parent.mkdir(parents=True, exist_ok=True)            # its folder
        (folder / name).write_text(f"made up: {name}\n", encoding="utf-8")   # its text
    git(folder, "init", "-q", "-b", "main"), git(folder, "add", "-A"), git(folder, "commit", "-q", "-m", "made up")
    return folder                                                            # with nothing changed


def _saved(folder: Path) -> None:
    """As an editor saves: the new text in a file of its own beside, renamed over the old one."""
    (folder / "a.txt.tmp").write_text("made up: again\n", encoding="utf-8")  # beside it
    os.replace(folder / "a.txt.tmp", folder / "a.txt")                       # in one step


def _brought(folder: Path) -> None:
    """A file from outside the checkout, moved in."""
    (folder.parent / "outside.txt").write_text("made up\n", encoding="utf-8")  # nobody watches there
    (folder.parent / "outside.txt").rename(folder / "src" / "brought.txt")   # in one step


def _accents(folder: Path) -> None:
    """Names with an accent, the letter written as one sign and then as two."""
    (folder / "a.txt").rename(folder / "perch\u00e9.txt")                    # one sign
    (folder / "Readme.md").rename(folder / "cosi\u0300.md")                 # a letter, and its accent after it


def _fifty(folder: Path) -> None:
    """Fifty files made, and each renamed at once."""
    for number in range(50):                                                 # as a build writes them
        (folder / "docs" / f"{number}.part").write_text("made up\n", encoding="utf-8")  # a name for now
        (folder / "docs" / f"{number}.part").rename(folder / "docs" / f"{number}.html")  # its own


MOVES = {                                                                    # what is done → how, in a `checkout`
    "a file renamed": lambda folder: (folder / "src/old.txt").rename(folder / "src/new.txt"),
    "by mv": lambda folder: subprocess.run(["mv", str(folder / "a.txt"), str(folder / "b.txt")], check=True),
    "by git mv": lambda folder: git(folder, "mv", "src/old.txt", "src/new.txt"),
    "into another folder": lambda folder: (folder / "src/old.txt").rename(folder / "docs/old.txt"),
    "out of the checkout": lambda folder: (folder / "src/old.txt").rename(folder.parent / "taken.txt"),
    "in from outside": _brought,
    "saved by an editor": _saved,
    "a folder that is open": lambda folder: (folder / "src").rename(folder / "lib"),
    "only the case of its letters": lambda folder: (folder / "Readme.md").rename(folder / "README.md"),
    "names with an accent": _accents,
    "fifty at once": _fifty}


class Followed:
    """The tree of a session whose folder is `cwd`, with `opened` folders beside its top. `batches` keeps what the
    watcher gave, as it came."""

    def __init__(self, cwd: "str | Path", *opened: str):
        """Nothing is watched before `async with`."""
        self.batches, self.log, self._ready = [], FakeLog(), asyncio.Event()  # events; what was logged; caught up
        self.row, self.opened = row_from_entry(entry("0000000a", cwd=str(cwd))), ("", *opened)  # a session in it
        clock, fs = Clock(), hosted.fs()                                     # the machine's own
        self.hub = ViewHub(clock, FakeSettingsStore(), self.log)             # the one state
        self.hub.use_host(host.host())                                       # whose paths these are
        self.changes = Changes(GitReader(hosted.run(), hosted.git_program()), fs,
                               FsWatch(start=hosted.stream(), host=host.host()),
                               Transcripts(over(FakeTranscriptReader()), self.hub, self.log), clock, self.hub, self.log)
        self.tree = Tree(fs, FakeHighlighter(), self.changes, self.hub, self.log)  # as the launcher builds it
        self.changes.feed_to(self._fed)                                      # the tree hears the watcher

    async def _fed(self, row, events) -> None:
        """One batch, kept and given on; the empty one says that the watcher runs."""
        self.batches.append(tuple(events))                                   # as it came
        await self.tree.on_events(row, events)                               # the tree's own work
        if not events:                                                       # started, and read again
            self._ready.set()                                                # from now on by events alone

    async def __aenter__(self) -> "Followed":
        """Selected, its folders opened, its watcher running."""
        self.hub.apply(lambda view: select(view, self.row.key))              # as a click selects it
        await self.tree.follow(self.row)                                     # its folder listed
        for folder in self.opened[1:]:                                       # each opened by the person
            await self.tree.listing(self.row, folder)                        # listed, and live
        await self.changes.follow(self.row)                                  # the watcher starts beside
        await asyncio.wait_for(self._ready.wait(), 30)                       # and runs
        assert not [kind for kind, _ in self.log.events if kind == "watch.unavailable"], self.log.events  # truly
        self.batches.clear()                                                 # what follows is news
        return self                                                          # to move things under

    async def __aexit__(self, *_error) -> None:
        """Nothing is left running."""
        await self.changes.follow(None), await self.tree.follow(None)        # the helper ended

    def shown(self) -> "dict[str, list[str]]":
        """What the page draws: each listed folder and its names, without those struck through (git still knows them)."""
        listings = self.hub.state()["panels"]["files"]["listings"]           # as pushed
        return {folder: sorted(node["name"] for node in one["nodes"] if node["mark"] != DELETED)
                for folder, one in listings.items()}                         # by folder

    def held(self) -> "dict[str, list[str]]":
        """What the disk holds in each of those folders that is still there."""
        there = [one for one in self.opened if os.path.isdir(os.path.join(self.row.cwd, one))]  # not gone
        return {one: sorted(name for name in os.listdir(os.path.join(self.row.cwd, one)) if name not in HIDDEN_FOLDERS)
                for one in there}                                            # by folder

    async def settled(self, bound_s: float = BOUND_S) -> "float | None":
        """The seconds until the watcher has spoken and the tree shows what the disk holds, None when that did not come
        within the bound."""
        begun = time.monotonic()                                             # from the move
        while not self.batches or self.shown() != self.held():               # not yet
            if time.monotonic() - begun > bound_s:                           # never
                return None                                                  # the tree is wrong
            await asyncio.sleep(0.02)                                        # the watcher's turn
        return time.monotonic() - begun                                      # as on the disk
