"""Groups in the session list, made by hand (the person: «on session drag onto another, it creates a folder that groups
them; quite useful to group sessions by type directly onto the left bar»). Pure.

A group is ordered as if it were ONE row of the list: a stand-in row whose conversation is the group's id takes part in
`model.order`, unchanged, with its own number (`Group.place`) and its own pin. Its sessions stand together in its place,
in the order of `members`; none of them holds a pin or a number of its own. `arranged` is the drawn order of every row:
whoever reads the list's order (its numbers, the switcher, `w`, the notices) follows it and knows nothing of groups.

A member is a conversation, named across the sources (`model.source.conversation_of`): sessions of several CLIs and
accounts may share a group, and a row known by its process only is never in one. A member with no row now (hidden, or of
a source not read yet) keeps its place; a group with no row to draw is not drawn; a group with no member is gone.

Every act gives an `Arranged`: the groups as they are after it, and the numbers and pins that the records must change
(`model.order.Move`). While there is a group no number is «tidied» away (`moved(…, whole=False)`).
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # a group; a group changed
from typing import Collection, Mapping, NamedTuple, NotRequired, Sequence, TypedDict  # read-only inputs; what is pushed

from ade.model.order import AFTER, BEFORE, ITSELF, Move, Numbers, in_order, moved, number  # the one rule of the order
from ade.model.pin import is_pinned                                          # among the pinned ones
from ade.model.session import Row, first_start                              # a session; its place by nature
from ade.model.source import SEPARATOR, conversation_of                      # whose conversation; never in an id

ID = "group:"                                                                # an id's beginning: no conversation's
NAME_MAX = 60                                                                # characters of a name
NONE = "none"                                                                # `into`: in no group
STANDS_FOR = "group"                                                         # the stand-in row's kind: never drawn


@dataclass(frozen=True)
class Group:
    """One group, as it is kept."""
    id: str                                                                  # `group:<n>`, the app's own
    name: str                                                                # as the person reads it
    members: tuple[str, ...]                                                 # conversations, in the order drawn
    place: float                                                             # as a row's number by hand (ms)
    pin: float | None = None                                                 # wall-clock seconds; None: not pinned
    folded: bool = False                                                     # its line alone is drawn


class GroupState(TypedDict):
    """A group as the page receives it, only while it has a row; its count and its states are read off its rows."""
    id: str
    name: str
    folded: bool
    pinned: bool
    placed: NotRequired[bool]                                                # by hand: it, or a session in it; left out: not
    sources: NotRequired[list[str]]                                          # on a heading of a CLI (`model/by_cli`): the
                                                                             # accounts under it; left out: made by hand
    under: NotRequired[str]                                                  # by CLI: the heading over this part of the
                                                                             # group; left out: the list has no headings


class Arranged(NamedTuple):
    """What an act leaves: every group, and what the records change."""
    groups: tuple[Group, ...]                                                # all of them, in no order
    change: Move = Move({}, {})                                              # numbers and pins, by conversation


class List(NamedTuple):
    """What an act reads: the rows the person sees, the records' numbers, the groups."""
    rows: Sequence[Row]                                                      # listed and drawn
    numbers: Numbers                                                         # the records' own
    groups: Sequence[Group]                                                  # as they are
    whole: bool = False                                                      # no source's list is missing
    left_out: Collection[str] = frozenset()                                  # the rows a person has left out of sight, by
                                                                             # key: each keeps its place after the one it
                                                                             # followed, whatever is put after that one


def group_of(name: str | None, groups: Sequence[Group]) -> Group | None:
    """The group the conversation `name` is in, or None."""
    return next((g for g in groups if name in g.members), None)              # one at most


def find(groups: Sequence[Group], id: str) -> Group:
    """The group `id` names (its id, or its name when one alone has it); `LookupError` in words for none."""
    found = [g for g in groups if g.id == id] or [g for g in groups if g.name == id]  # the id first
    if len(found) != 1:                                                      # none, or several of one name
        raise LookupError(f"no one group is named {id!r}" if found else f"no group is named {id!r}")  # said
    return found[0]                                                          # that one


