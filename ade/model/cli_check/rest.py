"""How long the check of a coding CLI watches one terminal: until the program has said what stands, and with a prompt
until its turn is over. Every wait has an end. Pure; the clock is the caller's.
"""
from __future__ import annotations

from ade.model.cli_check.heard import Heard                                  # what it said and drew so far
from ade.model.held.stands import ASKS, SIGN_IN_S                            # a word that often passes by itself
from ade.model.terminal.program_status import IDLE, WORKING                  # what a program says

READY_S = 10.0                                                               # for a first screen and a first word
STANDS_S = 1.0                                                               # a word that stood so long is its last:
                                                                             # some rest an instant between two steps
BEGINS_S = 20.0                                                              # at rest, with a prompt to work on
TURN_S = 180.0                                                               # for the whole of a turn


def over(heard: Heard, state: str, lived: float, stood: float, prompted: bool, says: bool = True) -> bool:
    """Whether there is nothing more to wait for. `state`: what its row says now; `lived`, `stood`: the seconds since it
    was started, and since it said another word. `says`: it is known to say what it does, so a word is waited for."""
    if prompted and state == WORKING:                                        # the turn goes on, however it says so
        return lived >= TURN_S
    if not heard.letters or says and not heard.said:                         # it shows nothing, or says nothing, yet
        return lived >= READY_S
    last = heard.said[-1] if heard.said else None
    if prompted and last and last.state == IDLE and WORKING not in heard.states:  # it has not begun with the prompt
        return stood >= BEGINS_S
    return stood >= (SIGN_IN_S if last and (last.state, last.kind) == ASKS else STANDS_S)
