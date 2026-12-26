"""The start of the session that goes on in the other account (`usecases/carry`): the line of its CLI, run once, and the
session looked for in that account's list until it is there, or until nothing of it is known to have come.

A folder that the other account has not trusted yet is asked about by its CLI itself, in the pane.
"""
from __future__ import annotations

from dataclasses import replace                                              # one more word of a move

from ade.adapters.source_port import SessionSource                           # an account
from ade.model.acted import said                                             # what a line printed
from ade.model.carry import Under                                            # one move
from ade.model.command_line import CommandLine                               # a line
from ade.model.session import Row                                            # a session
from ade.model.source import full_key                                        # a row across the accounts
from ade.usecases.carry_back import CLEAR, NotCome, TakingBack               # a move that does not end
from ade.usecases.carry_same import PARTED, Same                             # one that goes on as itself
from ade.usecases.carry_steps import AGAIN, READS, NotMoved, Steps, run_of, words_of  # the small reads

NOT_LISTED = "{label} did not list it"
NOT_TRUSTED = "{label} asks whether you trust its folder: select the session, then change its account again"
NOT_ANSWERED = "{label} was not told to trust its folder"
TRUST = "change its account again and say yes there"


class _Cut(NotMoved):
    """The line was cut short: what it began may still come."""


class Starting:
    """One line, given once."""

    def __init__(self, steps: Steps, back: TakingBack, same: Same):
        """Nothing is started."""
        self._s, self._a, self._b = steps, steps.a, back                     # the small reads; the parts; the looks
        self._same = same                                                    # what differs where it goes on as itself

    async def started(self, under: Under) -> tuple[Under, Row]:
        """The session of the other account that goes on with it, seen in its list, and the move as it is then."""
        there, key = self._a.sources.of(full_key(under.to, "")), full_key(under.to, "")
        async with self._a.lifecycle.launching(under.place or under.folder, key):  # nobody else starts one there
            await self._a.sessions.poll_once(key)
            line, note = await self._line(under, key)
            under = replace(under, known=self._s.known(key), sent=True, note=note)  # those of now; it may be
            self._s.mark(under)
            await self._s.write(under)
            clear = CLEAR                                                    # how often it is looked for in vain
            try:
                under = await self._sent(under, there, line)
                for _ in range(READS):
                    await self._a.sessions.poll_once(key)
                    new = self._s.new(under)
                    if new is not None and self._s.opens(new):
                        return under, await self._taken_up(under, new)
                    if under.same and (why := await self._same.copy_ended(under)) is not None:
                        raise NotCome(why, None)                             # a copy, ended: nothing of it is there
                    await self._s.sleep()
                raise _Cut(NOT_LISTED.format(label=there.source.label))
            except NotCome:                                                  # judged already
                raise
            except _Cut as error:                                            # its CLI may be at it still
                clear, why = READS, error
            except Exception as error:                                       # said by its CLI, or a list
                why = error
            look = await self._b.looked(under, clear)
            if isinstance(look, Row) and self._s.opens(look):                # it came all the same
                return under, await self._taken_up(under, look)
        raise NotCome(words_of(why), look, getattr(why, "then", AGAIN)) from why

    async def _line(self, under: Under, key: str) -> tuple[CommandLine, str]:
        """What is run, and what is said of it afterwards: as itself, as a copy, or as its CLI does it alone."""
        if under.same:
            return await self._same.line(under)
        if self._same.can(under.key, key):                                   # a copy that keeps what it began with
            return await self._same.copy_line(under), under.note
        return await self._a.lifecycle.carry_line(under, key), ""

    async def _taken_up(self, under: Under, new: Row) -> Row:
        """`new`, once both accounts have the one text; `NotCome` otherwise."""
        if under.same and not await self._same.whole(under):
            raise NotCome(PARTED.format(label=self._a.sources.of(new.key).source.label), new)
        return new

    async def _sent(self, under: Under, there: SessionSource, line: CommandLine) -> Under:
        """The line, given to the other account's CLI; the move with what that said of the session."""
        ran = await run_of(there, line)
        if there.untrusted(ran):
            await self._trusted(under, there, line)
        elif ran.code not in (0, None):                                      # None: no answer in time, it may be there
            raise NotMoved(said(ran))
        elif ran.stdout.strip():                                             # it may say which one it is
            under = replace(under, said=ran.stdout)
            await self._s.write(under)
        return under

    async def _trusted(self, under: Under, there: SessionSource, line: CommandLine) -> None:
        """The same line in the pane, where the CLI asks about the folder and a person answers; only while the session is
        the one that is looked at."""
        label = there.source.label
        if self._a.hub.view.selected != under.key:                           # the pane shows another one
            raise NotMoved(NOT_TRUSTED.format(label=label), "")
        code = await self._a.lifecycle.in_pane(line, there)
        if code != 0:                                                        # a «no», or the pane was left
            raise (NotMoved if code == 1 else _Cut)(NOT_ANSWERED.format(label=label), TRUST)
