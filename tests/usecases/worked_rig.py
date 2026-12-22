"""The rig of the checkouts-worked-in checks: the worktree switch's rig (`WorktreeRig`: the real wiring over the fakes,
a repository of three worktrees, `/home` a link to `/var/home`) with a made-up Claude Code config folder on the disk
in memory, a third row C in a folder outside any repository, and builders for file tools' calls with their results.
Checkouts are scripted per folder (`WorktreeGit.answer_in`) and put on the disk (`FakeFsReader.files`, `dirs`), which
keeps every question it is asked. Every value is made up.
"""
from __future__ import annotations

import asyncio                                                               # waiting for the worked read's task
import json                                                                  # transcript lines
from pathlib import Path                                                     # the test's folder; a transcript

from ade import launcher                                                     # the real composition
from tests.fakes.app import fake_adapters                                    # a fake for every adapter
from tests.fakes.env import FakeEnv                                          # the environment it stands for
from tests.fakes.fs_reader import FakeFsReader                               # a disk in memory
from tests.fakes.worktree_git import WorktreeGit                             # git per folder
from tests.usecases.rig import entry                                         # made-up entries
from tests.usecases.worktree_rig import A, AGENT, B, ELSEWHERE, MAIN, SIDE, TREES, WorktreeRig  # the switch's rig

C = "0000000c"                                                               # a row outside any repository
PLAIN = "/var/home/u/plain"                                                  # its folder: no repository
CONFIG = "/home/u/.claude-config"                                            # Claude Code's config folder, as given
CLONE = "/var/home/u/clone"                                                  # a checkout beside the repository
WRITTEN = "/home/u/clone"                                                    # the same, as the session spells it
OWN_ROWS = [MAIN, SIDE, AGENT]                                               # the switch's own rows, in order


class AskedFs(FakeFsReader):
    """The disk in memory; `asked` holds every path it was asked to follow, or what it is, in order."""

    def __init__(self, root: str):
        """An empty checkout at `root`."""
        super().__init__(root)                                               # as the fake
        self.asked: list[str] = []                                           # nothing yet

    async def resolve(self, path: str) -> str:
        """As the fake, the question kept."""
        self.asked.append(path)                                              # in order
        return await super().resolve(path)                                   # its answer

    async def kind_of(self, path: str) -> str | None:
        """As the fake, the question kept."""
        self.asked.append(path)                                              # in order
        return await super().kind_of(path)                                   # its answer


class ConfigEnv(FakeEnv):
    """The made-up environment with Claude Code's config folder on the disk in memory (never under `/tmp`, where a
    test's own folder lies)."""

    def config_dir(self) -> Path:
        """The made-up config folder, through the `/home` link."""
        return Path(CONFIG)                                                  # as the variable would give it


