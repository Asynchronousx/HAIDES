"""A pty running a command line it is given: read, write, resize, close. Knows nothing of `claude`.

The only module that calls `os.write` (guard). `feed_pty` is the one write, and the file descriptor is never handed
out. The pseudo-terminal's own calls (a new pair, its size, the child's controlling terminal) are `posix/tty`'s. Proven
against real sessions: openpty, setsid with the slave as controlling terminal, loop reader, queued writes and
hangup→TERM→KILL; the master is closed when the start fails, and what the child left in the pty is handed on before
`on_exit` is called.
"""
from __future__ import annotations

import asyncio                                                               # the loop's reader and the child's wait
import os                                                                    # read, write, close, non-blocking
import signal                                                                # TERM, then KILL, on close
from typing import Callable, Mapping, Sequence                               # callbacks, the environment, the line

READ_SIZE = 65536                                                            # bytes per read
CLOSE_GRACE_S = 2.0                                                          # after the hangup, before TERM, then KILL
MIN_SIZE, MAX_SIZE = 1, 1000                                                 # columns and rows; anything else is ignored
_LAST_READS = 64                                                             # reads of what is left once the child ended


class PtyClosed(RuntimeError):
    """`feed_pty` after the child ended or the pty was closed: nothing was written, and the caller is told so."""


def _in_range(cols: int, rows: int) -> bool:
    """A size a terminal can have: a zero-size container or an absurd value is not one."""
    return MIN_SIZE <= cols <= MAX_SIZE and MIN_SIZE <= rows <= MAX_SIZE     # both bounds, both sides


