"""What the terminal's place says while a session goes on with another account (`usecases/carry`): one card from the
press until the terminal there has drawn, with the spinner of «Attaching…» and, from the third second on, how long it has
been (the page counts them from `since`). It stands where the session is shown, in the main window or in a window of its
own. It lies over the terminal as long as that is open here, and gives it back when nothing was done.
"""
from __future__ import annotations

from typing import Callable                                                  # which pane shows a session

from ade.adapters.clock import Clock                                         # when it was asked for
from ade.model.pane import going_on                                          # the card
from ade.model.source import Source, own_name                                # an account, as its person calls it
from ade.model.state import CardState                                        # what is pushed
from ade.usecases.sources import Sources                                     # the accounts
from ade.usecases.terminal import Terminal                                   # a pane


def called(one: Source) -> str:
    """`Claude Code · mine`, as the lists of the window have it; the CLI alone, or with its number, where nobody named
    the account."""
    cli, name = one.cli_label or one.label, own_name(one)
    return f"{cli} · {name}" if name else f"{cli} {one.number}" if one.number > 1 else cli


def named(one: Source) -> str:
    """`mine`, where its CLI is known already; as `called` where nobody named the account."""
    return own_name(one) or called(one)


class GoingCard:
    """The card of the one move under way."""

    def __init__(self, sources: Sources, pane: Callable[[str], Terminal], clock: Clock):
        """Nothing is said. `pane`: the one that shows the row of a key now."""
        self._sources, self._pane, self._clock = sources, pane, clock
        # the row it is about; then its next one too
        self._keys: tuple[str, ...] = ()
        self._since, self._card = 0, None                                    # when it was asked for; as it is drawn

    def of(self, key: str) -> CardState | None:
        """What the place of the row `key` says instead of its own words; None: it does not move."""
        return self._card if key in self._keys else None

    def begins(self, key: str, to: str) -> None:
        """The row `key` is to go on with the account `to`."""
        self._keys, self._since = (key,), int(self._clock.now() * 1000)
        self._says(to)

    def back(self, key: str) -> None:
        """It does not: the row `key` is taken back."""
        if self._keys:                                                       # a move that nobody looks at says nothing
            self._says(key, back=True)

    def came(self, key: str) -> None:
        """The row `key` takes the place of the first one: its terminal opens under the same card."""
        self._keys += (key,)

    def over(self) -> bool:
        """Nothing is said any more: what the card lay over is there again. The one over a terminal that opens goes by
        itself, once that has drawn. True: it stands there with no terminal under it, and the pane is to say what is."""
        keys, card = self._keys, self._card
        self._keys, self._card = (), None
        return any([one.uncover(card) for one in dict.fromkeys(map(self._pane, keys))])  # all of them

    def _says(self, whose: str, back: bool = False) -> None:
        """The card, over the terminal that shows the row; `whose`: the account of its words, by a key of it."""
        self._card = going_on(called(self._sources.of(whose).source), self._since, back)
        for key in self._keys:
            self._pane(key).cover(self._keys, self._card)