def call(call_id: str, name: str, **tool_input) -> dict:
    """An assistant line holding one tool call, run in the repository."""
    return {"type": "assistant", "cwd": MAIN, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": name, "input": tool_input}]}}


def result(call_id: str, error: bool = False) -> dict:
    """A user line holding the call's result; a refusal carries `is_error`."""
    block = {"type": "tool_result", "tool_use_id": call_id, "content": "made-up result"}  # the API's shape
    return {"type": "user", "cwd": MAIN, "message": {"role": "user", "content": [
        {**block, "is_error": True} if error else block]}}


def worked(call_id: str, name: str, path: str, error: bool = False) -> list[dict]:
    """A file tool's call on `path` and its result (refused with `error`)."""
    field = "notebook_path" if name == "NotebookEdit" else "file_path"       # Claude Code's own field names
    return [call(call_id, name, **{field: path}), result(call_id, error)]    # two lines


def lines(*groups: list[dict]) -> bytes:
    """The groups' lines as a transcript holds them."""
    return b"".join(json.dumps(line).encode() + b"\n" for group in groups for line in group)  # JSON lines


class WorkedRig(WorktreeRig):
    """`WorktreeRig` built over `ConfigEnv`, with row C in `PLAIN`; `files_on_disk` and `remove` act on the disk."""

    def __init__(self, root: Path, trees=TREES):
        """Rows A (in the repository), B (a checkout of its own) and C (no repository); every worktree clean."""
        adapters = fake_adapters(root, home=Path("/home/u"))                 # the home as the environment gives it
        adapters.env = ConfigEnv(root, home=Path("/home/u"))                 # the config folder on the made-up disk
        self.git, self.fs = WorktreeGit(), AskedFs(MAIN)                     # per folder; the disk
        self.fs.add_link("/home", "var/home")                                # `/home` → `/var/home`, as here
        for folder in (MAIN, SIDE, AGENT, ELSEWHERE, PLAIN, "/var/home/u/.claude-config/projects"):  # on disk
            self.fs.add_file(f"{folder}/README.md", f"made-up readme of {folder}\n")
        adapters.git, adapters.fs = self.git, self.fs                        # replaced before the build
        adapters.cli.entries = [entry(A, cwd=MAIN), entry(B, cwd=ELSEWHERE), entry(C, cwd=PLAIN)]  # the list
        self.backend = launcher.build(adapters)                              # the real wiring
        b = self.backend                                                     # the use cases by name
        self.hub, self.table, self.sessions, self.changes, self.tree = b.hub, b.table, b.sessions, b.changes, b.tree
        self.watch, self.reader, self.log = adapters.watch, adapters.transcripts, adapters.log  # the fakes
        self.repository(MAIN, trees)                                         # git's answers
        self.checkout(ELSEWHERE, ())                                         # B's checkout: one worktree
        self.fs.add_checkout(ELSEWHERE)                                      # and its repository on the disk

    def clone(self, top: str, *subfolders: str, settings: str = "") -> None:
        """A checkout at `top` (as git prints it) on the disk with a file in each of `subfolders`, clean on `main`; its
        repository's own `settings` are what its `config` holds."""
        self.fs.add_checkout(top, settings)                                  # its repository
        self.fs.add_file(f"{top}/README.md", "made-up readme\n")             # its top's own file
        for sub in subfolders:                                               # each folder worked in
            self.fs.add_file(f"{top}/{sub}/a.py", "made-up code\n")         # one file there
        self.checkout(top, ())                                               # git, asked in its top alone

    def remove(self, top: str) -> None:
        """Every file and folder at or under `top` gone from the disk."""
        gone = lambda p: p == top or p.startswith(top + "/")                 # at or under it
        self.fs.files = {p: d for p, d in self.fs.files.items() if not gone(p)}  # its files
        self.fs.dirs = {p for p in self.fs.dirs if not gone(p)}              # its folders

    def transcript(self, key: str, *groups: list[dict]) -> Path:
        """Row `key`'s conversation holding `groups`; its made-up path."""
        return self.reader.write(f"00000000-0000-4000-8000-{int(key, 16):012x}", lines(*groups))

    def looked(self) -> list[str]:
        """The folders in which a repository was looked for on the disk, in order: each look is for its `.git`."""
        return [path.removesuffix("/.git") for path in self.fs.asked if path.endswith("/.git")]  # one a folder

    def probes(self, folder: str) -> int:
        """How many times the checkout of `folder` was looked up."""
        return self.looked().count(folder)                                   # each one begins there

    async def rows(self, key: str = A) -> list[str]:
        """`worktrees` for the row `key` (the list and the checkouts worked in, read now): the rows' folders."""
        answer = await self.call("worktrees", session=key)                   # as the page opens the list
        assert answer["ok"], answer                                          # never refused here
        return [r["folder"] for r in answer["result"]]                       # in order

    def pushed(self) -> list[str] | None:
        """The folders of the pushed switch's rows; None with no switch."""
        state = (self.files() or {}).get("worktrees")                        # as last pushed
        return None if state is None else [r["folder"] for r in state["rows"]]  # in order

    @staticmethod
    async def until(holds, seconds: float = 5.0) -> None:
        """Let the loop and the reads' threads run until `holds()` is true; an assertion error at the bound."""
        for _ in range(int(seconds / 0.01)):                                 # bounded
            if holds():                                                      # seen
                return                                                       # done
            await asyncio.sleep(0.01)                                        # the task and its threads run
        assert holds(), "never held"                                         # said at the bound