def arranged(rows: Sequence[Row], numbers: Numbers, groups: Sequence[Group]) -> tuple[Row, ...]:
    """`rows` in the drawn order, each group's together at the group's place; with no group, `in_order`'s."""
    if not groups:                                                           # a list with none is what it was
        return in_order(rows, numbers)                                       # to the letter
    inside = _inside(rows, groups)                                           # each group's rows, in its order
    out: list[Row] = []                                                      # from the top
    for unit in in_order(_units(rows, groups), _with(numbers, groups)):      # loose rows and stand-ins
        out += inside.get(unit.key, (unit,))                                 # a group's rows, or the row
    return tuple(out)                                                        # every row once


def state_of(group: Group, rows: Sequence[Row]) -> GroupState:
    """The group as the page receives it; `rows`: all those the person sees."""
    return GroupState(id=group.id, name=group.name, folded=group.folded, pinned=group.pin is not None,
                      **({"placed": True} if by_hand(group, rows) else {}))  # said only when it is so


def drawn_groups(rows: Sequence[Row], groups: Sequence[Group]) -> tuple[Group, ...]:
    """The groups with a row among `rows` (in the drawn order), in that order."""
    held = dict.fromkeys(g.id for row in rows if (g := group_of(conversation_of(row), groups)))  # each once
    return tuple(find(groups, id) for id in held)                            # as drawn


def without_members(numbers: Numbers, groups: Sequence[Group]) -> Numbers:
    """The records' numbers and pins without those of the sessions in a group: what an older build that knows no group
    gave one of them meanwhile says nothing while it is in one."""
    held = {name for g in groups for name in g.members}                      # every session in a group
    return Numbers(*({n: at for n, at in each.items() if n not in held} for each in numbers))  # the loose ones'


def put(now: List, row: Row, neighbour: Row | None, side: str, pinned: bool | None, into: str | None,
        at: float) -> Arranged:
    """`row` put on `side` of `neighbour`. `into`: the id of the group it ends in, `NONE` for none, None: as the
    neighbour is. Into a group: beside a neighbour that is in it, at the end nearest to one that is not, first with
    none. In none: beside the neighbour, or beside the whole group a neighbour is in. `pinned` True takes it to the
    pinned ones, so out of any group. `at`: a pin's instant at the very top."""
    name, there = str(conversation_of(row)), None if neighbour is None else conversation_of(neighbour)  # who; beside
    if there == name:                                                        # the same session
        raise ValueError(ITSELF.format(key=row.key))                         # said
    if into is None and not pinned and neighbour is not None:                # nothing said: as the neighbour is
        into = getattr(group_of(there, now.groups), "id", None)              # its group, or none
    if into not in (None, NONE):                                             # it ends in a group
        if pinned:                                                           # a session in a group holds no pin
            raise ValueError("move: a session in a group is not pinned; pin the group: nothing was moved")  # said
        return _join(now, name, find(now.groups, into), there, side)         # among its sessions
    if neighbour is None:                                                    # nowhere to stand
        raise ValueError("move: name a neighbour, or the group it goes into: nothing was moved")  # said
    other = group_of(there, now.groups)                                      # a neighbour in a group: all of it
    return _loose(now, row, _stand_in(other, now.rows) if other else neighbour, side, pinned, at)  # beside it


