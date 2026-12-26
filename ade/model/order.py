"""The order of the session list put by hand (the person: «dragging the session up and down to change their position in
the session list»). Pure.

Every row has a place by nature: the start first seen for it, newest on top (`model.session.order_rows`). A row moved by
hand gets ONE number of its own, in the same measure (milliseconds), that stands between those of its two new
neighbours; nothing else is stored and no other row changes. So a session started later still comes on top, a list
nobody put in order is `order_rows`' to the letter, and whatever shows only some of the rows shows them in the same
order. Among the pinned rows (`model.pin`) the number is the pin's own instant, in seconds.

A move names a neighbour («before this one», «after that one»), never an index, so that a list that changed meanwhile
cannot put the row elsewhere. A row moved to where its own start would put it holds no number any more, and a list
moved back into its natural order holds none. When two neighbours leave no room for a number between them (a gap halved
about a dozen times, or two rows of the same start), the rows around the gap get new numbers, as few of them as leave
each a millisecond.

A number belongs to a conversation, as a pin does (`model.record.Entry.place`), and to that of one source alone
(`model.source.conversation_of`): two accounts may hold one of the same id. A row known by its process only takes none:
it is never moved, but it may be a move's neighbour. The rows of several sources stand in one order, and no place is
ever counted: those of a source not read yet come back where they were.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # what a move changes
from math import floor                                                       # the millisecond a session starts in
from typing import Mapping, NamedTuple, Sequence                             # read-only inputs

from ade.model.pin import is_pinned, pinned_first                            # the pinned rows first
from ade.model.session import Row, first_start                              # a row; its place by nature
from ade.model.source import conversation_of, source_of, split_key           # whose conversation a number is of

BEFORE, AFTER = "before", "after"                                            # the neighbour's two sides
ROOM_MS, ROOM_S = 1.0, 0.001                                                 # what new numbers leave each row
STEP_MS, STEP_S = 1000.0, 1.0                                                # under the last row: a second
NO_CONVERSATION = ("move: {key} names no conversation (a row known by its process only): nothing was "  # a `pid:` row
                   "moved")                                                  # said as `pin` says it
ITSELF = "move: {key} cannot be its own neighbour: nothing was moved"        # one session named twice
NO_ROOM = ("move: the two neighbours started at the same instant and are known by their process only, so that no "
           "session can stand between them: nothing was moved")              # neither takes a number


class Numbers(NamedTuple):
    """What the list is ordered by besides the rows' own starts, by conversation."""
    places: Mapping[str, float]                                              # the numbers given by hand (ms)
    pins: Mapping[str, float]                                                # the pins' instants (s): `record.pins`


@dataclass(frozen=True)
class Move:
    """What one move changes, by conversation; both empty: the row stands there already."""
    places: Mapping[str, float | None]                                       # a number by hand; None: its own start
    pins: Mapping[str, float | None]                                         # a pin's instant; None: not pinned


class _Spot(NamedTuple):
    """One row of a group, as the order reads it."""
    name: str | None                                                         # its conversation; None: takes no number
    number: float                                                            # what it is ordered by, newest first
    key: str                                                                 # the tie-break


def number(row: Row, places: Mapping[str, float]) -> float:
    """What a row that is not pinned is ordered by: its number by hand, else the start first seen for it."""
    by_hand = places.get(str(conversation_of(row))) if row.session_id else None  # its conversation's, if any
    return first_start(row) if by_hand is None else by_hand                  # milliseconds either way


def in_order(rows: Sequence[Row], numbers: Numbers) -> tuple[Row, ...]:
    """The rows as the person sees them: the pinned first (`model.pin.pinned_first`), then every other row by its
    `number`, newest first, the key as tie-break: `order_rows`' order when no row holds a number by hand."""
    ordered = sorted(rows, key=lambda row: (-number(row, numbers.places), row.key))  # by hand, else by nature
    return pinned_first(ordered, numbers.pins)                               # the pinned above every other row


def by_hand(row: Row, numbers: Numbers) -> bool:
    """Whether `row` stands where a hand put it: it holds a number and is not pinned (a pinned row keeps its number for
    the day it is unpinned)."""
    return conversation_of(row) in numbers.places and not is_pinned(row, numbers.pins)  # its number is in use


