"""A subagent in the strip: its entry and its mark, the strip's order, whether it works elsewhere; and the readable
pieces of its view. Pure. How a CLI writes a subagent down is that CLI's (`model/claude/subagent`).
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the entry, an item
from enum import Enum                                                        # the three marks
from typing import Iterable, Mapping                                         # entries, parsed lines

from ade.model.conversation import Subagent                                  # a helper, as its source names it
from ade.model.path_form import LINUX, join                                  # a path's written forms
from ade.model.paths import is_inside                                        # confinement by path arithmetic
from ade.model.settings import SUBAGENT_RUNNING_MAX_S                        # how long a running file may stay unwritten


class Mark(str, Enum):
    """The three marks of a subagent in the strip. `finished` is only ever true or absent, and true also for a
    subagent stopped with its session: the tick means ended, not succeeded."""
    DONE = "✓"                                                               # `finished` is true
    RUNNING = "◐"                                                            # no flag, the process lives, written lately
    ENDED = "ended"                                                          # otherwise


@dataclass(frozen=True)
class StripEntry:
    """One subagent in the strip under the terminal."""
    agent: str                                                               # its id
    type: str                                                                # its kind
    description: str                                                         # what it was asked
    mark: Mark                                                               # one of the three
    elsewhere: bool = False                                                  # it works in a worktree of its own


@dataclass(frozen=True)
class Item:
    """One readable piece of a subagent's transcript."""
    kind: str                                                                # `prompt`, `text`, `tool` or `result`
    text: str                                                                # what is shown
    name: str | None = None                                                  # a tool's name


_WORKTREES = ".claude/worktrees"                                             # where Claude Code puts a worktree


def strip_entry(sub: Subagent, session_alive: bool, now: float | None = None, elsewhere: bool = False) -> StripEntry:
    """The entry of one subagent, its mark by the rule above; `session_alive` is the row's `pid` being present. Only
    one that says it finished has the tick. Running also asks that it wrote something within `SUBAGENT_RUNNING_MAX_S`
    of `now` (without it, dozens read running although they had ended days ago with no flag); `written_at` and `now`
    are wall-clock seconds given by the caller (the model reads no clock), and when either is None the time is not
    asked."""
    fresh = sub.written_at is None or now is None or now - sub.written_at <= SUBAGENT_RUNNING_MAX_S  # written lately
    mark = Mark.DONE if sub.finished else Mark.RUNNING if session_alive and fresh else Mark.ENDED  # the three marks
    return StripEntry(sub.agent, sub.type, sub.description, mark, elsewhere)   # as the source names it


def strip_order(entries: Iterable[tuple[StripEntry, float | None]]) -> tuple[StripEntry, ...]:
    """The strip's order: the running ones first, by agent id (a running file is written all the time:
    ordered by its time, the line would reshuffle at every poll, under the pointer); then the others, most recently
    written first (a time not known counts as the most recent), the agent id between equals."""
    pairs = list(entries)                                                    # (entry, its file's time)
    running = sorted((e for e, _ in pairs if e.mark is Mark.RUNNING), key=lambda e: e.agent)  # by id
    others = sorted(((e, t) for e, t in pairs if e.mark is not Mark.RUNNING),
                    key=lambda p: (-(p[1] if p[1] is not None else float("inf")), p[0].agent))  # newest first
    return tuple(running) + tuple(e for e, _ in others)                      # one line's order


def works_elsewhere(lines: Iterable[Mapping[str, object]], checkout: str, host: str = LINUX) -> bool:
    """True when the `cwd` of its transcript lines lies outside the session's checkout: a subagent with
    `isolation: worktree`, which no field of its meta file names. Its edits are then not the session's.

    Claude Code places a worktree at `<checkout>/.claude/worktrees/<name>`: lexically inside, yet
    another checkout, so a `cwd` there counts as elsewhere too. Lines without a `cwd` say nothing. `host`: the
    system whose paths these are."""
    nested = join(checkout, _WORKTREES, host=host)                           # where a worktree of this checkout lives
    for line in lines:                                                       # every line read
        cwd = line.get("cwd")                                                # where the subagent ran
        if isinstance(cwd, str) and cwd and (not is_inside(checkout, cwd, host) or is_inside(nested, cwd, host)):
            return True                                                      # another checkout
    return False                                                             # every cwd inside, or none given
