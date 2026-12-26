"""`model/order` over the rows of several sources: a number is of one conversation of one source, a source not read yet
finds its rows where they were, and each record is told of its own conversations under the ids that source knows. Pure:
every expected value is written out here.
"""
import random                                                                # the sequences, by fixed seeds

import pytest                                                                # cases

from ade.model.order import (AFTER, BEFORE, ITSELF, Move, Numbers, by_hand, by_source, in_order, moved)  # under test
from ade.model.source import full_row, source_of                             # a row of another source, as held
from tests.unit.model.test_order import NONE, NOW, T, after, room, sid       # made-up rows; the numbers after a move

OTHER = "made-up"                                                            # the second source's id


def there(n: int, started: "int | None" = None):
    """`room(n)` of the second source: the same short id, the same conversation."""
    return full_row(OTHER, room(n, started))                                 # held under its source's id


HERE = [room(n) for n in (1, 3, 5)]                                          # by nature: 5 3 1
BOTH = [*HERE, there(2), there(4), there(6)]                                 # by nature, all of them: 6 5 4 3 2 1


def seen(rows, numbers: Numbers) -> list:
    """The rows as the person sees them, by their short number, those of the second source below zero."""
    return [int(r.key.rpartition("/")[2], 16) * (-1 if source_of(r.key) else 1) for r in in_order(rows, numbers)]


def act(rows, numbers, n, side, m, **more) -> Numbers:
    """`move n side m` made on the rows given, by the numbers of `seen`."""
    by_number = {number: row for number, row in zip(seen(rows, numbers), in_order(rows, numbers))}  # as drawn
    return after(numbers, moved(rows, by_number[n], by_number[m], side, more.pop("pinned", None), numbers, NOW, **more))


def test_a_row_stands_between_those_of_another_source():
    # Catches: an order kept a source at a time, or a number written under an id the other source has too.
    assert seen(BOTH, NONE) == [-6, 5, -4, 3, -2, 1]
    one = act(BOTH, NONE, 1, AFTER, -6)                                      # between a row of each
    assert seen(BOTH, one) == [-6, 1, 5, -4, 3, -2] and list(one.places) == [sid(1)]
    two = act(BOTH, one, -2, BEFORE, 1)                                      # one of the other source's, over it
    assert seen(BOTH, two) == [-6, -2, 1, 5, -4, 3] and list(two.places) == [sid(1), f"{OTHER}/{sid(2)}"]


def test_the_same_conversation_in_two_sources_is_two_rows():
    # Catches: one moved and both follow; one said to be the other's own twin, or its own neighbour.
    rows = [room(1), room(2), there(1, T + 1500)]                            # by nature: 2, the other's 1, 1
    numbers = act(rows, NONE, -1, BEFORE, 2)
    assert seen(rows, numbers) == [-1, 2, 1] and by_hand(there(1), numbers) and not by_hand(room(1), numbers)
    assert seen(rows, act(rows, NONE, 1, BEFORE, -1)) == [2, 1, -1]          # each other's neighbour
    pins = Numbers({}, {sid(1): NOW - 5})                                    # one of the two pinned
    assert seen(rows, act(rows, pins, -1, BEFORE, 1)) == [-1, 1, 2]          # and the other put over it, pinned too
    with pytest.raises(ValueError) as said:
        moved(rows, there(1), there(1), AFTER, None, NONE, NOW)
    assert str(said.value) == ITSELF.format(key=f"{OTHER}/{room(1).key}")


def test_a_source_not_read_yet_finds_its_rows_where_they_were():
    # Catches: a number dropped as needless because the rows it stands against are not listed yet.
    numbers = act(BOTH, NONE, 5, AFTER, -4)                                  # 5 under the other source's 4
    assert seen(BOTH, numbers) == [-6, -4, 5, 3, -2, 1] and seen(HERE, numbers) == [5, 3, 1]  # alone: as by nature
    for whole, order in ((False, [-6, -4, 5, 3, -2, 1]), (True, [-6, 5, -4, 3, -2, 1])):  # the other not read; or gone
        there_and_back = act(HERE, act(HERE, numbers, 1, BEFORE, 3, whole=whole), 1, AFTER, 3, whole=whole)
        assert seen(BOTH, there_and_back) == order, whole


def test_each_record_is_told_of_its_own_conversations():
    # Catches: a number sent to the wrong record, or under an id its source does not know.
    change = Move({sid(1): 5.0, f"{OTHER}/{sid(1)}": 4.0, f"{OTHER}/{sid(2)}": None}, {f"{OTHER}/{sid(1)}": None, sid(3): NOW})
    assert by_source(change) == {"": Move({sid(1): 5.0}, {sid(3): NOW}),
                                 OTHER: Move({sid(1): 4.0, sid(2): None}, {sid(1): None})}
    assert by_source(Move({}, {})) == {}                                     # nothing to tell


@pytest.mark.parametrize("seed", range(20))
def test_moves_made_while_a_source_is_not_read_leave_its_rows_among_the_same_ones(seed):
    # Catches: any order in which a row nobody moved changes sides with another nobody moved.
    rng = random.Random(seed)                                                # fixed
    rows = [room(n, T + 60000 * n) if n % 2 else there(n, T + 60000 * n) for n in range(1, 11)]  # a minute apart
    numbers = NONE                                                           # nothing by hand yet
    for _ in range(12):                                                      # few enough that no gap is used up
        unread = rng.choice((None, None, 1, -1))                             # every source read, or one of them not yet
        listed = [r for r in rows if unread is None or (source_of(r.key) != "") != (unread < 0)]  # the rows there are
        n, m = rng.sample(seen(listed, numbers), 2); side = rng.choice((BEFORE, AFTER))
        before = [k for k in seen(rows, numbers) if k != n]                  # every other row, unread ones included
        numbers = act(listed, numbers, n, side, m, whole=unread is None)
        assert [k for k in seen(rows, numbers) if k != n] == before, seed    # none of them moved
        shown = seen(listed, numbers)
        assert shown.index(n) - shown.index(m) == (1 if side == AFTER else -1), seed  # and it stands where it was put
