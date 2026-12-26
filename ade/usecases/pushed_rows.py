"""The rows as they are pushed: the shown rows in order, each with its number, its folder as read, its wait, whether it
is pinned, stands where a hand put it, is in a group, and what its CLI offers. Pure over what `usecases/sessions` gives.
"""
from __future__ import annotations

from typing import Mapping, Sequence                                         # read-only inputs

from ade.adapters.source_port import SessionSource                           # whose row it is
from ade.model.order import Numbers, by_hand                                 # where a hand put it
from ade.model.pin import is_pinned                                          # among the pinned ones, or not
from ade.model.session import Row                                            # a session
from ade.model.source import own_row, source_of                              # its key there; its source
from ade.model.state import RowState, row_state, with_pin, with_place, with_source  # what the page receives


def pushed_rows(rows: Sequence[Row], at: Numbers, inside: Mapping[str, str], whose: Mapping[str, SessionSource],
                shown: Mapping[str, str], now: float) -> list[RowState]:
    """`rows`, in the drawn order, as the page receives them. `at`: the numbers and pins of the loose ones;
    `inside`: the group of each that is in one, by its key; `whose`: each
    source by its id; `shown`: the folders as they were read; `now`: the wall clock."""
    out = []                                                                 # in order
    for n, row in enumerate(rows, 1):                                        # numbered as drawn, folded ones too
        port = whose[source_of(row.key)]                                     # whose session it is
        state = with_place(with_pin(row_state(row, n, shown.get(row.cwd, row.cwd), now), is_pinned(row, at.pins)),
                           by_hand(row, at))                                 # as read, its pin, its place
        if row.key in inside:                                                # else the row as it always was
            state = RowState(**{**state, "in_group": inside[row.key]})       # said on a row of a group only
        out.append(with_source(state, port.source, port.typed(own_row(row))))  # the acts its CLI offers
    return out                                                               # as pushed
