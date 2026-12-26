"""The variables a described CLI starts with, in its terminal and as a server: the person's own, as their terminal would
give them, less what only this app put there. Pure.

A server outlives the app, and what it was started with stays with it and with every command it runs, for days. So
three things never go into it: the app's own variables, those of the package the app runs from, whose files are gone
once the app is, and those of a coding session the app was started from. Nothing else is touched: a key, a proxy or a
folder the person has set for a CLI is what makes it work.
"""
from __future__ import annotations

from typing import Iterable, Mapping                                         # the groups of marks; an environment

OURS = ("ADE_SHELL_BACKEND", "OSC7577_TOKEN")                                # the window's words to the app; the secret
                                                                             # of one terminal, not a server's business
PACKAGE = ("APPIMAGE", "APPDIR", "ARGV0", "OWD")                             # the AppImage's runtime sets these


def cleaned(variables: Mapping[str, str], marks: Iterable[tuple[str, ...]] = ()) -> dict[str, str]:
    """A copy of `variables` without the three. `marks` holds, for each described CLI, the variables it sets for the
    commands of a session (`Description.marks`): a group goes whole, and only when its first is there. Without that one
    the app was not started from such a session, and a `PAGER` or a `NO_COLOR` is the person's own."""
    within = [group for group in marks if group and group[0] in variables]   # the sessions the app stands in
    dropped = {*OURS, *PACKAGE, *(name for group in within for name in group)}  # by name, never by value
    return {name: value for name, value in variables.items() if name not in dropped}
