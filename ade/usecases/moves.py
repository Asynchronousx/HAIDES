"""What a move of a conversation to another account (`usecases/carry`) does to what one record's sessions look like while
it lasts: the row that is left says that it moves, and the row that comes is in no list until it has taken that one's
place, so that nobody ever sees two rows of one conversation. In memory, one for each record (`usecases/record`).
"""
from __future__ import annotations

from dataclasses import replace                                              # a row with its stamp
from typing import Callable, Sequence                                        # which row it is; the rows of one read

from ade.model.path_form import same                                         # the same folder
from ade.model.session import Row                                            # a session

TWICE = "two programs in one conversation"                                   # no wait that a CLI knows: «needs you»


class Moves:
    """Of one account's sessions: those that leave it, and the one that comes to it."""

    def __init__(self):
        """None moves."""
        self.leaving: set[str] = set()                                       # their conversations, as their CLI has them
        self.both: dict[str, str] = {}                                       # those that run in another account too, and
        #                                                                      how its person calls that one
        self.starts: dict[str, int] = {}                                     # the start a session that came is placed by
        self.late: list[Callable[[Row], bool]] = []                          # which row is one that is looked for still
        self._coming: tuple[Sequence[str], frozenset[str], str] | None = None  # where, the rows known before; host

    def expect(self, folders: Sequence[str], known: Sequence[str], host: str) -> None:
        """A session comes in one of `folders` (one folder, as it may be written): until `arrived`, no row there but the `known` ones (own keys) is shown."""
        self._coming = (folders, frozenset(known), host)

    def arrived(self) -> None:
        """It stands in its place, or it does not come: every row is shown again."""
        self._coming = None

    def seen(self, rows: Sequence[Row]) -> tuple[Row, ...]:
        """The rows as the person sees them now (under the source's own keys)."""
        shown = [row for row in rows if not self._comes(row)]                # but for the one that comes
        changed = self.leaving or self.starts or self.both                   # mostly they are as they are
        return tuple(map(self._stamped, shown)) if changed else tuple(shown)

    def _stamped(self, row: Row) -> Row:
        """A row that leaves says so, and waits for nobody meanwhile; one that came stands where the one it was stood."""
        if row.session_id in self.leaving:                                   # on its way
            return replace(row, moving=True, waiting_since=None)
        if row.session_id in self.both and row.pid is not None:              # it needs its person: one is to be ended
            row = replace(row, state="blocked", waiting_for=TWICE, also=self.both[row.session_id])
        return replace(row, first_started_at=self.starts.get(row.session_id, row.first_started_at))

    def _comes(self, row: Row) -> bool:
        """Whether `row` may be the session that comes, and stands nowhere yet."""
        if row.recorded:                                                     # drawn from the record: not listed
            return False
        if any(is_it(row) for is_it in self.late):                           # nobody has judged it yet
            return True
        if self._coming is None:                                             # nothing is on its way
            return False
        folders, known, host = self._coming
        return row.key not in known and any(same(row.cwd, folder, host) for folder in folders)          # new, and there
