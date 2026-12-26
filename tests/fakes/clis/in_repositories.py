"""Folders of the made-up sessions that are Git checkouts, so that a session there can have a worktree of its own; the
others are plain ones. Given after the scene that has the sessions."""
from pathlib import Path

CHECKOUTS = ("/home/user/shop", "/home/user/books")                          # of `five_accounts`: both of Claude Code's


def prepare(adapters, root: Path) -> None:
    """Their repositories on the made-up disk."""
    for top in CHECKOUTS:
        adapters.fs.add_checkout(top)                                        # its `.git`
