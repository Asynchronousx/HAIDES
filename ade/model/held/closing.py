"""What the app would end by closing: the sessions that live in their terminal alone and have something under way. Pure:
the rows, and what is known of the terminals.

- **Work**: the program says that it works, or it waits for the person: its turn would be cut off.
- **Unsent text**: a person has typed something in it and not sent it: it would be thrown away.
- **Nobody knows**: the program says nothing of what it does, and a person has sent something in it since it was opened:
  that may be under way still. These are named after all the others. One that was only opened has nothing to lose.

A session at rest loses nothing: it comes back at the next start by itself. So does one whose CLI asks something before
its first turn, a folder's trust or a sign-in: it is started anew with the same prompt. A start that runs in the pane
itself is lost while it runs (`starting`): its CLI lists a session only once it has begun, and nobody else knows of it
(Claude Code 2.1.358: closed at its question about the folder, it has kept nothing). One that something else keeps, its CLI's
server or another terminal, goes on.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # what is known of a terminal
from typing import Iterable, Mapping                                         # the rows; the terminals

from ade.model.driving import PtyKind                                        # what the pane runs
from ade.model.row import Row                                                # a session
from ade.model.session import WORDS_NEEDS_YOU, WORDS_OPEN, WORDS_WORKING     # the list's own words
from ade.model.session_name import shown_name                                # what the list calls it
from ade.model.state import LostState, TerminalState                         # one of them, as it is pushed; the pane
from ade.model.terminal.program_status import BLOCKED, WORKING               # what a program says that it does

WORDS_UNSENT = "has unsent text"                                             # typed in its terminal, never sent
WORDS_STARTING, NEW = "not begun yet", "a session that is starting"           # in the pane; it has no name yet
_AT_WORK = {WORKING: WORDS_WORKING, BLOCKED: WORDS_NEEDS_YOU}                # what outranks a text that waits


@dataclass(frozen=True)
class Alone:
    """A terminal that nothing else keeps, beside what its row says."""
    unsent: bool = False                                                     # a person's text waits in it
    sent: bool = False                                                       # and they have sent some in it
    silent: bool = False                                                     # its program says nothing of what it does
    anew: bool = False                                                       # it has not begun: it comes back, and asks
                                                                             # again (`entry.unbegun`)


def lost(rows: Iterable[Row], alone: Mapping[str, Alone]) -> list[LostState]:
    """Those of `rows` that the app would end and that lose something by it, each with the one word that says what: in
    their order, those of which nobody knows after the others. `alone`: the terminal of each session, by its key, that
    has nothing but it."""
    named = [(row, words) for row in rows if row.key in alone and (words := _words(row, alone[row.key]))]
    named.sort(key=lambda one: one[1] == WORDS_OPEN)                         # the others keep their places
    return [LostState(name=shown_name(row), words=words, orange=row.state == BLOCKED) for row, words in named]


def starting(pane: TerminalState | None) -> list[LostState]:
    """The start that runs in the pane, with its person's first prompt; none when nothing starts there."""
    runs = pane is not None and pane["kind"] == PtyKind.LAUNCH.value and pane["alive"]
    return [LostState(name=NEW, words=WORDS_STARTING, orange=False)] if runs else []


def _words(row: Row, its: Alone) -> str:
    """What this session loses with its terminal; empty: nothing."""
    unknown = WORDS_OPEN if its.silent and its.sent else ""                  # the word of its row in the list
    return (None if its.anew else _AT_WORK.get(row.state)) or (WORDS_UNSENT if its.unsent else unknown)
