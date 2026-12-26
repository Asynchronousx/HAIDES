"""Who sends a command from outside the window. A caller is a session when it carries the variable of any CLI's sessions
(`adapters/callers`), or when its program was started by one, whatever its CLI says of itself: a CLI that sets nothing
would else pass for the person's own terminal, which may do more.
"""
from __future__ import annotations

from typing import Mapping, Protocol, Sequence                               # what a caller says of itself

from ade.model.row import Row                                                # a session
from ade.model.session_name import shown_name                                # what a session is called
from ade.usecases.commands.table import Caller, Via                          # the caller record
from ade.usecases.sessions import Sessions                                   # the rows

CLAUDE = "CLAUDE_CODE_SESSION_ID"                                            # Claude Code's own variable
SCRIPT = "a script"                                                          # a caller that is no session
SESSION = "a session"                                                        # one that no list has by what it said


class Parents(Protocol):
    """Who started a process (`adapters/parents`)."""

    async def of(self, pid: int) -> tuple[int, ...] | None:
        """The processes that started `pid`, the nearest first; None: it could not be read."""


class WhoCalls:
    """One per backend."""

    def __init__(self, sessions: Sessions, parents: Parents | None = None):
        """`parents` None: none can be read, and what a caller says of itself is all there is."""
        self._sessions, self._parents = sessions, parents

    async def caller(self, ids: Mapping[str, str], pid: int | None = None) -> Caller:
        """The caller record for a program that carries `ids` and is the process `pid`: named by its row when one is
        found; «a session» for one that no list has; «a script» for a program of the person's own."""
        found = self._by_id(ids) if ids else await self._by_process(pid)
        if ids and found and await self._borrowed(found, pid):               # one session under the id of another
            return Caller(Via.CONTROL, None, SESSION, unknown=True)          # without the ids: whoever leads is known by them
        if found is None:                                                    # nobody can tell who it is: never the person
            return Caller(Via.CONTROL, None, SESSION, ids, unknown=True)
        keys = {row.key for row in found}
        drawn = next((row for row in self._sessions.shown_rows() if row.key in keys), None)  # with the person's name
        label = shown_name(drawn or found[0]) if found else SESSION if ids else SCRIPT
        return Caller(Via.CONTROL, ids.get(CLAUDE), label, ids, key=found[0].key if len(keys) == 1 else None)

    def _by_id(self, ids: Mapping[str, str]) -> Sequence[Row]:
        """The rows that bear one of its ids, by conversation or by its CLI's own id: two accounts may hold the same."""
        said = {*ids.values()} - {""}
        return [row for row in self._sessions.rows() if said & {row.session_id, row.raw.get("id")}]

    async def _borrowed(self, said: Sequence[Row], pid: int | None) -> bool:
        """Whether the processes above the caller are another session's than the one it says it is. A program that holds
        several sessions tells nothing."""
        above = await self._by_process(pid)
        return bool(above) and above[0].key not in {row.key for row in said} and \
            sum(row.pid == above[0].pid for row in self._sessions.rows()) == 1

    async def _by_process(self, pid: int | None) -> Sequence[Row] | None:
        """The row whose program started the caller, if any does; None: the processes could not be read."""
        if pid is None or self._parents is None:                             # not said, or none can be read
            return ()
        line = await self._parents.of(pid)
        if line is None:
            return None
        by_pid = {row.pid: row for row in self._sessions.rows() if row.pid is not None}
        return [by_pid[one] for one in line if one in by_pid][:1]            # the nearest
