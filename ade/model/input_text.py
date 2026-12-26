"""A text the person puts in a session's own input without sending it: when it may be typed, the text of a file's
reference (`path:line`) and that of files dropped on the session. Pure.

A session that asks for approval, asks a question with choices or shows a menu takes a typed character as the answer
(«1. Yes» … «4. No»). So the rule lets a text in only when everything it asks is known to be right, and refuses on
anything else: a value it does not know, a list it could not read, a pane that shows something other than that session.
A CLI that does not tell each of its questions (`told`) is no such reason: the page types the text as one paste, and
only where the program takes a paste as one piece, so that no character of it is a key, and the person who put it there
sees where it lands. The facts are arguments (`InputFacts`), gathered by `usecases.input_text`; whatever else comes to
say what a session shows joins them there.
"""
from __future__ import annotations

import posixpath                                                             # a path seen from a folder: no disk
import unicodedata                                                           # what kind of character a name holds
from dataclasses import dataclass                                            # the facts
from enum import Enum                                                        # the refusals
from typing import Sequence                                                  # a drop's paths

from ade.model.driving import PtyKind, is_view                               # what the pane runs
from ade.model.session import WAITING_INPUT, WAITING_PERMISSION, Row         # a session; the two waits with words

AT_WORK = ("busy", "idle")                                                   # `status` while nothing is asked
WAITING_DIALOG = "dialog open"                                               # `waitingFor`: a menu of the session's own
BEFORE = "(before the change)"                                               # said of a line the file has no more
_BIDI = frozenset(map(chr, (0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A))))  # turn a
                                                                             # line's reading order around
_UNTYPED = ("Cc", "Cs", "Zl", "Zp")                                          # controls, broken text, line separators


class NotTyped(str, Enum):
    """Why nothing is typed; the value is what the person reads after «not typed: »."""
    MOVED = "another session is selected now"                                # selected while the list was read
    ELSEWHERE = "this session is open in another terminal"                   # an interactive one: read-only here
    STARTING = "a session is starting in the terminal"                       # a start, its trust question perhaps
    VIEW = "the terminal shows Claude Code's own screen, not this session"   # the agent view, the login
    NOT_ATTACHED = "the terminal is not attached to this session"            # asleep, ended, not opened yet
    ATTACHING = "the terminal is still attaching to this session"            # its first bytes not drawn yet
    UNREAD = "the list of sessions could not be read"                        # nothing known: nothing typed
    NOT_RUNNING = "this session is not running"                              # gone, or with no process
    APPROVAL = "this session needs approval: answer it first"                # a digit would answer
    QUESTION = "this session asks a question: answer it first"               # so would one here
    DIALOG = "this session shows a menu: close it first"                     # a character moves in it
    WAITS = "this session waits for an answer: give it first"                # any other wait, a new one too
    UNSAID = "the list does not say whether this session waits for an answer"  # a status it does not know


_WAITS = {WAITING_PERMISSION: NotTyped.APPROVAL, WAITING_INPUT: NotTyped.QUESTION,  # the waits with words of
          WAITING_DIALOG: NotTyped.DIALOG}                                   # their own; any other is `WAITS`


@dataclass(frozen=True)
class InputFacts:
    """What `input_refusal` weighs, all read at the press."""
    row: Row                                                                 # the session the text is for
    selected: str | None                                                     # the view's selected row now
    pty: PtyKind | None                                                      # what the pane runs; None: nothing
    attached: str | None                                                     # the row the pane speaks of
    alive: bool                                                              # its program runs
    covered: bool                                                            # a card stands over the terminal
    told: bool                                                               # its CLI tells each of its waits
    readable: bool                                                           # the list could be read just now
    listed: Row | None                                                       # the row as just listed, with its process


