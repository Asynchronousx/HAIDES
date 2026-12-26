"""The one order under any sequence of what a hand does in the session list: rows and groups moved, rows held over others,
taken out, pinned, groups ended and folded, headings moved, a CLI left out and back, one list or by CLI. After each step
every session stands exactly once; a moved one stands right beside the one it was put beside, as seen; nobody else moves,
and one out of sight stays after the one it followed. Pure, over random lists of three accounts (fixed seeds).
"""
from dataclasses import replace                                              # a row of another account
from random import Random                                                    # the lists, the steps

import pytest                                                                # cases

from ade.model import groups as rules                                        # under test
from ade.model.by_cli import heads_state, headings, moved, ordered, under    # under test
from ade.model.groups import List                                            # what an act reads
from ade.model.order import AFTER, BEFORE, Numbers                           # a neighbour's side; the numbers, the pins
from ade.model.source import conversation_of, source_of                      # a session's name; its account
from tests.unit.model.test_by_cli import CLAUDE, CODEX, WORK, of             # three accounts; a row on one

ACCOUNTS = (CLAUDE, WORK, CODEX)                                             # in their order


class Hand:
    """A list as the app holds it, and a hand that does one thing at a time."""

    def __init__(self, seed: int):
        self.dice = Random(seed)                                             # every choice
        self.rows = [of(n, self.dice.choice(ACCOUNTS).id) for n in range(1, 10)]
        self.numbers, self.groups, self.order, self.out, self.by = Numbers({}, {}), (), (), frozenset(), False
        self.at = 100.0                                                      # a pin's instant

    def drawn(self) -> list:
        """Every row, in the order drawn."""
        heads = self.heads()                                                 # none in one's own order
        return list(ordered(self.rows, self.numbers, heads, self.groups) if heads
                    else rules.arranged(self.rows, self.numbers, self.groups))

    def heads(self) -> tuple:
        """The headings in force."""
        return headings(self.rows, ACCOUNTS, self.out, self.order) if self.by else ()

    def seen(self) -> list:
        """The rows in sight."""
        return [row for row in self.drawn() if source_of(row.key) not in self.out]

    def now(self) -> List:
        """What an act reads."""
        out = frozenset(row.key for row in self.rows if source_of(row.key) in self.out)
        return List(self.rows, self.numbers, self.groups, True, out)

    def keep(self, done) -> None:
        """What an act gave."""
        self.groups = tuple(done.groups)
        places, pins = ({n: v for n, v in {**held, **given}.items() if v is not None}
                        for held, given in zip(self.numbers, (done.change.places, done.change.pins)))
        self.numbers = Numbers(places, pins)

    def beside(self, row) -> list:
        """Whom a row may be put beside: those in sight; by CLI those under its heading."""
        whose = under(self.rows, self.heads()) if self.heads() else {}
        return [one for one in self.seen() if one.key != row.key and whose.get(one.key) == whose.get(row.key)]

    def levels(self) -> dict:
        """The run each row stands in: its heading, its group, the pinned ones or the others."""
        heads = under(self.rows, self.heads(), self.groups) if self.heads() else {}
        def run(row):
            group = rules.group_of(conversation_of(row), self.groups)
            return heads.get(row.key), group and group.id, conversation_of(row) in self.numbers.pins
        return {row.key: run(row) for row in self.rows}

    def step(self) -> "tuple | None":
        """One thing done; for a plain move: the row, its neighbour, the side, the order before."""
        self.at += 1
        act, dice = self.dice.choice(("move",) * 5 + ("hold", "out", "end", "carry", "pin", "fold", "head", "leave", "view")), self.dice
        row = dice.choice(self.seen()); near = self.beside(row); group = rules.group_of(conversation_of(row), self.groups)
        side = dice.choice((AFTER, BEFORE))
        if act == "move" and near:
            other, before = dice.choice(near), self.drawn()
            self.keep(rules.put(self.now(), row, other, side, None, None, self.at))
            return row, other, side, before
        if act == "hold" and near:
            self.keep(rules.made(self.now(), row, dice.choice(near), None, self.at))
        elif act == "out" and group:
            self.keep(rules.out(self.now(), row, self.at))
        elif act == "end" and group:
            self.keep(rules.ended(self.now(), group, self.at))
        elif act == "carry" and group and (away := [one for one in near if conversation_of(one) not in group.members]):
            self.keep(rules.carried(self.now(), group, dice.choice(away), side, None, self.at))
        elif act == "pin" and not group:
            name, pins = str(conversation_of(row)), dict(self.numbers.pins)
            pins.pop(name) if name in pins else pins.update({name: self.at})
            self.numbers = Numbers(self.numbers.places, pins)
        elif act == "fold" and group:
            self.groups = rules.changed(self.groups, group.id, folded=not group.folded)
        elif act == "head" and len(self.heads()) > 1:
            one, two = dice.sample(self.heads(), 2)
            self.order = moved(self.order, self.heads(), self.out, one.id, two.id, side)
        elif act == "leave":
            out = self.out ^ {dice.choice(ACCOUNTS).id}
            self.out = out if any(source_of(one.key) not in out for one in self.rows) else frozenset()
        elif act == "view":
            self.by = not self.by
        return None


def whole(hand: Hand) -> None:
    """Every session once, in one group at most, under a line that is drawn once and holds its sessions together."""
    keys = [row.key for row in hand.drawn()]
    assert sorted(keys) == sorted(row.key for row in hand.rows)
    members = [name for group in hand.groups for name in group.members]
    assert len(members) == len(set(members)) and all(group.members for group in hand.groups)
    heads = hand.heads()
    if not heads:
        return
    lines = [one["id"] for one in heads_state(heads, (), hand.drawn(), hand.groups)]
    stands = [under(hand.rows, heads, hand.groups)[key] for key in keys]
    runs = [one for at, one in enumerate(stands) if one not in ("", *stands[max(0, at - 1):at])]
    assert len(lines) == len(set(lines)) and set(stands) <= set(lines)       # one id, one line
    parts = [one for one in runs if one.startswith("group:")]
    assert len(parts) == len(set(parts))                                     # none in two pieces


@pytest.mark.parametrize("seed", range(300))
def test_no_sequence_loses_or_doubles_a_session_and_a_move_is_what_was_shown(seed):
    # Catches: a session lost between two groups or two views, a group drawn in pieces, a move that lands elsewhere with a
    # CLI left out, one that takes along or overtakes somebody out of sight.
    hand = Hand(seed)
    for _ in range(60):
        level = hand.levels(); done = hand.step(); whole(hand)
        if done is None:
            continue
        row, other, side, before = done
        keys, was = [one.key for one in hand.drawn()], [one.key for one in before]
        near = [one.key for one in hand.seen()]
        assert abs(near.index(row.key) - near.index(other.key)) == 1, (seed, side)  # beside it, as seen
        assert (near.index(row.key) > near.index(other.key)) is (side == AFTER)
        assert [key for key in keys if key != row.key] == [key for key in was if key != row.key]  # nobody else moved
        if side == AFTER and hand.out and keys != was:                       # those that followed it unseen still do
            rest = [key for key in was if key != row.key]
            next_ = rest[rest.index(other.key) + 1:][:1]
            if next_ and source_of(next_[0]) in hand.out and level[next_[0]] == level[other.key]:  # of the same run
                assert keys[keys.index(other.key) + 1] == next_[0]
