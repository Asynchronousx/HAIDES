"""Who may act now: the quiet period after the person's last press, and the notice of the last outside command. Pure.

Split from `model/view`: a second job, tested alone. Every instant is a number the caller reads from `adapters.clock`:
`now` is monotonic seconds, `wall` the wall clock, to show.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # the state and its transitions
from enum import Enum                                                        # the pty's kind


class PtyKind(str, Enum):
    """What the pane's pty runs."""
    ATTACH = "attach"                                                        # `claude attach <id>`: a session
    LAUNCH = "launch"                                                        # a person's start: no session's own screen
    AGENTS = "agents"                                                        # Claude Code's agent view: no session's own screen
    LOGIN = "login"                                                          # Claude Code's own login: no session's own screen


VIEWS = frozenset({PtyKind.AGENTS, PtyKind.LOGIN})                           # the kinds that run a view over the selection


def is_view(kind: "PtyKind | None") -> bool:
    """Whether a pty of `kind` runs one of Claude Code's own screens over the selection (the agent view, the login)
    rather than a session: the list draws no row selected, the poll leaves it open over its row, its end gives the
    pane back (`usecases/terminal_view`). None is no pty."""
    return kind in VIEWS                                                     # one of the two


@dataclass(frozen=True)
class Outside:
    """The last outside command, shown with its caller until the person's next input."""
    command: str                                                             # the command's name
    caller: str                                                              # a row's name, or «a script»
    at: float                                                                # wall-clock seconds, for the notice


@dataclass(frozen=True)
class Driving:
    """The default is a fresh start: nobody pressed anything, nothing came from outside."""
    last_input: float | None = None                                          # monotonic instant of the person's last press
    outside: Outside | None = None                                           # the notice


def touch(driving: Driving, now: float) -> Driving:
    """The person pressed a key or a pointer button: the quiet period restarts, and the outside notice goes."""
    return replace(driving, last_input=now, outside=None)                    # the person comes first


def in_quiet_period(driving: Driving, now: float, quiet_s: float) -> bool:
    """True while the person's last press is less than `quiet_s` seconds old: at exactly `quiet_s` it is over.
    Nobody has pressed anything since the start: never quiet."""
    return driving.last_input is not None and now - driving.last_input < quiet_s  # strictly less


def record_outside(driving: Driving, command: str, caller: str, wall: float) -> Driving:
    """Keep the last outside command and its caller for the window's notice."""
    return replace(driving, outside=Outside(command, caller, wall))          # shown until the person's next press
