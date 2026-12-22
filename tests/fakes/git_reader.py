"""A git that answers from a table: a test scripts what each line prints; every call is recorded with its folder.
The real reader's own check refuses a subcommand outside the list, so a refused line is refused here too."""
from __future__ import annotations

from ade.adapters.git_reader import GitReader, GitResult, _argv              # the adapter it stands for; its check

NOT_A_REPOSITORY = GitResult(128, b"", "fatal: not a git repository (or any of the parent directories): .git\n",
                             False)                                          # git's own answer outside a checkout


class FakeGitReader:
    """`answers[(subcommand, *args)]` is what that call prints; anything unscripted answers `default` (not a
    repository). `calls` holds (cwd, subcommand, args) in order; `alone` the tops asked for themselves alone, each with
    the folder in which, and over which, git looks for no repository; `apart` those of them asked with nothing that the
    person set up."""
    ADAPTER = GitReader                                                      # checked against it

    def __init__(self):
        """Nothing scripted: every folder is «not a git repository»."""
        self.answers: dict[tuple[str, ...], GitResult] = {}                  # scripted outputs
        self.default = NOT_A_REPOSITORY                                      # what an unscripted call prints
        self.calls: list[tuple[str, str, tuple[str, ...]]] = []              # what was run, and where
        self.alone: list[tuple[str, str]] = []                               # which of them never look above
        self.apart: list[str] = []                                           # and which get nothing of the person's

    def answer(self, subcommand: str, *args: str, stdout: bytes = b"", code: int | None = 0, stderr: str = "",
               cut: bool = False) -> None:
        """Script one call's output (for tests)."""
        self.answers[(subcommand, *args)] = GitResult(code, stdout, stderr, cut)  # kept

    async def run(self, cwd: str, subcommand: str, *args: str) -> GitResult:
        """The scripted output; `GitRefused` by the real check for anything outside the list."""
        _argv(subcommand, args)                                              # the real refusal, before recording
        self.calls.append((cwd, subcommand, tuple(args)))                    # recorded with its folder
        return self.answers.get((subcommand, *args), self.default)           # scripted, or not a repository

    async def run_at(self, top: str, above: str, subcommand: str, *args: str) -> GitResult:
        """The same answer: a scripted folder is a top already. Recorded as `run` in it, and as asked alone."""
        self.alone.append((top, above))                                      # where git would look no further
        return await self.run(top, subcommand, *args)                        # by the one way, which a test may replace

    async def run_apart(self, top: str, above: str, subcommand: str, *args: str) -> GitResult:
        """The same answer: nobody's settings are in memory. Recorded as `run_at`, and as asked apart."""
        self.apart.append(top)                                               # in order
        return await self.run_at(top, above, subcommand, *args)              # by the one way
