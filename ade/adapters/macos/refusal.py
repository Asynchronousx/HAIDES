"""The one sentence of the second host's halves for a part of the app that has no way there yet, and the error that
carries it. A `ValueError`, so that a caller that already says a refusal in words says this one the same way."""
from __future__ import annotations


def refused(what: str) -> str:
    """The sentence for `what`: «not available on this system: <what>»."""
    return f"not available on this system: {what}"                           # the one form


class Refused(ValueError):
    """A part of the app refused on this system; its text is `refused`'s sentence."""
