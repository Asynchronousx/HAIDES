"""The follow rule: what the panels show belongs to the selected row, and is re-rooted when that row moves. Split from
`usecases/sessions`, which reads the lists and says which row is selected.

A follower is one panel's use case (`Follower`): the worktrees, the tree, the transcripts, the Diff tab, the file pane.
They run in groups, side by side, each group in its own order. A row's `name`, `cwd` and `session_id` are taken from
the last read of its list, never from what was held.
"""
from __future__ import annotations

import asyncio                                                               # the groups, side by side; one lock each
from typing import Callable, Mapping, Protocol, Sequence                     # what is asked; the groups

from ade.adapters.log import Log                                             # a follower that failed
from ade.model.row import Row                                                # a session
from ade.usecases.pending import Pending                                     # the panels' signs while they read
from ade.usecases.view import ViewHub                                        # the pushed parts

Held = tuple[str, str | None, str, str | None]                               # what roots the followers: `_held_of`


def _held_of(row: Row) -> Held:
    """What roots the followers on `row`: a change of any of the four re-roots them."""
    return row.key, row.name, row.cwd, row.session_id                        # (key, name, cwd, session_id)


class Follower(Protocol):
    """A use case that is rooted on the selected row and is re-rooted when that row moves."""

    async def follow(self, row: Row | None) -> None:
        """Root on `row`, or on nothing."""

    def let_go(self) -> None:
        """Forget the row it is rooted on and push its empty shape at once, with no read; a call still under way
        for that row writes and pushes nothing afterwards."""


