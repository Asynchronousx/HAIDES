"""What the page is told of the session that leads (`state.lead`). Pure."""
from __future__ import annotations

from typing import Callable, Mapping, Sequence                               # the orders; the rows

from ade.model.lead_need import Need                                         # what the person is asked
from ade.model.orders import OUT, Order, State, stopped_before               # an order
from ade.model.row import Row                                                # a session
from ade.model.state import GivenState, LeadState, NeedState                 # as they are pushed

ASKS_YOU = "asks_you"                                                        # its session waits for the person
_SAID = {State.REFUSED: State.ENDED.value}                                   # what the page has no word of its own for


def lead_state(session: str, since: float, orders: Sequence[Order], need: Need | None, rows: Mapping[str, Row],
               held: str = "", word: Callable[[str], str] = str, unheard: str = "") -> LeadState:
    """The lead, how many orders it gave, and the last order of each session, in the order they were first given one.
    `held`: why the last line for it was not
    typed; `word`: the page's word for a reason; `unheard`: what was typed into
    it twice and never stood in its record, in words."""
    last = {one.to: one for one in orders if one.state is not State.DROPPED}  # a later one takes its place
    first = {one.to: one for one in reversed(orders) if one.state is State.WAITS}  # what it waits for keeps the others
    given = [GivenState(session=key, order=one.number, state=_word(one, rows.get(key)),
                        why=_why(first.get(key, one) if one.state is State.WAITS else one, word)) for key, one in last.items()]
    needs = None if need is None else NeedState(kind=need.kind, session=need.session)
    return LeadState(session=session, since=since, orders=len(orders), given=given, needs=needs, stopped=False,
                     held=word(held), unheard=unheard)


def _why(order: Order, word: Callable[[str], str]) -> str:
    """What it waits for; and why it was not given where its person did that: any other end is said by its state."""
    said = word(order.why) if order.state in (State.WAITS, State.REFUSED) else ""
    return said if order.state is State.WAITS or said in ("stopped", "no") else ""


def _word(order: Order, row: Row | None) -> str:
    """What became of it, in the page's words."""
    if order.state in OUT and row is not None and row.waiting_for is not None:
        return ASKS_YOU
    if stopped_before(order):
        return State.NOT_TAKEN.value
    return _SAID.get(order.state, order.state.value)
