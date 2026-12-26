"""The shapes of the history and the filter in what the page receives, in a module of their own (`model/state.py`
would pass its budget): a hidden entry as the history and the filter draw
it, and the filter's results. Pure: built from values; `model/state` imports the types.
"""
from __future__ import annotations

from pathlib import PurePosixPath                                            # a folder's name, lexically
from typing import NotRequired, TypedDict                                    # JSON shapes

from ade.model.record import Entry                                           # a hidden entry
from ade.model.session import waited_words                                   # a span of time, in words
from ade.model.session_name import shown_name                                # what a session is called
from ade.model.source import source_of                                       # whose session it was


class HiddenState(TypedDict):
    """A hidden session, as the history (and the filter's `history` part) draws it: `name · folder · since`."""
    session_id: str                                                          # the conversation: what `restore` takes
    name: str                                                                # what it was called (`model/session_name`)
    folder: str                                                              # its folder's name
    since: str                                                               # how long ago it was hidden: `2h ago`, `just now`
    prompt: str | None                                                       # its first prompt's opening words (the history's)
    source: NotRequired[str]                                                 # whose it was, as a row's


class FolderOffer(TypedDict):
    """A folder offered in the filter's line (`model.search.folder_offer`): `<label> · n sessions`."""
    path: str                                                                # its first row's `cwd`: what the page sends back
    label: str                                                               # its name, else its parent's and its name
    sessions: int                                                            # its rows drawn, asleep ones included


class FolderChosen(TypedDict):
    """The folder chosen in the filter's line, as the line draws it."""
    path: str                                                                # its first row's `cwd`, else as chosen
    label: str                                                               # as the offer wrote it


class SearchState(TypedDict):
    """The filter's results: put at every publish of the list and at every `filter`, `filter-folder`,
    `filter-working` and `filter-leading`."""
    text: str | None                                                         # the view's filter: None closed, "" open
    keys: list[str]                                                          # the drawn rows that match, in the list's order
    hidden: list[HiddenState]                                                # the hidden entries that match, last hidden first
    count: str                                                               # `n of m` while open; "" closed
    folders: list[FolderOffer]                                               # the folders: six at most; none, none drawn
    folders_more: int                                                        # the folders beyond those
    folders_rest: list[FolderOffer]                                          # those folders, in order, sixty at most
    folder: FolderChosen | None                                              # the folder chosen; None: every folder
    working: int                                                             # the rows «Working» offers; 0: no line
    leading: int                                                             # the rows «Leading» offers; 0: no line


def since_words(seconds: float) -> str:
    """How long ago, in words: `just now` under a minute (or for an instant the clock places in the future), else
    `model.session.waited_words` and `ago` (`3m ago`, `2h ago`, `5d ago`)."""
    words = waited_words(seconds)                                            # rounded down, as a wait is
    return f"{words} ago" if words else "just now"                           # never empty


def hidden_state(entry: Entry, now: float, prompt: str | None = None) -> HiddenState:
    """A hidden entry as drawn at `now` (the wall clock: the model reads none), with its first prompt's words or None."""
    folder = PurePosixPath(entry.cwd).name or entry.cwd                      # as a row's second line names it
    since = since_words(now - (entry.hidden_at if entry.hidden_at is not None else now))  # since it was hidden
    whose = source_of(entry.session_id)                                      # its name says it (`model.merge.past`)
    return HiddenState(session_id=entry.session_id, name=shown_name(entry), folder=folder,  # as the list called it
                       since=since, prompt=prompt, **({"source": whose} if whose else {}))  # drawn as it is


def empty_search() -> SearchState:
    """The results while the filter's line is closed: nothing."""
    return SearchState(text=None, keys=[], hidden=[], count="", folders=[], folders_more=0,
                       folder=None, folders_rest=[], working=0, leading=0)             # nothing
