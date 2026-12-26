"""What the row of the session that leads the others says of that: what its person is asked before it goes on, and
whether an order that it gave has no answer yet. Pure.

The question is HAIDES's own, not its CLI's: the row takes it like any other question (`model.session.state_words`: the
orange dot, counted, told once), and what may be typed into the session is what it was (`model/rest`).

An order is to a lead what a program is that a session started: with its turn over and one of them out it is «waiting»
(`model.session.waits_on_led`), not at rest, for HAIDES writes to it once there is an answer.
"""
from __future__ import annotations

from typing import Mapping                                                   # what is pushed

from ade.model.lead_state import ASKS_YOU                                    # its session waits for the person
from ade.model.orders import OPEN                                            # its answer is still to come
from ade.model.session import WORDS_NEEDS_YOU                                # as every question begins

_ABOUT = {"account": "use another account?", "no_prompts": "order one that asks no permission?",  # by the kind of the
          "stopped": "wake one that you stopped?"}                           # question (`model/lead_need`)
_OUT = frozenset({*(one.value for one in OPEN), ASKS_YOU})                   # `GivenState.state`: no answer yet


def asked(lead: Mapping[str, object] | None) -> dict[str, str]:
    """The key of the row that asks → its words, from the pushed `lead` (`model.state.LeadState`); empty when nothing is
    asked. One that has not heard what was typed into it twice says so too. A kind with no words of its own says «needs you»."""
    needs = lead.get("needs") if lead else None
    if not lead or lead.get("stopped"):
        return {}
    if not needs:                                                            # it waits for a line that it never got
        unheard = lead.get("unheard")
        return {lead["session"]: f"{WORDS_NEEDS_YOU}: open it, {unheard}"} if unheard else {}
    about = _ABOUT.get(needs["kind"])
    return {lead["session"]: f"{WORDS_NEEDS_YOU}: {about}" if about else WORDS_NEEDS_YOU}


def awaits(lead: Mapping[str, object] | None) -> frozenset[str]:
    """The key of the session that leads while an order that it gave has no answer yet, from the pushed `lead`; else
    empty. One whose session asks its person has none either."""
    if not lead or lead.get("stopped"):
        return frozenset()
    return frozenset({lead["session"]} if any(one["state"] in _OUT for one in lead["given"]) else ())
