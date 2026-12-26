"""A session takes the right to lead by itself, where the person's setting is `any`: whose call it is, and why it does not
get it now. Three things have to be so. Its call is told from every other one; a prompt that came by the person's hand
began the turn it is in, so neither an order of another session's, nor a program left running, nor a turn that its CLI
began takes it; and nobody leads, or one that took it by itself is at rest with nothing open. Each refusal says what to
do next. `usecases/lead` holds who leads, and asks and gives in one step.
"""
from __future__ import annotations

from typing import Callable, Mapping, Protocol                               # a caller; the id of a row

from ade.model.control import is_session, refusal                            # whose call; whether it can lead at all
from ade.model.lead_page import safe_name                                    # another session's name, for a model
from ade.model.row import Row                                                # a session
from ade.model.rest import rest_of                                           # whether it is at rest
from ade.model.session_name import shown_name                                # what it is called
from ade.model.source import own_row                                         # as its source knows it
from ade.usecases.order_desk import OrderDesk                                # the orders of the one that leads
from ade.usecases.order_parts import Parts                                   # the rows, the CLIs

NOT_ASKED = "only in a turn that your person began: ask them to say it again"
UNKNOWN = "HAIDES does not know this session yet: again after your first answer"
TWICE = "this conversation is open twice here: close one of the two rows"
CANNOT = "{label} cannot lead: HAIDES cannot tell which of its sessions calls"
PICKED = "«{name}» leads now: your person picked it, with its sign. Ask them if you should lead"
TAKEN = "«{name}» leads now: again once nothing of its own is open, or ask your person"


class Calls(Protocol):
    """Who calls, as the command table has it."""
    ids: Mapping[str, str]                                                   # what its CLI, and any around it, says it is


def who_asks(caller: Calls, parts: Parts, called: Callable[[Row], str | None]) -> Row | str | None:
    """The one session whose call it is; or why it is none that can lead; None: the general refusal says all there is,
    as for a session that HAIDES did not open. `called`: what its CLI calls the conversation of a row."""
    source = lambda row: parts.sources.of(row.key).source                    # its account
    rows = [row for row in parts.sessions.shown_rows() if row.kind != "interactive"]  # those in HAIDES's hands
    mine = [row for row in rows if is_session(caller.ids, source(row).variable, called(row) or "")]
    open_ones = [row for row in mine if row.pid is not None] or mine         # a copy that sleeps calls nobody
    if len(open_ones) > 1:
        return TWICE
    if open_ones:
        row = open_ones[0]
        return row if source(row).can.leads else CANNOT.format(label=source(row).label)
    unnamed = any(row.pid is not None and called(row) is None and source(row).variable in caller.ids for row in rows)
    return UNKNOWN if unnamed else None                                      # its id comes with its first answer


async def persons_turn(row: Row, parts: Parts) -> bool:
    """Whether the turn it is in holds a prompt that came by hand and that HAIDES did not type. A record that cannot be
    read says nothing: no."""
    said = await parts.sources.of(row.key).turns.read(own_row(row), None)
    last = None if said is None else said.last
    return last is not None and last.open and any(one.hand and not one.ours for one in last.prompts)


def cannot(row: Row, parts: Parts, own: str | None) -> str | None:
    """Why this row cannot lead now, whoever asks, or None."""
    return refusal(row, parts.stopped.holds(row), own)


def taken(lead: Row | None, desk: OrderDesk, itself: bool) -> str | None:
    """Why the one that leads keeps it, or None: it took it by itself, is at rest, and nothing of it is open. `lead`: its
    row; None: the list could not be read, so nobody knows."""
    rests = lead is not None and (rest_of(lead).now or lead.state == "error")  # after a failure nobody goes on by itself
    if itself and rests and not desk.engaged:
        return None
    name = safe_name(desk.lead if lead is None else shown_name(lead))
    return (TAKEN if itself else PICKED).format(name=name)
