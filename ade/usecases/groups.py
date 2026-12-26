"""The groups of the session list, held for the backend's life (`model/groups` has the rules, `adapters/groups_file` the
file). `Sessions` asks `arranged` for the drawn order at every push, and tells `read` after every whole read of a
source: a session that went on in a new conversation keeps its place in its group, one whose record holds nothing of it
any more leaves it. The file is written on a change only, whole, never at a poll that changed nothing. A disk that
refuses is logged and the groups kept in memory: the list never fails for them. Neither a name nor a conversation is
ever logged.

`Sessions` holds one from its start, with no file; the launcher gives it the file (`use_file`).
"""
from __future__ import annotations

import asyncio                                                               # one write at a time
from typing import Callable, Mapping, Protocol, Sequence                     # the record as it is asked; read-only

from ade.adapters.clock import Clock                                         # the stamp of a file set aside
from ade.adapters.groups_file import GroupsFile                              # where they are kept
from ade.adapters.log import Log                                             # a disk that refuses
from ade.model import groups as rules, record_words as words                 # the rules; what is said of a damaged file
from ade.model.by_cli import Heading, ordered, under                         # one; the order under them; who is under each
from ade.model.groups import Group, GroupState                               # one group; what the page receives
from ade.model.order import Numbers                                          # the records' numbers and pins
from ade.model.record import stamp                                           # an instant in a file's name
from ade.model.session import Row                                            # a session
from ade.model.source import Source, conversation_of, source_of, split_key   # an account; whose conversation; its id there
from ade.usecases.by_cli import ByCli                                        # the headings, when the list has them
from ade.usecases.view import ViewHub                                        # the settings and the view


class Told(Protocol):
    """What a source's record says after a read (`usecases.record.Recorder`)."""
    def went_on(self) -> dict[str, str]:
        """The conversations left → those gone on in."""

    def lacks(self, session_id: str) -> bool:
        """Whether nothing is known of the conversation any more."""


