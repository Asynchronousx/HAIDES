"""What the person is asked while a session leads the others, and what the lead reads meanwhile. Pure."""
from __future__ import annotations

from typing import NamedTuple                                                # one question

ACCOUNT, NO_PROMPTS, STOPPED = "account", "no_prompts", "stopped"            # its kinds, as the page has them
WORDS = {                                                                    # each as the lead reads it: why it waits
    ACCOUNT: "this is about a session on another account: the person is asked first, once.",
    NO_PROMPTS: "it works without asking for permission: the person is asked first, once.",
    STOPPED: "the person stopped it: they are asked whether it may go on.",
}
FOR_ALL = (ACCOUNT, NO_PROMPTS)                                              # one yes is for every session, until the
#                                                                              leading ends; the other for that session


class Need(NamedTuple):
    """One question to the person."""
    kind: str
    session: str                                                             # the key of the session it is about
