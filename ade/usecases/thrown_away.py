"""What an act on a session would throw away that nothing brings back: words typed in its terminal and not sent, which
go with its program, and a program at work in its shells, which end when the session leaves the list. Such an act is
refused once, in words, and goes when its person asks for it again within half a minute. Another session's is refused
each time: what would be lost is the person's, and they decide.
"""
from __future__ import annotations

from typing import Awaitable, Callable, Protocol, Sequence                   # an act; who has shells; the sessions

from ade.adapters.clock import Clock                                         # the instants
from ade.model.session import Row                                            # a session
from ade.model.session_name import shown_name                                # as the list calls it
from ade.usecases.unsent import Unsent                                       # words that were not sent

AGAIN_S = 30.0                                                               # a line to read, and the same act again
NAMED = 3                                                                    # named in a line; the rest are counted
WORDS = "{names} {has} words in {its} that were not sent"                    # what goes with the program
SHELLS = "a program still runs in the shell of {names}"                      # what ends with the shells
BOTH = "{words}, and a program still runs in its shell"                      # of one session
KEEP = {(True, False): "send or copy them first",                            # what keeps the words
        (False, True): "end it there first",                                 # the program
        (True, True): "send or copy the words and end the program first"}    # both
THEIRS = "{lost}: that is the person's, who can do this in the window"       # said to another session


class HasShells(Protocol):
    """The shells beside the sessions (`usecases/shell`, `usecases/shell_tab`)."""

    def at_work(self, key: str) -> bool:
        """Whether a program runs in one beside the row `key`."""


class ThrownAway:
    """The question, asked before the act."""

    def __init__(self, unsent: Unsent | None, shells: Sequence[HasShells], clock: Clock):
        """Nothing was asked."""
        self._unsent, self._shells, self._clock = unsent, tuple(shells), clock
        self._said: tuple[object, float] = None, 0.0                         # what was asked last, and when

    async def refuse(self, again: str, rows: Sequence[Row], person: bool, words: bool = True,
                     shells: bool = True) -> None:
        """A `RuntimeError` in words where the act on `rows` loses something and its person was not told so within
        `AGAIN_S`. `again` is what they do then («hide it again»); `person`: a person asks, no other session; `words`,
        `shells`: whether it ends the sessions' programs, and their shells. The look at a line can take seconds: what
        was asked before the refusal was said is no answer to it."""
        asked = self._clock.monotonic()                                      # when the key was pressed
        unsent = [row for row in rows if words and self._unsent is not None and await self._unsent.waits(row)]
        running = [row for row in rows if shells and any(one.at_work(row.key) for one in self._shells)]
        if not unsent and not running:                                       # nothing is lost
            return
        if not person:
            raise RuntimeError(THEIRS.format(lost=_lost(unsent, running)))
        now, this = self._clock.monotonic(), (again, *({row.key for row in lost} for lost in (unsent, running)))
        (said, at), self._said = self._said, (this, now)
        if said != this or asked < at or now - at >= AGAIN_S:                # not told when they asked, or long ago
            keep = KEEP[bool(unsent), bool(running)]
            raise RuntimeError(f"{_lost(unsent, running)}: {keep}, or {again} to let go of it")
        self._said = None, 0.0                                               # their word holds once
        for row in unsent:
            self._unsent.over(row.key)

    def only_safe(self, act: Callable[[Row], Awaitable[object]]) -> Callable[[Row], Awaitable[object]]:
        """`act` on one session, done only where nothing is lost by it and refused each time otherwise: for one that can
        be asked nothing any more, as a session's own window that its person closed."""
        async def done(row: Row) -> object:
            """The act, or its refusal."""
            await self.refuse("", (row,), person=False)
            return await act(row)
        return done


def _lost(unsent: Sequence[Row], running: Sequence[Row]) -> str:
    """What goes, in one line."""
    several = len(unsent) > 1
    words = WORDS.format(names=_names(unsent), has="have" if several else "has",
                         its="their terminals" if several else "its terminal")
    if not several and [row.key for row in unsent] == [row.key for row in running]:
        return BOTH.format(words=words)
    return ", and ".join([words] * bool(unsent) + [SHELLS.format(names=_names(running))] * bool(running))


def _names(rows: Sequence[Row]) -> str:
    """«A», «A and B», «A, B, C and 2 more»."""
    named, more = [shown_name(row) for row in rows[:NAMED]], len(rows) - NAMED
    last = [f"{more} more"] if more > 0 else named[1:][-1:]                  # what stands after the «and»
    first = named if more > 0 else named[:len(named) - len(last)]
    return " and ".join([", ".join(first), *last])
