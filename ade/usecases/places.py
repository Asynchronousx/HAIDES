"""The accounts that were taken out of the app and where a conversation may run still: nothing of an account is stopped
or deleted when it leaves (`usecases/accounts`), so a session that went on there runs on, and the same conversation,
opened here from the History, would have a second program. Each is kept, by its CLI, its name and its folder, in a file
as that of the accounts (`places.json`), and asked only about a conversation that has a text there
(`usecases/one_alive`). Nothing of it is shown. One that is added again is an account like any other, and one whose
folder is gone is forgotten.
"""
from __future__ import annotations

import asyncio                                                               # a write that nobody waits for
from dataclasses import replace                                              # its name, as it was

from ade.adapters.clock import Clock                                         # the stamp of a file set aside
from ade.adapters.log import Log                                             # a disk that refuses
from ade.adapters.source_port import AccountMaker, SessionSource, same_of    # an account, and who makes one
from ade.adapters.sources_store import SourcesStore                          # the file
from ade.model.record import stamp                                           # a file set aside
from ade.model.source import renamed                                         # as its person called it
from ade.model.source_list import AddedSource                                # what is kept of it
from ade.usecases.sources import Sources                                     # those that are in the app

PLACES_FILE = "places.json"                                                  # beside `sources.json`


class Places:
    """Those accounts."""

    def __init__(self, sources: Sources, store: SourcesStore | None, maker: AccountMaker | None, clock: Clock,
                 log: Log):
        """None is known before `load`; `store` or `maker` None: only those that leave from now on."""
        self._sources, self._store, self._maker, self._clock, self._log = sources, store, maker, clock, log
        self._out: dict[str, SessionSource] = {}                             # by the folder of each
        self._tasks: set[asyncio.Task] = set()                               # held until each is done
        sources.on_removed(self._left)                                       # from now on

    async def load(self) -> None:
        """At the start, once the accounts of the app are there: those that an earlier run was told to forget."""
        if self._store is None or self._maker is None:                       # nothing is kept
            return
        try:
            kept = (await self._store.read(stamp(self._clock.now()))).sources
        except OSError as error:                                             # damaged, and not even set aside
            return self._log.event("places.unreadable", error=str(error))
        for one in kept:
            if one.cli == self._maker.cli and one.home is not None and await self._store.there(one.home):  # there still
                source = self._maker.source(one, self._sources.default)      # nothing of it is run
                source.source = renamed(replace(source.source, number=one.number), one.label)
                self._out.setdefault(one.home, source)                       # one that left just now is newer

    def of(self, cli: str) -> tuple[SessionSource, ...]:
        """Those of that CLI which are in the app under no other name."""
        there = {one.source.home for one in self._sources.all()}             # added again
        return tuple(one for home, one in self._out.items() if one.source.cli == cli and home not in there)

    def _left(self, source: SessionSource) -> None:
        """One was taken out of the app."""
        if same_of(source) is None or source.source.home is None:            # nothing of another one goes on there
            return
        self._out[source.source.home] = source                               # as it was
        if self._store is not None:
            task = asyncio.get_running_loop().create_task(self._write())     # nobody waits for the disk
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def _write(self) -> None:
        """The file, whole; a disk that refuses is said: this run knows them all the same."""
        kept = [AddedSource(one.id, one.cli, one.account, one.home, number=one.number)
                for one in (each.source for each in self._out.values())]
        try:
            await self._store.write(kept)
        except (OSError, ValueError) as error:
            self._log.event("places.unwritten", error=str(error))
