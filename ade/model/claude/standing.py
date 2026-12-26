"""What a conversation stands in when its session is left: the permission mode and the effort, as its own file says them,
for the copy that goes on with it in another account (`adapters/claude/source.carry_line`). Pure.

A copy begins in the other account's own defaults: one that only planned could then do more than its person allowed. So
the line names the mode, of a closed list, and with no mode that can be read the one that asks. `bypassPermissions` is
never named: no session starts so without its person's own act there, and that account's own mode stands.
"""
from __future__ import annotations

import json                                                                  # a line of the file
from dataclasses import dataclass, replace                                   # what was read so far

from ade.model.settings import EFFORTS                                       # the efforts a line may name

ASKS = "default"                                                             # Claude Code asks before it acts
MODES = (ASKS, "plan", "acceptEdits", "auto", "dontAsk")                     # its other modes that a line may name
BYPASS = "bypassPermissions"                                                 # every question skipped: never passed on
_MANUAL = "manual"                                                           # its own other word for `default`
_MODE, _EFFORT = b'"permission-mode"', b'"effort"'                           # most lines hold neither


@dataclass(frozen=True)
class Told:
    """The last word of each kind so far, as written; None: none yet."""
    mode: object = None
    effort: object = None


def told(before: Told, data: bytes) -> tuple[Told, bytes]:
    """What `data`, the next piece of the file, says last of each, else what stood before; and its cut last line, to be
    put before the next piece."""
    whole, _, tail = data.rpartition(b"\n")
    for raw in whole.split(b"\n"):                                           # in the file's order
        if _MODE not in raw and _EFFORT not in raw:                          # not worth reading
            continue
        try:
            line = json.loads(raw)
        except ValueError:                                                   # a damaged line says nothing
            continue
        if not isinstance(line, dict):
            continue
        if line.get("type") == "permission-mode":                            # the mode from here on
            before = replace(before, mode=line.get("permissionMode"))
        elif line.get("type") == "assistant" and line.get("effort") and not line.get("isSidechain"):  # an answer's own
            before = replace(before, effort=line["effort"])
    return before, tail


def mode_of(last: Told) -> str:
    """The mode it stands in; one that is not known is the one that asks."""
    return ASKS if last.mode == _MANUAL or last.mode not in (*MODES, BYPASS) else last.mode


def started_with(last: Told) -> tuple[str | None, str | None]:
    """The mode and the effort that the line names; None: it names none."""
    mode = mode_of(last)
    return None if mode == BYPASS else mode, last.effort if last.effort in EFFORTS else None


_CAREFUL = ("plan", ASKS, "acceptEdits", "auto", "dontAsk", BYPASS)          # the more careful first


def careful(*said: str | None) -> tuple[str, str | None]:
    """Of what two places say of one session's mode, the more careful one, and the other where they differ; one that is
    not known is the one that asks. After a hard kill only one of the two has heard of the last change."""
    every = [ASKS if one not in _CAREFUL else one for one in said if one is not None] or [ASKS]  # none said: it asks
    ranked = sorted(every, key=_CAREFUL.index)                               # the first is taken
    return ranked[0], ranked[-1] if ranked[-1] != ranked[0] else None
