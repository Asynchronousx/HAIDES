"""At the first start, and only then, the app offers once to bring in the sessions that run outside it: a line on the
start screen, or in the bar once that is open, with how many there are and two answers (`model/first_offer`,
`js/first_offer`).

- **When.** Nothing of the app's was kept before this start (`adapters/first_offer_file`), so somebody who updates is
  never asked. The offer then stands, over restarts too, until it is answered or a session belongs in the list: one
  started here, or one opened from New session.
- **What comes first.** While the default CLI is missing or signed out, is still being checked, or a list could not be
  read, there is no line: the first steps are said there. With no session outside there is none either.
- **What it counts** is what `elsewhere` lists, of every CLI, after every read of any of them. While a start made here is
  under way the line stays as it is: the new session is listed before it is the app's own.
- **«add them»** makes all of them the app's own (`usecases/own.adopt_all`): nothing is selected, attached or started.
"""
from __future__ import annotations

from typing import Callable                                                  # whether the first steps are done

from ade.adapters.first_offer_file import FirstOfferFile                     # where the answer is kept
from ade.adapters.log import Log                                             # a disk that refuses
from ade.model.first_offer import NEW, OPEN, OVER, added, offered            # the line; what was done
from ade.usecases.own import adopt_all, strangers                            # those outside; all of them made own
from ade.usecases.sessions import Sessions                                   # the rows; the records
from ade.usecases.view import ViewHub                                        # the pushed state

GONE = "first-offer: nothing is offered now: nothing was done"               # answered already, or no session outside


class FirstOffer:
    """One per backend; without a file (a backend built with none) nothing is ever offered."""

    def __init__(self, file: FirstOfferFile | None, sessions: Sessions, hub: ViewHub, settled: Callable[[], bool],
                 starting: Callable[[], bool], log: Log):
        """Nothing is offered until `load`. `settled`: whether the default CLI was checked and nothing is wrong with
        it. `starting`: whether a start made here is under way (`Lifecycle.starting`)."""
        self._file, self._sessions, self._hub = file, sessions, hub          # where it is kept; the rows; the pages
        self._settled, self._starting, self._log = settled, starting, log    # the first steps; a start; the log
        self._offer = OVER                                                   # as kept, once it is read
        sessions.on_read(self._read)                                         # after every read of any list

    async def load(self) -> None:
        """At the start, before anything is written in the data folder: whether the offer stands."""
        if self._file is None:                                               # a backend that keeps nothing
            return                                                           # never offered
        try:
            self._offer = await self._file.read()                            # as kept, or a first start
        except OSError as error:                                             # the folder cannot be read
            self._log.event("first_offer.unreadable", error=type(error).__name__)  # said once; never offered
            return                                                           # nor written
        if self._offer == NEW:                                               # the first start
            await self._keep(OPEN)                                           # it stands until it is answered

    async def answer(self, add: bool) -> dict[str, object]:
        """The person's answer: `add` brings all of them into the list; either way it is never offered again. How many
        joined the list, and what to say of it. Refused in words when nothing is offered."""
        if not self._hub.state().get("first_offer"):                         # no line stands
            raise ValueError(GONE)                                           # another page answered, or they all ended
        rows = await adopt_all(self._sessions) if add else ()                # those that are outside now
        await self._end()                                                    # answered
        return {"added": len(rows), "words": added(rows) if rows else ""}    # drawn where the line stood

    async def _read(self, _selected: object) -> None:
        """A list was read: the line as it is now, or its end."""
        if self._offer != OPEN:                                              # answered, or never offered
            return                                                           # nothing to look at
        if any(record.in_use() for _id, record in self._sessions.records()):  # a session belongs in the list
            return await self._end()                                         # the person has begun
        if self._starting():                                                 # its row may be listed, and is no stranger
            return                                                           # the next read says it
        ready = self._settled() and not self._hub.state()["rows_problem"]    # the first steps are done
        self._put(len(strangers(self._sessions)) if ready else 0)            # as many as `elsewhere` lists

    def _put(self, count: int) -> None:
        """Push the line for so many sessions, or that there is none; no key in the state before the first line."""
        line = offered(count)                                                # its words
        if line is not None or "first_offer" in self._hub.state():           # there is one, or there was
            self._hub.put("first_offer", line)                               # nothing is pushed when it is the same

    async def _end(self) -> None:
        """Never again: the line goes, and that is kept."""
        self._put(0)                                                         # from every page
        if self._offer != OVER:                                              # not kept yet
            await self._keep(OVER)                                           # for every later start

    async def _keep(self, offer: str) -> None:
        """What holds from now on, written; a disk that refuses is said in the log, and this run goes on by it."""
        self._offer = offer                                                  # in memory first
        try:
            await self._file.write(offer)                                    # off the loop
        except OSError as error:                                             # full, or read only
            self._log.event("first_offer.unwritten", error=type(error).__name__)  # said
