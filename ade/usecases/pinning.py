"""Pin a session (`pin`): the person's way to keep a session on top of the list («Having a lot of session and having
some of them becoming more important would be useful to have a feature that take them on top»).

The rules are `model/pin`'s (the order, the refusal, the toggle) and `model/record`'s (the pin kept with the entry,
written at once); the record is the row's source's (`Sessions.record_of`), and whether a row is pinned is asked of
every source's (`Sessions.pins`). A pin moves its row at once: the shown rows are ordered again and
pushed with no read of the list (`Sessions.order_again`), and the filter's results follow (`Search.refresh`, which a
read would otherwise run). It moves no selection, opens nothing, raises no notice and no sound.
"""
from __future__ import annotations

from ade.adapters.clock import Clock                                         # the filter's «2h ago»
from ade.model.groups import pruned                                          # a session out of its group
from ade.model.pin import is_pinned, next_pin, refusal                       # the pin's rules
from ade.model.session import Row                                            # a session
from ade.model.source import conversation_of                                 # its name across the sources
from ade.usecases.own import NOT_OWN, NotOwn, listed_name                    # a session outside the app
from ade.usecases.search import Search                                       # the filter's results, again
from ade.usecases.sessions import Sessions                                   # the rows, the record
from ade.usecases.view import ViewHub                                        # the pushed state

NO_RECORD = "pin: this backend keeps no record of sessions: nothing was done"  # built with no `Recorder`
NO_ENTRY = "pin: {key} has no entry in the app's record yet (its conversation was listed a moment ago): nothing was " \
           "pinned; try again"                                               # a conversation not merged yet


class Pinning:
    """No state of its own: the record holds the pins, `Sessions` the rows."""

    def __init__(self, sessions: Sessions, hub: ViewHub, clock: Clock):
        """The rows and the record, the pushed state, the wall clock (the filter's)."""
        self._sessions = sessions                                            # the rows; the record
        self._search = Search(hub, sessions, clock)                          # the filter's results, put again

    async def pin(self, row: Row, pinned: bool | None) -> dict[str, object]:
        """`pin session [pinned]`: `row` (named in what is drawn, an asleep row included) pinned, or unpinned;
        `pinned` left out: the other way. Refused in words for a session not own, a row keyed by its process, a
        conversation with no entry yet. The row's key and whether it is pinned now."""
        record = self._sessions.record_of(row.key)                           # its source's, built by the launcher
        if record is None:                                                   # none: nothing can be pinned
            raise RuntimeError(NO_RECORD)                                    # said
        if not record.owns(row):                                             # not the app's
            raise NotOwn(NOT_OWN.format(name=listed_name(row)))              # refused, nothing done
        words = refusal(row)                                                 # a `pid:` row
        if words is not None:                                                # names no conversation
            raise ValueError(words)                                          # said
        if record.entry(str(row.session_id)) is None:                        # own by its key, not merged yet
            raise ValueError(NO_ENTRY.format(key=row.key))                   # said
        now = next_pin(is_pinned(row, self._sessions.pins()), pinned)        # asked, or the other way
        groups = self._sessions.groups                                       # a pinned session is in none
        if now:                                                              # it leaves its group, and stands on top
            groups.change(pruned(groups.all(), {str(conversation_of(row))}))  # in memory, with its pin
        await record.pin(str(row.session_id), now)                           # kept, written at once
        await groups.save()                                                  # `groups.json`, when it was in one
        self._sessions.order_again()                                         # on top, or back at its place
        self._search.refresh()                                               # the filter's rows in the new order
        return {"key": row.key, "pinned": now}                               # what the list now says
