"""Whether this process stands in a box, a CLI's sandbox or a container, out of which the backend is neither seen nor
reached. `cli.ade` asks it before it says that a backend is gone: a session whose CLI runs its commands in a sandbox
would give up, where one word of its person lets the command out.

Two signs, and no CLI's name: the system forbids the call to the loopback, which it does to nothing outside a box; and
on Linux this process counts processes of its own.
"""
from __future__ import annotations

import os                                                                    # the namespace's number

_OWN_PIDS = "/proc/self/ns/pid"                                              # Linux: the space its pids count in
_FIRST_PIDS = 0xEFFFFFFC                                                     # Linux's first (`PROC_PID_INIT_INO`)


def denied(error: BaseException | None) -> str | None:
    """The system's words when it forbade this process the call that failed with `error`, else None. urllib keeps the
    socket's error as its `reason`; Windows' refusal by a rule (10013) is a `PermissionError` too."""
    cause = getattr(error, "reason", error)                                  # the socket's own
    return cause.strerror or "not permitted" if isinstance(cause, PermissionError) else None


def own_pids() -> bool:
    """True when a process outside this one's box would not be seen from here, running or not. False on a system
    without such boxes: there `denied` alone tells."""
    try:
        return os.stat(_OWN_PIDS).st_ino != _FIRST_PIDS                      # a number that Linux never changes
    except OSError:                                                          # another system, or no /proc
        return False