class Groups:
    """The groups as they are now; what was last written."""

    def __init__(self, clock: Clock, log: Log, hub: ViewHub, sources: Callable[[], Sequence[Source]]):
        """None, and no file: in memory only until `use_file`. `hub` and `sources` (every
        account, in their order) say whether the list stands under the CLIs' headings (`usecases/by_cli`)."""
        self._clock, self._log = clock, log                                  # the stamp; events
        self.by_cli = ByCli(hub, sources)                                    # whether there are headings
        self._heads: tuple[Heading, ...] = ()                                # those of the last order; none: one's own
        self._file: GroupsFile | None = None                                 # where they are kept, or nowhere
        self._now: tuple[Group, ...] = ()                                    # as they are
        self._written: tuple[Group, ...] = ()                                # as the disk holds them
        self._writing = asyncio.Lock()                                       # one write at a time
        self.trouble: str | None = None                                      # a damaged file, in words for the window
        self.unkept: str | None = None                                       # why the disk does not take them now

    def use_file(self, file: GroupsFile | None) -> None:
        """Keep them in `file` from now on (the launcher's, before `load`)."""
        self._file = file                                                    # None: in memory only

    async def load(self) -> None:
        """The groups the last run kept, read once at the start, before the first push. A file that cannot be read is
        set aside, and the groups of it that do read are kept and written anew; said once in the log, and by `trouble`
        in the window. One that cannot even be renamed is never written over."""
        if self._file is None:                                               # nothing kept
            return                                                           # none
        try:
            read = await self._file.read(stamp(self._clock.now()))           # in a worker thread
        except OSError as error:                                             # it stays where it is
            self._log.event("groups.unreadable", error=f"{type(error).__name__}: {error}")  # said once
            self.trouble = words.groups_not_kept(error.strerror or str(error))  # and in the window
            self._file = None                                                # never written over
            return                                                           # none this time
        if read.set_aside is not None:                                       # damaged, or a later build's
            self._log.event("groups.unreadable", error=read.set_aside)       # said once, with its new name
            self.trouble = words.groups_damaged(read.set_aside, read.lost, len(read.groups))  # and in the window
        self._now = read.groups                                              # as kept
        self._written = read.groups if read.set_aside is None else ()        # the file is gone: what is left of it
        await self.save()                                                    # is written at once

    def all(self) -> tuple[Group, ...]:
        """Every group, one with no row now too."""
        return self._now                                                     # as they are

    def of(self, name: str | None) -> Group | None:
        """The group the conversation is in (`model.source.conversation_of`), or None."""
        return rules.group_of(name, self._now)                               # one at most

    def change(self, groups: Sequence[Group]) -> None:
        """The groups from now on, in memory; `save` writes them."""
        self._now = tuple(groups)                                            # at once: nothing is awaited

    def arranged(self, rows: Sequence[Row], numbers: Numbers) -> tuple[Row, ...]:
        """The rows in the drawn order, with these groups (`model.groups.arranged`): under the CLIs' headings while they
        are in force (`model.by_cli`)."""
        self._heads = self.by_cli.headings(rows)                             # as the setting and the view say now
        if self._heads:                                                      # the same order, heading by heading
            return ordered(rows, numbers, self._heads, self._now)            # each group in its parts
        return rules.arranged(rows, numbers, self._now)                      # with none, the rows' own

    def loose(self, numbers: Numbers) -> Numbers:
        """The records' numbers and pins without those of the sessions in a group."""
        return rules.without_members(numbers, self._now) if self._now else numbers  # a group holds its own

    def state(self, rows: Sequence[Row]) -> list[GroupState]:
        """The groups that have a row, in the drawn order, as the page receives them; under the headings while in force."""
        if self._heads:                                                      # of the order made last
            return self.by_cli.state(self._heads, rows, self._now)           # each heading, then what is in it
        return [rules.state_of(g, rows) for g in rules.drawn_groups(rows, self._now)]  # the page counts their rows

    def inside(self, rows: Sequence[Row]) -> Mapping[str, str]:
        """Which group each row stands in: a row's key → the group's id; while headings are in force, that of the group's
        part under its heading, or the heading's."""
        if self._heads:                                                      # of the order made last
            return under(rows, self._heads, self._now)                       # every row has one
        held = ((row.key, self.of(conversation_of(row))) for row in rows if self._now)  # those made by hand
        return {key: group.id for key, group in held if group is not None}   # a loose row is in none

    def heading(self, id: str) -> Heading:
        """The heading `id` names, in force now; `LookupError` in words for none."""
        found = [one for one in self._heads if one.id == id]                 # off, or its last session went
        if not found:                                                        # none
            raise LookupError(f"no group is named {id!r}")                   # as `model.groups.find` says it
        return found[0]                                                      # that one

    def carry(self, id: str, neighbour: Row, side: str) -> None:
        """A heading put on `side` of the one `neighbour` stands under (`model.by_cli.moved`)."""
        there = under([neighbour], self._heads)                              # its heading
        if neighbour.key not in there:                                       # its account has none
            raise ValueError(f"group-move: {neighbour.key} is under no heading: nothing was moved")  # said
        self.by_cli.move(self._heads, self.heading(id).id, there[neighbour.key], side)  # kept with the view

    def join(self, beside: str | None, row: Row) -> bool:
        """`row`, a session just started from the one whose conversation is `beside`, put under it in its group
        (`model.groups.with_new`); whether there was one to put it in. In memory: the next read shows and writes it."""
        was, self._now = self._now, rules.with_new(self._now, beside, conversation_of(row))  # at once
        return self._now != was                                              # it is in it now

    def read(self, source: str, record: Told | None) -> None:
        """After a whole read of `source`: its sessions that went on, and those nothing is known of any more. `record`
        None: the source keeps none, or the read was not whole: it proves nothing."""
        if record is None:                                                   # nothing is known
            return                                                           # as they are
        followed = rules.followed(self._now, record.went_on())               # in the same place
        gone = {name for g in followed for name in g.members
                if source_of(name) == source and record.lacks(split_key(name)[1])}  # only what this record says
        self._now = rules.pruned(followed, gone) if gone else followed       # an empty group goes too

    async def save(self) -> None:
        """Write them when they are not what the disk holds; a disk that refuses is logged, once for each reason, and said
        in the window by `unkept`; the next read of the list tries again."""
        if self._file is None or self._now == self._written:                 # nothing to write, or nowhere
            self.unkept = None; return                                       # the file as it is
        async with self._writing:                                            # one at a time
            groups = self._now                                               # as they are now
            try:
                await self._file.write(groups)                               # whole, off the loop
            except (OSError, ValueError) as error:                           # the disk refuses: kept in memory
                told, self.unkept = self.unkept, words.reason(error)         # for the window
                if told != self.unkept:                                      # not at every try
                    self._log.event("groups.unwritten", error=f"{type(error).__name__}: {error}")
                return
            self._written, self.unkept = groups, None                        # what the disk holds
