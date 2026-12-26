"""The scene `long_branches` (`--scene long_branches`): the three worktrees of `tests/fakes/scenes/worktrees.py`, the own
one and the one beside it on two long branches that differ in their last letters alone. Every name is made up."""
from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import worktrees                                     # the repository, its git

ONE = "feature/made-up-answers-on-the-page-one"                              # the own worktree's
TWO = "feature/made-up-answers-on-the-page-two"                              # the one's beside it


def prepare(adapters, root: Path) -> None:
    """The same three worktrees, two of them on the long branches."""
    worktrees.prepare(adapters, root, {worktrees.CHECKOUT: ONE.encode(), worktrees.SIDE: TWO.encode()})
