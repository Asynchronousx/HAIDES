"""The whole backend with the real git and the real disk: `launcher.build` over the fakes, except the two that a stranger's
folder meets. Row A's session runs in a folder of the test's own; its conversation is made up (`tests/usecases/worked_rig`).
Every git that the app starts is kept with its folder. Nothing is read or written outside the test's own folder.
"""
from pathlib import Path                                                     # the made-up folders

from ade import launcher                                                     # the real composition
from ade.adapters import _process                                            # the real run of a program
from ade.adapters.fs_reader import FsReader                                  # the real disk
from ade.adapters.git_reader import GitReader                                # the real git
from tests.contract import made_repos as made                                # which git this is
from tests.fakes.app import fake_adapters                                    # a fake for everything else
from tests.usecases.rig import entry                                         # made-up entries
from tests.usecases.worked_rig import WorkedRig, worked                      # its commands; a file tool's call
from tests.usecases.worktree_rig import A                                    # the row


class RealRig(WorkedRig):
    """Row A in `home`. `ran` holds (folder, line) of every git, in order."""

    def __init__(self, monkeypatch, root: Path, home: Path):
        """The backend, nothing read yet. The test's folder may lie in a scratch folder: none is left out here."""
        for module in ("ade.model.worked_folders", "ade.usecases.worked_folders"):  # where they are asked about
            monkeypatch.setattr(f"{module}.TEMP_FOLDERS", ())                # so that what is made here is offered
        adapters = fake_adapters(root / "app", home=root)                    # the app's own files, beside
        self.ran: list[tuple[str, tuple[str, ...]]] = []                     # nothing yet
        real = _process.run                                                  # what runs a program

        async def run(argv, cwd, env, timeout_s, max_bytes):
            """The same, kept."""
            self.ran.append((cwd, tuple(argv)))                              # in order
            return await real(argv, cwd, env, timeout_s, max_bytes)          # as it is

        monkeypatch.setattr(_process, "run", run)                            # git alone is run by it: the rest is fakes
        adapters.git, adapters.fs = GitReader(), FsReader()                  # the two real ones
        adapters.cli.entries = [entry(A, cwd=str(home))]                     # what the next list returns
        self.backend = b = launcher.build(adapters)                          # the real wiring
        self.hub, self.table, self.sessions, self.changes, self.tree = b.hub, b.table, b.sessions, b.changes, b.tree
        self.reader = adapters.transcripts                                   # the conversations

    def read(self, *paths: Path) -> None:
        """A's conversation: it read each of these files."""
        self.transcript(A, *(worked(f"t{n}", "Read", str(path)) for n, path in enumerate(paths)))  # in order

    def asked_in(self, folder: Path) -> list[str]:
        """The subcommands git was asked for in `folder` or below it."""
        inside = [line for cwd, line in self.ran if Path(cwd).is_relative_to(folder)]  # there
        return [next(word for word in line[1:] if word in ("rev-parse", "status", "diff", "worktree")) for line in inside]

    @staticmethod
    def notes(diff: dict) -> list:
        """What the Diff tab says of git, short of one thing: a git before 2.36 cannot list worktrees as the app asks."""
        return [note for note in diff["notes"] if note.get("kind") != "worktree" or made.version() >= (2, 36)]

    async def looked_at(self, top: str) -> dict:
        """The folder `top` picked in Files, and everything a page reads of one; the Diff tab as last pushed."""
        assert (await self.pick(top))["ok"], top                             # it is in the switch
        await self.call("diff", session=A)                                   # the Diff tab
        for path in ("a.txt", "README.md"):                                  # a file of it, the lines and the text
            await self.call("file-diff", session=A, path=path)               # refused when it is not there: as answered
            await self.call("file", session=A, path=path)                    # the same
        await self.sessions.poll_once()                                      # and one poll more
        await self.settle()                                                  # with what it started
        return self.hub.state()["panels"]["diff"]                            # as a page shows it
