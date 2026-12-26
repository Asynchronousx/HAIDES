"""The options that Claude Code keeps with a background session and wakes it with (`respawnFlags` of its job file,
read on 2.1.358): they follow what its person changes in it, Shift+Tab among it. Pure.
"""
from __future__ import annotations

from ade.model.claude.standing import BYPASS                                 # the mode that skips every question

NAMES = {"--permission-mode": "mode", "--model": "model", "--effort": "effort"}  # the three that change what it does
SKIPS = "--dangerously-skip-permissions"                                    # the other word for that mode


def saved(flags: object) -> dict[str, str]:
    """The mode, the model and the effort that `flags` name, the last word of each; nothing for another shape."""
    words = flags if isinstance(flags, list) and all(isinstance(one, str) for one in flags) else []
    found, before = {}, ""
    for word in words:
        name, _, value = word.partition("=")                                 # written in one word too
        if word == SKIPS:
            found["mode"] = BYPASS
        elif name in NAMES and value:
            found[NAMES[name]] = value
        elif before in NAMES and not word.startswith("--"):                 # the word after its name
            found[NAMES[before]] = word
        before = word
    if found.get("mode") == "manual":                                        # its own other word for `default`
        found["mode"] = "default"
    return found
