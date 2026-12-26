"""Why an order waits, or was not given, in the one word that the page has for it (`js/lead_words`, `waitsFor`). The lead reads
the reason itself; its person reads in the menu what they can do about it, or that it passes.
"""
from __future__ import annotations

from ade.model.lead_need import WORDS                                        # the person is asked first
from ade.model.orders import NO                                              # to one of those questions
from ade.model.rest import (ASKS, AT_WORK, MOVING, SILENT, STOPPED, UNBEGUN, UNSAID)  # what a row says
from ade.usecases.typing_rule import (MENU, MOVED, RECORD, TYPING, UNREAD, UNSENT, UNTOLD, WAKES)  # and the typing rule

BEHIND = "an order before it is not answered yet"
FAILED = "its last turn failed: tell the person, who goes on there"
SOON = "HAIDES looks again in a moment"
_WORD = {UNSENT: "unsent", MENU: "keys", TYPING: "typing", RECORD: "record", UNTOLD: "untold", WAKES: "wakes", MOVED: "work",
         UNREAD: "list", MOVING: "moving", UNBEGUN: "first", ASKS: "asks", AT_WORK: "work", SILENT: "silent",
         UNSAID: "silent", BEHIND: "behind", FAILED: "failed", SOON: "soon", STOPPED: "stopped", NO: "no",
         **{why: "yes" for why in WORDS.values()}}


def word(why: str) -> str:
    """The page's word for a reason; "" for none. One with more behind it (how a stopped session is started again) is
    known by its beginning; any other comes from a terminal that did not open."""
    if not why:
        return ""
    return _WORD.get(why) or ("stopped" if why.startswith(STOPPED) else "terminal")