def made(now: List, row: Row, target: Row | None, name: str | None, at: float) -> Arranged:
    """`row` grouped with `target`: into the target's group, right under it; or a new group at the target's place, with
    its pin, of the two of them. With no target, a new group of `row` alone, where it stands. `name`: the new group's
    (None: `first_name`)."""
    mine = str(conversation_of(row))                                         # who joins
    if target is not None and conversation_of(target) == mine:               # with itself
        raise ValueError(ITSELF.format(key=row.key).replace("move:", "group:"))  # said
    there = group_of(None if target is None else conversation_of(target), now.groups)  # the target's group
    if there is not None:                                                    # it has one
        return _join(now, mine, there, conversation_of(target), AFTER)       # right under it
    first = out(now, row, at) if target is None and group_of(mine, now.groups) else Arranged(tuple(now.groups))  # loose
    now = List(now.rows, _changed(now.numbers, first.change), first.groups)  # as it then is
    stands = target or row                                                   # whose place the group takes
    held = str(conversation_of(stands))                                      # its conversation
    members = tuple(dict.fromkeys((held, mine)))                             # the target, then the one dropped on it
    group = Group(_free_id(now.groups), checked_name(name) or first_name([stands, row], now.groups), members,
                  number(stands, now.numbers.places), now.numbers.pins.get(held))  # the target's number and pin
    groups = (*_without(now.groups, mine), group)                            # the row left any other
    given = Move(dict.fromkeys(members), dict.fromkeys(members))             # both give up their own
    before = List(now.rows, now.numbers, _without(now.groups, mine) if target else now.groups)  # the row let go
    beside = _beside(before, held, mine)                                     # who stands by the target
    if beside is None:                                                       # nobody: its number is its place
        return Arranged(groups, _joined(first.change, given))                # as it is
    after = List(now.rows, _changed(now.numbers, given), groups)             # with the group in it
    settled = _carry(after, group, *beside, group.pin is not None, at)       # a row of the very same start: past it
    return Arranged(settled.groups, _joined(first.change, given, settled.change))  # all of it


def out(now: List, row: Row, at: float) -> Arranged:
    """`row` taken out of its group: right after the group, pinned as the group is; the last one takes its place."""
    group = group_of(conversation_of(row), now.groups)                       # where it is
    if group is None:                                                        # in none
        raise ValueError(f"ungroup: {row.key} is in no group: nothing was done")  # said
    if len(group.members) > 1:                                               # others stay
        return _loose(now, row, _stand_in(group, now.rows), AFTER, None, at)  # under the last of them
    name = group.members[0]                                                  # the group ends with it
    place = None if first_start(row) == group.place else group.place         # by nature where that is the same
    return Arranged(_without(now.groups, name), Move({name: place}, {name: group.pin}))  # in its place


def ended(now: List, group: Group, at: float) -> Arranged:
    """The group gone, its sessions loose at its place, in their order (a pinned group's: each pinned)."""
    rows = {str(conversation_of(row)): row for row in _inside(now.rows, [group])[group.id]}  # those drawn, in order
    now = now._replace(left_out=())                                          # they stay together, in its place
    left = Arranged(_without(changed(now.groups, group.id, members=tuple(rows))))  # those with no row are let go
    for row in reversed(rows.values()):                                      # the last one first: each right under it
        step = out(List(now.rows, _changed(now.numbers, left.change), left.groups), row, at)  # out of the group
        left = Arranged(step.groups, _joined(left.change, step.change))      # and so on
    return left                                                              # the first took the group's place


def carried(now: List, group: Group, neighbour: Row, side: str, pinned: bool | None, at: float) -> Arranged:
    """The whole group put on `side` of `neighbour`, or of the whole group that one is in."""
    other = group_of(conversation_of(neighbour), now.groups)                 # the neighbour's group
    if other is not None and other.id == group.id:                           # one of its own
        raise ValueError("group-move: a session of the group cannot be its neighbour: nothing was moved")  # said
    return _carry(now, group, _stand_in(other, now.rows) if other else neighbour, side, pinned, at)  # as one row


def changed(groups: Sequence[Group], id: str, **fields: object) -> tuple[Group, ...]:
    """The groups with some fields of one changed."""
    return tuple(replace(g, **fields) if g.id == id else g for g in groups)  # the others as they are


def newest(groups: Sequence[Group], starts: Mapping[str, float]) -> tuple[Group, ...]:
    """Every group where the start of its newest session puts it, its sessions newest first (`starts`, by conversation;
    one with none known stays last); a pin stays."""
    def by_start(group: Group) -> Group:
        """One of them."""
        members = tuple(sorted(group.members, key=lambda n: (-starts.get(n, float("-inf")), n)))  # newest first
        return replace(group, members=members, place=float(starts.get(members[0], group.place)))  # its newest's
    return tuple(map(by_start, groups))                                      # each of them


