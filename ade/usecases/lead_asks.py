"""What the person is asked while one session leads the others: once before it goes on with a session of another account,
once before one that works without asking for permission, and before it wakes one that they stopped by hand. How many
orders it gives is no question.

One for each leading, gone with it. The questions come from the orders that wait (`usecases/order_desk`) and from the
commands that were refused for one: those are named to the lead, to be run again, once the person has said yes.
"""
from __future__ import annotations

from typing import Callable                                                  # a session as last read

from ade.model.lead_need import ACCOUNT, FOR_ALL, NO_PROMPTS, STOPPED, WORDS, Need  # the kinds
from ade.model.row import Row                                                # a session
from ade.model.source import source_of                                       # its account
from ade.usecases.stopped import Stopped                                     # what a person stopped

LATER = " HAIDES writes here when they said yes: end your turn, then run it again"


def same(one: Need, need: Need) -> bool:
    """Whether one answer to `need` answers `one` as well."""
    return one == need or one.kind == need.kind and need.kind in FOR_ALL


class Asks:
    """The questions of one leading."""

    def __init__(self, stopped: Stopped, row: Callable[[str], Row | None]):
        """Nothing is asked, and nothing allowed. `row`: a session of the list, by its key."""
        self._stopped, self._row = stopped, row
        self.need: Need | None = None                                        # what is asked now: one at a time
        self.go_on: list[str] = []                                           # what the lead may run again
        self.said_no: list[str] = []                                         # what it may not
        self._allowed: set[str] = set()                                      # kinds, for as long as it leads
        self._unasking: set[str] = set()                                     # sessions known to work without asking
        self._refused: dict[Need, list[str]] = {}                            # → the commands that wait for the yes

    def allowed(self, kind: str) -> bool:
        """Whether the person said yes to this kind, for as long as the session leads."""
        return kind in self._allowed

    def of(self, row: Row, lead: str, wakes: bool = True, works: bool = True) -> Need | None:
        """What the person is asked before the session `lead` goes on with `row`; `wakes`: what it does there starts a
        session that does not run; `works`: it gives it work."""
        if source_of(row.key) != source_of(lead) and ACCOUNT not in self._allowed:
            return Need(ACCOUNT, row.key)
        if wakes and self._stopped.asks(row):
            return Need(STOPPED, row.key)
        return Need(NO_PROMPTS, row.key) if works and row.key in self._unasking and self.unasked(row.key) else None

    def works_unasked(self, key: str) -> bool:
        """Whether the session `key` is known to work without asking for permission."""
        return key in self._unasking

    def knows_unasked(self, key: str) -> None:
        """Its record says that it does."""
        self._unasking.add(key)

    def unasked(self, key: str) -> bool:
        """Whether an order for `key`, which works without asking for permission, waits for the person's yes."""
        self._unasking.add(key)
        return NO_PROMPTS not in self._allowed

    def ask(self, need: Need) -> str:
        """Ask it, unless another question is open; why the order waits."""
        self.need = self.need or need
        return WORDS[need.kind]

    def refuse(self, need: Need, command: str) -> str:
        """The same for a command of the lead's, which runs it again after the yes: the words of its refusal."""
        waiting = self._refused.setdefault(need, [])
        if command not in waiting:
            waiting.append(command)
        return self.ask(need) + LATER

    def again(self) -> None:
        """A new look: the first question that a refused command waits for, else none until an order asks. One about a
        session that the person woke themselves, or that is gone, is over."""
        for need in [one for one in self._refused if one.kind == STOPPED]:
            row = self._row(need.session)
            if row is None or not self._stopped.asks(row):
                commands = self._refused.pop(need)
                self.go_on += [] if row is None else commands
        self.need = next(iter(self._refused), None)

    @property
    def owed(self) -> bool:
        """Whether the lead has something to hear, or a command of its own waits for the person."""
        return bool(self.go_on or self.said_no or self._refused)

    def yes(self, need: Need) -> None:
        """The person allows what they were shown. `ValueError` when another question is open by then, or none."""
        if self.need != need:
            raise ValueError("that is not asked any more")
        if need.kind in FOR_ALL:
            self._allowed.add(need.kind)
        else:
            self._stopped.wakes(need.session)                                # their word: it may go on
        for one in [one for one in self._refused if same(one, need)]:
            self.go_on += self._refused.pop(one)
        self.need = None

    def no(self, need: Need) -> None:
        """The person does not allow it: the commands that waited for it are dropped. The next order or command asks anew.
        `ValueError` as for a yes."""
        if self.need != need:
            raise ValueError("that is not asked any more")
        for one in [one for one in self._refused if same(one, need)]:
            self.said_no += self._refused.pop(one)
        self.need = None

    def moved(self, key: str, to: str) -> None:
        """The session `key` has another key: it goes on with another account."""
        if key in self._unasking:
            self._unasking.add(to)
        self._refused = {one._replace(session=to) if one.session == key else one: commands
                         for one, commands in self._refused.items()}
        self.need = self.need._replace(session=to) if self.need and self.need.session == key else self.need
