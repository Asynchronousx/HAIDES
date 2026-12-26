"""`model/order`: the session list put in order by hand. A list nobody touched is `order_rows`' to the letter; one move
gives one number between its two neighbours' and changes no other row; a session started later still comes on top; a row
back at its own place, or a list back in its natural order, holds no number; a gap with no room is spread again over as
few rows as it takes; the pinned rows are ordered by their pins' instants; a neighbour that left the group sends the row
to that group's end on its side. Then random sequences of moves, pins, starts and ends (fixed seeds) against a plain
list handled by hand. Pure: every expected value is written out here.
"""
import random                                                                # the sequences, by fixed seeds
from dataclasses import replace                                              # a row placed by an earlier start

import pytest                                                                # cases

from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.order import (AFTER, BEFORE, ITSELF, NO_ROOM, Move, Numbers, by_hand, in_order, moved,  # under test
                             refusal)
from ade.model.pin import pinned_first                                       # the order with no hand
from ade.model.session import Row, order_rows                                # a row; its natural order

T, NOW = 1794508000000, 1_800_000_000.0                                      # a made-up start (ms); the wall clock (s)
NONE = Numbers({}, {})                                                       # nothing by hand, nothing pinned


def sid(n: int) -> str:
    """The conversation of `room(n)`."""
    return f"00000000-0000-4000-8000-{n:012x}"                               # one made-up conversation


def room(n: int, started: "int | None" = None) -> Row:
    """A listed background row, started `n` seconds after T (or at `started` ms)."""
    return row_from_entry({"id": f"{n:08x}", "kind": "background", "cwd": "/home/user/project-1", "sessionId": sid(n),
                           "startedAt": T + 1000 * n if started is None else started, "state": "done"})


def terminal(pid: int, started: int) -> Row:
    """A row known by its process only: it names no conversation."""
    return row_from_entry({"kind": "interactive", "cwd": "/home/user/p", "startedAt": started, "pid": pid})


ROWS = [room(n) for n in (1, 2, 3, 4, 5, 6)]                                 # by nature: 6 5 4 3 2 1


def seen(rows, numbers: Numbers) -> list:
    """The rows as the person sees them, by their short number (a `pid:` row by its key)."""
    return [int(r.key, 16) if r.session_id else r.key for r in in_order(rows, numbers)]  # 6, 5, 4…


def after(numbers: Numbers, change: Move) -> Numbers:
    """The numbers once `change` is made: what the record holds from then on."""
    def merged(old, new):                                                    # None takes a number away
        return {k: v for k, v in {**old, **new}.items() if v is not None}
    return Numbers(merged(numbers.places, change.places), merged(numbers.pins, change.pins))  # both kinds


def act(rows, numbers, n, side, m, pinned=None, now=NOW) -> Numbers:
    """`move n side m`, made on the rows given."""
    by_key = {r.key: r for r in reversed(rows)}                              # the listed ones, with their own starts
    return after(numbers, moved(rows, by_key[f"{n:08x}"], by_key[f"{m:08x}"], side, pinned, numbers, now))


def test_a_list_nobody_touched_is_order_rows_to_the_letter():
    # Catches: a new rule that moves a row when nothing was put by hand (ties, first starts and pins included).
    rows = [terminal(5151, T + 3000), replace(room(8), first_started_at=T + 2500), room(9, T + 3000), *ROWS]  # ties
    pins = {sid(2): NOW, sid(5): NOW + 1}                                    # two pinned
    assert in_order(rows, NONE) == order_rows(rows)
    assert in_order(rows, Numbers({}, pins)) == pinned_first(order_rows(rows), pins)


@pytest.mark.parametrize("n, side, m, order", [
    (2, BEFORE, 5, [6, 2, 5, 4, 3, 1]), (2, AFTER, 5, [6, 5, 2, 4, 3, 1]), (6, AFTER, 3, [5, 4, 3, 6, 2, 1]),
    (6, AFTER, 1, [5, 4, 3, 2, 1, 6]), (1, BEFORE, 6, [1, 6, 5, 4, 3, 2])])
def test_one_move_gives_one_number_and_changes_no_other_row(n, side, m, order):
    # Catches: a row put on the wrong side of its neighbour, or a move that numbers other rows too.
    change = moved(ROWS, room(n), room(m), side, None, NONE, NOW)            # one move
    assert seen(ROWS, after(NONE, change)) == order
    assert list(change.places) == [sid(n)] and change.pins == {}             # one number, no pin


