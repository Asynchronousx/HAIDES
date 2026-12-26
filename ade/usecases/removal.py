"""Whether a session may be taken away for good, for «delete», «forget» and «forget all» alike: one rule, one place.

Two things of one session can be another's. Its worktree: Claude Code removes that with the session, and a fork, or a
session that went on with another account, stands in the same one. And its conversation: a session that came from
another account and had no prompt since has none of its own; it is begun again from the first one's file
(`usecases/carry`). While another session of the app, in its list or in its history, needs either, the first stays, in
words that name the other.
"""
from __future__ import annotations

from typing import Awaitable, Callable, Collection                           # what follows a folder's links; names

from ade.adapters.source_port import SessionSource, same_of                  # what keeps something aside
from ade.model.session_name import shown_name                                # what it is called
from ade.model.source import full_key                                        # a conversation across the accounts
from ade.usecases.sessions import Sessions                                   # the records

TREES = "/.claude/worktrees/"                                                # where Claude Code makes a session's own
SHARED = "{other} works in the same worktree, which would go with this one: nothing was removed"
NEEDED = "{other} goes on with this conversation and had no prompt since: nothing was removed"


class KeptFor(RuntimeError):
    """It stays: another session needs something of it."""


async def refuse_needed(sessions: Sessions, conversation: str, tree: str | None,
                        real: Callable[[str], Awaitable[str]], kin: Collection[str] = ()) -> None:
    """`KeptFor` when another session needs `conversation` (its full name), or stands in `tree`, the folder that its CLI
    is to take away with it (None: it is not asked to). `real` follows the links of a folder. `kin`: the same
    conversation in other accounts, by its names there: it goes with this one, and needs nothing."""
    tree = None if tree is None else _tree(await real(tree))
    for id, record in sessions.records():
        for other in record.entries():
            name = full_key(id, other.session_id)
            if name == conversation or name in kin:
                continue
            if other.origin is not None and other.origin.conversation == conversation and \
                    not await record.written(other.session_id):              # it has nothing of its own yet
                raise KeptFor(NEEDED.format(other=shown_name(other)))
            if tree is not None and TREES in other.cwd and _tree(await real(other.cwd)) == tree:
                raise KeptFor(SHARED.format(other=shown_name(other)))


async def clear_aside(source: SessionSource, conversation: str | None) -> str:
    """After a person's delete, never after a forget: what the app set aside of the conversation in its own folder goes
    too. "", or why it is there still: the session itself is deleted either way."""
    same = same_of(source)
    if same is None or conversation is None:                                 # nothing of it is ever set aside
        return ""
    try:
        await same.drop_aside(conversation)
    except (OSError, ValueError) as error:
        return f"\nits ended tasks are still in the app's own folder: {error}"
    return ""


def _tree(folder: str) -> str | None:
    """The worktree of Claude Code's that `folder` is, or lies in; None: in none."""
    root, trees, rest = folder.partition(TREES)
    return root + trees + rest.partition("/")[0] if rest else None
