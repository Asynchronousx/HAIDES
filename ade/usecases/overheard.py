"""A terminal whose program is also listened to, for the check of a coding CLI. It is the app's own pty in everything:
each byte goes on as it came, first, so that the program is answered as soon as in the app; what it said of itself is
kept beside it (`model/cli_check/heard`), all of it, where the app keeps the last word alone.
"""
from __future__ import annotations

from typing import Callable, Mapping, Sequence                               # who draws, who hears of the end; the line

from ade.adapters.clock import Clock                                         # how long each thing took
from ade.adapters.pty_bridge import Pty                                      # the terminal itself
from ade.model.cli_check.heard import Heard, Terminal, after                 # what is heard
from ade.model.terminal.program_resume import TOKEN_NAME                     # the variable that holds its token
from ade.model.terminal.stream import read                                   # whole sequences


class Overheard:
    """One terminal, used once, as a `Pty`."""

    def __init__(self, pty: Pty, clock: Clock, windows: bool = False):
        """Nothing runs yet. `windows`: whose paths the program writes."""
        self._pty, self._clock, self._windows = pty, clock, windows          # the terminal; the outside world
        self._token, self._cut = "", b""                                     # of this terminal; a sequence cut in two
        self.heard = Heard()                                                 # what it said so far
        self.began = self.spoke = clock.monotonic()                          # when it started; when there was something
                                                                             # new: another state, its first word to read
        self.drew: float | None = None                                       # its first word to read
        self.over: float | None = None                                       # its end, by itself or by a hang-up
        self.code: int | None = None                                         # and how

    def __getattr__(self, name: str) -> object:
        """Everything else is the terminal's own: its size, what is typed, the hang-up, its program's number."""
        return getattr(self._pty, name)

    @property
    def ran(self) -> bool:
        """Whether its program was started at all."""
        return self._pty.pid is not None                                     # it stays when that has ended

    async def open(self, argv: Sequence[str], cwd: str, env: Mapping[str, str], cols: int, rows: int) -> None:
        """Start the program, as the pty does; what it signs is signed with the token it is given here."""
        self._token, self.began = env.get(TOKEN_NAME, ""), self._clock.monotonic()
        await self._pty.open(argv, cwd, env, cols, rows)

    def on_output(self, callback: Callable[[bytes], None]) -> None:
        """Its bytes go to `callback` first: that is who answers its questions, some of which wait no longer than a
        quarter of a second."""
        def both(data: bytes) -> None:
            """One read."""
            callback(data)
            self._listen(data)
        self._pty.on_output(both)

    def on_exit(self, callback: Callable[[int | None], None]) -> None:
        """Its end is told as well."""
        def both(code: int | None) -> None:
            """Once."""
            self.over, self.code = self._clock.monotonic(), code
            callback(code)
        self._pty.on_exit(both)

    def _listen(self, data: bytes) -> None:
        """One read: whole sequences, and what was drawn between them."""
        found, left = read(self._cut, data)
        whole, before, now = self._cut + data, self.heard, self._clock.monotonic()
        self._cut = left                                                     # its end comes with the next one
        self.heard = after(before, found, whole[:len(whole) - len(left)],
                           Terminal(self._token, self._clock.now(), self._own, self._windows))
        if self.heard.said != before.said:                                   # another state
            self.spoke = now
        if self.drew is None and self.heard.letters:                         # the first word of all: perhaps its last,
            self.drew = self.spoke = now                                     # and it ends in a moment

    def _own(self, pid: int) -> bool:
        """Whether this process is the program of the terminal, or what a small script put in its place."""
        return pid == self._pty.pid or self._pty.is_child(pid)
