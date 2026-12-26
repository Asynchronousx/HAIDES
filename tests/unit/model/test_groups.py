"""`model/groups`: groups in the session list. A list with none is `in_order`'s to the letter; a group stands as one row
where the row it was made on stood, pinned as that one was; sessions join, leave, and end with their group at its place;
several accounts share one; a conversation followed or gone takes its membership along. Then random sequences of acts
(fixed seeds) against plain lists handled by hand. Pure: every expected value is written out here.
"""
import random                                                                # the sequences, by fixed seeds
from dataclasses import replace                                              # a row of another account, or folder

import pytest                                                                # refusals

from ade.model.groups import (NONE, Group, List, arranged, carried, changed, checked_name, drawn_groups, ended,  # it
                              find, first_name, followed, group_of, made, newest, out, pruned, put, without_members)
from ade.model.order import AFTER, BEFORE, Move, Numbers, in_order          # the order of the rows
from ade.model.source import conversation_of                                 # a row's conversation
from tests.unit.model.test_order import NOW, ROWS, T, after, room, sid, terminal  # rows 6 5 4 3 2 1 by nature

R = {n: room(n) for n in range(1, 7)}                                        # by their short number


class Board:
    """The list as the app holds it: rows, the records' numbers, groups; each act applied as the app applies it."""

    def __init__(self, rows=ROWS, pins=None, whole=True):
        """No group; `pins`: by short number."""
        self.rows, self.groups, self.whole = list(rows), (), whole           # as read
        self.numbers = Numbers({}, {sid(n): at for n, at in (pins or {}).items()})  # nothing by hand

    @property
    def now(self) -> List:
        """What an act reads."""
        return List(self.rows, without_members(self.numbers, self.groups), self.groups, self.whole)

    def do(self, act, *args):
        """One act, kept; the board."""
        done = act(self.now, *args, NOW)
        assert not any(name.startswith("group:") for part in (done.change.places, done.change.pins) for name in part)  # never to a record
        self.groups, self.numbers = done.groups, after(self.numbers, done.change)
        return self

    def seen(self) -> list:
        """The drawn order: a loose row by its number, a group as the list of its sessions."""
        out = []
        for row in arranged(self.rows, self.numbers, self.groups):
            group = group_of(conversation_of(row), self.groups)
            if group is None:
                out.append(int(row.key, 16))
            elif out and isinstance(out[-1], list) and out[-1][0] == group.id:
                out[-1].append(int(row.key, 16))
            else:
                out.append([group.id, int(row.key, 16)])
        return [g[1:] if isinstance(g, list) else g for g in out]

    def pinned(self) -> list:
        """The names that hold a pin, groups and rows."""
        return sorted([*(int(n[-12:], 16) for n in self.numbers.pins), *(g.id for g in self.groups if g.pin)], key=str)


def test_a_list_with_no_group_is_in_orders_and_a_move_is_todays():
    # Catches: a list nobody grouped that changed.
    board = Board(pins={2: 5.0})
    assert arranged(board.rows, board.numbers, ()) == in_order(board.rows, board.numbers)
    assert board.do(put, R[1], R[5], BEFORE, None, None).seen() == [2, 6, 1, 5, 4, 3]
    board.do(put, R[6], R[5], AFTER, None, None).do(put, R[5], R[6], AFTER, None, None)
    assert board.seen() == [2, 1, 6, 5, 4, 3]
    assert board.do(put, R[1], R[3], AFTER, None, None).numbers.places == {}  # by nature again: all tidied


def test_a_group_stands_where_the_row_it_was_made_on_stood():
    # Catches: a group on top, the dropped one first, or numbers left on its sessions.
    board = Board().do(put, R[1], R[5], BEFORE, None, None).do(made, R[2], R[4], None)
    assert board.seen() == [6, 1, 5, [4, 2], 3] and board.groups[0].name == "project-1"
    assert set(board.numbers.places) == {sid(1)} and board.groups[0].place == T + 4000


