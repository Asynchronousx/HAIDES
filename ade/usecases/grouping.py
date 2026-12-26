"""The acts on groups of sessions (`group`, `ungroup`, `group-set`, `group-move`; the person: «on session drag onto
another, it creates a folder that groups them», «quite useful to group sessions by type directly onto the left bar»).

The rules are `model/groups`'; what each gives is kept and shown by `usecases/placing` (`Placing.keep`), as a move is:
the records' numbers and pins and the groups in one step, then the files, the rows pushed at once with no read of the
list. No act selects, opens or wakes a session, raises a notice or a sound, or touches a session itself.
"""
from __future__ import annotations

from dataclasses import replace                                              # one field of a group

from ade.adapters.clock import Clock                                         # a pin's instant
from ade.model.by_cli import is_heading, whole_id                            # a CLI's heading; the group a part is of
from ade.model.groups import (Arranged, Group, carried, changed, checked_name, ended, find, made, out)  # its rules
from ade.model.session import Row                                            # a session
from ade.model.source import conversation_of                                 # its name in a group
from ade.usecases.placing import Placing                                     # what an act gave, kept and shown
from ade.usecases.sessions import Sessions                                   # the rows, the groups

HEADING = "group-set: the heading of a CLI is folded or opened, nothing else: nothing was done"  # not a hand's
HEAD_PIN = "group-move: the heading of a CLI has no pin: nothing was moved"   # it stands among its own kind
NO_WAY = "group-set: name a new name, `folded` or `pinned`: nothing was done"  # none of the three


class Grouping:
    """No state of its own: `Sessions.groups` holds the groups, the records the numbers."""

    def __init__(self, sessions: Sessions, placing: Placing, clock: Clock):
        """The rows and the groups, what keeps an act, the wall clock."""
        self._sessions, self._placing, self._clock = sessions, placing, clock  # fellow use cases

    async def group(self, row: Row, target: Row | None, name: str | None) -> dict[str, object]:
        """`row` grouped with `target` (`model.groups.made`): into its group, right under it, or a new one where it
        stands; with no target, a new group of `row` alone. Where the session stands now, and whether the group is
        new."""
        for each in (row, *(() if target is None else (target,))):           # both of them
            self._placing.checked(each, "group")                             # own, with a conversation
        now = self._placing.now()                                            # as the person sees it
        done = made(now, row, target, name, self._clock.now())               # the rule
        await self._placing.keep(done, row, "group")                         # kept and shown
        said = self._placing.place_of(row)                                   # its group too
        new = whole_id(str(said["group"])) not in {g.id for g in now.groups}  # it was not there
        return {**said, "made": new}                                         # its name's field opens then

    async def leave(self, row: Row) -> dict[str, object]:
        """`row` out of its group, right after it (`model.groups.out`)."""
        self._placing.checked(row, "ungroup")                                # own, with a conversation
        await self._placing.keep(out(self._placing.now(), row, self._clock.now()), row, "ungroup")  # kept and shown
        return self._placing.place_of(row)                                   # where it stands

    async def end(self, id: str) -> dict[str, object]:
        """The group `id` gone, its sessions loose at its place, in their order (`model.groups.ended`)."""
        now, group = self._placing.now(), self._find(id)                     # what is there
        await self._placing.keep(ended(now, group, self._clock.now()), None, "ungroup")  # kept and shown
        return {"group": group.id, "sessions": len(group.members)}           # how many were in it

    async def set(self, id: str, name: str | None, folded: bool | None, pinned: bool | None) -> dict[str, object]:
        """The group's name (an empty one leaves the one it has), whether its line alone is drawn, and its pin; each
        left out: as it is. A CLI's heading is folded or opened alone."""
        if is_heading(id):                                                   # none of these groups
            return self._heading(id, name, folded, pinned)                   # nothing of them changes
        group = self._find(id)                                               # which one
        if name is None and folded is None and pinned is None:               # nothing asked
            raise ValueError(NO_WAY)                                         # said
        new = replace(group, name=checked_name(name) or group.name, folded=group.folded if folded is None else folded)
        if pinned is not None and pinned != (group.pin is not None):         # the pin changes
            new = replace(new, pin=self._clock.now() if pinned else None)    # on top now, or back at its place
        fields = {"name": new.name, "folded": new.folded, "pin": new.pin}    # what may have changed
        await self._placing.keep(Arranged(changed(self._sessions.groups.all(), group.id, **fields)), None, "group-set")
        return {"group": new.id, "name": new.name, "folded": new.folded, "pinned": new.pin is not None}  # as it is now

    def _heading(self, id: str, name: str | None, folded: bool | None, pinned: bool | None) -> dict[str, object]:
        """A CLI's heading folded or open, kept with the view; it has no name to give and no pin."""
        held = self._sessions.groups.heading(id)                             # in force, or refused
        if folded is None or name is not None or pinned is not None:         # another act
            raise ValueError(HEADING)                                        # said; nothing done
        self._sessions.groups.by_cli.fold(id, folded)                        # in the view, saved
        self._placing.show()                                                 # its rows drawn, or not
        return {"group": id, "name": held.name, "folded": folded, "pinned": False}  # as it is now

    async def carry(self, id: str, neighbour: Row, side: str, pinned: bool | None) -> dict[str, object]:
        """The whole group on `side` of `neighbour`, or of the whole group that one is in (`model.groups.carried`); a CLI's
        heading beside the one that `neighbour` stands under."""
        if is_heading(id):                                                   # none of these groups
            if pinned:                                                       # it has no pin
                raise ValueError(HEAD_PIN)                                   # said
            self._sessions.groups.carry(id, neighbour, side)                 # kept with the view
            self._placing.show()                                             # each with what is under it
            return self._stands(id, frozenset(), False)                      # no session was moved
        now, group = self._placing.now(), self._find(id)                     # what is there
        done = carried(now, group, neighbour, side, pinned, self._clock.now())  # the rule
        await self._placing.keep(done, None, "group-move")                   # kept and shown
        after = self._sessions.groups.of(group.members[0])                   # the same group, moved
        return self._stands(id, frozenset(group.members), after is not None and after.pin is not None)  # as it ended

    def _stands(self, id: str, members: frozenset[str], pinned: bool) -> dict[str, object]:
        """Where a group, one part of it or a heading begins now: the place of the first session pushed under `id`, else of
        the first of `members`; of how many that are listed."""
        rows, groups = self._sessions.shown_rows(), self._sessions.groups    # the new order
        inside = groups.inside(rows)                                         # who is where, as pushed
        parts = {one["id"]: one.get("under") for one in groups.state(rows)}  # a part → its heading
        listed = self._placing.listed()                                      # a CLI left out is not counted
        here = [n for n, row in enumerate(listed, 1) if id in (inside.get(row.key), parts.get(inside.get(row.key)))]
        here = here or [n for n, row in enumerate(listed, 1) if conversation_of(row) in members]  # named by its name
        return {"group": id if id in parts or is_heading(id) else self._find(id).id, "place": here[0] if here else None,
                "of": len(listed), "pinned": pinned}                           # its first session drawn

    def _find(self, id: str) -> Group:
        """The group a command names."""
        return find(self._sessions.groups.all(), whole_id(id))               # by its id, a part's, or its name