def by_hand(group: Group, rows: Sequence[Row]) -> bool:
    """Whether a hand put the group, or a session in it, elsewhere than `newest` would: read off the sessions drawn, so a
    group that stands higher than they do is where a hidden one put it."""
    starts = {str(conversation_of(row)): float(first_start(row)) for row in rows}  # of every one drawn
    here = [name for name in group.members if name in starts]                # its own, in their order
    if not here:                                                             # none drawn
        return False                                                         # nothing to say
    top = max(starts[name] for name in here)                                 # the newest one's
    hidden = len(here) < len(group.members)                                  # one of them is not drawn
    return here != sorted(here, key=lambda n: (-starts[n], n)) or not (group.place == top or hidden and group.place > top)


def followed(groups: Sequence[Group], conversations: Mapping[str, str]) -> tuple[Group, ...]:
    """The groups after sessions went on in a new conversation (old → new): the new one stands in the old one's place,
    and leaves any other place it had."""
    if not any(old in g.members for g in groups for old in conversations):   # nothing of theirs
        return tuple(groups)                                                 # as they are
    moving = {old: new for old, new in conversations.items() if group_of(old, groups)}  # those in a group
    bare = _without(groups, *moving.values())                                # a new one stands once
    return tuple(replace(g, members=tuple(moving.get(n, n) for n in g.members)) for g in bare)  # in their places


def with_new(groups: Sequence[Group], beside: str | None, name: str | None) -> tuple[Group, ...]:
    """The groups once `name`, a session just started, stands right under `beside` in that one's group; as they are when
    either is no conversation, `beside` is in none, or `name` is in one already."""
    group = group_of(beside, groups)                                         # where it was started from
    if group is None or name is None or group_of(name, groups) is not None:  # nowhere to put it, or nobody
        return tuple(groups)                                                 # nothing changes
    at = group.members.index(str(beside)) + 1                                # under that one
    return changed(groups, group.id, members=(*group.members[:at], name, *group.members[at:]))  # the others as they are


def pruned(groups: Sequence[Group], gone: Collection[str]) -> tuple[Group, ...]:
    """The groups without the conversations `gone`; one with nobody left is gone too."""
    return _without(groups, *gone)                                           # dropped


def checked_name(text: str | None) -> str | None:
    """A name as typed, in one line, trimmed and cut to `NAME_MAX`; None for nothing."""
    line = " ".join("".join(c if c.isprintable() else " " for c in text or "").split())  # no control character
    return line[:NAME_MAX].rstrip() or None                                  # never empty


def first_name(rows: Sequence[Row], groups: Sequence[Group]) -> str:
    """A new group's name: the folder's own when every one of `rows` runs in it, else «Group n», the first free."""
    folders = {row.cwd.rstrip("/\\") for row in rows}                        # where they run
    own = checked_name(folders.copy().pop().replace("\\", "/").rsplit("/", 1)[-1]) if len(folders) == 1 else None  # its
    if own:                                                                  # one folder
        return own                                                           # `shop`
    taken, n = {g.name for g in groups}, 1                                   # those there are
    while f"Group {n}" in taken:                                             # the first number
        n += 1                                                               # that is free
    return f"Group {n}"                                                      # it


def _join(now: List, name: str, group: Group, beside: str | None, side: str) -> Arranged:
    """`name` in `group`: beside a session of it; at the end nearest to one that is not; first with none. It gives up
    its own number and pin."""
    order = [str(conversation_of(row)) for row in arranged(now.rows, now.numbers, now.groups)]  # as drawn
    rest = [n for n in group.members if n != name]                           # the others of the group
    if beside in rest:                                                       # one of them
        at = rest.index(beside) + (1 if side == AFTER else 0)                # under it, or over it
    else:                                                                    # none, or one outside
        drawn = [order.index(n) for n in rest if n in order]                 # where the group stands
        at = len(rest) if beside in order and drawn and order.index(beside) > drawn[0] else 0  # under it: last
    seen = _seen(now)                                                        # who is in sight
    while side != BEFORE and now.left_out and at < len(rest) and rest[at] not in seen:  # those that follow that one
        at += 1                                                              # unseen go on doing so
    members = (*rest[:at], name, *rest[at:])                                 # in its place
    if members == group.members:                                             # it stands there
        return Arranged(tuple(now.groups))                                   # nothing changes
    bare = [g for g in now.groups if g.id == group.id or name not in g.members or len(g.members) > 1]  # not emptied
    groups = tuple(replace(g, members=members if g.id == group.id else tuple(n for n in g.members if n != name))
                   for g in bare)                                            # it left any other
    return Arranged(groups, Move({name: None}, {name: None}))                # and holds nothing of its own