def test_a_session_started_later_still_comes_on_top_of_a_row_moved_there():
    # Catches: a row moved to the top given «now», or a number at or past the next start: a new session under it.
    numbers = act(ROWS, NONE, 1, BEFORE, 6)                                  # the oldest on top
    assert T + 6000 < numbers.places[sid(1)] < T + 6001                      # inside the first row's millisecond
    new = room(7, T + 6001)                                                  # started one millisecond after that row
    assert seen([*ROWS, new], numbers) == [7, 1, 6, 5, 4, 3, 2]


def test_a_row_put_back_where_its_start_puts_it_holds_no_number():
    # Catches: a number left on a row that stands where nature puts it («newest first» offered for nothing).
    one = act(ROWS, NONE, 1, BEFORE, 6)                                      # another row put by hand, and left so
    there = act(ROWS, one, 4, BEFORE, 6)                                     # up two
    assert seen(ROWS, there) == [1, 4, 6, 5, 3, 2] and set(there.places) == {sid(1), sid(4)}
    assert act(ROWS, there, 4, AFTER, 5) == one                              # and down two: its start puts it there


def test_a_list_put_back_in_its_natural_order_holds_no_number():
    # Catches: two rows swapped, then swapped back by moving the other one, that both keep a number.
    swapped = act(ROWS, NONE, 5, AFTER, 4)                                   # 5 under 4
    assert seen(ROWS, swapped) == [6, 4, 5, 3, 2, 1] and by_hand(room(5), swapped)
    assert act(ROWS, swapped, 4, AFTER, 5) == NONE                           # 4 under 5: as it was


@pytest.mark.parametrize("n, side, m", [(4, BEFORE, 3), (4, AFTER, 5), (6, BEFORE, 5), (1, AFTER, 2)])
def test_a_move_to_where_the_row_stands_changes_nothing(n, side, m):
    # Catches: a row dropped at its own place that is numbered and written.
    assert moved(ROWS, room(n), room(m), side, None, NONE, NOW) == Move({}, {})


def test_two_rows_of_the_same_start_leave_room_for_a_row_between_them():
    # Catches: a number equal to its neighbours' (the key then decides where the row lands).
    rows = [room(n, T) for n in (1, 2, 3)] + [room(4, T + 9000)]             # three of the same millisecond
    assert seen(rows, NONE) == [4, 1, 2, 3]                                  # by key
    numbers = act(rows, NONE, 4, AFTER, 1)                                   # between two of them
    assert seen(rows, numbers) == [1, 4, 2, 3]
    assert seen([*rows, room(9, T + 1)], numbers)[0] == 9                    # a later start still on top


def test_a_gap_used_two_hundred_times_keeps_the_order_and_touches_only_the_rows_around_it():
    # Catches: a gap halved until two numbers meet, or a spread that numbers the whole list.
    numbers, met = act(ROWS, NONE, 1, BEFORE, 6), 0                          # 1 6 5 4 3 2: never natural from here on
    for i in range(200):                                                     # always the same gap, under row 6
        n, other = (5, 4) if i % 2 else (4, 5)                               # one of two rows, then the other
        change = moved(ROWS, ROWS[n - 1], ROWS[5], AFTER, None, numbers, NOW)
        numbers, met = after(numbers, change), met + (len(change.places) > 1)  # how often there was no room
        assert seen(ROWS, numbers) == [1, 6, n, other, 3, 2], i
        assert not {sid(3), sid(2)} & set(numbers.places)                    # the rows further down never numbered
    assert 5 < met < 20                                                      # once in about a dozen and a half


def test_a_row_that_names_no_conversation_is_a_neighbour_and_never_numbered():
    # Catches: a `pid:` row given a number (it has no entry to keep it), or a spread that steps over it.
    one, two = terminal(5151, T + 3500), terminal(5252, T + 3500)            # both between 4 and 3, the same start
    rows = [*ROWS, one]                                                      # one of them listed
    first = after(NONE, moved(rows, room(6), one, AFTER, None, NONE, NOW))   # under it
    assert seen(rows, first) == [5, 4, "pid:5151", 6, 3, 2, 1] and set(first.places) == {sid(6)}
    numbers, order = first, [5, 4, "pid:5151", 6, 3, 2, 1]                   # then many rows through the same gap
    for i in range(60):                                                      # past what the gap can be halved
        n = order[-1] if i % 2 else order[4]                                 # another row
        order.remove(n); order.insert(3, n)                                  # under the `pid:` row
        numbers = after(numbers, moved(rows, room(n), one, AFTER, None, numbers, NOW))
        assert seen(rows, numbers) == order, i
    with pytest.raises(ValueError, match="known by their process only") as said:  # between the two of one start
        moved([*ROWS, one, two], room(6), one, AFTER, None, NONE, NOW)
    assert str(said.value) == NO_ROOM
    assert refusal(one) == ("move: pid:5151 names no conversation (a row known by its process only): nothing was "
                            "moved") and refusal(room(1)) is None


