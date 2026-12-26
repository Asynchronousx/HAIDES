"""GNOME Terminal's profiles as a test sets them: by default the dump of `tests/fixtures/terminal-profiles.dconf`
(the real format, made-up colours, names and ids), None for a machine without `dconf`, or an error to raise."""
from __future__ import annotations

from pathlib import Path                                                     # the fixture

from ade.adapters.terminal_profiles import ProfilesError, TerminalProfiles  # the adapter it stands for

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "terminal-profiles.dconf"  # seven profiles, made up


class FakeTerminalProfiles:
    """`raw` is what `dconf dump` would print (None: no `dconf`); `error`, when set, is raised instead."""
    ADAPTER = TerminalProfiles                                               # checked against it
    absent: str | None = None                                                # a system that never has any, when a test sets it

    def __init__(self, raw: str | None = None):
        """With None, the fixture's dump."""
        self.raw = FIXTURE.read_text(encoding="utf-8") if raw is None else raw  # the real format
        self.error: ProfilesError | None = None                              # a failing dconf, when a test wants one

    async def dump_raw(self) -> str | None:
        """The dump; None when there is no `dconf` or it printed nothing, as the real one answers."""
        if self.error is not None:                                           # dconf failed
            raise self.error                                                 # as the real one raises it
        return self.raw if self.raw and self.raw.strip() else None           # nothing printed: None