def refusal(row: Row) -> str | None:
    """Why `row` may not be moved, in words, or None: a row keyed by its process names no conversation."""
    return None if row.session_id else NO_CONVERSATION.format(key=row.key)   # only a conversation holds a number


def moved(rows: Sequence[Row], row: Row, neighbour: Row, side: str, pinned: bool | None, numbers: Numbers,
          now: float, *, whole: bool = True) -> Move:
    """What moves `row` (one that names a conversation) to `side` of `neighbour` among `rows`, those the person sees.
    `pinned`: whether it ends among the pinned rows (None: as the neighbour is); a neighbour of the other group puts it
    at the end of its own that is on that side. `now` is the pin's instant at the very top. `whole`: whether every
    source's list was read, so that no row is missing from `rows`. `ValueError` in words for a row named as its own
    neighbour, and for a gap no number fits in."""
    pins, name = numbers.pins, str(conversation_of(row))                     # short; the conversation moved
    if neighbour.key == row.key or conversation_of(neighbour) == name:       # the same session
        raise ValueError(ITSELF.format(key=row.key))                         # said
    to = is_pinned(neighbour, pins) if pinned is None else pinned            # the group it ends in
    group = [r for r in in_order(rows, numbers) if is_pinned(r, pins) is to]  # that group, as it stands
    others = [r for r in group if conversation_of(r) != name]                # without the row (nor its twin of a bring)
    at = _index(others, neighbour, side, to)                                 # its place among them
    if is_pinned(row, pins) is to and at == _above(group, row, name):        # as many above it already
        return Move({}, {})                                                  # it stands there
    ordered_by = (lambda r: pins[str(conversation_of(r))]) if to else (lambda r: number(r, numbers.places))  # its number
    spots = [_Spot(conversation_of(r), ordered_by(r), r.key) for r in others]  # as they stand
    if to:                                                                   # among the pinned: the pin's instant
        return Move({}, _pin_numbers(spots, at, name, now))                  # its number by hand kept, for the unpin
    given = _place_numbers(spots, at, row)                                   # one number, or a few
    given = _tidy([*others, row], given, numbers.places) if whole else given  # a row not read yet may stand between two
    return Move(given, {name: None} if is_pinned(row, pins) else {})         # and no pin any more


def by_source(change: Move) -> dict[str, Move]:
    """`change` as each source's own record keeps it: a source's id → what changes there, each conversation under the id
    that source knows it by."""
    def mine(given: Mapping[str, float | None], source: str) -> dict[str, float | None]:
        """What is given to the conversations of `source`."""
        return {split_key(name)[1]: at for name, at in given.items() if source_of(name) == source}  # its own ids
    sources = dict.fromkeys(source_of(name) for name in (*change.places, *change.pins))  # each once
    return {source: Move(mine(change.places, source), mine(change.pins, source)) for source in sources}


def _above(group: Sequence[Row], row: Row, name: str) -> int:
    """How many rows of other conversations than `name` stand above `row` in its group."""
    keys = [r.key for r in group]                                            # in order
    return sum(1 for r in group[:keys.index(row.key)] if conversation_of(r) != name)  # its place without itself


def _index(others: Sequence[Row], neighbour: Row, side: str, to: bool) -> int:
    """Where the moved row stands among `others`, the group it goes to: beside the neighbour; when the neighbour is of
    the other group, at the end nearest to it (the pinned stand above: the last pinned place, or the first other)."""
    keys = [r.key for r in others]                                           # the group's rows
    if neighbour.key in keys:                                                # the neighbour is one of them
        return keys.index(neighbour.key) + (1 if side == AFTER else 0)       # under it, or over it
    return len(others) if to else 0                                          # the last pinned, or the first other


def _place_numbers(spots: Sequence[_Spot], at: int, row: Row) -> dict[str, float | None]:
    """The moved row's number at `at` among the rows that are not pinned: none when its own start already puts it
    there; at the top, under the next whole millisecond, where every later session starts."""
    name = str(conversation_of(row))                                         # whose number it is
    own = _Spot(name, first_start(row), row.key)                             # by nature
    above, below = spots[at - 1] if at else None, spots[at] if at < len(spots) else None  # its new neighbours
    if (above is None or _rank(above) < _rank(own)) and (below is None or _rank(own) < _rank(below)):  # fits
        return {name: None}                                                  # back to nature
    return dict(_numbers(spots, at, name, floor(spots[0].number) + 1, (STEP_MS, ROOM_MS)))  # one, or a few