def test_a_session_is_not_its_own_neighbour():
    # Catches: a row moved beside itself (its other row of a bring under way included).
    twin = replace(room(3), key=f"sid:{sid(3)}", kind="interactive")         # the same conversation, listed twice
    for other in (room(3), twin):                                            # itself, and its twin
        with pytest.raises(ValueError) as said:
            moved([*ROWS, twin], room(3), other, AFTER, None, NONE, NOW)
        assert str(said.value) == ITSELF.format(key="00000003")
    numbers = act([*ROWS, twin], NONE, 3, BEFORE, 6)                         # both rows of it go
    assert [r.key for r in in_order([*ROWS, twin], numbers)][:3] == ["00000003", f"sid:{sid(3)}", "00000006"]
    assert moved([*ROWS, twin], room(3), room(2), BEFORE, None, NONE, NOW) == Move({}, {})  # only its twin between


PINS = {sid(1): NOW - 30, sid(3): NOW - 20, sid(5): NOW - 10}                # pinned: 5 3 1, then 6 4 2


@pytest.mark.parametrize("n, side, m, pinned, order, pin", [
    (6, BEFORE, 3, None, [5, 6, 3, 1, 4, 2], NOW - 15), (6, AFTER, 1, True, [5, 3, 1, 6, 4, 2], NOW - 31),
    (6, BEFORE, 5, None, [6, 5, 3, 1, 4, 2], NOW), (1, BEFORE, 3, None, [5, 1, 3, 6, 4, 2], NOW - 15),
    (5, AFTER, 1, None, [3, 1, 5, 6, 4, 2], NOW - 31), (4, BEFORE, 6, True, [5, 3, 1, 4, 6, 2], NOW - 31)])
def test_a_row_put_among_the_pinned_is_pinned_at_that_place(n, side, m, pinned, order, pin):
    # Catches: a row pinned on top wherever it was put, a pinned row's number by hand, another row's pin changed; a
    # row said pinned beside a row that is not that does not end as the last pinned one.
    change = moved(ROWS, room(n), room(m), side, pinned, Numbers({}, PINS), NOW)
    assert change == Move({}, {sid(n): pin}) and seen(ROWS, after(Numbers({}, PINS), change)) == order


@pytest.mark.parametrize("n, side, m, pinned, order", [
    (3, AFTER, 6, None, [5, 1, 6, 3, 4, 2]), (3, AFTER, 1, False, [5, 1, 3, 6, 4, 2]),
    (5, AFTER, 2, None, [3, 1, 6, 4, 2, 5]), (1, BEFORE, 6, None, [5, 3, 1, 6, 4, 2])])
def test_a_pinned_row_put_among_the_others_is_unpinned_there(n, side, m, pinned, order):
    # Catches: an unpinned row sent back to its start's place instead of where it was put, or left pinned.
    change = moved(ROWS, room(n), room(m), side, pinned, Numbers({}, PINS), NOW)
    assert change.pins == {sid(n): None} and seen(ROWS, after(Numbers({}, PINS), change)) == order


def test_a_pinned_row_keeps_its_number_for_the_day_it_is_unpinned():
    # Catches: a row pinned by a move that loses the place it was given by hand, or that counts as put by hand.
    numbers = act(ROWS, Numbers({}, {sid(5): NOW}), 1, BEFORE, 4)            # 5 pinned; 1 over 4
    assert seen(ROWS, numbers) == [5, 6, 1, 4, 3, 2] and by_hand(room(1), numbers)
    pinned = act(ROWS, numbers, 1, BEFORE, 5, now=NOW + 5)                   # then on top of the pinned
    assert seen(ROWS, pinned) == [1, 5, 6, 4, 3, 2] and not by_hand(room(1), pinned)
    assert seen(ROWS, Numbers(pinned.places, {sid(5): NOW})) == [5, 6, 1, 4, 3, 2]  # unpinned: where the hand put it