def _loose(now: List, row: Row, beside: Row, side: str, pinned: bool | None, at: float) -> Arranged:
    """`row` in no group, on `side` of `beside`, a loose row or a stand-in."""
    name = str(conversation_of(row))                                         # who
    units, inside = _units(now.rows, now.groups), group_of(name, now.groups) is not None  # the list as it stands
    whole = now.whole and not now.groups                                     # with a group no number is tidied away
    beside, side = _past(now, name, beside, side, pinned)                    # after those that follow it unseen
    change = moved([*units, row] if inside else units, row, beside, side, pinned, _with(now.numbers, now.groups), at,
                   whole=whole)                                              # the one rule
    if inside:                                                               # it stands by nature unless it is told
        change = Move({name: None, **change.places}, {name: None, **change.pins})  # nothing older of its own
    return _split(_without(now.groups, name), now.rows, change)              # the groups' part, the records'


def _carry(now: List, group: Group, beside: Row, side: str, pinned: bool | None, at: float) -> Arranged:
    """`group` as one row, on `side` of `beside`, a loose row or a stand-in."""
    beside, side = _past(now, group.id, beside, side, pinned)                # after those that follow it unseen
    change = moved(_units(now.rows, now.groups), _stand_in(group, now.rows), beside, side, pinned,
                   _with(now.numbers, now.groups), at, whole=False)          # the one rule
    return _split(now.groups, now.rows, change)                              # the groups' part, the records'


def _seen(now: List) -> set[str | None]:
    """The conversations with a row in sight."""
    return {conversation_of(row) for row in now.rows if row.key not in now.left_out}  # listed, and not left out


def _past(now: List, name: str, beside: Row, side: str, pinned: bool | None) -> tuple[Row, str]:
    """Whom `name` is put beside, and on which side, once nobody that is out of sight loses the one it follows: the last
    of those that stand unseen right after `beside`, or at the top of the kind (pinned or not) that `name` goes to."""
    if not now.left_out:                                                     # everybody is in sight
        return beside, side                                                  # as named
    numbers, seen = _with(now.numbers, now.groups), _seen(now)               # the groups' too; who is in sight
    to = is_pinned(beside, numbers.pins) if pinned is None else pinned       # among the pinned ones, or not
    line = [u for u in in_order(_units(now.rows, now.groups), numbers)
            if is_pinned(u, numbers.pins) is to and conversation_of(u) != name]  # those it will stand among
    keys = [u.key for u in line]                                             # from the top
    if beside.key in keys and side == BEFORE or beside.key not in keys and to:  # right over one; under the last pinned
        return beside, side                                                  # nobody comes between
    at = keys.index(beside.key) + 1 if beside.key in keys else 0             # under it, or the first of its kind
    members = {g.id: g.members for g in now.groups}                          # a group is in sight with one of its own
    unseen = lambda u: u.key in now.left_out if u.key not in members else not seen & set(members[u.key])  # nobody is
    last = beside                                                            # so far
    while at < len(line) and unseen(line[at]):                               # each that follows it
        last, at, side = line[at], at + 1, AFTER                             # it goes on doing so
    return last, side                                                        # the last of them, or the one named


def _beside(now: List, held: str, mine: str) -> tuple[Row, str] | None:
    """Who stands by the unit `held` among those of its own kind (pinned or not), the row `mine` left out: the one over
    it, else the one under it, with the side `held` is on; None: it stands alone."""
    numbers = _with(now.numbers, now.groups)                                 # the groups' too
    kind, units = held in numbers.pins, in_order(_units(now.rows, now.groups), numbers)  # pinned, or not
    line = [u for u in units if conversation_of(u) == held  # and without the row that is dropped
            or is_pinned(u, numbers.pins) is kind and conversation_of(u) != mine]
    at = next(i for i, unit in enumerate(line) if conversation_of(unit) == held)  # where it stands
    if at:                                                                   # one over it
        return line[at - 1], AFTER                                           # it stands under that one
    return (line[at + 1], BEFORE) if len(line) > 1 else None                 # over the next one, or alone


