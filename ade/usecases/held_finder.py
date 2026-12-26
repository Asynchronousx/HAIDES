"""Which session a terminal shows, for a CLI that never tells its terminal an id, or does not always: found by the title
the terminal tells (`model/held/ids.listed`) among the sessions the CLI has written down, in a list it prints or in a
file of its own.

What is written there and what the terminal shows come one after the other, from a CLI that knows nothing of this. So
an answer counts only when two looks some time apart give the same one, and the first look waits for no one: a session
is known a few seconds after its title is. Until then, and where nobody can say, its terminal is not closed by the app.

A file of the CLI's own may name a session only some time after its terminal does: Codex (0.179.0) does once a model has
found a name for it, in two seconds or in as long as a slow one takes. Its title is looked for again with each word of
the program, then; and while two terminals tell one title and neither is known, a session of that title may be either's,
also once one of the two has closed.

A person can go on to another session in the same terminal: a new one, an older one, a copy, or back. The title goes
then, if only for an instant, and nothing that was known of the terminal's session holds for the next.
"""
from __future__ import annotations

import asyncio                                                               # each search on its own
from dataclasses import dataclass                                            # what is known of a terminal
from typing import Awaitable, Callable, Mapping                              # what is asked; who is told

from ade.adapters.clock import Clock                                         # the time between two looks
from ade.model.held.ids import NotListed, listed                             # what they say

WAITS_S = (0.0, 2.0, 2.0, 4.0, 8.0)                                          # before each look, until the title is
                                                                             # there: a list may lag behind
AGAIN_S, AGAIN = 2.0, 4                                                      # then a look after each so long, and so
                                                                             # many at most, until two of them agree
AT_ONCE_S = 0.2                                                              # between two titles of a program that goes
                                                                             # to another session by itself


@dataclass(eq=False)
class _Shown:
    """One terminal, and the session it tells the title of."""
    before: frozenset[str] | None = None                                     # what was listed before it opened, or at
                                                                             # its last answer; None: not known
    new: bool = False                                                        # a session has just been started there
    title: str = ""                                                          # what it told last
    known: bool = True                                                       # which session that is
    missing: bool = False                                                    # it is not: that title was nowhere
    shared: bool = False                                                     # one that is gone told that title as well
    left: int = 0                                                            # how often a title has gone there
    other: bool = False                                                      # one has, and nobody knows what is shown
    at: float = 0.0                                                          # when it went
    since: frozenset[str] | None = None                                      # what was written down then
    search: asyncio.Task[None] | None = None                                 # the look for it, under way or over


