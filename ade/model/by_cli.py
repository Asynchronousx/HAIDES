"""The session list under one heading for each CLI (the person: «shouldn't we have just ONE sitting somewhere to
differentiate them? someone could want to see all the sessions grouped»). Pure.

A heading is one more kind of group for the page (`model.groups.GroupState`), made of what is there at each push and
never kept: one for each account that has a session, told apart by its name, or by its number where nobody named it (the
row of signs, `js/cli_units`, has one for all the accounts of a CLI); two or more CLIs that nobody drew a sign for stand
together under one, «Others». They stand as the person put them (`cli_order`, a part of the view), those never moved
after them in the accounts' order.

Under each the person's own order holds, the one there is, with its groups: the pinned first, then as moved by hand, then
newest first. A group with sessions of two CLIs stands under both headings, each part with its own sessions: one group in
two places, so each part has an id of its own (`part_id`), which every command takes for the group (`whole_id`).

A heading's id begins as no hand-made group's does (`model.groups.ID`), and what follows is an account's id, which holds
no colon (`model.source.is_id`), or that of «Others». Which headings are folded is a part of the view too (`folded_clis`).
"""
from __future__ import annotations

from dataclasses import dataclass                                            # a heading
from typing import Collection, Mapping, Sequence                             # read-only inputs

from ade.model.groups import (ID as GROUP, Group, GroupState, arranged as in_groups, drawn_groups,  # the groups; the one
                              group_of, state_of)                            # order; what the page receives
from ade.model.order import AFTER                                            # a neighbour's side
from ade.model.order import Numbers                                          # the numbers by hand, the pins
from ade.model.session import Row                                            # a session
from ade.model.source import Source, conversation_of, source_of              # an account; whose a row is

ID = "cli:"                                                                  # an id's beginning: no hand-made group's
OTHERS = ":others"                                                           # the sign of several CLIs: no account's id
OTHERS_NAME = "Others"                                                       # as a person reads it
PART = "@"                                                                   # between a group and the heading over a part of it
ITSELF = "group-move: a heading cannot be its own neighbour: nothing was moved"  # said


@dataclass(frozen=True)
class Heading:
    """One heading: a sign of the row, and what stands under it."""
    id: str                                                                  # `cli:<account>`, `cli::others`
    name: str                                                                # the CLI's, as its maker writes it
    sources: tuple[str, ...]                                                 # the accounts under it, by their ids


def is_heading(id: str) -> bool:
    """Whether a group's id is a heading's."""
    return id.startswith(ID)                                                 # a group made by hand begins otherwise


def part_id(group: str, heading: str) -> str:
    """The id of the part of a group that stands under a heading: `group:3@cli:codex`."""
    return f"{group}{PART}{heading}"                                         # one place, one id


def whole_id(id: str) -> str:
    """The group a part's id stands for; any other id, or a name, as it is."""
    return id.partition(PART + ID)[0] if id.startswith(GROUP) else id        # an account's id may hold the sign too


def headings(rows: Sequence[Row], sources: Sequence[Source], hidden: Collection[str],
             order: Sequence[str] = ()) -> tuple[Heading, ...]:
    """The headings over `rows`, every session the person sees, as `order` has them, then in the accounts' order: one with
    one CLI too, so that the choice is seen. None while no session is listed (those of no account in `hidden`)."""
    held = {source_of(row.key) for row in rows}                              # the accounts with a session
    mine = [one for one in sources if one.id in held]                        # each of them, in the accounts' order
    names = {one.cli: one.cli_label or one.label for one in reversed(sources)}  # a CLI's name: its first account says it
    bare = {one.cli for one in mine if one.sign is None}                     # the CLIs that nobody drew a sign for
    joined = tuple(one.id for one in mine if one.cli in bare and len(bare) > 1)  # one alone stands by itself
    out = [Heading(ID + one.id, names[one.cli], (one.id,)) for one in mine if one.id not in joined]  # in their order
    if joined:                                                               # the last one
        out.append(Heading(ID + OTHERS, OTHERS_NAME, joined))                # all of them
    if not seen_of(out, hidden):                                             # every one left out, or none there
        return ()                                                            # none at all
    place = {id: at for at, id in enumerate(order)}                          # where a hand put each
    return tuple(sorted(out, key=lambda one: place.get(one.id, len(place))))  # stable: the others after them


