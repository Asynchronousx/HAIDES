"""What a session of a described CLI was started with, kept until it has begun, and what its row says meanwhile. Pure.

A CLI may ask before it begins: whether a folder is trusted, who signs in. Until then it has no conversation and has told
no id, so nothing of its own brings the session back once its program has ended. The app can start it anew, with the same
first prompt, and the CLI asks again. The prompt is the person's own text: it is dropped as soon as the session has had a
turn or its CLI has said what it is called (`entry.heard`, `HeldSource`), and never sent by the app without a press.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # the shape; one thing changed

NOT_BEGUN = "not begun yet"                                                  # it asked something when it was closed
NOT_BEGUN_ENDED = "ended before it began"                                    # its program ended by itself, or by Ctrl+C
NOT_SAID = "did not say that it began"                                       # its program said nothing: it may have
AGAIN = "↵ or a click starts it again"                                       # the way on, in each of these
AGAIN_PROMPT = "↵ or a click starts it again with the same first prompt"     # where one was given


@dataclass(frozen=True)
class First:
    """What a start is given beside its folder."""
    prompt: str = ""                                                         # its first prompt; empty: it waits for one
    model: str | None = None                                                 # None: the CLI's own choice
    effort: str | None = None                                                # as well
    worktree: bool = False                                                   # its CLI makes it a worktree of its own

    def settled(self) -> "First":
        """The same for a session that stands in its worktree already: no second one is made."""
        return replace(self, worktree=False)


def hint(words: str, prompted: bool) -> str:
    """The hover of a row that says one of these."""
    return f"{words}: {AGAIN_PROMPT if prompted else AGAIN}"
