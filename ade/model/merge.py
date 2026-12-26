"""The sessions of several sources as one list, and what each of them hid as one history. Pure.

What each source's last read gave (`SourceList`) stands until its next read ends: the merge waits for nobody, so a
source that is slow, broken or gone changes nothing of another's rows. The order is the list's one rule
(`model.session.order_rows`), over every source's rows at once.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # one source's list; an entry renamed
from typing import Iterable, Sequence                                        # the lists; the rows seen

from ade.model.record import Entry, hidden_order                             # what was hidden; the history's order
from ade.model.session import Row, order_rows                                # a session; the list's order
from ade.model.source import DEFAULT, LOGIN, conversation_of, full_key       # a sign-in missing; a conversation, across them
from ade.model.state import Problem                                          # why a read failed


@dataclass(frozen=True)
class SourceList:
    """What one read of a source gave, as the app holds it: every row under the app's key."""
    rows: tuple[Row, ...] = ()                                               # every session listed, in the list's order
    drawn: tuple[Row, ...] = ()                                              # the record's rows, drawn beside them
    problem: Problem | None = None                                           # it failed, or some entries were misshapen
    failed: bool = False                                                     # no list at all: no row is known
    read: bool = True                                                        # False until a first read ended
    late: Problem | None = None                                              # its CLI is waited for: no word on the list


ACCOUNTS = "accounts"                                                        # the kind of a line about several accounts
LATE = "late"                                                                # the kind of a CLI that is waited for
UNREAD = SourceList(read=False)                                              # a source not read yet


def merged(lists: Iterable[Sequence[Row]]) -> tuple[Row, ...]:
    """Every source's rows, in the list's order."""
    return order_rows([row for rows in lists for row in rows])               # as if one source had listed them all


def first_problem(problems: Iterable[Problem | None]) -> Problem | None:
    """The one problem the bar shows: the first there is in the sources' order, the default's before any other's."""
    return next((problem for problem in problems if problem is not None), None)  # None: every list was read whole


def bar_problem(said: Iterable[tuple[Problem | None, str | None]]) -> Problem | None:
    """The bar's one problem, of what each source says and what it lacks: the first there is (`first_problem`). Where
    that is a sign-in and more accounts wait for one, a single line counts them, of the kind `accounts`."""
    pairs = list(said)                                                       # in the sources' order
    out = [problem for problem, lacks in pairs if problem is not None and lacks == LOGIN]  # said of, signed out
    first = first_problem(problem for problem, _ in pairs)                   # what one line would say
    if len(out) < 2 or first is not out[0]:                                  # one alone, or something worse before
        return first                                                         # as written
    return Problem(kind=ACCOUNTS, message=f"{len(out)} accounts are signed out", raw=None)  # the page opens their list


def past(histories: Iterable[tuple[str, Sequence[Entry]]]) -> tuple[Entry, ...]:
    """The hidden entries of each source (its id, its entries) as one history, the last hidden first. An entry stands
    under its conversation's name across the sources (`model.source.full_key`), which says whose it is."""
    named = [entry if source == DEFAULT else replace(entry, session_id=full_key(source, entry.session_id))
             for source, entries in histories for entry in entries]          # the default's as they are
    return tuple(sorted(named, key=hidden_order))                            # as one record's are


def holders(rows: Sequence[Row]) -> dict[str, str]:
    """Where each conversation is now: `model.source.conversation_of` → its row's key."""
    return {str(conversation_of(row)): row.key for row in rows if row.session_id}  # a `pid:` row holds none
