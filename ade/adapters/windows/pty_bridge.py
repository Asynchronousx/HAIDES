"""A terminal of the third host: a program on a pseudoconsole (`windows.pseudoconsole`), told to the loop. The class has
the first host's name for every call. Measured on GitHub's Windows Server 2025 (`tests/windows/real_pty_bridge.py`).

- **A call may wait for long**: a read until the program says something, a write until the console takes it, the wait
  for the program's end. Each has a thread of its own, as the documentation of the pseudoconsole asks, and the loop
  never waits.
- **The hangup is the console's own end.** Every program on it is told, and the system ends one that does not leave.
  Whatever is still drawn is read to its end and dropped.
- **The program's end is the console's end too**: what shared the terminal with it gets the hangup, and what it drew
  last is handed on before its end is told.
- **No job, and nobody but the program is ever ended here.** An attach may have started Claude Code's background
  service, a person may have started a session in a shell: both go on.
"""
from __future__ import annotations

import asyncio                                                               # the loop everything is told on
import errno                                                                 # how a missing folder is numbered
import os                                                                    # whether the folder is there
import queue                                                                 # what is still to be typed
import threading                                                             # one reads, one types, one waits
from typing import Callable, Mapping, Sequence                               # the contract's types

from ade.adapters import pty_bridge                                          # the grace and the sizes
from ade.adapters.pty_bridge import Pty, PtyClosed                           # the contract
from ade.adapters.refusal import Refused, refused                            # said when the library is not there
from ade.adapters.windows import process, winapi                             # the program, held; the console's keys
from ade.adapters.windows.env import complete                                # what a program can be started with
from ade.adapters.windows.parents import snapshot                            # who started whom
from ade.adapters.windows.pseudoconsole import Pseudoconsole                 # the console itself
from ade.adapters.windows.run import line, starting                          # what is started; why it did not start

AHEAD = 8                                                                    # pieces handed to the loop, not yet drawn
LAST_WORDS_S = 1.0                                                           # what was drawn last is waited for so long
SETTLES_S = 0.1                                                              # a program this young misses a hangup


