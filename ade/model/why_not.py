"""Why an act does not apply to a session, and what does instead: a refusal that ends at «no» leaves its reader
standing. Pure. A person reads these words on the message line, a session that called `haides` reads them as its answer.
"""
from __future__ import annotations

from ade.model.row import Row                                                # a session
from ade.model.session_name import shown_name                                # what it is called in the list
from ade.model.source import DELETE, FORK, LOGS, RESTART, STOP, Source       # the acts; whose it is

BRING, OPEN = "bring", "open"                                                # an ability; an act every CLI has
MOVING = "{name} changes its account just now: try again when that is done"
ELSEWHERE = "{name} is open in another terminal: bring it here first, or end it there"
ENDS_THERE = "{name} is open in another terminal: end it there first"        # its CLI has no way to bring one
ASLEEP = {                                                                   # its process ended, its words are kept
    STOP: "{name} is not running, so nothing is left to stop: open it to go on, or hide it",
    RESTART: "{name} is asleep: open it, and it goes on",
    DELETE: "{name} is asleep: open it first, then delete it, or hide it",
    LOGS: "{name} is asleep: open it to read what it says"}
LESS = {                                                                     # its CLI has no such act
    STOP: "which ends a session only in its own terminal: open it, and end it there",
    RESTART: "which has no restart: stop it, then open it again, and the same conversation goes on",
    DELETE: "which deletes no conversation: hide takes it out of the list",
    LOGS: "which keeps no log: open it to read what it says",
    FORK: "which copies no conversation: start a new session instead",
    BRING: "which cannot be brought here: end it there first, then open it here"}


def now(row: Row, act: str, source: Source) -> str:
    """Why `act` does not apply to `row` as it stands (`model.session.actions_for`)."""
    if row.moving:                                                           # nothing is done with it until that ends
        return MOVING.format(name=shown_name(row))
    if row.kind == "interactive" and not row.recorded:                       # read-only here
        return (ELSEWHERE if source.can.offers(BRING) else ENDS_THERE).format(name=shown_name(row))
    return ASLEEP[act].format(name=shown_name(row))


def never(row: Row, what: str, source: Source) -> str:
    """Why `what`, an act or an ability, is nothing that the CLI of `row` has."""
    return f"{shown_name(row)} runs with {source.label}, {LESS.get(what, f'which does not offer {what}')}"
