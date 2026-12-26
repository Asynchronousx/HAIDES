"""A stop that somebody asked for wins, always, whatever is opening the session just then.

`claude attach` starts a session that does not run. So a pane that began to attach a moment before the stop, and gets to
the session a moment after it, wakes it again: nobody asked for that. Before a stop, every pane that is opening the
session, or opened it a moment ago, lets go of it, and none takes it until the stop is done. And since a program that
was let go of may have asked its CLI for the session already, a session stopped so soon is looked at for a while: one
that comes up again, and that nobody opened since, is stopped again.
"""
from __future__ import annotations

import asyncio                                                               # the look, in the background
from typing import Callable, Iterable, Protocol                              # the panes there are

from ade.adapters.clock import Clock                                         # when a pane opened a session
from ade.adapters.log import Log                                             # one stopped again
from ade.model.command_line import CliError, CliResult                       # how the stop ended
from ade.model.session import Row, to_stop                                   # a session, and whether it goes on
from ade.model.source import STOP                                            # the act
from ade.usecases.sessions import Sessions                                   # the lists
from ade.usecases.sources import Sources                                     # the CLIs

YOUNG_S = 10.0                                                               # a waking takes a few seconds, on a slow day
LOOKS, EVERY_S = 8, 1.0                                                      # how long one stopped so soon is looked at


class Pane(Protocol):
    """What is asked of a pane (`usecases/terminal.Terminal`), and of the terminals nobody sees (`usecases/unseen`)."""

    async def lets_go(self, key: str, all: bool) -> bool:
        """It holds nothing of that session any more; whether it did."""

    async def shows_again(self, row: Row) -> None:
        """What is so now."""


class StopWins:
    """Every stop of a session, and what was opening it."""

    def __init__(self, sources: Sources, sessions: Sessions, clock: Clock, log: Log):
        """Nothing is stopped; no pane yet."""
        self._sources, self._sessions, self._clock, self._log = sources, sessions, clock, log
        self._panes: Callable[[], Iterable[Pane]] = tuple
        self._stopping: set[str] = set()                                     # their keys, until their CLI has answered
        self._asked: dict[str, asyncio.Future] = {}                          # by key: how each one under way ends
        self._opened: dict[str, float] = {}                                  # when a pane last opened each one
        self._looks: dict[str, tuple[str | None, asyncio.Task]] = {}         # by key: its conversation; the look at it

    def use_panes(self, given: Callable[[], Iterable[Pane]]) -> None:
        """Every pane there is, asked at each stop."""
        self._panes = given

    def stopping(self, key: str) -> bool:
        """Whether it is being stopped: no pane opens it."""
        return key in self._stopping

    def opened(self, key: str) -> None:
        """A pane opened it just now."""
        self._opened[key] = self._clock.monotonic()

    def waking(self, row: Row) -> bool:
        """Whether a pane opened it a moment ago and it has no process yet: one may still come."""
        return row.pid is None and self._young(row.key)

    def coming(self, row: Row) -> bool:
        """The same of one that nobody stopped since."""
        return self.waking(row) and row.key not in self._stopping and row.key not in self._looks

    def ended(self, key: str) -> None:
        """Its process was seen to be gone, for good: what opened it before is over."""
        self._opened.pop(key, None)

    def wanted(self, key: str, conversation: str | None = None) -> None:
        """Somebody opens or starts it, or that conversation wherever it is: an earlier stop is over."""
        for one, (talk, look) in list(self._looks.items()):
            if one == key or (talk is not None and talk == conversation):
                look.cancel()
                del self._looks[one]

    async def stop(self, row: Row) -> CliResult:
        """Its source's `STOP`, once no pane is opening it; the list read afterwards, and every pane that let go says
        what is so now. A second one meanwhile (two presses) is the same stop: its CLI is asked once."""
        if (under_way := self._asked.get(row.key)) is not None:
            return await asyncio.shield(under_way)
        ended = self._asked[row.key] = asyncio.get_running_loop().create_future()
        try:
            result = await self._stopped(row)
        except BaseException as error:                                       # it could not run: the second one hears it
            ended.set_exception(error if isinstance(error, Exception) else RuntimeError("the stop was cut short"))
            ended.exception()                                                # nobody may be waiting for it
            raise
        finally:
            del self._asked[row.key]
        ended.set_result(result)
        return result

    async def _stopped(self, row: Row) -> CliResult:
        """The steps of one stop."""
        self.wanted(row.key)                                                 # an earlier look ends with this one
        self._stopping.add(row.key)                                          # from here on none begins to open it
        young, held = self._young(row.key), []
        try:
            held = [pane for pane in self._panes() if await pane.lets_go(row.key, young)]
            result = await self._sources.act(STOP, row)                      # in the session's own folder
            self._log.event("stop", session=row.key, code=result.code)       # what ran and how it ended
            self._stopping.discard(row.key)
            await self._sessions.poll_once(row.key)                          # the window shows what it did
        finally:
            self._stopping.discard(row.key)                                  # one that could not run at all, too
            now = self._listed(row.key)
            for pane in held if now is not None else ():
                await pane.shows_again(now)
        if result.code == 0 and (young or held):
            look = asyncio.get_running_loop().create_task(self._stays(row))
            self._looks[row.key] = row.session_id, look
        return result

    async def _stays(self, row: Row) -> None:
        """It is looked at for a while: one that came up again is stopped again."""
        gone = False                                                         # seen without its process
        for _ in range(LOOKS):
            await self._sleep()
            try:
                await self._sessions.poll_once(row.key)
                now = self._listed(row.key)
            except LookupError:                                              # its account left the app
                break
            if now is None or not to_stop(now):
                gone = True
            elif now.pid is not None and (gone or now.pid != row.pid):       # another process than the one stopped
                try:
                    result = await self._sources.act(STOP, now)
                except (CliError, LookupError, OSError, ValueError) as error:  # nobody waits for it: looked at again
                    self._log.event("stop.again", session=row.key, error=type(error).__name__)
                else:
                    self._log.event("stop.again", session=row.key, code=result.code)
        self._looks.pop(row.key, None)

    def _young(self, key: str) -> bool:
        """Whether a pane opened it so shortly ago that its waking may still be under way."""
        return self._clock.monotonic() - self._opened.get(key, float("-inf")) < YOUNG_S

    def _listed(self, key: str) -> Row | None:
        """As its CLI lists it now."""
        return next((row for row in self._sessions.rows_of(key) if row.key == key), None)

    async def _sleep(self) -> None:
        """A moment on the app's clock."""
        done = asyncio.get_running_loop().create_future()
        self._clock.call_later(EVERY_S, lambda: done.done() or done.set_result(None))
        await done
