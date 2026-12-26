"""A folder's past conversations, read for the new-session panel (`resumable`): the newest ones of a source's history,
at most `model.resumable.RESUMABLE_READ_MAX` of them per opening, each read from its start; the rules (which, in what
order, what words) are `model/resumable`'s. Reached through `Recorder.resumable`, which holds the history, so that
neither the launcher nor the table's `Deps` changes. Reads only: nothing is written, kept or logged of a conversation's
content.
"""
from __future__ import annotations

from typing import Collection, Mapping, Sequence                             # read-only inputs

from ade.adapters.source_port import ConversationSource                      # the past conversations and their starts
from ade.model.path_form import LINUX                                        # the system left out: today's
from ade.model.record import Entry                                           # the app's own entries
from ade.model.resumable import (RESUMABLE_READ_MAX, RESUMABLE_SHOWN, Opening, ResumeListState,  # the rules
                                 listed, resume_list, to_read)               # and the shapes


async def listing(history: ConversationSource | None, spellings: Sequence[str], homes: Sequence[str],
                  entries: Mapping[str, Entry], held: Collection[str], now: float,
                  host: str = LINUX) -> ResumeListState:
    """The chosen folder's past conversations (`spellings`: the folder as given and resolved; `homes`: the home as
    given and resolved), newest first, fifty at most: the newest listed (`ConversationSource.past`, the bound), each
    conversation's newest file read from its start (`opening`) until fifty rows are found, one the system refuses
    counted as unreadable; what the bound or the fifty left unread counted as not searched. A folder that is missing
    raises `FileNotFoundError` in the source's words (never «none»). A CLI whose history cannot be read has none.
    `host`: whose paths these are."""
    if history is None:                                                      # nothing to look at
        return resume_list((), entries, now, 0, 0)                           # no row, no note
    found = await history.past(RESUMABLE_READ_MAX)                           # the newest, bounded
    places = to_read([past.conversation for past in found.found])            # each one once, never a subagent's
    rows: list[Opening] = []                                                 # the listed starts, newest first
    unreadable, done = found.unreadable, 0                                   # refused so far; files read
    for place in places:                                                     # newest first
        if len(rows) >= RESUMABLE_SHOWN:                                     # the list is full
            break                                                            # the rest are not searched
        done += 1                                                            # one more looked at
        try:
            said = await history.opening(found.found[place])                 # read and parsed off the loop, bounded
        except OSError:                                                      # gone meanwhile, or refused
            unreadable += 1                                                  # said in the dim line
            continue                                                         # the next one
        if listed(said, spellings, homes, held, host):                       # the folder's, not held, a prompt
            rows.append(said)                                                # a row
    unsearched = found.older + len(places) - done                            # past the bound, or past the fifty
    return resume_list(rows, entries, now, unsearched, unreadable)           # the rows and the dim line
