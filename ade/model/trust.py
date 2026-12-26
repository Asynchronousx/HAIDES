"""A folder whose CLI does not trust it yet: a resume run there is refused, and one act is offered, «trust this folder
and open it»: the same line run in the pane, where the person answers that CLI's own question. The app never answers
it, never types into it, and never reads or writes a file of the CLI's. How a CLI words its refusal is that CLI's
(`model/claude/trust`). Pure: no I/O.
"""
from __future__ import annotations

from ade.model.state import TrustOffer                                       # what the act runs

OFFER = "trust this folder and open it"                                      # the act's words, on a card or a line


class NotTrusted(RuntimeError):
    """A resume refused for its folder: its words are the refusal's, as before; the offer goes apart, in the answer's
    `trust` (`usecases.commands.table`), never appended to the words."""

    def __init__(self, words: str, offer: TrustOffer):
        """`words`, as said before; `offer`, what the act runs."""
        super().__init__(words)                                              # the answer's `error`
        self.offer = offer                                                   # the answer's `trust`
