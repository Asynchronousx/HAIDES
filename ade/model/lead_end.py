"""The end of a leading, in words: what the session that had it reads from then on, why that is, and what goes on and
what was dropped. Pure. The words are made for a model: they say what is so, that nothing was done, and what to do now.
"""
from __future__ import annotations

from enum import Enum                                                        # why it is over
from typing import NamedTuple, Sequence                                      # what is left; the orders

from ade.model.lead_page import safe_name                                    # another session's name, for a model
from ade.model.orders import OUT, Order, State                               # an order

NO_MORE = "you direct the other sessions no more"
_THEN = "Nothing was done. Do not look for another way: tell your person what is still open."
NAMED = 2                                                                    # sessions told by name; more, by their number


class Why(str, Enum):
    """Why a session leads no more; `{at}`: the time of day."""
    PERSON = "the person ended it at {at}"
    SETTING = "the person turned it off in Settings at {at}"
    ANOTHER = "the person let another session lead at {at}"
    PASSED = "it passed to another session at {at}, nothing of yours was open"
    ITSELF = "you gave it back at {at}"
    CLOSED = "HAIDES was closed"
    OTHER_TALK = "this is another conversation than the one that led"
    OVER = "your session had ended at {at}"


class Left(NamedTuple):
    """What a leading leaves."""
    finish: tuple[str, ...]                                                  # the sessions that go on with what was typed
    dropped: int                                                             # orders that were never typed


def former_words(why: Why, at: str) -> str:
    """What one that led reads at a command that needs it. `at`: the time of day, as the person's clock has it."""
    return f"{NO_MORE}: {why.value.format(at=at)}. {_THEN}"


def left_of(orders: Sequence[Order], over: str) -> Left:
    """What goes on and what does not, of the orders of a leading that ends or has ended. `over`: why an order ended with
    it."""
    typed = [one.to for one in orders if one.state in OUT or one.state is State.ENDED and one.why == over]
    return Left(tuple(dict.fromkeys(typed)), sum(one.state in (State.WAITS, State.DROPPED) for one in orders))


def gave_back(names: Sequence[str], dropped: int) -> str:
    """What the session that gives it back reads; `names`: those that go on."""
    said = ["You direct the other sessions no more."]
    if names:
        who = f"{len(names)} sessions" if len(names) > NAMED else " and ".join(f"«{safe_name(one)}»" for one in names)
        said.append(f"{who} {'finishes its order' if len(names) == 1 else 'finish theirs'}, nobody reads "
                    f"{'its answer' if len(names) == 1 else 'their answers'} here{';' if dropped else '.'}")
    if dropped:
        said.append(f"{dropped} {'order was not typed and is' if dropped == 1 else 'orders were not typed and are'} dropped.")
    return " ".join(said)
