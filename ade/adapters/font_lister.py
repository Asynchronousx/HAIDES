"""The only module that runs `fc-list` and `fc-match` (guard): the installed monospace families, and the one the system
draws where a program asks for «monospace».

`fc-list` prints one line per font file, each the file's family names separated by commas, with `\\`, `-`, `:` and
`,` inside a name escaped by a backslash (fontconfig's unparse). A missing `fc-list` is None (the panel offers a
free-text field); one that fails, hangs or prints something unreadable is a `FontListError` with its raw output. A font
file of several weights (a variable one) carries no spacing, so that `fc-list` leaves it out: the system's own monospace
is often such a one, and is added by the name `fc-match` gives it.
"""
from __future__ import annotations

from typing import Iterable                                                  # names to sort

from ade.adapters import _process                                            # bounded runs, always reaped

EXECUTABLE = "fc-list"                                                       # found on the PATH, or absent
ARGS = (":spacing=mono", "family")                                           # monospace families only
MATCH = ("fc-match", "-f", "%{family}", "monospace")                         # the system's own, by its name
_TIMEOUT_S, _MAX_BYTES = 10.0, 4 * 1024 * 1024                               # a font cache rebuild can take seconds


class FontListError(RuntimeError):
    """`fc-list` ran and did not give a readable list; `raw` is what it printed, shown as written."""

    def __init__(self, message: str, raw: str):
        """`message` says what failed; `raw` is the output."""
        super().__init__(message)                                            # the message
        self.raw = raw                                                       # never hidden


def _names(line: str) -> list[str]:
    """The family names of one line: split at commas that are not escaped, then unescaped."""
    names, current, escaped = [], [], False                                  # what is found, the name being read
    for char in line:                                                        # one character at a time
        if escaped:                                                          # the character after a backslash
            current.append(char)                                             # taken as it is
            escaped = False                                                  # back to normal
        elif char == "\\":                                                   # an escape
            escaped = True                                                   # the next character is literal
        elif char == ",":                                                    # the end of one name
            names.append("".join(current))                                   # kept
            current = []                                                     # the next name
        else:                                                                # an ordinary character
            current.append(char)                                             # part of the name
    names.append("".join(current))                                           # the last name
    return [name.strip() for name in names if name.strip()]                  # empty ones dropped


def _sorted_unique(names: Iterable[str]) -> list[str]:
    """Each name once, sorted as a person reads a list (case aside, then exactly); the fake uses it too."""
    return sorted(set(names), key=lambda name: (name.casefold(), name))      # stable and readable


class FontLister:
    """Lists fonts; installs and reads none."""

    async def monospace_families(self) -> list[str] | None:
        """The family names, each once, sorted; None when `fc-list` is missing (the panel then offers a free-text
        field). Raises `FontListError` when it fails, hangs or prints something that is not UTF-8."""
        try:
            text = await _process.output_text((EXECUTABLE, *ARGS), _TIMEOUT_S, _MAX_BYTES)  # read-only
        except _process.Failed as failed:                                    # ran, and gave no readable list
            raise FontListError(str(failed), failed.raw) from failed         # typed, with the raw output
        if text is None:                                                     # no fc-list on this machine
            return None                                                      # the free-text field
        listed = [name for line in text.splitlines() for name in _names(line)]  # each file's
        system = await self.system_monospace()                               # listed by its spacing too, or not
        return _sorted_unique([*listed, *([system] if system else [])])      # once; [] only when none

    async def system_monospace(self) -> str | None:
        """The family drawn where «monospace» is asked for; None when the machine does not say it: the list is as good
        without it."""
        try:
            said = await _process.output_text(MATCH, _TIMEOUT_S, _MAX_BYTES)  # read-only
        except _process.Failed:                                              # ran, and gave no name
            return None
        names = [name.strip() for name in (said or "").split(",") if name.strip()]  # not escaped here, unlike a list's
        return names[0] if names else None                                   # its first name: the family's own
