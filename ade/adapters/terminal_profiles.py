"""The only module that runs `dconf` (guard), with `dump` and nothing else: the colour profiles of GNOME
Terminal. Parsing is `model.palette_import.parse_profiles`.

A missing `dconf`, or a dump that prints nothing (no profile stored), is None; a `dconf` that fails, hangs or
prints something unreadable is a `ProfilesError` with its raw output, never an empty answer.

A system that has no GNOME Terminal is asked nothing (`NoProfiles`): where a bare name is looked up in the current
folder first, a `dconf` that stands in a checkout would be the one that is found, and run at every start.
"""
from __future__ import annotations

from ade.adapters import _process                                            # bounded runs, always reaped
from ade.adapters.refusal import refused                                     # a system that has no such terminal

EXECUTABLE = "dconf"                                                         # found on the PATH, or absent
ARGS = ("dump", "/org/gnome/terminal/legacy/profiles:/")                     # read-only
_TIMEOUT_S, _MAX_BYTES = 10.0, 1024 * 1024                                   # seven profiles are a few kilobytes


class ProfilesError(RuntimeError):
    """`dconf dump` ran and gave no readable answer; `raw` is what it printed, shown as written."""

    def __init__(self, message: str, raw: str):
        """`message` says what failed; `raw` is the output."""
        super().__init__(message)                                            # the message
        self.raw = raw                                                       # never hidden


class TerminalProfiles:
    """Reads the terminal's profiles; changes none."""
    absent: str | None = None                                                # why a system never has any, where one does not

    async def dump_raw(self) -> str | None:
        """What `dconf dump` printed for the profiles, or None when `dconf` is missing or prints nothing. Raises
        `ProfilesError` when it fails, hangs or prints something that is not UTF-8."""
        try:
            text = await _process.output_text((EXECUTABLE, *ARGS), _TIMEOUT_S, _MAX_BYTES)  # `dump` only
        except _process.Failed as failed:                                    # ran, and gave no readable answer
            raise ProfilesError(str(failed), failed.raw) from failed         # typed, with the raw output
        return text if text and text.strip() else None                       # nothing stored: None


class NoProfiles(TerminalProfiles):
    """A system without GNOME Terminal: there are no profiles of its, and no program is asked for them."""
    absent = refused("the terminal's own font")                              # the one sentence, for the log

    async def dump_raw(self) -> str | None:
        """None: nothing is stored there."""
        return None                                                          # as where `dconf` is missing
