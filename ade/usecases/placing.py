"""Put the session list in order by hand (`move`; the person: «dragging the session up and down to change their position
in the session list»).

The rule is `model/order`'s (one number between two neighbours, named, never counted), and `model/groups`' for the
sessions in a group, which `usecases/grouping` arranges through `keep` too; a number is kept in the record of
its row's own source (`Sessions.record_of`, `model.record.renumbered`), written at once. A move may stand a row between
those of two other sources, and give a number to a few of them. What the person sees is read, the rule applied and every
record changed in one step, with nothing awaited between: a read of a list that comes meanwhile
finds the row at its new place. The list is ordered again and pushed with no read of it (`Sessions.order_again`), and
the filter's results follow (`Search.refresh`), as a pin does. It moves no selection, opens and wakes nothing, raises no
notice and no sound.
"""
from __future__ import annotations

from ade.adapters.clock import Clock                                         # a pin's instant; the filter's «2h ago»
from ade.model.by_cli import whole_id                                        # the group a part under a heading is of
from ade.model.groups import Arranged, List, newest, put                     # the rule, with the groups
from ade.model.order import Move, by_source, refusal                         # the rule
from ade.model.pin import is_pinned                                          # among the pinned, or not
from ade.model.search import listed_rows                                     # those whose CLI is not left out
from ade.model.session import Row, first_start                               # a session
from ade.model.source import conversation_of, full_key, source_of, split_key  # a source's record, by its id
from ade.usecases.own import NOT_OWN, NotOwn, listed_name                    # a session outside the app
from ade.usecases.search import Search                                       # the filter's results, again
from ade.usecases.sessions import Sessions                                   # the rows, the record
from ade.usecases.view import ViewHub                                        # the pushed state

NO_RECORD = "move: this backend keeps no record of sessions: nothing was done"  # built with no `Recorder`
NO_ENTRY = "move: {key} has no entry in the app's record yet (its conversation was listed a moment ago): nothing was " \
           "moved; try again"                                                # a conversation not merged yet