def test_pins_of_the_same_instant_and_a_clock_set_back_keep_the_order():
    # Catches: two pins of one instant with no room between them; a move to the top that lands under a later pin.
    same = Numbers({}, {sid(n): NOW for n in (1, 2, 3)})                     # 1 2 3 by key, then 6 5 4
    between = act(ROWS, same, 3, AFTER, 1)                                   # the third under the first
    assert seen(ROWS, between) == [1, 3, 2, 6, 5, 4]
    top = act(ROWS, between, 2, BEFORE, 1, now=NOW - 3600)                   # an hour ago on a clock set back
    assert seen(ROWS, top) == [2, 1, 3, 6, 5, 4]


class ByHand:
    """The list handled by hand: two plain lists of short numbers, the pinned one above the other."""

    def __init__(self):
        """Nothing listed."""
        self.pinned, self.others = [], []                                    # top first

    def seen(self) -> list:
        """As drawn."""
        return [*self.pinned, *self.others]                                  # the pinned first

    def take(self, n: int) -> None:
        """The row out of the list."""
        for group in (self.pinned, self.others):                             # wherever it is
            if n in group:
                group.remove(n)

    def move(self, n: int, side: str, m: int, pinned: "bool | None") -> None:
        """The row beside another, or at the end of the group asked for when that one is of the other group."""
        to = m in self.pinned if pinned is None else pinned                  # the group it ends in
        self.take(n)
        group = self.pinned if to else self.others                           # as a person sees it
        at = group.index(m) + (side == AFTER) if m in group else (len(group) if to else 0)  # beside it, or the end
        group.insert(at, n)


def step(rng: random.Random, state: dict) -> None:
    """One act chosen at random, made on both: a start, an end, a pin, an unpin, or a move (four times in seven)."""
    rows, plain, numbers = state["rows"], state["plain"], state["numbers"]   # the list, by hand, the numbers
    state["now"] += rng.choice((0.0, 0.0004, 1.0, 90.0))                     # time passes, or not
    act_ = rng.choice(("start", "end", "pin", "move", "move", "move", "move"))  # what is done
    if act_ == "start" or len(rows) < 3:                                     # a new session: on top of the others
        state["next"] += 1; state["started"] += rng.choice((1, 2, 40000))    # a millisecond after the last at least
        rows.append(room(state["next"], state["started"])); plain.others.insert(0, state["next"])
        return
    n = rng.choice(plain.seen())                                             # a row of the list
    if act_ == "end":                                                        # it ends: gone, its numbers too
        rows[:] = [r for r in rows if r.key != f"{n:08x}"]; plain.take(n)
        state["numbers"] = Numbers(*({k: v for k, v in kind.items() if k != sid(n)} for kind in numbers))
    elif act_ == "pin" and n in plain.pinned:                                # unpinned: where its number puts it
        state["numbers"] = Numbers(numbers.places, {k: v for k, v in numbers.pins.items() if k != sid(n)})
        plain.take(n)
        others = [k for k in seen(rows, state["numbers"]) if k not in plain.pinned]  # as the rule places it
        plain.others.insert(others.index(n), n)                              # every other row where it was
    elif act_ == "pin":                                                      # pinned: on top
        state["now"] += 0.002                                                # a press a moment after the last act
        state["numbers"] = Numbers(numbers.places, {**numbers.pins, sid(n): state["now"]})
        plain.take(n); plain.pinned.insert(0, n)
    else:                                                                    # moved beside another
        m = rng.choice([k for k in plain.seen() if k != n])                  # its neighbour
        side, pinned = rng.choice((BEFORE, AFTER)), rng.choice((None, None, True, False))  # where; which group
        state["numbers"] = act(rows, numbers, n, side, m, pinned, state["now"]); plain.move(n, side, m, pinned)


@pytest.mark.parametrize("seed", range(40))
def test_any_sequence_gives_the_order_of_a_plain_list_handled_by_hand(seed):
    # Catches: any case the tests above do not name (ties, spreads across a pin border, a group left empty…).
    rng = random.Random(seed)                                                # fixed: the same sequence every time
    state = {"rows": [], "plain": ByHand(), "numbers": NONE, "next": 0, "started": T, "now": NOW}
    for i in range(400):                                                     # acts in turn
        step(rng, state)
        assert seen(state["rows"], state["numbers"]) == state["plain"].seen(), (seed, i)  # after each one
