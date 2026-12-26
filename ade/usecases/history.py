"""The history: the sessions hidden or ended, of every source, the last hidden first.

Each source keeps a record of its own (`Sessions.records`). Here their hidden entries stand together
(`model.merge.past`), each under its conversation's name across the sources (`model.source.full_key`): the name that
`restore`, `forget` and `resume` are given back, and by which each goes to the record that holds it.
"""
from __future__ import annotations

from ade.model.history_state import HiddenState, hidden_state                # the history's rows, as drawn
from ade.model.merge import past                                             # every source's, as one
from ade.model.record import HISTORY_SHOWN, Entry                            # the history's bound; an entry
from ade.model.source import full_key, split_key                             # whose; its own name there
from ade.usecases.sessions import Sessions                                   # the records


def hidden(sessions: Sessions) -> tuple[Entry, ...]:
    """Every hidden entry of every source: what the history, the filter and `forget-all` go over. A conversation that
    went on with another account stands here once, where it is now, and not at all while the list has it."""
    every = past((source, record.hidden()) for source, record in sessions.records())  # the last hidden first
    return tuple(entry for entry in every if lives(sessions, entry.session_id) == entry.session_id)


def lives(sessions: Sessions, session_id: str) -> str:
    """The name of the conversation `session_id` where it is now: it may have gone on with another account, and from
    there with a third; the last one that still has it. Where an account in between was taken out of the app nothing says
    where it went from there: an account that has it as its own is the one."""
    seen = {session_id}
    while True:
        native = split_key(session_id)[1]
        entry = _entry(sessions, session_id)
        to = None if entry is None or entry.went is None else full_key(entry.went, native)
        if to is not None and _entry(sessions, to) is None:                  # that account is not in the app any more
            to = next((full_key(source, native) for source, record in sessions.records()
                       if (one := record.entry(native)) is not None and one.went is None), None)
        if to is None or to in seen:                                         # it is here
            return session_id
        seen.add(to)
        session_id = to


def names(sessions: Sessions, session_id: str) -> tuple[str, ...]:
    """Every name of the conversation that is now at `session_id`: there, and in the accounts it came by."""
    native = split_key(session_id)[1]
    every = (full_key(source, native) for source, record in sessions.records() if record.entry(native) is not None)
    return tuple(name for name in every if lives(sessions, name) == session_id)


def _entry(sessions: Sessions, session_id: str) -> Entry | None:
    """The entry of a conversation, by its name across the sources."""
    try:
        record = sessions.record_of(session_id)
    except LookupError:                                                      # its account was forgotten
        return None
    return None if record is None else record.entry(split_key(session_id)[1])


async def history(sessions: Sessions, now: float) -> list[HiddenState]:
    """The history as the panel draws it: the `HISTORY_SHOWN` last hidden, each with how long before `now` (the wall
    clock) it was hidden and its first prompt's opening words, read by its own record. Nothing of it is kept."""
    shown = []                                                               # in the history's order
    for entry in hidden(sessions)[:HISTORY_SHOWN]:                           # the last fifty
        record = sessions.record_of(entry.session_id)                        # its source's
        if record is not None:                                               # None: its account was forgotten meanwhile
            words = await record.first_prompt(split_key(entry.session_id)[1])  # by its name there
            shown.append(hidden_state(entry, now, words))                    # drawn as it is
    return shown                                                             # as listed
