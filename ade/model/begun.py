"""Where a session was begun, as the record keeps it (`model.record.Record.outside`): in HAIDES, as nearly all, or
outside it, when it was opened into the list later (`usecases/own.adopt`). The shell of such a session has the `PATH` of
the terminal that it was begun from, where the name `haides` may reach nothing: it is told the whole path
(`adapters/own_command.finds`). It goes by its conversation's id, and by its row's key until it has one, as in
`model/own_tree`. In doubt it stays one of those: the whole path works everywhere. Pure; a record is given, never made.
"""
from __future__ import annotations

from dataclasses import replace                                              # a record changed


def begun_here(record, session_id: str):
    """The record once HAIDES itself has started that conversation anew: brought here, woken, or moved to another
    account. What it starts has its own `PATH`."""
    return replace(record, outside=record.outside - {session_id})


def begun_outside(record, session_id: str):
    """The record once another program was seen to run that conversation: its shell has that one's `PATH`."""
    return replace(record, outside=record.outside | {session_id})
