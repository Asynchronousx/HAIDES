"""A git that answers per folder (the last push, W: the worktree switch): a repository of several worktrees, where
`rev-parse`, `status`, `--numstat`, a file's `diff` and `worktree list` each print what that folder's git would.
Every call is recorded with its folder, as the table fake records it; a line no folder scripts falls back to the
table fake's `answers`, then to its default (not a repository). The `answers` key is unchanged. No made-up repository
has a submodule, so a line answers alike with the option that keeps git out of them.
"""
from __future__ import annotations

from ade.adapters.git_reader import GitResult, _argv                         # a git answer; the real refusal
from ade.usecases._asked import UNOPENED                                     # the options that keep out of submodules
from tests.fakes.git_reader import FakeGitReader                             # the table fake it extends

LIST = ("worktree list", "--porcelain", "-z")                                # the one line that lists the worktrees


def porcelain(*records: tuple[str, ...]) -> bytes:
    """`git worktree list --porcelain -z` of `records`, each `(folder, field, …)`: every attribute ended by a NUL,
    each record by one more (the `-z` form git 2.54 prints)."""
    out = b""                                                                # the whole output
    for folder, *fields in records:                                          # one record each
        out += b"".join(f.encode() + b"\0" for f in (f"worktree {folder}", *fields)) + b"\0"  # its fields, its end
    return out                                                               # as printed


class WorktreeGit(FakeGitReader):
    """`folders[cwd][(subcommand, *args)]` is what that line prints in that folder; anything else as the table
    fake answers it."""

    def __init__(self):
        """No folder scripted: every line answers as the table fake does."""
        super().__init__()                                                   # `answers`, `default`, `calls`
        self.folders: dict[str, dict[tuple[str, ...], GitResult]] = {}       # folder → line → output

    def answer_in(self, cwd: str, subcommand: str, *args: str, stdout: bytes = b"", code: int | None = 0,
                  stderr: str = "", cut: bool = False) -> None:
        """Script one line's output in one folder (for tests and the scene)."""
        self.folders.setdefault(cwd, {})[(subcommand, *args)] = GitResult(code, stdout, stderr, cut)  # kept

    async def run(self, cwd: str, subcommand: str, *args: str) -> GitResult:
        """That folder's scripted output; else the table's; `GitRefused` by the real check first."""
        _argv(subcommand, args)                                              # the real refusal, before recording
        self.calls.append((cwd, subcommand, tuple(args)))                    # recorded with its folder
        line = (subcommand, *(word for word in args if word not in UNOPENED.get(subcommand, ())))  # no submodule here
        if line in self.folders.get(cwd, {}):                                # scripted in that folder
            return self.folders[cwd][line]                                   # its own answer
        return self.answers.get(line, self.default)                          # the table's, or not a repository