def input_refusal(facts: InputFacts) -> NotTyped | None:
    """The whole rule: None when a text may be typed into the session, else the first reason that applies, in the
    order of `NotTyped`. The pane comes first (is it this session's screen), then the list (does it wait for
    anything): Claude Code gives `waitingFor` while `status` is `waiting`, and one of `busy` and `idle` otherwise, so
    any wait refuses, and so does a status of any other word; of a CLI that does not tell each of its waits
    (`model.source.Capabilities.waiting`) a wait alone."""
    pane, fresh = facts.pty, facts.listed                                    # what runs in it; the row as listed now
    checks = (                                                               # (refused when true, the reason)
        (facts.selected != facts.row.key, NotTyped.MOVED),                   # the pane is another session's now
        (facts.row.kind != "background", NotTyped.ELSEWHERE),                # never attached here
        (pane is PtyKind.LAUNCH, NotTyped.STARTING),                         # its output, its trust question
        (is_view(pane), NotTyped.VIEW),                                      # one of Claude Code's own screens
        (pane is None or facts.attached != facts.row.key or not facts.alive, NotTyped.NOT_ATTACHED),  # not its screen
        (facts.covered, NotTyped.ATTACHING),                                 # nobody sees what is typed
        (not facts.readable, NotTyped.UNREAD),                               # unknown is refused
        (fresh is None, NotTyped.NOT_RUNNING),                               # gone, or its process ended
    )
    pane_says = next((reason for refused, reason in checks if refused), None)  # the first that applies
    return pane_says or _asked(fresh, facts.told)                            # else what the session itself asks


def _asked(row: Row, told: bool) -> NotTyped | None:
    """What the session waits for, as listed: None when nothing (`busy`, `idle`), and when its CLI, which does not tell
    each wait (`told`), names none."""
    if row.waiting_for is not None:                                          # named by the list
        return _WAITS.get(row.waiting_for, NotTyped.WAITS)                   # its words, or any wait's
    return NotTyped.UNSAID if told and row.status not in AT_WORK else None   # not known, or nothing asked


def in_sight_of(path: str, base: str) -> str:
    """`path` as seen from the folder `base`, both relative to one checkout: `app.py` for `src/app.py` from `src`,
    `../README.md` from below the top, `path` itself from the top (`""`)."""
    return posixpath.relpath("/" + path, "/" + base)                         # both made absolute: no disk is asked


def _as_text(path: str) -> None:
    """Refuse (`ValueError`) a path that is not one line of plain text: a line's end would send the input, an escape
    would end the paste, a character that turns the reading order shows another name. Never cleaned in silence."""
    if any(c in _BIDI or unicodedata.category(c) in _UNTYPED for c in path):  # one is enough
        raise ValueError("the file's name holds a control character")        # never typed


def reference(path: str, first: int, last: int | None = None, old: bool = False) -> str:
    """The text put in the input: `path:12 `, or `path:12-20 ` for a range in either order, one space after it so that
    the person goes on typing. The path stands first in an empty input perhaps, where a session reads some characters
    as a command (`!`, `#`, `@`, `&`…): one that begins with neither a letter, a digit, `.`, `_` nor `/` is written
    `./path`. With `old` the lines are the file's before its change, and `BEFORE` says so. Refused (`ValueError`): a line
    below 1, and a name with a character that is no text."""
    _as_text(path)                                                           # one line of plain text
    low, high = sorted((first, first if last is None else last))             # either order
    if low < 1:                                                              # lines are counted from 1
        raise ValueError(f"there is no line {low}")                          # said
    name = path if path[:1].isalnum() or path[:1] in (".", "_", "/") else f"./{path}"  # never read as a command
    tail = f" {BEFORE}" if old else ""                                       # else the session reads another line
    return f"{name}:{low}{tail} " if low == high else f"{name}:{low}-{high}{tail} "  # one line, or a range


def dropped(paths: Sequence[str]) -> list[str]:
    """The texts put in the input for files dropped on the session, one for each file and each typed as a paste of its
    own: of two paths in one paste some CLIs see two paths and no picture. A text is the path as the desktop gave it,
    between single quotes as a shell writes one word (`'/home/user/a plan.pdf' `; a quote in a name as `'\\''`), one
    space after it. The quotes hold a name with spaces together, and keep a first path from being read as a command
    (`/…`). Refused (`ValueError`): no path at all, and a name with a character that is no text."""
    if not paths:                                                            # nothing to type
        raise ValueError("no file was dropped")                              # said
    for path in paths:                                                       # every one, before any is typed
        _as_text(path)                                                       # one line of plain text
    return ["'" + path.replace("'", "'\\''") + "' " for path in paths]       # each closed, then a space