class Pty:
    """One child process on a fresh pty. Used once: `open`, then `close`."""

    def __init__(self):
        """Nothing runs until `open`."""
        self._output: Callable[[bytes], None] | None = None                  # set by `on_output`
        self._exit: Callable[[int | None], None] | None = None               # set by `on_exit`
        self._fd: int | None = None                                          # the master side, never handed out
        self._proc: asyncio.subprocess.Process | None = None                 # the child
        self._reaper: asyncio.Task | None = None                             # waits for the child's end
        self._pending = b""                                                  # bytes not yet taken by the kernel
        self._writing = False                                                # a writer callback is registered
        self._used = False                                                   # `open` was called once
        self._exited = asyncio.Event()                                       # set when the child is reaped
        self._code: int | None = None                                        # its exit code, once reaped

    async def open(self, argv: Sequence[str], cwd: str, env: Mapping[str, str], cols: int, rows: int) -> None:
        """Start `argv` in `cwd` with `env`, the pty as its controlling terminal, at `cols` × `rows`; its output is
        read through the event loop. No shell."""
        if self._used:                                                       # one child per pty
            raise RuntimeError("a Pty is used once: open, then close")       # refused: the message says why
        if not _in_range(cols, rows):                                        # no child starts at a size it cannot have
            raise ValueError(f"not a terminal size: {cols}x{rows}")          # refused before anything opens
        from ade.adapters.posix import tty                                   # here: this module imports on every host
        self._used = True                                                    # from here, never again
        master, slave = tty.pair()                                           # a new pair
        try:
            tty.set_size(master, cols, rows)                                 # the size before the child reads it
            self._proc = await asyncio.create_subprocess_exec(               # no shell: the argv as given
                *argv, cwd=cwd, env=dict(env), stdin=slave, stdout=slave, stderr=slave,  # the pty is all three
                start_new_session=True, preexec_fn=tty.make_controlling)     # setsid, then the controlling tty
        except BaseException:                                                # it did not start
            os.close(master)                                                 # no descriptor is left behind
            raise                                                            # the cause, as raised
        finally:
            os.close(slave)                                                  # only the child keeps the slave
        os.set_blocking(master, False)                                       # reads and writes never block the loop
        self._fd = master                                                    # kept private
        loop = asyncio.get_running_loop()                                    # the loop that reads it
        loop.add_reader(master, self._read_once)                             # output through the loop
        self._reaper = loop.create_task(self._reap())                        # wait for the end in the background

    def on_output(self, callback: Callable[[bytes], None]) -> None:
        """Hand every chunk the child writes to `callback`; set before `open`."""
        self._output = callback                                              # one consumer

    def on_exit(self, callback: Callable[[int | None], None]) -> None:
        """Call `callback` with the exit code once the child is reaped; set before `open`."""
        self._exit = callback                                                # one consumer

    @property
    def pid(self) -> int | None:
        """The child's pid once it started, else None (the pane's own `claude attach` is told apart
        from another client of the same session by it)."""
        return self._proc.pid if self._proc is not None else None            # read-only

    def is_child(self, pid: int) -> bool:
        """Whether that process is the child, or stands in its place: the program that a small script starts is in the
        script's process group, while a command that a program runs has a group of its own. False once it is gone."""
        try:
            return self._proc is not None and os.getpgid(pid) == self._proc.pid  # setsid made the group
        except OSError:                                                      # no such process any more
            return False                                                     # nobody can say whose it was

    def busy(self) -> bool:
        """Whether another program than the child has the terminal in front: a command at work in a shell. One that was
        sent to the background is not told: some shells keep helpers of their own there. False once the child ended."""
        if self._fd is None or self._proc is None or self._exited.is_set():  # nothing runs in it
            return False
        from ade.adapters.posix import tty                                   # loaded by `open` already
        return tty.in_front(self._fd) not in (None, 0, self._proc.pid)       # setsid made the child's own group

    def feed_pty(self, data: bytes) -> None:
        """THE one write to the pty. Called from `usecases.terminal.Terminal.send_input` and `usecases.unseen` only
        (guard). Bytes the kernel does not take at once are kept and written in order; nothing after the
        child ended: then `PtyClosed` is raised and no byte is written."""
        if self._fd is None or self._proc is None or self._exited.is_set():  # closed, never opened, or ended
            raise PtyClosed("the pty is not open: nothing was written")      # refused: the caller knows
        self._pending += bytes(data)                                         # in order, after anything still queued
        self._flush()                                                        # as much as fits now

    def resize(self, cols: int, rows: int) -> None:
        """Tell the pty its size; a size outside `MIN_SIZE`..`MAX_SIZE` is ignored (a zero-size container)."""
        if self._fd is None or not _in_range(cols, rows):                    # closed, or a zero-size container
            return                                                           # nothing to tell
        from ade.adapters.posix import tty                                   # loaded by `open` already
        tty.set_size(self._fd, cols, rows)                                   # the ioctl; SIGWINCH follows

    async def close(self) -> int | None:
        """End the child: a hangup, then TERM, then KILL, and return its exit code. The session behind an attach
        is not touched by this."""
        if self._fd is not None:                                             # once
            self._stop_reading()                                             # no callbacks on a closed fd
            os.close(self._fd)                                               # hangup for the child's session
            self._fd, self._pending = None, b""                              # `feed_pty` now refuses
        if self._proc is None:                                               # never started
            return None                                                      # nothing
        for sig in (None, signal.SIGTERM, signal.SIGKILL):                   # hangup first, then the two signals
            if sig is not None and not self._exited.is_set():                # still there
                try:
                    os.killpg(self._proc.pid, sig)                           # its whole session (setsid made a group)
                except ProcessLookupError:                                   # already gone
                    pass                                                     # nothing to do
            try:
                await asyncio.wait_for(self._exited.wait(), CLOSE_GRACE_S)   # give it the grace period
                break                                                        # reaped, `on_exit` called
            except TimeoutError:                                             # not yet: next signal
                continue                                                     # the next one
        return self._code                                                    # None only if even KILL did not reap it

    async def hang_up(self) -> int | None:
        """Close the master side only: a hangup for the child's session, and never a signal. For a launch, whose
        child may have started a supervisor in its own process group: that group is left alone. Waits up to
        `CLOSE_GRACE_S` for the child's end and returns its code, or None while it runs on (it is still reaped when
        it ends)."""
        if self._fd is not None:                                             # once
            self._stop_reading()                                             # no callbacks on a closed fd
            os.close(self._fd)                                               # the hangup, nothing more
            self._fd, self._pending = None, b""                              # `feed_pty` now refuses
        if self._proc is None:                                               # never started
            return None                                                      # nothing
        try:
            await asyncio.wait_for(self._exited.wait(), CLOSE_GRACE_S)       # it may end on the hangup
        except TimeoutError:                                                 # it runs on: not signalled
            pass                                                             # reaped whenever it ends
        return self._code                                                    # None while it runs

    def _read_once(self) -> bool:
        """The loop's reader: hand one chunk on; at the end (EIO on Linux) stop reading. True when bytes came."""
        if self._fd is None:                                                 # closed meanwhile
            return False                                                     # nothing to read
        try:
            data = os.read(self._fd, READ_SIZE)                              # what the child wrote
        except BlockingIOError:                                              # nothing there now
            return False                                                     # nothing more to do
        except OSError:                                                      # EIO: the slave side is gone
            data = b""                                                       # the end
        if not data:                                                         # end of output
            self._stop_reading()                                             # no more callbacks
            return False                                                     # nothing came
        if self._output is not None:                                         # one consumer: the terminal
            self._output(data)                                               # handed on
        return True                                                          # a chunk came

    def _stop_reading(self) -> None:
        """Remove the loop's reader and writer."""
        if self._fd is not None:                                             # still open
            loop = asyncio.get_running_loop()                                # the loop that registered them
            loop.remove_reader(self._fd)                                     # no more reads
            if self._writing:                                                # a pending write callback
                loop.remove_writer(self._fd)                                 # no callback needed
                self._writing = False                                        # kept for below

    async def _reap(self) -> None:
        """Wait for the child, hand on what it left in the pty, then report its exit code."""
        self._code = await self._proc.wait()                                 # the loop's child watcher reaps it
        for _ in range(_LAST_READS):                                         # its last output comes before the exit
            if not self._read_once():                                        # nothing more, or the end
                break                                                        # done
        self._exited.set()                                                   # `feed_pty` refuses from here
        if self._exit is not None:                                           # the terminal tells the pages
            self._exit(self._code)                                           # reported once

    def _flush(self) -> None:
        """Write queued bytes; register a writer callback when the kernel's buffer is full."""
        loop = asyncio.get_running_loop()                                    # for the writer callback
        while self._pending and self._fd is not None:                        # until empty or blocked
            try:
                n = os.write(self._fd, self._pending)                        # a partial write is possible
            except BlockingIOError:                                          # the buffer is full: try later
                if not self._writing:                                        # register once
                    loop.add_writer(self._fd, self._flush)                   # called when the kernel takes more
                    self._writing = True                                     # kept for below
                return                                                       # nothing more to do
            except OSError:                                                  # the child is gone: drop the bytes
                self._pending = b""                                          # nothing can take them
                break                                                        # enough
            self._pending = self._pending[n:]                                # what is left
        if self._writing and self._fd is not None:                           # emptied: no callback needed
            loop.remove_writer(self._fd)                                     # no callback needed
            self._writing = False                                            # kept for below