class Placing:
    """No state of its own: the records hold the numbers, `Sessions` the rows."""

    def __init__(self, sessions: Sessions, hub: ViewHub, clock: Clock):
        """The rows and the records, the pushed state, the wall clock (a pin's instant, and the filter's)."""
        self._sessions, self._clock, self._hub = sessions, clock, hub        # the rows; the records; the instant; the view
        self._search = Search(hub, sessions, clock)                          # the filter's results, put again

    async def move(self, row: Row, neighbour: Row | None, side: str, pinned: bool | None,
                   into: str | None = None) -> dict[str, object]:
        """`row` put on `side` of `neighbour` (`model.groups.put`, over `model.order.moved`), both of what is drawn;
        `pinned`: among the pinned ones or among the others (None: as the neighbour is); `into`: the group it ends in, or
        `none` (None: as the neighbour is). Refused in words, nothing changed, for a session not own, one that names no
        conversation, one with no entry yet, itself as its neighbour, and a gap with no room. The row's key, its place
        now, of how many, whether it is pinned, and its group when it is in one."""
        self.checked(row, "move")                                            # its own, with a conversation
        into = None if into is None else whole_id(into)                      # a part stands for its group
        done = put(self.now(), row, neighbour, side, pinned, into, self._clock.now())  # the rule
        await self.keep(done, row, "move")                                   # the records, the groups, the rows pushed
        return self.place_of(row)                                            # what the list now says

    def now(self) -> List:
        """What every act on the order reads: the rows of the list, the numbers and pins, the groups, and which rows the
        person has left out with their CLI: each keeps its place after the one it followed. The order is one, whether it
        is drawn by CLI or not."""
        sessions, out = self._sessions, self._hub.view.hidden_sources        # what there is; the accounts left out
        rows = sessions.shown_rows()                                         # those of every account
        return List(rows, sessions.numbers(), sessions.groups.all(), sessions.all_read(),
                    frozenset(row.key for row in rows if source_of(row.key) in out))  # now

    def checked(self, row: Row, act: str) -> None:
        """Refused in words, in the name of the command `act`: a row with no record, not own, or with no conversation."""
        record = self._sessions.record_of(row.key)                           # its source's, built by the launcher
        if record is None:                                                   # nothing could keep the number
            raise RuntimeError(_as(NO_RECORD, act))                          # said
        if not record.owns(row):                                             # not in the app's list
            raise NotOwn(NOT_OWN.format(name=listed_name(row)))              # `hide`'s refusal, its words
        words = refusal(row)                                                 # a `pid:` row
        if words is not None:                                                # no conversation to keep the number with
            raise ValueError(_as(words, act))                                # nothing changed

    async def keep(self, done: Arranged, row: Row | None, act: str) -> None:
        """What an act gave, kept and shown: every record it names changed in one step with the groups, nothing awaited
        between; then each file written; then the rows ordered again and pushed. `row`, when given, is the session the
        act was for: with no entry yet, or when any it names has none, the act is refused and nothing changes."""
        sessions, groups = self._sessions, self._sessions.groups             # the records; the groups
        parts = [(sessions.record_of(full_key(source, "")), part) for source, part in by_source(done.change).items()]
        if row is not None and sessions.record_of(row.key).entry(str(row.session_id)) is None or any(  # no entry holds
                each is None or each.entry(name) is None for each, part in parts for name in (*part.places, *part.pins)):
            raise ValueError(_as(NO_ENTRY.format(key=row.key if row else "a session"), act))  # it, or another's
        groups.change(done.groups)                                           # the groups, in memory
        for each, part in parts:                                             # every record it touches: in memory
            each.renumber(part)                                              # in one step, with nothing awaited
        self.show()                                                         # moved at once
        for each, _part in parts:                                            # then each of them
            await each.save()                                                # is written
        await groups.save()                                                  # and `groups.json`, when it changed

    def listed(self) -> tuple[Row, ...]:
        """The rows a place is counted among, in the order pushed: those of the accounts that are not left out."""
        return listed_rows(self._sessions.shown_rows(), self._hub.view.hidden_sources)  # what the person can count

    def place_of(self, row: Row) -> dict[str, object]:
        """Where `row` stands now: its key, its place, of how many that are listed (None: it is left out with its CLI),
        whether it is pinned, and its group when in one, by the id it is pushed with (by CLI: its part's)."""
        sessions = self._sessions                                            # what is seen
        keys = [shown.key for shown in self.listed()]                        # the new order
        group = sessions.groups.of(conversation_of(row))                     # the group it is in, or None
        return {"key": row.key, "place": keys.index(row.key) + 1 if row.key in keys else None, "of": len(keys),
                "pinned": is_pinned(row, sessions.pins()), **({"group": sessions.groups.inside([row]).get(row.key, group.id)} if group else {})}  # as pushed

    async def newest_first(self) -> dict[str, object]:
        """Every session back where its own start puts it, the hidden ones too, the pinned ones as they are; how many
        held a number."""
        records = [record for _source, record in self._sessions.records()]   # every source's
        if not records:                                                      # none: nothing was kept
            raise RuntimeError(NO_RECORD)                                    # said
        held = [record.numbers().places for record in records]               # whose numbers they are
        for record, places in zip(records, held):                            # every record at once
            record.renumber(Move(dict.fromkeys(places), {}))                 # each back at its own start's place
        groups = self._sessions.groups                                       # each where its newest session started
        groups.change(newest(groups.all(), self._starts()))                  # its sessions newest first
        for record in records:                                               # then each on the disk
            await record.save()                                              # due when it held one
        await groups.save()                                                  # when one moved
        self.show()                                                         # by their starts again
        return {"moved": sum(len(places) for places in held)}                # 0: nobody had moved a row

    def _starts(self) -> dict[str, float]:
        """The start of every session that is in a group, hidden ones too, by its conversation."""
        rows = {str(conversation_of(row)): float(first_start(row)) for row in self._sessions.shown_rows()}  # drawn
        for name in (name for group in self._sessions.groups.all() for name in group.members if name not in rows):
            record = self._sessions.record_of(name)                          # its source's
            entry = None if record is None else record.entry(split_key(name)[1])  # what is kept of it
            if entry is not None:                                            # hidden, or not read yet
                rows[name] = float(entry.first_started_at)                   # as it was first placed
        return rows                                                          # one with none stays last

    def show(self) -> None:
        """The rows ordered again and pushed, nothing read, then the filter's."""
        self._sessions.order_again()                                         # as the record says now
        self._search.refresh()                                               # the filter's rows in the new order


def _as(words: str, act: str) -> str:
    """A refusal of `move`, said in the name of the command `act`."""
    return words.replace("move:", f"{act}:", 1) if act != "move" else words  # which command it was