def test_a_group_made_on_a_pinned_row_is_pinned_and_its_sessions_are_not():
    # Catches: a pin lost, or kept by a session.
    board = Board(pins={3: 5.0, 1: 9.0, 6: 2.0}).do(made, R[1], R[3], "Shop")
    assert board.seen() == [[3, 1], 6, 5, 4, 2] and board.pinned() == [6, "group:1"]
    assert board.do(made, R[4], R[5], None).seen() == [[3, 1], 6, [5, 4], 2]
    assert Board(pins={3: 5.0}).do(made, R[3], R[5], None).pinned() == []    # dropped on a loose one: loose


def test_rows_of_the_same_start_do_not_move_a_group():
    # Catches: a group beside its place because a tie is decided by the key.
    same = [room(n, T) for n in (1, 2, 3, 4)]                                # by key: 1 2 3 4
    for target, want in ((1, [[1, 4], 2, 3]), (2, [1, [2, 4], 3]), (3, [1, 2, [3, 4]])):
        assert Board(same).do(made, same[3], same[target - 1], None).seen() == want


def test_a_session_joins_beside_a_member_first_or_at_the_near_end():
    # Catches: a wrong place inside the group.
    board = Board().do(made, R[4], R[5], None)                               # 6 [5 4] 3 2 1
    assert board.do(put, R[1], R[4], BEFORE, None, None).seen() == [6, [5, 1, 4], 3, 2]
    assert board.do(put, R[2], None, "", None, "group:1").seen() == [6, [2, 5, 1, 4], 3]
    assert board.do(put, R[6], R[4], AFTER, None, None).seen() == [[2, 5, 1, 4, 6], 3]
    assert board.do(put, R[3], R[3 + 2], AFTER, None, None).seen() == [[2, 5, 3, 1, 4, 6]]
    again = Board().do(made, R[4], R[5], None)
    assert again.do(put, R[6], R[3], BEFORE, None, "group:1").seen() == [[5, 4, 6], 3, 2, 1]  # under it: last
    assert again.do(put, R[4], R[4 - 3], AFTER, None, "group:1").seen() == [[5, 6, 4], 3, 2, 1]


def test_a_session_leaves_right_after_its_group_and_the_last_one_takes_its_place():
    # Catches: a session thrown back to its own start, or an empty group kept.
    board = Board(pins={2: 5.0}).do(made, R[5], R[2], None).do(made, R[4], R[2], None)
    assert board.seen() == [[2, 4, 5], 6, 3, 1]
    assert board.do(out, R[4]).seen() == [[2, 5], 4, 6, 3, 1] and board.pinned() == [4, "group:1"]
    assert board.do(out, R[2]).seen() == [[5], 2, 4, 6, 3, 1]
    assert board.do(out, R[5]).seen() == [5, 2, 4, 6, 3, 1] and board.groups == () and board.pinned() == [2, 4, 5]


def test_a_session_moved_out_by_its_neighbour_and_a_pin_takes_it_out():
    # Catches: a loose neighbour that leaves it in the group; a session beside a member of another group in it.
    board = Board().do(made, R[4], R[5], None).do(made, R[1], R[2], None)    # 6 [5 4] 3 [2 1]
    assert board.do(put, R[4], R[6], BEFORE, None, None).seen() == [4, 6, [5], 3, [2, 1]]
    assert board.do(put, R[4], R[1], BEFORE, None, NONE).seen() == [6, [5], 3, 4, [2, 1]]  # beside the whole of it
    assert board.do(put, R[1], R[5], AFTER, True, None).seen() == [1, 6, [5], 3, 4, [2]] and board.pinned() == [1]
    with pytest.raises(ValueError, match="pin the group"):
        put(board.now, R[6], None, "", True, "group:1", NOW)
    with pytest.raises(ValueError, match="its own neighbour"):
        put(board.now, R[6], R[6], AFTER, None, None, NOW)
    with pytest.raises(ValueError, match="name a neighbour"):
        put(board.now, R[6], None, "", None, None, NOW)


