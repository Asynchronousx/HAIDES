"""Desktop notifications' events: the one use case of `model/notify`.

`Sessions` hands it every read of the list, ordered, with whether the read was whole. A whole read is compared with
the last whole one of the same source (`model.notify.changes`), under the setting `notify` as it is at that poll, and
becomes the last one whatever the setting (so that switching it back gives nothing old); a read that failed or was
misshapen is not compared and is not kept. A source's first whole read is compared with what is known of the time
before the start, the rows that worked when the app was closed (`use_before`): a turn that ended, failed or came to a
question since is told, and nothing else. In a served start the events wait for the first page (`wait_for_page`,
`page_joined`): a page takes those that are there when it loads for shown ones. Each event takes a number
that begins with the instant of this use case's first call (the
clock's, read then: `launcher.build` reads nothing), so that none is reused across restarts of the app. The last
`model.settings.EVENTS_KEPT` events are the state's part `events`, put only when one is new.
"""
from __future__ import annotations

from typing import Callable, Iterable, Sequence                                                # the rows of a read

from ade.adapters.clock import Clock                                         # the instant of the first call
from ade.model.notify import as_working, changes, event, number, words_of    # the rule, pure
from ade.model.session import Row, Words                                     # a session; its words
from ade.model.settings import EVENTS_KEPT                                   # the bound
from ade.model.source import source_of                                       # whose row a key names
from ade.model.state import EventState                                       # the event's shape
from ade.usecases.view import ViewHub                                        # the setting as pushed; the part

JOINED_S = 1.0                                                               # a page that joined has drawn its first
#                                                                              state by then


class Notices:
    """Each source's last whole read's words, the events made and their count."""

    def __init__(self, hub: ViewHub, clock: Clock):
        """Nothing read, nothing kept: the first call reads the clock."""
        self._hub, self._clock = hub, clock                                  # the pushed tree; the instant
        self._last: dict[str, dict[str, Words]] = {}                         # source id → its last whole read's, by key
        self._first_ms: int | None = None                                    # the first call's instant, milliseconds
        self._count = 0                                                      # events made since then
        self._events: tuple[EventState, ...] = ()                            # the last ones, oldest first
        self._before: Callable[[], Iterable[str]] = tuple                    # who worked when the app was closed
        self._held = False                                                   # they wait for a page

    def use_before(self, worked: Callable[[], Iterable[str]]) -> None:
        """The keys of the rows that worked when the app was closed (`ReadyMarks.worked`), asked at first reads."""
        self._before = worked

    def wait_for_page(self) -> None:
        """Hold the events back from here on, until `page_joined`."""
        self._held = True

    def page_joined(self) -> None:
        """The first page opens its state socket: it gets the events that wait as new ones, a moment later."""
        self._clock.call_later(JOINED_S, self._let_go)

    def _let_go(self) -> None:
        """The events that waited are pushed, and each later one at once."""
        self._held = False
        if self._events:                                                     # none: nothing to push
            self._hub.put("events", list(self._events))

    def poll(self, rows: Sequence[Row], whole: bool, source: str) -> None:
        """One read of the list of `source` (`Sessions._publish`): compared with that source's last one and kept when
        `whole`, else passed over; the events it gives are numbered and put in `events`, the oldest dropped past
        `EVENTS_KEPT`."""
        if self._first_ms is None:                                           # the first call
            self._first_ms = int(self._clock.now() * 1000)                   # begins every number
        if not whole:                                                        # failed or misshapen: a row may be missing
            return                                                           # neither compared nor kept
        before = self._last.get(source)                                      # its last whole read
        if before is None:                                                   # the first one: as the app was closed
            before = as_working(self._before())
            rows_now = [row for row in rows if row.key in before]            # of no other is anything known
        else:
            rows_now = rows
        found = changes(before, rows_now, self._setting())                   # the events, under the setting now
        self._last[source] = words_of(rows, before)                          # the last whole read, whatever the setting
        if not found:                                                        # nothing new
            return                                                           # nothing to push
        made = []                                                            # this read's events, in the rows' order
        for kind, row in found:                                              # each one numbered
            self._count += 1                                                 # never reused
            made.append(event(number(self._first_ms, self._count), kind, row))  # its shape
        self._events = (self._events + tuple(made))[-EVENTS_KEPT:]           # the last ones
        if not self._held:                                                   # else with the first page
            self._hub.put("events", list(self._events))                      # to every page

    def known(self, rows: Sequence[Row]) -> None:
        """Rows the person brought into the list (`adopt`): their words now are taken as the
        last whole read's, so that the state each has at that moment raises no event; what changes later does. Nothing
        before its source's first whole read (it gives no event anyway)."""
        for row in rows:                                                     # each of its own source
            if source_of(row.key) in self._last:                             # a whole read of it was kept
                self._last[source_of(row.key)].update(words_of([row]))       # as if listed then

    def _setting(self) -> str:
        """The setting `notify` as it is now: as `usecases.settings` pushed it (the defaults' `all` before)."""
        return str(self._hub.state()["settings"]["values"]["notify"])       # validated by `model.settings`