class Followers:
    """The groups, and the row they are rooted on."""

    def __init__(self, groups: Sequence[Mapping[str, Follower]], hub: ViewHub, log: Log,
                 selected: Callable[[], Row | None], put_folders: Callable[[], None],
                 keep: Callable[[asyncio.Task], asyncio.Task]):
        """Rooted on nothing. `groups` are re-rooted side by side, each one follower after the other in its order,
        each named by its panel in `panels.pending` (`model.pending.NAMES`; another name has no sign). `selected` gives
        the selected row as listed or drawn now; `put_folders` is run as soon as it moved; `keep` holds a task until it
        ends (`Sessions`, which cancels it at its stop)."""
        self._groups = tuple(dict(group) for group in groups)                # re-rooted side by side, each in order
        self._all = tuple(f for group in self._groups for f in group.values())  # every one, for `let_go`
        self._locks = tuple(asyncio.Lock() for _ in self._groups)            # one re-root of a group at a time
        self._hub, self._log, self._selected = hub, log, selected            # the parts; a failure; the row now
        self._put_folders, self._keep = put_folders, keep                    # the panel's folders; a task, held
        self._pending = Pending(hub)                                         # `panels.pending`: the signs
        self._moved: list = []                                               # told the row the followers moved to
        self._epoch = 0                                                      # moved by `let_go`: an older re-root stops
        self.held: Held | None = None                                        # what the followers are rooted on

    def on_moved(self, listener) -> None:
        """Be told, at once, each time the selection moves to another row (or none): a `(row) -> None`."""
        self._moved.append(listener)                                         # called in order

    async def follow(self) -> None:
        """The follow rule: take the selected row's `name`, `cwd` and `session_id` from the last read of its list, never
        from what was held; when any changed, or the row is another one or gone, call every follower's `follow(row)` so
        that title, tree, diff and transcript readers are re-rooted. A follower that fails is logged; the others are
        still re-rooted.

        The groups run side by side, each under a lock of its own (never a list's: a click's re-root does not wait
        for a read of the list; a pick after a pick waits only for the old group that holds the same lock), so that
        the tree never waits for a transcript's read. The selection is read once, at the call, so the last selection
        wins; a `let_go` meanwhile stops each group before its next follower. While a session row's followers read,
        `panels.pending` names their panels (`usecases.pending`): each name leaves when its follower returns or
        raises."""
        await self._follow(None)                                             # no sign begun before the call

    def let_go(self) -> None:
        """The selection is moving: every follower forgets its row and pushes its empty shape at
        once (Files, the Diff tab, the Artifacts and the strip empty), the file pane's panel goes with them, no
        panel is pending any more, and nothing is held, so that the next `follow` re-roots whatever is selected then
        (A → B → A included). Synchronous, no read: the caller moves the view right after, with no await between."""
        self._epoch += 1                                                     # a re-root under way stops
        for follower in self._all:                                           # worktrees, tree, transcripts, changes
            try:
                follower.let_go()                                            # emptied at once
            except Exception as error:                                       # noqa: BLE001 — one failing follower
                self._log.event("follow.failed", name=type(follower).__name__,  # must not keep the others' panels
                                error=f"{type(error).__name__}: {error}")    # said, not hidden
        self._hub.put("panels.file", None)                                   # the view's `select` closes the file too
        self._pending.clear()                                                # no sign; a late end ends nothing
        self.held = None                                                     # nothing held: the next follow re-roots

    def follow_soon(self) -> asyncio.Task:
        """`follow` in a task of its own, kept until it ends; returned, so that a caller (a test) can await it. `select`
        and a start never await it: the selection does not wait for the reads. When the selected row is a session row
        the follow will root (not the row held already), its panels are named pending at once, in the caller's own
        step: the page never gets the new selection with emptied panels and no sign."""
        row = self._selected()                                               # as listed or drawn now
        roots = row is not None and _held_of(row) != self.held               # a follow will re-root it
        begun = self._pending.begin() if roots else None                     # the signs, from this step on
        return self._keep(asyncio.get_running_loop().create_task(self._follow(begun)))  # the re-root, in the background

    async def _follow(self, begun: int | None) -> None:
        """`follow`, given the token of the signs `follow_soon` began for it (or None): a follow that roots nothing
        ends them (no follower would); one that roots a session row begins them again, then runs the groups."""
        epoch, row = self._epoch, self._selected()                           # the generation served; the row now
        held = None if row is None else _held_of(row)                        # what roots the followers
        if held == self.held:                                                # nothing moved
            self._pending.end_all(begun)                                     # its signs, unless a newer begin took over
            return                                                           # the followers stay as they are
        self.held = held                                                     # from now on
        for told in self._moved:                                             # the selection moved (the filter's folder)
            told(row)                                                        # the row now selected, or None
        self._put_folders()                                                  # the panel's first folder, at once
        token = None if row is None else self._pending.begin()               # a session row: its signs, anew
        if row is None:                                                      # nothing selected, or not shown now
            self._pending.clear()                                            # no sign
        await asyncio.gather(*(self._group(group, lock, row, epoch, token)  # side by side
                               for group, lock in zip(self._groups, self._locks)))

    async def _group(self, group: Mapping[str, Follower], lock: asyncio.Lock, row: Row | None, epoch: int,
                     token: int | None) -> None:
        """One group's followers, one after the other under the group's lock; the generation checked before each
        (a `let_go` meanwhile stops it). Each follower's panel leaves `panels.pending` when it returns or raises."""
        async with lock:                                                     # this group's re-roots never interleave
            for name, follower in group.items():                             # in the group's order
                if epoch != self._epoch:                                     # the selection moved on meanwhile
                    return                                                   # the next re-root takes it (token stale)
                try:
                    await follower.follow(row)                               # re-rooted, or emptied with None
                except Exception as error:                                   # noqa: BLE001 — one failing follower
                    self._log.event("follow.failed", name=type(follower).__name__,  # must not stop the others
                                    error=f"{type(error).__name__}: {error}")  # said, not hidden
                finally:                                                     # read, failed or cancelled
                    if token is not None:                                    # a session row's re-root
                        self._pending.end(name, token)                       # its sign goes
