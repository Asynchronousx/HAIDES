"""What stands in a session, its words, its files and what it changed, is shown to a session of the same account alone.
The list itself is not under this rule: the name, the folder and the state of every session are read by all.

One border for the whole command table (`model/may.CONTENT` and `IN_FRONT` name the commands). An ordinary session is
refused another account's; for the one that leads the person is asked once (`usecases/lead_gate`), and until they have
said yes it reads the state and the history without what stands in those sessions, as every other one does.
"""
from __future__ import annotations

from typing import Callable, Mapping, Protocol                               # a caller; the lead's yes

from ade.model.may import CONTENT, IN_FRONT                                  # the commands
from ade.model.row import Row                                                # a session
from ade.model.source import source_of                                       # its account
from ade.usecases.sessions import Sessions                                   # the rows
from ade.usecases.sources import Sources                                     # the accounts
from ade.usecases.view import ViewHub                                        # the session in front

NOT_YOURS = ("that session is on another account, and what stands in it is not shown to you: work with the sessions of "
             "your own account, or tell the person what you need from it")
WHOSE = ("HAIDES does not know yet on which account you run, so it does not show you what stands in a session: try again "
         "after your next answer, or tell the person")
_NO_PANELS = {"diff": None, "files": None, "artifacts": [], "strip": [], "folders": [], "file": None, "cover": [],
              "pending": []}                                                 # as they are before a session is selected


class Calls(Protocol):
    """Who calls, as the command table has it."""
    ids: Mapping[str, str]                                                   # what its CLI, and any around it, says it is
    key: str | None                                                          # its row, when that is known


class ContentBorder:
    """One per backend, asked by the command table for every call of a session."""

    def __init__(self, sessions: Sessions, sources: Sources, hub: ViewHub, lead_may: Callable[[], bool]):
        """`lead_may`: whether the person lets the session that leads go on with their other accounts."""
        self._sessions, self._sources, self._hub, self._lead_may = sessions, sources, hub, lead_may

    def refusal(self, name: str, args: Mapping[str, object], caller: Calls, row: Row | None) -> str | None:
        """Why an ordinary session is not shown what `name` prints, or None. `row`: the session that it is about."""
        if name not in CONTENT and name not in IN_FRONT or row is None or self._one():
            return None                                                      # nothing of a session; none: its handler says so
        whose = self._accounts(caller)
        if source_of(row.key) in whose:
            return None
        return f"{name}: {NOT_YOURS if whose else WHOSE}"

    def shown(self, name: str, result: object, caller: Calls, leads: bool) -> object:
        """The answer of `state` or `history` without what stands in the sessions of other accounts."""
        if name not in ("state", "history") or self._one() or leads and self._lead_may():
            return result
        whose = self._accounts(caller)
        if name == "history":
            return [one if (one.get("source") or "") in whose else {**one, "prompt": None} for one in result]
        front = self._hub.view.selected
        return result if front is None or source_of(front) in whose else {**result, "panels": dict(_NO_PANELS)}

    def _one(self) -> bool:
        """Whether there is one account alone."""
        return len(self._sources.all()) < 2

    def _accounts(self, caller: Calls) -> frozenset[str]:
        """The accounts that the caller may run on: its row's; else those that list its id, for one conversation may
        stand in two; else the only one of the CLI whose variable it carries. Empty: not known."""
        if caller.key is not None:
            return frozenset({source_of(caller.key)})
        said = {*caller.ids.values()} - {""}
        listed = {source_of(row.key) for row in self._sessions.rows() if said & {row.session_id, row.raw.get("id")}}
        if listed:
            return frozenset(listed)
        same = [one.source.id for one in self._sources.all() if one.source.variable and one.source.variable in caller.ids]
        return frozenset(same if len(same) == 1 else ())