class WinPty(Pty):
    """One child process on a fresh pseudoconsole. Used once: `open`, then `close`."""

    def __init__(self):
        """Nothing runs until `open`."""
        super().__init__()                                                   # the callbacks, the end, the code
        self._line: _Line | None = None                                      # the pseudoconsole and its three threads

    async def open(self, argv: Sequence[str], cwd: str, env: Mapping[str, str], cols: int, rows: int) -> None:
        """Start `argv` in `cwd` with `env` on a pseudoconsole of `cols` × `rows`. No shell, and never a script."""
        if self._used:                                                       # one child per pty
            raise RuntimeError("a Pty is used once: open, then close")       # refused: the message says why
        if not pty_bridge._in_range(cols, rows):                             # no child starts at a size it cannot have
            raise ValueError(f"not a terminal size: {cols}x{rows}")          # refused before anything opens
        self._used, whole = True, complete(env)                              # from here, never again
        begun = await asyncio.to_thread(_ready, argv, cwd, whole)            # the disk
        self._line = _Line(asyncio.get_running_loop(), self._given, self._ended)  # nothing runs yet
        try:
            with starting(begun[0]):                                         # a failure names the file
                self._line.start(begun, cwd, whole, cols, rows)              # with no wait: a cancel leaves no child
        except BaseException:                                                # it did not start
            self._line = None                                                # nothing to close
            raise                                                            # the cause, as raised

    @property
    def pid(self) -> int | None:
        """The child's pid once it started, else None."""
        return self._line.child.pid if self._line is not None else None      # read-only

    def is_child(self, pid: int) -> bool:
        """Always: which process started which is not asked on this system, and a program that a script started must not
        be taken for a stranger."""
        return True                                                          # whoever knows the terminal's token

    def busy(self) -> bool:
        """Whether the child, a shell, has started a program that still runs. A console does not say who has it in
        front, so one that was sent to the background counts here. False once the child ended, or when the list cannot
        be read."""
        if self._line is None or self._line.shut:                            # nothing runs in it
            return False
        try:
            return self.pid in snapshot().values()                           # some process names it as its parent
        except OSError:                                                      # the system gives no list
            return False

    def feed_pty(self, data: bytes) -> None:
        """THE one write to the pty: `data` is typed in order by the writing thread. Raises `PtyClosed` once the child
        ended or the pty was closed, and nothing is written then."""
        if self._line is None or self._line.shut:                            # never opened, closed, or ended
            raise PtyClosed("the pty is not open: nothing was written")      # refused: the caller knows
        self._line.type(data)                                                # after anything still queued

    def resize(self, cols: int, rows: int) -> None:
        """Tell the pty its size; a size outside the bounds is ignored (a zero-size container)."""
        if self._line is not None and pty_bridge._in_range(cols, rows):      # open, and a size it can have
            self._line.console.resize(cols, rows)                            # the program is told by its console

    async def close(self) -> int | None:
        """End the child: the hangup, which everything on the terminal gets, then after the grace the child alone is
        ended. Its exit code. The session behind an attach is not touched by this."""
        if self._line is None:                                               # never started
            return None                                                      # nothing
        await self._line.hang_up()                                           # once: a second one finds nothing to do
        if not await self._gone():                                           # it is still there
            self._line.end()                                                 # it alone, never what it started
            await self._gone()                                               # bounded too
        return self._code                                                    # None only if even that did not end it

    async def hang_up(self) -> int | None:
        """The hangup only: nobody is ended by this app. For a launch. Waits up to the grace for the child's end and
        returns its code, or None while it runs on (its end is still told)."""
        if self._line is None:                                               # never started
            return None                                                      # nothing
        await self._line.hang_up()                                           # the terminal goes
        await self._gone()                                                   # it may end on it
        return self._code                                                    # None while it runs

    async def _gone(self) -> bool:
        """True once the child's end was told, waiting for it at most the grace."""
        try:
            await asyncio.wait_for(self._exited.wait(), pty_bridge.CLOSE_GRACE_S)  # the first host's
        except TimeoutError:                                                 # it runs on
            return False                                                     # its caller's to decide
        return True                                                          # its code is there

    def _given(self, data: bytes) -> None:
        """On the loop: one chunk the child wrote, handed on."""
        if self._output is not None:                                         # one consumer: the terminal
            self._output(data)                                               # in order

    def _ended(self, code: int) -> None:
        """On the loop, after the last chunk: the child's end, told once."""
        self._code = code                                                    # as it left
        self._exited.set()                                                   # `close` and `hang_up` go on
        if self._exit is not None:                                           # the terminal tells the pages
            self._exit(code)                                                 # reported once