def seen_of(heads: Sequence[Heading], hidden: Collection[str]) -> list[str]:
    """The headings with an account that is not left out, by their ids: those the person sees."""
    return [one.id for one in heads if not set(one.sources) <= set(hidden)]  # with a session in the list


def moved(order: Sequence[str], heads: Sequence[Heading], hidden: Collection[str], id: str, neighbour: str,
          side: str) -> tuple[str, ...]:
    """The headings' order once `id` stands on `side` of `neighbour`, both of `heads`. One not in sight keeps its place
    after the one it followed. `ValueError` in words for its own neighbour."""
    if id == neighbour:                                                      # the same one
        raise ValueError(ITSELF)                                             # said
    line = [one for one in (*order, *(each.id for each in heads if each.id not in order)) if one != id]  # without it
    at, seen = line.index(neighbour) + (1 if side == AFTER else 0), seen_of(heads, hidden)  # beside it; who is in sight
    while side == AFTER and at < len(line) and line[at] not in seen:         # those that follow it unseen
        at += 1                                                              # go on doing so
    return (*line[:at], id, *line[at:])                                      # there


def ordered(rows: Sequence[Row], numbers: Numbers, heads: Sequence[Heading],
            groups: Sequence[Group] = ()) -> tuple[Row, ...]:
    """`rows` under their headings, each heading's in the person's own order: a group's sessions stand together there."""
    place = {source: at for at, one in enumerate(heads) for source in one.sources}  # an account → its heading's
    own = in_groups(rows, numbers, groups)                                   # the one order
    return tuple(sorted(own, key=lambda row: place.get(source_of(row.key), len(heads))))  # stable


def heads_state(heads: Sequence[Heading], folded: Collection[str], rows: Sequence[Row] = (),
                groups: Sequence[Group] = ()) -> list[GroupState]:
    """The headings as the page receives them: groups that name their accounts, each before the parts of the groups that
    have a session of `rows` (in the drawn order) under it; what is said of a part is the whole group's."""
    out = []                                                                 # from the top
    for one in heads:                                                        # in the drawn order
        out.append(GroupState(id=one.id, name=one.name, folded=one.id in folded, pinned=False, sources=list(one.sources)))
        mine = [row for row in rows if source_of(row.key) in one.sources]    # its sessions
        out += [GroupState(**{**state_of(each, rows), "id": part_id(each.id, one.id), "under": one.id})
                for each in drawn_groups(mine, groups)]                      # a part of each
    return out                                                               # as drawn


def under(rows: Sequence[Row], heads: Sequence[Heading], groups: Sequence[Group] = ()) -> Mapping[str, str]:
    """What each row stands under: a row's key → the id of its group's part there, or of the heading alone."""
    of = {source: one.id for one in heads for source in one.sources}         # an account → its heading
    out = {}                                                                 # one known by its process too
    for row in rows:                                                         # each
        head, group = of.get(source_of(row.key)), group_of(conversation_of(row), groups)  # both, or one
        if head is not None:                                                 # an account that has a heading
            out[row.key] = head if group is None else part_id(group.id, head)  # its part, or loose under it
    return out                                                               # by key


def folds(folded: Collection[str], id: str, on: bool) -> tuple[str, ...]:
    """The folded headings with one more, or without it; the others as they were."""
    others = set(folded) - {id}                                              # all but that one
    return tuple(sorted(others | {id} if on else others))                    # one order


def folds_from(value: object) -> tuple[str, ...]:
    """The folded headings a layout file holds; whatever is no heading's id is dropped."""
    return tuple(sorted(order_from(value)))                                  # one order


def order_from(value: object) -> tuple[str, ...]:
    """The headings' order a layout file holds, each once; whatever is no heading's id is dropped."""
    if not isinstance(value, list):                                          # another shape, or an older build's
        return ()                                                            # none moved, or every one open
    return tuple(dict.fromkeys(id for id in value if isinstance(id, str) and is_heading(id)))  # as it stands