class HeldFinder:
    """The searches of one source."""

    def __init__(self, look: Callable[[], Awaitable[Mapping[str, str] | None]], whole: bool, clock: Clock,
                 found: Callable[[str, str | None], None]):
        """`look` gives the sessions that are written down, each id with its title, None when that fails; `whole`: they
        are all there. Else only the latest are, each once it has a name, and they are looked at only while an id is
        wanted. `found` is told a row's key and its id, None when nobody can say."""
        self._look, self._whole, self._clock, self._found = look, whole, clock, found  # what is looked at; who hears
        self._shown: dict[str, _Shown] = {}                                  # the terminals, each by its row's key

    async def before(self, key: str, new: bool, own: str | None = None) -> None:
        """Before a terminal opens, by the id `own` or by none: what is listed now is not the session that is about to
        start there (`new`)."""
        titles = await self._look() if self._whole or own is None else None  # by its id: none is wanted yet
        there = None if titles is None else frozenset(titles)                # with no list, nothing can be ruled out
        self.forget(key)                                                     # the terminal before this one
        self._shown[key] = _Shown(there, new)

    def hear(self, key: str, title: str, own: str | None, left: int = 0, begun: bool = False) -> bool:
        """A terminal tells this title now, or none; `own` is the id its row goes by. Looked up when it is another one,
        or was nowhere. The first title of a terminal that was opened by an id is that session's: it may be too old for
        the latest ones, and another session may have the same words. `left` is how often a title has gone there: what
        it shows since may be another session, of the same title too, and one that a person has `begun` there is none
        of those from before. Whether the row's id still stands, for all anybody knows."""
        shown = self._shown.setdefault(key, _Shown())
        if left != shown.left:                                               # the last one has gone
            shown = self._another(key, shown, left)
        if title and (title != shown.title or shown.missing):                # it says it again with every state
            self._look_for(key, shown, title, own, begun)
        return not (shown.other and begun)

    def rest(self, key: str) -> None:
        """Nothing is looked for in this row's name any more: its program has said which it is, or has another title."""
        shown = self._shown.get(key)
        if shown is not None:
            shown.known, shown.missing = True, False
            if shown.search is not None:
                shown.search.cancel()                                        # harmless when it is over

    def forget(self, key: str) -> None:
        """The terminal is gone."""
        self._leaves(self._shown.get(key, _Shown()))
        self.rest(key)
        self._shown.pop(key, None)

    def close(self) -> None:
        """Nothing is looked for any more."""
        for key in self._shown:
            self.rest(key)

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _look_for(self, key: str, shown: _Shown, title: str, own: str | None, begun: bool) -> None:
        """Look for the session of this title from now on."""
        self.rest(key)                                                       # what was looked for is over
        first = not shown.title                                              # since it opened, or the last one went
        at_once = not begun and self._clock.monotonic() - shown.at < AT_ONCE_S  # an older one is picked, or a copy made
        if title != shown.title and shown.other and not at_once and not self._whole:  # a whole list has it soon enough
            shown.new, shown.before = first and begun, shown.since           # by a later name it is written down first
        its_own = first and own is not None and not shown.other              # opened by it
        shown.title, shown.shared = title, shown.shared and title == shown.title
        if self._whole or not its_own:
            shown.known = its_own
            looks = self._search(key, shown, None if shown.other else own)   # another may have the row's own title
            shown.search = asyncio.get_running_loop().create_task(looks)

    def _another(self, key: str, gone: _Shown, left: int) -> _Shown:
        """A title has gone. What the terminal shows from now on may be another session, and its row's id is no sign of
        which: a copy of its own has the same title (Codex's `/fork`), and so may a new one have."""
        self._leaves(gone)
        self.rest(key)
        shown = self._shown[key] = _Shown(gone.before, left=left, other=True, at=self._clock.monotonic())
        if not self._whole:
            shown.search = asyncio.get_running_loop().create_task(self._there(shown))
        return shown

    async def _there(self, shown: _Shown) -> None:
        """What is written down before a person has typed the first words of a new one; a copy just made is in it."""
        titles = await self._look()
        shown.since = None if titles is None else frozenset(titles)

    def _leaves(self, shown: _Shown) -> None:
        """A terminal does not show its session any more. When nobody knew which that was, a line of its title may be
        that one's: no other terminal that tells the same title now is known by it any more."""
        for one in () if shown.known else self._shown.values():
            one.shared |= one.title == shown.title

    async def _search(self, key: str, shown: _Shown, own: str | None) -> None:
        """Look until the title is there and two looks in a row agree, then tell. One that is in no list leaves the row
        its id: a list may cut a title short, and then says nothing about it. One that is not among the latest sessions
        is an older one's, and nobody can say whose; or it is not written down yet, and then what was there before the
        terminal opened still tells it from the others."""
        for n, wait in enumerate(WAITS_S, 1):
            await self._pass(wait)
            shown.missing = n == len(WAITS_S) and (own is None or not self._whole)  # after the last look a word starts
            titles = await self._look() or {}                                # it again: none comes too early for both
            if now := self._says(shown, titles, own):                        # it is there
                break
        for left in reversed(range(AGAIN if now else 0)):
            shown.missing = False
            await self._pass(AGAIN_S)
            last, titles = now, await self._look() or {}                     # none: as if it were not there
            now = self._says(shown, titles, own)
            if now == last:                                                  # twice the same
                break
            now = now if left else (None,)                                   # it changes all the time
        if now:
            shown.before, shown.new = frozenset(titles) or shown.before, False  # it can go to an older one from now on
            shown.other = False                                              # and its row goes by this answer
        id = now[0] if now else own if self._whole or not titles else None
        shown.known, shown.missing = id is not None, not now and id is None
        self._found(key, id)

    def _says(self, shown: _Shown, titles: Mapping[str, str], own: str | None) -> tuple[str | None, ...]:
        """What one look says: an id, None for nobody can say, or nothing at all while the title is not there."""
        try:
            found = listed(titles, shown.title, own, shown.before or (), shown.new)
        except NotListed:                                                    # not yet, perhaps
            return ()
        if found is not None and found == own:                               # that session has this title now
            return (own,)
        others = (one for one in self._shown.values() if one is not shown and not one.known)
        if not self._whole and (shown.shared or any(one.title == shown.title for one in others)):
            return ()                                                        # it may be the other one's, and this one's
                                                                             # not be written down yet
        return (None if shown.before is None and shown.new else found,)      # it could be one from before

    async def _pass(self, seconds: float) -> None:
        """Let some time pass."""
        if seconds:                                                          # the first look waits for nothing
            passed = asyncio.Event()
            self._clock.call_later(seconds, passed.set)                      # by the app's clock
            await passed.wait()
