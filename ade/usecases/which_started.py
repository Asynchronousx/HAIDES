"""Which of several sessions that began in one folder at one moment was given a certain first prompt: another program, or
the person, may start one there while HAIDES does. Their CLI's own record tells, a moment after the start.
"""
from __future__ import annotations

import asyncio                                                               # a moment between two looks
from typing import Sequence

from ade.adapters.source_port import BEGINNING                               # a whole record is new
from ade.model.row import Row                                                # a session
from ade.model.source import own_row                                         # as its source knows it
from ade.usecases.sessions import Sessions                                   # the rows
from ade.usecases.sources import Sources                                     # the records

LOOKS, WAIT_S = 6, 0.5                                                       # three seconds in all: a record is written at once


async def which_started(keys: Sequence[str], text: str, sessions: Sessions, sources: Sources) -> str | None:
    """The one of `keys` whose record has `text` as a prompt; None: none has it yet, or more than one."""
    for look in range(LOOKS):
        if look:
            await asyncio.sleep(WAIT_S)
        found = [row.key for row in sessions.shown_rows() if row.key in keys and await _has(row, text, sources)]
        if found:
            return found[0] if len(found) == 1 else None
    return None


async def _has(row: Row, text: str, sources: Sources) -> bool:
    """Whether the record of `row` holds that prompt."""
    turns = sources.of(row.key).turns
    record = None if turns is None else await turns.read(own_row(row), BEGINNING)
    return record is not None and record.given(text) is not None
