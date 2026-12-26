"""Which sessions were started to work in a Git worktree of their own (`model.source.Start.worktree`), as the record
keeps them (`model.record.Record.own_trees`). Such a session may make its worktree only at its first edit (Claude Code
does): one that is taken up again before that is told so once more, or it would edit in the folder itself.

A session goes by its conversation's id here, and by its row's key until it has one (a start with no first prompt). Pure.
"""
from __future__ import annotations

from typing import Collection, Mapping, Sequence                             # what is held; which conversation follows

from ade.model.row import Row                                                # a listed session

NONE: frozenset[str] = frozenset()                                           # no such session


def named(rows: Sequence[Row]) -> frozenset[str]:
    """What the sessions `rows` go by."""
    return frozenset(row.session_id or row.key for row in rows)              # a conversation, or a key until then


def followed(names: frozenset[str], rows: Sequence[Row], left: Mapping[str, str],
             held: Collection[str]) -> frozenset[str]:
    """`names` after a read of the list (`rows`): a key becomes the id of the conversation its row has now; the new
    conversation of a row (a `/clear`) is one of them as the one it continues is (`left`: the new one → that one); a
    name the record holds no more (`held`: its conversations, its rows' keys) is dropped. An interactive row's key
    changes with its first conversation, so it is followed by its process."""
    if not names:                                                            # nearly always
        return NONE
    ids = {key: row.session_id for row in rows if row.session_id and not row.recorded  # as listed now
           for key in (row.key, *([f"pid:{row.pid}"] if row.kind == "interactive" else []))}  # and before
    now = {ids.get(name, name) for name in names} | {new for new, old in left.items() if old in names}
    return frozenset(name for name in now if name in held)
