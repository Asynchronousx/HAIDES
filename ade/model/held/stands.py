"""How long a word of a program has to stand before its row says it. Pure; the clock is the caller's.

Two words are said for an instant and ask nothing of a person then:
- «at rest» between two steps of one turn: one CLI says it in 22 of 69 turns, for less than 0.2 s. A row that followed
  each word would say that the turn is over;
- «needs a sign-in» while a CLI signs in by itself as it starts: in one of 27 starts, for less than two seconds.

Either would call the person for nothing. Every other word is told at once: work, an approval, a question, a failure,
and a rest that comes after anything but work.
"""
from __future__ import annotations

from ade.model.held.rule import SIGN_IN                                      # what the second one waits for
from ade.model.terminal.program_status import BLOCKED, DONE, IDLE, WORKING, Record  # what a program says

REST_S = 0.5                                                                 # of a rest after work: longer than any
                                                                             # pause that was seen, too short to miss
SIGN_IN_S = 3.0                                                              # of a sign-in: a person takes longer
ASKS = (BLOCKED, SIGN_IN)                                                    # the state and the kind of that word


def stands_for(told: Record | None, said: Record | None) -> float:
    """How many seconds a row that says `told` waits before it says `said`; 0: it says it at once. None: the program
    says nothing (any more), which is no work either."""
    if _word(said) == ASKS:                                                  # unless the row says it already
        return SIGN_IN_S if _word(told) != ASKS else 0.0
    rests = said is None or said.state in (IDLE, DONE)
    return REST_S if rests and told is not None and told.state == WORKING else 0.0


def _word(said: Record | None) -> tuple[str, str | None] | None:
    """What a row takes from what a program says."""
    return None if said is None else (said.state, said.kind)