def _units(rows: Sequence[Row], groups: Sequence[Group]) -> list[Row]:
    """The loose rows, and a stand-in for each group, one with no row now included: it keeps its place."""
    held = {name for g in groups for name in g.members}                      # those in a group
    return [*(row for row in rows if conversation_of(row) not in held), *(_stand_in(g, rows) for g in groups)]  # each


def _stand_in(group: Group, rows: Sequence[Row]) -> Row:
    """The row a group is ordered as: its id is its key and its conversation; its start is its newest session's."""
    starts = [first_start(row) for row in rows if conversation_of(row) in group.members]  # its sessions'
    return Row(key=group.id, kind=STANDS_FOR, cwd="", started_at=max(starts, default=int(group.place)), id=None,
               session_id=group.id, name=group.name, pid=None, state=None, status=None, waiting_for=None, raw={})


def _inside(rows: Sequence[Row], groups: Sequence[Group]) -> dict[str, list[Row]]:
    """Each group's rows, in the group's order, by its id; two rows of one conversation stay together."""
    of: dict[str | None, list[Row]] = {}                                     # by conversation
    for row in rows:                                                         # every one
        of.setdefault(conversation_of(row), []).append(row)                  # a bring lists it twice for a moment
    return {g.id: [row for name in g.members for row in of.get(name, ())] for g in groups}  # as drawn


def _with(numbers: Numbers, groups: Sequence[Group]) -> Numbers:
    """What the units are ordered by: the loose rows' numbers and pins, and the groups'."""
    loose = without_members(numbers, groups)                                 # the records'
    return Numbers({**loose.places, **{g.id: g.place for g in groups}},
                   {**loose.pins, **{g.id: g.pin for g in groups if g.pin is not None}})  # by the stand-in's name


def _split(groups: Sequence[Group], rows: Sequence[Row], change: Move) -> Arranged:
    """What `moved` gave, each to whom it belongs: the groups' numbers and pins to them, the rest to the records."""
    ids = {g.id for g in groups}                                             # the groups that stay
    def of(group: Group) -> Group:
        """One group with what it was given; back to nature: its newest session's start."""
        place = change.places.get(group.id, group.place)                     # its number
        place = float(first_start(_stand_in(group, rows))) if place is None else place  # always one
        return replace(group, place=place, pin=change.pins.get(group.id, group.pin))  # and its pin
    rest = Move(*({n: v for n, v in each.items() if not n.startswith(ID)} for each in (change.places, change.pins)))
    return Arranged(tuple(of(g) if g.id in ids else g for g in groups), rest)  # the records' part


def _without(groups: Sequence[Group], *names: str) -> tuple[Group, ...]:
    """The groups without these sessions, and without a group that then has none."""
    left = (replace(g, members=tuple(n for n in g.members if n not in names)) for g in groups)  # each
    return tuple(g for g in left if g.members)                               # those with somebody


def _changed(numbers: Numbers, change: Move) -> Numbers:
    """The records' numbers as `change` leaves them."""
    def after(held: Mapping[str, float], given: Mapping[str, float | None]) -> dict[str, float]:
        """One of the two."""
        return {name: at for name, at in {**held, **given}.items() if at is not None}  # None: none any more
    return Numbers(after(numbers.places, change.places), after(numbers.pins, change.pins))  # both


def _joined(*changes: Move) -> Move:
    """Several changes, one after the other, as one."""
    places, pins = {}, {}                                                    # the last word on each
    for change in changes:                                                   # in order
        places.update(change.places)                                         # a number
        pins.update(change.pins)                                             # a pin
    return Move(places, pins)                                                # all of it


def _free_id(groups: Sequence[Group]) -> str:
    """An id no group has."""
    taken = [int(g.id[len(ID):]) for g in groups if g.id[len(ID):].isdecimal()]  # their numbers
    return f"{ID}{max(taken, default=0) + 1}"                                # one more


def is_id(text: object) -> bool:
    """Whether `text` may be a group's id: it then never reads as a conversation of a source."""
    return isinstance(text, str) and text.startswith(ID) and len(text) > len(ID) and SEPARATOR not in text  # its own
