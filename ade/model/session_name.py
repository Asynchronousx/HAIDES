"""What a session is called wherever the app names one: the list, the line over the session, a notice, the history, the
sessions that run elsewhere, the past conversations. One rule, for every CLI. Pure.

The name the person gave it first (`label`: nothing replaces it), then the one its CLI gives it, and while it has
neither, the first signs of its id. Never its folder's name: three sessions of one folder would look the same, and the
folder stands beside the name in every list. The id is the one the row has had since its start (`Row.id`: Claude Code's
short one, the app's own for a CLI that tells its own late or never), so that what a person reads stays when another id
is learnt, or when a `/clear` gives the row another conversation.
"""
from __future__ import annotations

from ade.model.paths import folder_name                                      # a folder's name, as a row writes it
from ade.model.record import Entry                                           # a session the app keeps
from ade.model.row import Row                                                # a session of the list
from ade.model.source import split_key                                       # an id without its source's
from ade.model.turning import straight                                       # what turns the words after it, left out

ID_SHOWN = 8                                                                 # the signs of an id a person reads


def given_name(one: Row | Entry) -> str | None:
    """The name somebody gave it, the person before its CLI; None: nobody has yet. No sign in it turns the line round
    that names it."""
    return straight(one.label or one.name or "") or None                     # an empty one is none


def kept_name(row: Row) -> str | None:
    """What a session is to be called once it is opened again, so that it keeps its name: the person's own, else the one
    its CLI gave it, which would call it by its id from then on (Claude Code 2.1.358). None: it has none, or one that
    no line can carry."""
    if row.label or row.said_name:                                           # a program's own words are no name of its
        return row.label
    name = " ".join((row.name or "").split())                                # one line of it
    unnamed = not name or name in (row.id, row.key) or (row.session_id or "").startswith(name)  # an id is none
    return None if unnamed or name.startswith("-") or not name.isprintable() else name


def short_id(conversation: str) -> str:
    """The first signs of a conversation's id, whichever source it is of."""
    return split_key(conversation)[1][:ID_SHOWN]                             # never the account's


def shown_name(one: Row | Entry) -> str:
    """What it is called; never empty."""
    name = given_name(one)
    if name is not None:                                                     # it has one
        return name
    if one.id or one.session_id:                                             # the row's own, else its conversation's
        return one.id[:ID_SHOWN] if one.id else short_id(one.session_id)
    return split_key(one.key)[1]                                             # `pid:4242`, whole: a row of no conversation
    #                                                                          yet, known by its process alone


def notice_name(row: Row) -> str:
    """What a notice calls it, where no list stands beside it: with its folder when an id is all there is (`3cc41e53 in
    shop`)."""
    name = shown_name(row)
    return name if given_name(row) is not None else f"{name} in {folder_name(row.cwd)}"  # an id alone says nothing
