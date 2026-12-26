"""What a conversation says, in words no CLI owns: the facts of its history, its subagents, the past ones. Pure.
How a CLI writes them down is that CLI's (`model/claude`).
"""
from __future__ import annotations

from dataclasses import dataclass, field                                     # every shape here

from ade.model.state import Problem                                          # a line that could not be read


@dataclass(frozen=True)
class Artifact:
    """One page a session published."""
    title: str                                                               # the page's title
    url: str                                                                 # its link: opened in the browser


@dataclass(frozen=True)
class LastTurn:
    """The last thing either side said in a conversation, a subagent's lines left out."""
    at_ms: int | None                                                        # when, milliseconds; None: not said
    stopped: bool                                                            # the person interrupted the work there


def turn_over(last: LastTurn | None, started_at: int) -> bool | None:
    """Whether the last turn of a session listed at work with a quiet process ended by itself. Claude Code lists with
    that one pair such a session, one interrupted with Esc, and one just woken: the last turn is then the interruption,
    or nothing was said since `started_at`, its process's start in milliseconds. None when it cannot be told: nothing
    said, or no time written."""
    if last is None or last.at_ms is None:                                   # nothing to go by
        return None                                                          # never a guess
    return not last.stopped and last.at_ms >= started_at                     # in this process, and not cut short


def answered(answer: LastTurn | None, started_at: int) -> bool | None:
    """Whether the process that began at `started_at` (milliseconds) has answered something; `answer` is the
    conversation's last one. None where that says no time."""
    if answer is None:                                                       # nobody has, ever
        return False
    return None if answer.at_ms is None else answer.at_ms >= started_at


@dataclass(frozen=True)
class Said:
    """What a conversation said up to now. `cursor` is the source's own, never looked into: an answer given back is gone
    on from there, not read again from the start. It counts for nothing when two answers are compared."""
    prompt: bool = False                                                     # a person has sent something
    turns: int = 0                                                           # how many times either side spoke
    edited: tuple[str, ...] = ()                                             # the files its file tools wrote, in order
    worked: tuple[str, ...] = ()                                             # the paths read, written or edited
    pages: tuple[Artifact, ...] = ()                                         # the pages published
    mode: str | None = None                                                  # the last permission mode, as written
    folders: tuple[str, ...] = ()                                            # the folders it ran in
    problem: Problem | None = None                                           # the first line that could not be read
    cursor: object = field(default=None, compare=False, repr=False)          # where to go on from
    last: LastTurn | None = None                                             # the last turn; None: none yet
    answer: LastTurn | None = None                                           # the CLI's last one; None: none yet


@dataclass(frozen=True)
class Subagent:
    """One helper a session started. `place` is the source's own handle of what it said: given back, it is not looked
    for again."""
    agent: str                                                               # its id
    type: str                                                                # its kind; "" when not said
    description: str                                                         # what it was asked; "" when not said
    finished: bool                                                           # it says it ended
    written_at: float | None                                                 # when it last wrote; None: not known
    place: str = ""                                                          # where the source keeps what it said


@dataclass(frozen=True)
class Past:
    """One conversation that can be read again. `place` is the source's own handle of it."""
    conversation: str                                                        # its id
    written_at: float | None                                                 # when it was last written; None: not known
    place: str                                                               # where the source keeps it


@dataclass(frozen=True)
class PastList:
    """The newest past conversations, and what was left out: never a silence."""
    found: tuple[Past, ...]                                                  # the newest first
    older: int                                                               # how many older ones the bound left out
    unreadable: int                                                          # how many could not be looked at
