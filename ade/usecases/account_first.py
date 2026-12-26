"""The first sign-in of an account that was added a moment ago. Where the person cancels it, by Esc, a
press on a session or Ctrl+C, nothing of the account ever
existed, and it leaves the app again (`usecases/accounts`, `cancelled`). It stays in every other case: a sign-in that
ended by itself, whatever came of it (one can try again); somebody is signed in, or was as it was added; a session or a
past conversation of it is there; or nobody can say whether anybody signed in, as with a CLI whose sign-in is its whole
screen (Pi). Kept in memory alone: after a start of the app every account is an old one.
"""
from __future__ import annotations

from ade.model.account import IN, UNKNOWN                                    # whether anybody is signed in
from ade.model.source import full_key                                        # an account's rows
from ade.usecases.sessions import Sessions                                   # what it lists
from ade.usecases.sources import Sources                                     # the accounts there are


class FirstSignIns:
    """The accounts whose first sign-in is still to come."""

    def __init__(self, sources: Sources, sessions: Sessions):
        """None yet."""
        self._sources, self._sessions = sources, sessions                    # who is asked; what is listed
        self._new: set[str] = set()                                          # their ids

    def added(self, id: str, signed_in: bool | None, made: bool) -> None:
        """The account `id` was added; `signed_in` as its CLI said then (None: it cannot say), `made`: its folder was
        not there before. One that may have been signed in elsewhere is an old one."""
        if signed_in is False or signed_in is None and made:                 # nobody is, or nobody can be
            self._new.add(id)                                                # its first sign-in is to come

    def over(self, id: str) -> None:
        """Its first sign-in ended by itself, or it left: whatever comes next takes no account away."""
        self._new.discard(id)                                                # an old one from now on

    async def nothing_of(self, id: str, whole: bool) -> bool:
        """Whether nothing of the account `id` ever existed, asked right after its sign-in was cancelled. `whole`: that
        sign-in is the CLI's whole screen, which goes on running once somebody signed in."""
        if id not in self._new:                                              # an old one
            return False                                                     # it stays
        source, key = self._sources.of(full_key(id, "")), full_key(id, "")   # the account, and its rows
        record = self._sessions.record_of(key)                               # the app's own notes of it
        if self._sessions.rows_of(key) or record is not None and record.entries():  # a session, in sight or not
            return False                                                     # something of it is there
        try:
            state = (await source.account()).state                           # the login may have just worked
            past = source.conversations                                      # what its folder holds
            older = past is not None and bool((await past.past(1)).found)    # of a folder used before
        except (OSError, ValueError):                                        # its folder cannot be used, or read
            return False                                                     # nothing is concluded
        return state != IN and not older and not (state == UNKNOWN and whole)  # a line cut short: nobody