def _pin_numbers(spots: Sequence[_Spot], at: int, name: str, now: float) -> dict[str, float | None]:
    """The moved row's pin at `at` among the pinned rows: at the very top the instant `now`, as a new pin's (or over
    the first one, when the clock was set back)."""
    if not at:                                                               # the very top
        return {name: max(now, spots[0].number + ROOM_S) if spots else now}  # as pinned now
    return dict(_numbers(spots, at, name, spots[0].number + ROOM_S, (STEP_S, ROOM_S)))  # between two pins


def _rank(spot: _Spot) -> tuple[float, str]:
    """A row's place in the order: by its number, newest first, then by its key."""
    return -spot.number, spot.key                                            # as `in_order` sorts


def _numbers(spots: Sequence[_Spot], at: int, name: str, ceiling: float,
             measure: tuple[float, float]) -> dict[str, float]:
    """The number of the conversation `name` at `at` among `spots` (the group without it): the middle of its two
    neighbours', `ceiling` standing above the first and a step (`measure`: the step, the room) under the last; when
    the middle is not between them, the numbers of the rows around the gap (`_spread`)."""
    step, room = measure                                                     # under the last; what a spread leaves
    high = spots[at - 1].number if at else ceiling                           # over it
    low = spots[at].number if at < len(spots) else high - 2 * step           # under it
    middle = (high + low) / 2                                                # between the two
    return {name: middle} if low < middle < high else _spread(spots, at, name, ceiling, room)  # one, or a few


def _spread(spots: Sequence[_Spot], at: int, name: str, ceiling: float, room: float) -> dict[str, float]:
    """New numbers, evenly apart, for the conversation `name` at `at` among `spots` and for the rows around it: the
    window grows one row up and one down at a time until each of its rows has `room`, and never over a row that takes
    no number. `ValueError` in words when that leaves no room at all."""
    line = [*spots[:at], _Spot(name, 0.0, ""), *spots[at:]]                  # the group, the moved row in its place
    first = last = at                                                        # the window: the moved row alone
    while True:                                                              # one row more at each side, at most all
        count = last - first + 1                                             # its rows
        high = line[first - 1].number if first else ceiling                  # what stands over it
        low = line[last + 1].number if last + 1 < len(line) else high - 2 * room * (count + 1)  # under it, or open
        up = first > 0 and line[first - 1].name is not None                  # the row over it may take a number
        down = last + 1 < len(line) and line[last + 1].name is not None      # and the row under it
        if high - low >= room * (count + 1) or not (up or down):             # room for all, or nowhere to grow
            break                                                            # the window stands
        first, last = first - up, last + down                                # one more at each side that may
    apart = (high - low) / (count + 1)                                       # evenly
    values = [high - apart * (i + 1) for i in range(count)]                  # from the top
    if any(a <= b for a, b in zip([high, *values], [*values, low])):         # two of the same number
        raise ValueError(NO_ROOM)                                            # said; nothing changes
    return {str(line[first + i].name): value for i, value in enumerate(values)}  # by conversation


def _tidy(group: Sequence[Row], given: Mapping[str, float | None],
          places: Mapping[str, float]) -> dict[str, float | None]:
    """`given`, or, when the group then stands in its natural order, None for each of its rows that would hold a
    number: a list put back as it was holds none."""
    after = {name: at for name, at in {**places, **given}.items() if at is not None}  # as the move leaves them
    held = [str(conversation_of(row)) for row in group if conversation_of(row) in after]  # those that hold a number
    by_nature, by_number = ([r.key for r in in_order(group, Numbers(p, {}))] for p in ({}, after))  # the two orders
    if by_nature != by_number:                                               # put in order by hand
        return dict(given)                                                   # as given
    return {**given, **dict.fromkeys(held)}                                  # nothing left by hand
