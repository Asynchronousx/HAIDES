"""The terminal use case's words and small types: what stands before `usecases.terminal.Terminal` and is read by
its callers too (the note beside a pty that is shown, what a click on it does, a pty's size before any page told one,
a page's sink, what the pane takes of the shared view). Apart
from `usecases/terminal` so that the class stays one module of its own; nothing here holds state or does I/O. Where the
pane shows no pty it says why in a card (`model/pane`): the notes that said it before became cards.
"""
from __future__ import annotations

from typing import Callable, Mapping, Protocol                               # a page's sink; the view

from ade.model.driving import Driving                                        # the person's last press
from ade.model.view import Tab                                               # the centre's tab

DEFAULT_COLS, DEFAULT_ROWS = 120, 36                                         # a pty's size before any page told one
RETELL_GAP_S = 0.06                                                          # `retell`: between its two resizes
NOTE_ENDED = "the attach ended: ↵ attaches again"                           # the attach process ended: its screen stays
NOTE_ALSO_ATTACHED = ("also attached in another terminal, drawn for whichever changed size last: click to "
                      "redraw it here")                                      # a second client
PUT_AWAY = "Click to put this line away."                                   # after a line that stays till then
NOTE_CLICKS: Mapping[str, str] = {NOTE_ENDED: "open", NOTE_ALSO_ATTACHED: "redraw"}  # a note → what a click on it
                                                                             # does (the page reads `note_click`)
CUTS = (b"\x03", b"\x04")                                                  # Ctrl+C, Ctrl+D: a program ended by hand
ESC_CANCELS, ESC_THEIRS = " · esc cancel", " · cancel"                       # how a sign-in's note ends: Esc cancels
                                                                             # it; or a press alone, Esc is its CLI's


def click_of(note: str | None) -> str | None:
    """What a click on the pane's note does, or None: `open` and `redraw` for the whole note (`NOTE_CLICKS`); for the
    last word of a sign-in's note `cancel`, which Esc does too, or `leave`, where Esc stays with the CLI."""
    if note is not None and note.endswith(ESC_CANCELS):                      # before the shorter one, which ends it too
        return "cancel"                                                      # the word, or the key
    return "leave" if note is not None and note.endswith(ESC_THEIRS) else NOTE_CLICKS.get(note)  # or the whole note


class PageSink(Protocol):
    """One open page's terminal socket, as the terminal sees it."""

    def output(self, data: bytes) -> None:
        """Bytes the pty wrote: one binary frame."""

    def frame(self, message: Mapping[str, object]) -> None:
        """One text frame: `{type: reset, n}` when a pty closes or a new one opens (the page clears its widget,
        and answers `{type: ack, n}`; no two resets share a number; with `held` and `lines` for a terminal that its
        source keeps open), `{type: owner, owner}` when the page gains or loses the size, `{type: size, cols, rows}`
        after a resize."""


class PaneView(Protocol):
    """What the pane reads of the view it stands in (`model.view.View` is one)."""

    @property
    def selected(self) -> str | None:
        """The key of the row the pane is over."""

    @property
    def tab(self) -> Tab:
        """The tab shown: `keys` asks it."""

    @property
    def subagent(self) -> str | None:
        """The subagent shown in place of the session, or None."""


class PaneHub(Protocol):
    """All that `Terminal`, with its attach rule and its views' ends, takes of the shared view: `usecases.view.ViewHub`
    is one, and so is whatever stands in for it over a pane of its own."""

    @property
    def view(self) -> PaneView:
        """The view now, read again at each use."""

    @property
    def driving(self) -> Driving:
        """Who may type now."""

    def drive(self, change: Callable[[Driving], Driving]) -> Driving:
        """Change who may type, and push it."""

    def touch(self, in_terminal: bool) -> None:
        """The person pressed something, in the terminal or not: the quiet period restarts."""

    def put(self, part: str, value: object) -> None:
        """Push one part of the tree: the pane puts `terminal`, and no other."""
