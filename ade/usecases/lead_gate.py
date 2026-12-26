"""What stands between a command of the session that leads and its handler: nothing is ended under the person's hands, and
they are asked first where `usecases/lead_asks` says so. The command table asks here for each of the lead's commands
that `model/may.TOUCHES` names, so no handler has to think of it. An order is not among them: it waits by itself.
"""
from __future__ import annotations

from math import ceil                                                        # whole seconds
from typing import Mapping                                                   # a command's arguments

from ade.model.lead_need import ACCOUNT, NO_PROMPTS, Need                    # a question
from ade.model.may import CONTENT, IN_FRONT, TOUCHES, Touch                  # what a command does to a session
from ade.model.row import Row                                                # a session
from ade.model.session import SessionNameError, find_row                     # one by its name
from ade.model.source import conversation_of, source_of                      # its conversation; its account
from ade.usecases.order_desk import OrderDesk                                # who is asked
from ade.usecases.order_parts import Parts                                   # what every desk works with
from ade.usecases.typing_rule import QUIET_S                                 # how long a key counts
from ade.usecases.sessions import Sessions                                   # the rows

TYPING = "the person typed there a moment ago, and nothing was done: try again in a few seconds, {seconds} at least"
START, CARRY, SELECT, RESTORE = "start", "carry", "select", "restore"        # those with an argument of their own


def named_one(sessions: Sessions, named: str) -> Row | None:
    """The one session that a command names so, a hidden one by its conversation; None: none, or several."""
    rows = tuple({row.key: row for row in (*sessions.rows(), *sessions.shown_rows())}.values())
    hidden = next((row for row in rows if named and conversation_of(row) == named), None)
    try:
        return hidden or find_row(rows, named)
    except SessionNameError:                                                 # its handler says so
        return None


def under_hands(name: str, row: Row, parts: Parts, front: bool) -> str | None:
    """Why no command from outside, whoever's, ends `row` or takes it out of its window now, or None: the person pressed a
    key in it a moment ago, or `front`, it is the one in front of them and they are at the keys."""
    last = parts.hands.last(row.key) if parts.hands is not None else None
    left = 0.0 if last is None else last + QUIET_S - parts.clock.monotonic()
    if left > 0 or front:
        return f"{name}: {TYPING.format(seconds=max(1, ceil(left)))}"
    return None


def not_now(name: str, args: Mapping[str, object], row: Row | None, desk: OrderDesk, parts: Parts) -> str | None:
    """Why the lead's command about `row` is not done now, or None. What the person is asked for is asked by this."""
    touch = TOUCHES.get(name) or (Touch() if name in CONTENT or name in IN_FRONT else None)
    if touch is None or name == SELECT and not (args.get("open") or args.get("now")):  # it looks, or orders the list
        return None
    named = str(args.get("session") or args.get("session_id") or "")
    if row is not None and (row.key == desk.lead or name == SELECT and row.pid and not parts.stopped.asks(row)):
        return None                                                          # itself; one that runs is only shown
    need = _account(name, args, named, row, desk, parts) or _unasked(name, args, desk, parts)
    if need is None and row is not None:
        need = desk.asks.of(row, desk.lead, wakes=touch.wakes, works=False)
    if need is None:
        return None
    return f"{name}: {desk.asks.refuse(need, name if row is None else f'{name} {row.key}')}"


def _account(name: str, args: Mapping[str, object], named: str, row: Row | None, desk: OrderDesk,
             parts: Parts) -> Need | None:
    """The question before another account is used by a start, by a move to it, or by a hidden session that no list has."""
    to = args.get("source") if name in (START, CARRY) else None              # the account it names, by its name or its id
    try:
        other = parts.sources.named(to) if to else named if row is None and name == RESTORE else desk.lead
    except (LookupError, ValueError):                                        # no such account: its handler says so
        return None
    if source_of(other) == source_of(desk.lead) or desk.asks.allowed(ACCOUNT):
        return None
    return Need(ACCOUNT, desk.lead if row is None else row.key)


def _unasked(name: str, args: Mapping[str, object], desk: OrderDesk, parts: Parts) -> Need | None:
    """The question before a start, whose first prompt is an order, where the new session is known to ask no permission:
    its CLI never does, or one that was started there before does not."""
    if name != START or desk.asks.allowed(NO_PROMPTS):
        return None
    try:
        key = parts.sources.named(args["source"]) if args.get("source") else desk.lead  # its own account, when it names none
        never = parts.sources.of(key).source.can.asks_nobody
    except (LookupError, ValueError):                                        # no such account: its handler says so
        return None
    return Need(NO_PROMPTS, desk.lead) if never or desk.starts_unasked(source_of(key)) else None
