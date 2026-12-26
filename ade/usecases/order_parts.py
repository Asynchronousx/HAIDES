"""What every desk of orders works with (`usecases/order_desk`), and what is known of an order that was typed."""
from __future__ import annotations

from dataclasses import dataclass, field                                     # plain holders
from typing import Callable                                                  # the app's own path

from ade.adapters.clock import Clock                                         # the instants
from ade.adapters.log import Log                                             # events, never a text
from ade.model.own_program import NAME, Program                              # how `haides` is run
from ade.model.row import Row                                                # a session
from ade.usecases.hands import Hands                                         # the person's keys
from ade.usecases.sessions import Sessions                                   # the rows
from ade.usecases.sources import Sources                                     # the CLIs
from ade.usecases.stopped import Stopped                                     # what a person stopped
from ade.usecases.typing_rule import Typist                                  # the one place that types


@dataclass
class Parts:
    """What every desk works with."""
    sessions: Sessions
    sources: Sources
    typist: Typist
    clock: Clock
    log: Log
    program: Callable[[], Program]                                           # how `haides` is run
    changed: Callable[[], None]                                              # the pushed state is another
    stopped: Stopped = field(default_factory=Stopped)                        # what no order wakes
    hands: Hands | None = None                                               # the person's last keys; None: not told
    finds: Callable[[Row], bool] = lambda _row: True                         # whether the name `haides` reaches it

    def program_of(self, row: Row | None) -> Program:
        """How `haides` is run in the shell of `row`: by its bare name where that reaches this program, and nothing is
        told of where it lies; else, and for a session that nobody knows, by its whole path."""
        program = self.program()
        return program._replace(path=NAME) if row is not None and self.finds(row) else program

    def unread(self, key: str) -> bool:
        """Whether a session that no read lists may be there all the same: the list could not be read, and the person has
        neither hidden nor deleted it here."""
        return self.sessions.unread(key) and not self.stopped.is_gone(key)


@dataclass
class Sent:
    """An order in its session."""
    mark: object                                                             # where the record ended before it
    at: float                                                                # when it was typed, or could last take none
    seen: tuple = ()                                                         # the row, when its record was last read
    read: float = 0.0                                                        # and when that was
    more: int = 0                                                            # turns after its answer that the lead was told
    rests: float | None = None                                               # since when it is at rest with the turn open
