"""An autostart entry in memory: nothing is written, no interpreter is run. `on` and `off` change it, `status` and `said`
read it, and what a test names is refused as the real one refuses it."""
from __future__ import annotations

from pathlib import Path                                                     # where the entry would be

from ade.adapters.autostart import FILE_NAME, MANAGED, OFF, ON, Autostart, AutostartRefused  # the adapter; its words


class FakeAutostart:
    """`state` is what `status` answers, one of the adapter's five words (off by default); `error`, when set, is raised by
    every call but `path` (a host with no way to start at login, an entry of another program)."""
    ADAPTER = Autostart                                                      # checked against it

    def __init__(self, state: str = OFF):
        """No entry, unless a test says so."""
        self.state = state                                                   # what is there
        self.error: AutostartRefused | None = None                           # a refusal, when a test wants one

    def path(self) -> Path:
        """A made-up place, never looked at."""
        return Path("/home/user/.config/autostart") / FILE_NAME              # the fixtures' made-up home

    def read(self) -> dict[str, str] | None:
        """This app's mark alone, or None when there is no entry."""
        return None if self._state() == OFF else {MANAGED: "true"}           # enough for a reader of the mark

    def status(self) -> str:
        """The state a test set, or the last `on` or `off` left."""
        return self._state()                                                 # one of the five words

    def said(self) -> str:
        """The state in one made-up line."""
        return f"made-up entry: {self._state()}"                             # printed by `--autostart status`

    async def on(self) -> str:
        """The entry is there from now on; the words."""
        self._state()                                                        # refused, when a test says so
        self.state = ON                                                      # kept in memory
        return "made-up entry: written"                                      # printed by `--autostart on`

    def off(self) -> str:
        """No entry from now on; the words."""
        self._state()                                                        # refused, when a test says so
        self.state = OFF                                                     # dropped
        return "made-up entry: removed"                                      # printed by `--autostart off`

    def _state(self) -> str:
        """What is there, or the refusal a test set."""
        if self.error is not None:                                           # refused
            raise self.error                                                 # as the real one says it
        return self.state                                                    # what is there
