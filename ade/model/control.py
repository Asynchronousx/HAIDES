"""Who has the control of the other sessions: what the person's setting allows, whether a call is that session's, whether
a session can be given it, and when it is over. Pure; `usecases/lead` holds which session it is. A person in the window
gives it, or, where their setting says so, the session takes it (`usecases/lead_takes`).

A call says whose it is by the variables that coding CLIs set for the commands of their sessions
(`adapters/callers`). It is the session's in control when its CLI's own variable holds the id that HAIDES reads for that
session in its CLI's list or record, and no other CLI's variable is there: a program inside a session has a name more,
or another id. No word and no mark of HAIDES's own is in it, so nothing has to be typed or handed over. This is no wall
against a program that runs as the person and lies about its id (`docs/security.md`).
"""
from __future__ import annotations

from typing import Mapping                                                   # a caller's ids

from ade.model.rest import STOPPED, rest_of                                  # whether a session is over
from ade.model.row import Row                                                # a session

PICKED = "on"                                                                # the setting `control`: one the person picks,
ANY = "any"                                                                  # or any, one at a time; `off`: nobody
SHARED = ("CLAUDECODE", "AI_AGENT", "AGENT")                                 # set by several CLIs: they name no session
OTHERS = ("GEMINI_CLI", "CURSOR_AGENT")                                      # of CLIs that no file here describes
ALLOW = "a session is given control only while Settings allows it: turn it on there first"
NO_ID = "HAIDES does not know its id yet: press again after its first answer"


def may_lead(setting: str) -> bool:
    """Whether a session may lead at all, by the person's setting `control`."""
    return setting in (PICKED, ANY)                                          # a word that nobody knows opens nothing


def by_itself(setting: str) -> bool:
    """Whether a session may take it by itself, with no press of the person's."""
    return setting == ANY


def is_session(ids: Mapping[str, str], variable: str, own: str) -> bool:
    """Whether a call with these `ids` is made by the session whose id is `own`, told in `variable`. A shared name may
    be there or not, and holds the version of a CLI, which is another after its update; `variable` is always looked at,
    whatever it is called."""
    if not variable or not own or ids.get(variable) != own:                  # nobody is known by nothing
        return False
    return all(name == variable or name in SHARED for name in ids)  # no other CLI around it, or inside it


def refusal(row: Row, stopped: bool, own: str | None) -> str | None:
    """Why `row` cannot be given the control now, or None. `stopped`: its person stopped it; `own`: its id, as far as it
    is known."""
    if row.moving or over(row, stopped):                                     # it would end at the next read
        return STOPPED if stopped else rest_of(row).why
    return None if own else NO_ID                                            # its calls could not be told from others


def wakeable(row: Row) -> bool:
    """Whether it does not run and can be started again by a command: no line would wake it."""
    return not row.moving and row.kind != "interactive" and (row.recorded or row.state in ("stopped", "failed"))


def over(row: Row, stopped: bool) -> bool:
    """Whether nobody goes on in `row`. After a turn that failed a person does."""
    return stopped or not rest_of(row).ever and row.state != "error"


def ended(row: Row | None, unread: bool, stopped: bool, called: str | None, own: str) -> bool:
    """Whether the control is over: its session is gone from the list (`unread`: the list could not be read, so nobody
    knows), or is over, or holds another conversation than the one that was given it (`/clear`)."""
    if row is None:
        return not unread
    return over(row, stopped) or called is not None and called != own        # an id that is not told now says nothing