def test_a_group_ends_at_its_place_and_in_its_order():
    # Catches: sessions scattered by their starts when a group ends.
    board = Board(pins={6: 5.0}).do(made, R[1], R[4], None).do(made, R[5], R[1], None)
    assert board.seen() == [6, [4, 1, 5], 3, 2]
    whole = Board(pins={6: 5.0}).do(made, R[1], R[4], None).do(made, R[5], R[1], None)
    assert whole.do(lambda now, at: ended(now, now.groups[0], at)).seen() == [6, 4, 1, 5, 3, 2] and not whole.groups
    top = Board(pins={6: 5.0, 3: 4.0}).do(made, R[1], R[6], None)
    assert top.do(lambda now, at: ended(now, now.groups[0], at)).seen() == [6, 1, 3, 5, 4, 2]
    assert top.pinned() == [1, 3, 6]                                         # as the group was


def test_a_group_moves_as_one_row_and_never_into_another():
    # Catches: a group inside a group, or its sessions moved one by one.
    board = Board().do(made, R[4], R[5], None).do(made, R[1], R[2], None)    # 6 [5 4] 3 [2 1]
    board.do(lambda now, at: carried(now, now.groups[1], R[4], BEFORE, None, at))
    assert board.seen() == [6, [2, 1], [5, 4], 3]
    board.do(lambda now, at: carried(now, now.groups[0], R[6], AFTER, True, at))
    assert board.seen() == [[5, 4], 6, [2, 1], 3] and board.pinned() == ["group:1"]
    board.do(lambda now, at: carried(now, now.groups[0], R[3], AFTER, None, at))
    assert board.seen() == [6, [2, 1], 3, [5, 4]] and board.pinned() == []
    with pytest.raises(ValueError, match="cannot be its neighbour"):
        carried(board.now, board.groups[0], R[4], AFTER, None, NOW)


def test_two_accounts_with_one_id_are_two_sessions_and_a_process_row_is_in_none():
    # Catches: a copied config folder's session drawn in the other account's group.
    twin = replace(R[4], key="claude@work/00000004")
    rows = [*ROWS, twin, terminal(77, T + 10_000)]
    board = Board(rows).do(made, twin, R[6], None)
    assert board.groups[0].members == (sid(6), f"claude@work/{sid(4)}")
    assert [r.key for r in arranged(rows, board.numbers, board.groups)] == [
        "pid:77", "00000006", "claude@work/00000004", "00000005", "00000004", "00000003", "00000002", "00000001"]
    assert group_of(None, board.groups) is None


def test_a_member_with_no_row_keeps_its_place_and_a_group_with_none_is_not_drawn():
    # Catches: a hidden session forgotten, or a line with nothing under it.
    board = Board().do(made, R[4], R[5], None).do(made, R[3], R[4], None)    # 6 [5 4 3] 2 1
    board.rows = [r for r in ROWS if r != R[4]]                              # hidden
    assert board.seen() == [6, [5, 3], 2, 1]
    board.rows = [R[6], R[2]]
    assert board.seen() == [6, 2] and drawn_groups(board.rows, board.groups) == ()
    board.rows = ROWS
    assert board.seen() == [6, [5, 4, 3], 2, 1] and drawn_groups(ROWS, board.groups) == board.groups


def test_newest_puts_a_group_where_its_newest_session_started():
    # Catches: a group left where a hand put it, or its sessions in the hand's order.
    board = Board().do(made, R[5], R[1], None).do(made, R[3], R[1], None)    # 6 4 2 [1 3 5]
    assert board.seen() == [6, 4, 2, [1, 3, 5]]
    board.groups = newest(board.groups, {sid(n): T + 1000 * n for n in R})
    assert board.seen() == [6, [5, 3, 1], 4, 2]


def test_a_conversation_followed_or_gone_takes_its_place_along():
    # Catches: a session out of its group after a `/clear`, or a name of nobody kept for ever.
    groups = Board().do(made, R[4], R[5], None).groups
    assert followed(groups, {sid(5): "new"})[0].members == ("new", sid(4))
    assert followed(groups, {sid(5): sid(4)})[0].members == (sid(4),)        # it stands once
    assert followed(groups, {"other": "new"}) == groups
    assert pruned(groups, {sid(5)})[0].members == (sid(4),) and pruned(groups, {sid(5), sid(4)}) == ()


