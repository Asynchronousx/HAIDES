"""What narrows the list, as transitions of the shared view (`model.view.View`). Pure. Two things do, each on its own,
and the list holds what both leave:
- the filter's line: words, and one thing beside them that is shown alone, a folder, «Working» or «Leading». Never two of
  these at a time: choosing one lets the others go and opens the line;
- the accounts left out, by the row of the CLIs' signs. Leaving one out opens the row; closing it keeps the choice, and the
  robot that opens it says so (`js/cli_row`).
The rows each of them keeps are `model.search`'s; when one is let go by itself, `usecases.search`'s. A part of the view,
never of the layout: closed at every start.
"""
from __future__ import annotations

from dataclasses import replace                                              # a transition: a new view
from typing import Iterable                                                  # accounts, in any order

from ade.model.view import View                                              # the shared view

FILTER_MAX = 200                                                             # the filter's characters at most


def set_filter(view: View, text: str | None) -> View:
    """The filter's line: `text` as typed (`""` the line open with nothing typed), or None (closed: what it shows alone
    goes too). Over `FILTER_MAX` characters: `ValueError` in words."""
    if text is None:                                                         # closed: the whole list
        return replace(_every(view), filter=None)                            # nothing of it stays
    if len(text) > FILTER_MAX:                                               # a pasted page is no filter
        raise ValueError(f"filter: at most {FILTER_MAX} characters, not {len(text)}")
    return replace(view, filter=text)                                        # as typed


def set_only_folder(view: View, folder: str | None) -> View:
    """The filter's one folder, as the person reads it (`~/work/api`), alone; None lets it go, the line as it was."""
    return replace(view if folder is None else _every(view), only_folder=folder)  # the others go with a new one


def set_cli_row(view: View, on: bool) -> View:
    """The row of the CLIs' signs, open or closed; what it leaves out as it was."""
    return replace(view, cli_row=on)                                         # the choice stays


def set_hidden_sources(view: View, ids: Iterable[str]) -> View:
    """The accounts left out of the list, by their ids (`""` the first one's); one more than before opens the
    row, fewer leave it as it was."""
    hidden = tuple(sorted(set(ids)))                                         # one order, whatever was pressed first
    return replace(view, hidden_sources=hidden, cli_row=view.cli_row or bool(set(hidden) - set(view.hidden_sources)))


def set_only_working(view: View, on: bool, kept: str | None = None) -> View:
    """The filter's «Working», alone; `kept` is the selected row it goes on drawing once at rest
    (`usecases.search`). False lets it go, the line as it was."""
    return replace(_every(view) if on else view, only_working=on, kept=kept if on else None)  # and the row with it


def set_only_leading(view: View, on: bool, kept: str | None = None) -> View:
    """The filter's «Leading», alone; `kept` as for «Working». False lets it go, the line as it was."""
    return replace(_every(view) if on else view, only_leading=on, kept=kept if on else None)


def _every(view: View) -> View:
    """None shown alone, the line open and its words kept: what each of them starts from."""
    return replace(view, only_folder=None, only_working=False, only_leading=False, kept=None, filter=view.filter or "")
