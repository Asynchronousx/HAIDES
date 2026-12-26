"""What the app's record (`model/record`) keeps of a conversation that moved between two accounts (`usecases/carry`):
where it went on to from here, that it came and waits for its next prompt, and what a copy came with. One that is opened
again here (`usecases/wake`) waits in the same way. Pure; an entry is given, never made here.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # what a copy came with; a row changed

from ade.model.session import Row                                            # what a read gives, and what is drawn


@dataclass(frozen=True)
class Origin:
    """What a session that goes on with a copy of another account's conversation came with."""
    conversation: str                                                        # whose it is, by its full name
    file: str                                                                # where that one is written


def went_on_elsewhere(entry) -> bool:
    """Whether the conversation of `entry` goes on in another account: whatever is listed of it here, it is drawn there
    alone, until it is moved, or followed, back."""
    return entry is not None and entry.hidden_at is not None and entry.went is not None


def waits(row: Row) -> bool:
    """Whether its CLI says no more than that it waits, as of any session it has just started."""
    return row.state == "blocked" and row.waiting_for is None


def still_came(entry, row: Row) -> bool:
    """Whether one that came has had no answer since: one that is known of ends that. A command without one (Claude
    Code's `/compact`) leaves it as it is, though it is listed at work meanwhile; so does a text not read yet."""
    return entry is not None and entry.came and row.answered is not True


def as_left(row: Row, entry) -> Row:
    """`row`, but for one that came with a whole conversation and waits for the next prompt: its CLI says that it waits
    for its first; it is at rest, as any whose turn has ended. Where it cannot be told whether something was answered
    here since, it may be asking: it stays as listed."""
    if entry is None or not waits(row):
        return row
    copy = entry.origin is not None and row.has_prompt is False              # nothing of it is written here yet
    return replace(row, state="done") if entry.came and row.answered is False or copy else row


def opened_again(record, session_id: str):
    """The record once the conversation `session_id` is about to be opened here again, whole, by its id: it waits for
    its next prompt from then on, as one that came from another account does, whatever its CLI says of a session that
    it has just started."""
    old = record.entries.get(session_id)
    return record if old is None else replace(record, entries={**record.entries, session_id: replace(old, came=True)})


def comes_back(record, session_id: str):
    """The record once what it has of `session_id` is a conversation of its own: drawn here again, beside the other."""
    old = record.entries.get(session_id)
    if old is None or old.went is None:
        return record
    entry = replace(old, went=None, hidden_at=None, held=False)
    return replace(record, entries={**record.entries, session_id: entry})
