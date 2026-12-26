"""Which sessions a person has stopped, and which they have hidden or deleted here. No order and no line of HAIDES's own
wakes one that was stopped, whatever its CLI's row says of it (a session whose terminal is kept says «done» after a
stop, as after any turn), until the person goes on there or says that it may. One that fell asleep by itself, or that
the session that leads has stopped, is not among them. Those that a person stopped are kept for the next start.
"""
from __future__ import annotations

from contextlib import contextmanager                                        # a stop, from its press to its end
from typing import Callable, Iterable, Iterator

from ade.model.row import Row                                                # a session

KEPT = 500                                                                   # names for the next start: the oldest go
ENDED = "stopped"                                                            # what a CLI's own list says of one


class Stopped:
    """One per backend."""

    def __init__(self):
        """None yet."""
        self._keys: dict[str, None] = {}                                     # until a person starts it again
        self._free: set[str] = set()                                         # its list says «stopped», and no person did it,
        #                                                                      or they said that it may go on
        self._down: set[str] = set()                                         # stopped by a person, and seen to have ended
        self._going: set[str] = set()                                        # whose stop is under way
        self._gone: set[str] = set()                                         # hidden or deleted in this app
        self._leads: set[str] = set()                                        # what the lead stops or hides just now
        self._keep: Callable[[tuple[str, ...]], None] = lambda _keys: None    # writes them for the next start

    def use_kept(self, keys: Iterable[str], keep: Callable[[tuple[str, ...]], None]) -> None:
        """Those of the last run, and who keeps them from now on."""
        self._keys |= dict.fromkeys(keys)
        self._keep = keep

    @contextmanager
    def by_person(self, key: str) -> Iterator[None]:
        """A person's stop of `key`: marked before it is done, and as it was when it fails."""
        before = key in self._keys
        self._keys[key] = None
        self._down.discard(key)
        self._going.add(key)
        try:
            yield
        except BaseException:                                                # it runs on
            if not before:
                self._keys.pop(key, None)
            raise
        finally:
            self._going.discard(key)
        self._free.discard(key)
        self._kept()

    @contextmanager
    def by_lead(self, key: str) -> Iterator[None]:
        """The session that leads stops or hides `key`: no word of the person's, and none of theirs is lost by it."""
        self._leads.add(key)
        try:
            yield
        finally:
            self._leads.discard(key)
        if key not in self._keys:
            self._free.add(key)

    def wakes(self, key: str) -> None:
        """A person starts it again, sends something in its terminal, lets it lead, or lets it go on."""
        self._free.add(key)
        if key in self._keys:
            self._keys.pop(key, None)
            self._kept()

    def leaves(self, key: str) -> None:
        """It was hidden or deleted: by the person, unless the lead does it. A person who puts one away has stopped it."""
        self._gone.add(key)
        if key not in self._leads:
            self._keys[key] = None
            self._down.add(key)                                              # its stop was before that
            self._free.discard(key)
            self._kept()

    def back(self, key: str) -> None:
        """It is in the list again."""
        self._gone.discard(key)

    def moved(self, key: str, to: str) -> None:
        """The session `key` goes on with another account, where its row is `to`."""
        if key in self._keys:
            self._keys[to] = None
            self._kept()
        if key in self._free:
            self._free.add(to)

    def seen(self, rows: Iterable[Row]) -> None:
        """The rows were read. One that runs may be stopped anew, by whomever; one that a person stopped, that had ended
        and runs again was started by them, with a click: nobody else could."""
        if not self._free and not self._keys:                                # nearly always
            return
        for row in rows:
            if row.pid is None:
                self._down |= {row.key} & self._keys.keys()
            elif row.key not in self._leads and row.key not in self._going:
                self._free.discard(row.key)
                if row.key in self._down:
                    self._down.discard(row.key)
                    self._keys.pop(row.key, None)
                    self._kept()

    def is_gone(self, key: str) -> bool:
        """Whether it was hidden or deleted here, though the list may not say so."""
        return key in self._gone

    def __contains__(self, key: str) -> bool:
        """Whether a person stopped it and has not started it again."""
        return key in self._keys

    def holds(self, row: Row) -> bool:
        """Whether a line typed there would wake what a person stopped, or is stopping now."""
        return row.key in self._going or row.key in self._keys and row.pid is None

    def asks(self, row: Row) -> bool:
        """Whether the person is asked before the lead wakes it: they stopped it, or its CLI's list says that somebody stopped it,
        and neither the lead did nor has the person said that it may go on."""
        return self.holds(row) or row.key in self._keys or row.pid is None and row.state == ENDED and row.key not in self._free

    def _kept(self) -> None:
        """Those that a person stopped, for the next start: the last ones."""
        self._keep(tuple(self._keys)[-KEPT:])