class _Line:
    """A pseudoconsole, the child on it, and the three threads that wait for them. `given` gets each piece of output and
    `ended` the exit code, both on the loop, in that order."""

    def __init__(self, loop: asyncio.AbstractEventLoop, given: Callable[[bytes], None], ended: Callable[[int], None]):
        """Nothing is started yet."""
        self._loop, self._given, self._ended = loop, given, ended            # where everything is told, and to whom
        self.shut = False                                                    # no more output, no more keys
        self._room = threading.Semaphore(AHEAD)                              # a flood waits for the loop
        self._typed: "queue.SimpleQueue[bytes | None]" = queue.SimpleQueue()  # in order; None: nothing more

    def start(self, argv: Sequence[str], cwd: str, env: Mapping[str, str], cols: int, rows: int) -> None:
        """A new pseudoconsole and `argv` on it, `argv[0]` a full path; then the three threads."""
        block = _block(env)                                                  # refused before anything opens
        winapi.SetConsoleCtrlHandler(None, False)                            # a child inherits «Ctrl+C is ignored»
        self.console = Pseudoconsole(cols, rows)                             # nothing on it yet
        self.child: process.Held = self.console.start(argv, cwd, block)      # it runs; closed, when it does not
        self._settled = self._loop.time() + SETTLES_S                        # a hangup reaches it from then on
        self._reads = threading.Thread(target=self._read, name="pty-reads", daemon=True)  # none holds up an exit
        self._reads.start()                                                  # from its first word
        for name, work in (("pty-types", self._type), ("pty-waits", self._wait)):  # the other two
            threading.Thread(target=work, name=name, daemon=True).start()    # each ends by itself

    def type(self, data: bytes) -> None:
        """`data` after whatever is still to be typed."""
        self._typed.put(data)                                                # never waits

    async def hang_up(self) -> None:
        """Close the pseudoconsole; back once it is, whoever was on it. Not in the first moment of its program: one that
        is still coming to its console is not told, and runs on for nobody (measured: up to some hundredths of a second,
        whatever the console has drawn by then)."""
        self.shut = True                                                     # nothing more is handed on or typed
        await asyncio.sleep(self._settled - self._loop.time())               # no wait at all for any other
        await asyncio.to_thread(self.console.close)                          # an older system waits in it

    def end(self) -> None:
        """End the child at once."""
        try:
            self.child.end()                                                 # it alone
        except OSError:                                                      # not allowed: it runs with higher rights
            pass                                                             # its end is told when it comes

    def _read(self) -> None:
        """The reading thread: all that is drawn, to its end, also when nobody looks: a console waits for its reader."""
        for data in self.console.output():                                   # until the last program has left
            if not self.shut:                                                # somebody draws it
                self._room.acquire()                                         # not faster than the loop
                self._tell(self._take, data)                                 # as it came

    def _type(self) -> None:
        """The writing thread: each piece in order, until None."""
        while (data := self._typed.get()) is not None:                       # waits for the next one
            if self.shut:                                                    # nobody reads it
                continue                                                     # dropped
            try:
                self.console.type(data)                                      # waits until the console has it
            except OSError:                                                  # the console is gone
                continue                                                     # dropped, as on the first host
        self.console.no_more_keys()                                          # after the console's end

    def _wait(self) -> None:
        """The waiting thread: the child's end, then the console's, then both are told."""
        self.child.ended_within(winapi.INFINITE)                             # hours, for a session
        code = self.child.exit_code()                                        # as it left
        self.console.close()                                                 # what it left on its terminal is told
        if not self.shut:                                                    # somebody looks at it
            self._reads.join(LAST_WORDS_S)                                   # its last words first; not a stranger's
        self._typed.put(None)                                                # nothing more is typed
        self._tell(self._over, code)                                         # after the last output

    def _tell(self, call: Callable[..., None], *what: object) -> None:
        """`call` on the loop, in order; nothing once the loop is closed: the app has ended."""
        try:
            self._loop.call_soon_threadsafe(call, *what)                     # at its next turn
        except RuntimeError:                                                 # closed
            self.shut = True                                                 # nobody listens any more

    def _take(self, data: bytes) -> None:
        """On the loop: one piece, and room for the next one."""
        self._room.release()                                                 # whatever its reader does with it
        if not self.shut:                                                    # still open
            self._given(data)                                                # handed on

    def _over(self, code: int) -> None:
        """On the loop, last: the child's end."""
        self.shut = True                                                     # nothing after it
        self.child.close()                                                   # its number may pass on
        self._ended(code)                                                    # told once


def _ready(argv: Sequence[str], cwd: str, env: Mapping[str, str]) -> tuple[str, ...]:
    """`argv` as it is started (`windows.run`), its console's library loaded. Raises `FileNotFoundError` naming the
    folder or the program that is not there."""
    try:
        winapi.CreatePseudoConsole                                           # found here: the disk, never on the loop
    except (OSError, Refused) as error:                                      # not installed with the app, or broken
        raise Refused(refused("a terminal: its library is missing")) from error  # by name
    if not os.path.isdir(cwd):                                               # the system says «the directory name…»
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), cwd)  # as a start fails on the first host
    return line(argv, env)                                                   # never looked up by the system


def _block(env: Mapping[str, str]) -> str:
    """`env` as `CreateProcessW` takes it: `NAME=value` and a zero, one after the other, sorted by name (the last zero
    of all is its buffer's). https://learn.microsoft.com/en-us/windows/win32/procthread/changing-environment-variables
    """
    for name in env:                                                         # each would change what follows it
        if not name or "=" in name or "\0" in name + env[name]:              # not one variable
            raise ValueError(f"not a variable a program can be given: {name!r}")  # its value is never said
    return "".join(f"{name}={env[name]}\0" for name in sorted(env))          # `complete` has them in capitals