def test_names():
    # Catches: a name on two lines, an empty one, or two groups of one made-up name.
    here, there = R[1], replace(R[2], cwd="/home/user/shop/")
    assert first_name([here, R[3]], ()) == "project-1" and first_name([there], ()) == "shop"
    assert first_name([replace(here, cwd="C:\\Users\\me\\shop")], ()) == "shop"
    one = Group("group:1", "Group 1", ("a",), 1.0)
    assert first_name([here, there], ()) == "Group 1" and first_name([here, there], [one]) == "Group 2"
    assert first_name([replace(here, cwd="/")], ()) == "Group 1"
    assert checked_name("  a\n b\x07 ") == "a b" and checked_name(" \n") is None and checked_name(None) is None
    assert checked_name("x" * 80) == "x" * 60
    assert find([one], "Group 1") is one and changed([one], "group:1", folded=True)[0].folded
    with pytest.raises(LookupError, match="no group is named 'b'"):
        find([one], "b")
    with pytest.raises(LookupError, match="no one group"):
        find([one, replace(one, id="group:2")], "Group 1")


class ByHand:
    """The same list kept as plain lists: pinned units, then the others; a unit is `[numbers]`, or a number."""

    def __init__(self):
        """By nature."""
        self.up, self.low = [], [6, 5, 4, 3, 2, 1]

    def unit(self, n):
        """Where `n` stands: the part, the index."""
        return next((part, i) for part in (self.up, self.low) for i, u in enumerate(part)
                    if n == u or isinstance(u, list) and n in u)

    def take(self, n):
        """`n` out of wherever it is."""
        part, i = self.unit(n)
        if isinstance(part[i], list) and len(part[i]) > 1:
            part[i].remove(n)
        else:
            del part[i]

    def beside(self, thing, n, side):
        """`thing` beside the unit of `n`."""
        part, i = self.unit(n)
        part.insert(i + (side == AFTER), thing)


@pytest.mark.parametrize("seed", range(60))
def test_any_acts_end_as_by_hand(seed):
    # Catches: whatever the cases above do not think of; the pinned border, spreads, groups that empty.
    dice, board, plain = random.Random(seed), Board(pins={}), ByHand()
    for _ in range(40):
        a, b = dice.sample(range(1, 7), 2)
        side, act = dice.choice((BEFORE, AFTER)), dice.choice(("beside", "make", "loose", "out", "end", "carry", "pin"))
        (part, i), mine = plain.unit(b), group_of(sid(a), board.groups)
        together = isinstance(part[i], list)
        if act == "pin":                                                     # to the very top, out of any group
            if a in plain.up[:1] or [a] in plain.up[:1]:
                continue
            top = next(iter(arranged(board.rows, board.numbers, board.groups)))
            if int(top.key, 16) == a:
                continue
            board.do(put, R[a], top, BEFORE, True, NONE)
            plain.take(a)
            plain.up.insert(0, a)
        elif act == "make" and not together:
            board.do(made, R[a], R[b], None)
            plain.take(a)
            part, i = plain.unit(b)
            part[i] = [b, a]
        elif act in ("beside", "make") and together:
            board.do(*((put, R[a], R[b], side, None, None) if act == "beside" else (made, R[a], R[b], None)))
            plain.take(a)
            part, i = plain.unit(b)
            part[i].insert(part[i].index(b) + (act == "make" or side == AFTER), a)
        elif act in ("beside", "loose") and not (together and a in part[i]):
            board.do(put, R[a], R[b], side, None, NONE)
            plain.take(a)
            plain.beside(a, b, side)
        elif act in ("out", "end") and mine is not None:
            part, i = plain.unit(a)
            if act == "end":
                board.do(lambda now, at: ended(now, mine, at))
                part[i:i + 1] = part[i]
            else:
                board.do(out, R[a])
                if len(part[i]) == 1:
                    part[i] = a
                else:
                    part[i].remove(a)
                    part.insert(i + 1, a)
        elif act == "carry" and mine is not None and sid(b) not in mine.members:
            board.do(lambda now, at: carried(now, mine, R[b], side, None, at))
            part, i = plain.unit(a)
            unit = part.pop(i)
            plain.beside(unit, b, side)
        assert board.seen() == plain.up + plain.low, (seed, act, a, b, side)
        assert all(sid(n) not in board.numbers.pins for g in board.groups for n in range(1, 7) if sid(n) in g.members)
