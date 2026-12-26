"""The one line a start writes on standard output, in its two forms, and the address they name; the line of an end that
was asked for. Pure: `launcher` writes the first two, `__main__` the second for a backend that ran already, and the third.
"""
from __future__ import annotations

from typing import Sequence                                                  # the sessions of an end

from ade.model.state import LostState                                        # one of them

HOST = "127.0.0.1"                                                           # loopback only; one backend per user


def window_line(port: int, reason: str | None = None, control_off: str | None = None) -> str:
    """The line `python -m ade` writes once its window was asked for: that ade runs, on which port of the loopback
    address, whether its window was opened (`reason` says why not), whether outside callers can reach it
    (`control_off` says why not), how it ends. No address: one without the secret opens nothing, and one with it
    must never be printed."""
    where = f"haides runs on {HOST}, port {port}"                            # the loopback and its port
    if reason is not None:                                                   # the browser refused
        return f"{where}, but its window could not be opened: {reason}. It ends now; the sessions keep running."
    off = f"; outside control is off: {control_off}" if control_off else ""  # `ade <command>` finds nothing
    return f"{where}; its window was opened{off}. Ctrl+C here ends haides; the sessions keep running."  # the usual case


def no_window_line(port: int, control_off: str | None = None) -> str:
    """The line of a backend served without a window: that ade runs, on which port of the loopback
    address, that `ade` opens its window and `ade --stop` ends it; with `control_off`, why outside callers cannot
    reach it, and that it therefore ends now. No address."""
    where = f"haides runs on {HOST}, port {port}, without a window"          # the loopback and its port
    if control_off is not None:                                              # nothing could ever reach it
        return (f"{where}, but outside control is off: {control_off}. Nothing could reach it: it ends now; the "
                "sessions keep running.")                                    # then it ends
    return f"{where}; `haides` opens its window, `haides --stop` ends it; the sessions keep running."  # the usual case


def ended_line(lost: Sequence[LostState] = ()) -> str:
    """The line `ade --stop` writes once the backend has ended: that the sessions go on, and which ones stopped with it
    and lose something by it, each with what it was at. A window asks about the same ones before it closes."""
    said = "haides's backend has ended"
    if not lost:                                                             # with Claude Code alone, always
        return f"{said}; the sessions keep running."
    them = ", ".join(f"{one['name']} ({one['words']})" for one in lost)      # all: nobody asked about them before
    count = "1 session" if len(lost) == 1 else f"{len(lost)} sessions"
    return f"{said}, and {count} with it: {them}. The other sessions keep running."
