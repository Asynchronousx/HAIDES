"""The `shell` part of the pushed state: what the drawer under the session draws. Pure.

Whether a shell runs for the selected session, the history its widget keeps (`model.settings.SHELL_SCROLLBACK`), the
words the drawer says where it shows no shell, and the last thing the shells said in words (a refusal of the `shell`
command, a program that could not start or ended at once). Nothing typed or shown in a shell is ever in it.

A session may run two shells side by side (`model.shell_pair`). The backend pushes the part built by
`shell_pair_state`, which adds to the five fields the places that run a shell in the order they are drawn, the place
that has the keys, and the words of the drawer's «+» and «✕». The empty state keeps the five fields alone
(`empty_shell`): the added ones are absent until the shells push their first part, and a page reads them as none.
"""
from __future__ import annotations

from typing import NotRequired, TypedDict                                    # a JSON shape; fields added later

from ade.model.settings import SHELL_SCROLLBACK                              # the widget's history, in lines
from ade.model.shell_pair import ADD_WORDS, END_ARMED, END_WORDS, Pair, can_open  # two shells side by side

NO_SHELL_WORDS = "no shell here: ↵ or a click starts one"                   # the drawer shown, the session without one


class ShellState(TypedDict):
    """The drawer's facts, as the page receives them."""
    running: bool                                                            # a shell runs for the selected session
    session: str | None                                                      # that session's key; None: none selected
    scrollback: int                                                          # lines the drawer's widget keeps
    words: str | None                                                        # what the drawer says with no shell
    note: str | None                                                         # the last refusal or end, in words
    slots: NotRequired[list[int]]                                            # the places running a shell, left to right
    focus: NotRequired[int | None]                                           # the place whose widget has the keys
    add_words: NotRequired[str | None]                                       # the «+»'s hint; None: no «+» drawn
    end_words: NotRequired[str]                                              # each «✕»'s hint
    end_armed: NotRequired[str]                                              # a «✕» pressed once says this


def shell_state(running: bool, session: str | None, note: str | None = None) -> ShellState:
    """The part for the selected session `session` (None: none selected): its shell runs or not, and `note`."""
    words = None if running or session is None else NO_SHELL_WORDS           # said only where a shell could start
    return ShellState(running=running, session=session, scrollback=SHELL_SCROLLBACK, words=words, note=note)


def shell_pair_state(pair: Pair, session: str | None, note: str | None = None) -> ShellState:
    """The part for the selected session `session` whose shells are `pair`: the five fields of `shell_state` (a shell
    runs when one place does), then the places in their drawn order, the focus, and the two controls' words."""
    part = shell_state(bool(pair.order), session, note)                      # today's five fields
    part.update(slots=list(pair.order), focus=pair.focus,                    # where each shell is drawn, the keys
                add_words=ADD_WORDS if can_open(pair) else None, end_words=END_WORDS, end_armed=END_ARMED)
    return part                                                              # pushed by `usecases.shell`


def empty_shell() -> ShellState:
    """The part of a backend that runs no shell and has nothing selected."""
    return shell_state(False, None)                                          # nothing to draw
