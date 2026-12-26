"""The third host's pseudoconsole (ConPTY): a console nobody sees, that draws into one pipe and reads its keys from
another; and one program started on it. The calls are the system's, in the order its documentation gives
(https://learn.microsoft.com/en-us/windows/console/creating-a-pseudoconsole-session).

They are found in the `conpty.dll` that comes with `pywinpty` 3.1.2, its `OpenConsole.exe` beside it. Both are
Microsoft's own (https://github.com/microsoft/terminal, `src/winconpty`), newer than those of many a system: with them a
program's status messages come through, as measured on a real one.

The program does not inherit how this process hears of errors (`CREATE_DEFAULT_ERROR_MODE`): the window that starts the
app has the system's boxes turned off, as every program over `libuv` has
(https://github.com/libuv/libuv/blob/v1.x/src/win/core.c, `uv__init`), and in a shell started so, a program that lacks a
library would end without a word.

The package's own class is not used, because it goes on using a handle after it has closed it: in `winpty-rs` 1.0.8,
`src/pty/base.rs`, the thread `alive_thread` still waits on `reader_exit_event` when `drop` has given it back. The
system gives that number to whatever is made next, a wait takes the signal of an event or a semaphore, and the thread
it was meant for sleeps for ever. That was seen twice on GitHub's Windows Server 2025, with terminals opened and closed
one after the other: the app's loop stood still for ever, once among a dozen of them, once among a hundred. With the
calls made here 150 in a row all end and leave nothing behind (`tests/windows/real_pty_bridge.py`).
"""
from __future__ import annotations

import contextlib                                                            # the one call that fails by design
import ctypes                                                                # the room the calls write in
import os                                                                    # the two pipes
import subprocess                                                            # a line quoted as that system reads it
import threading                                                             # closed once, never asked after it
from ctypes import byref, sizeof                                             # an answer's place; a structure's size
from typing import Iterator, Sequence                                        # what it draws; the program and its words

from ade.adapters.windows import process, winapi                             # the program, held; the calls

PIECE = 65536                                                                # the most that is read at once
STARTS = (winapi.CREATE_UNICODE_ENVIRONMENT | winapi.EXTENDED_STARTUPINFO_PRESENT  # how the program is started: as from
          | winapi.CREATE_DEFAULT_ERROR_MODE)                                # the desktop, whatever this process has


class Pseudoconsole:
    """One pseudoconsole. `output` is read by one thread, `type` called by one other; the rest by any."""

    def __init__(self, cols: int, rows: int):
        """A new one of that size. Raises `OSError` when the system makes none."""
        its_keys, self._keys = os.pipe()                                     # what is typed: written here, read there
        self._drawn, its_drawing = os.pipe()                                 # what is drawn: the other way
        self._guard, self._console = threading.Lock(), 0                     # none yet
        made, said = winapi.HANDLE(), -1                                     # its place; not answered
        try:
            said = winapi.CreatePseudoConsole(winapi.Coord(cols, rows), _handle(its_keys), _handle(its_drawing), 0,
                                              byref(made))                   # no special function
        finally:
            os.close(its_keys), os.close(its_drawing)                        # it has its own: the last ends `output`
            if said < 0:                                                     # none was made
                os.close(self._keys), os.close(self._drawn)                  # nothing is left open
        if said < 0:                                                         # an HRESULT that says no
            raise OSError(f"the terminal did not start: the system answered {said & 0xFFFFFFFF:#010x}")
        self._console = made.value                                           # there

    def start(self, argv: Sequence[str], cwd: str, block: str) -> process.Held:
        """Start `argv` on it, its program by its full path, in `cwd`, with the environment `block`; held until its
        caller closes it. Raises the system's `OSError`, with everything here closed."""
        try:
            with _attributes(self._console) as attributes:                   # which console it is given
                how = winapi.StartupInfo(size=sizeof(winapi.StartupInfo), flags=winapi.USE_STREAMS,  # none are named:
                                         attributes=ctypes.addressof(attributes))  # it takes the console's own
                line, made = ctypes.create_unicode_buffer(subprocess.list2cmdline(argv)), winapi.ProcessInfo()
                winapi.SetThreadErrorMode(winapi.NO_BOX, None)               # a failure is an error (`windows.run`)
                winapi.CreateProcessW(argv[0], line, None, None, False, STARTS,  # it inherits no handle
                                      ctypes.create_unicode_buffer(block), cwd, byref(how), byref(made))
        except BaseException:                                                # it did not start
            self.close(), self.no_more_keys(), os.close(self._drawn)         # nobody reads or types here
            raise                                                            # the system's words
        winapi.CloseHandle(made.thread)                                      # its first thread: not needed
        return process.Held(made.process, made.pid)                          # its number is nobody else's

    def output(self) -> Iterator[bytes]:
        """What it draws, piece by piece, until the last program on it has left and it is closed. Waits for each piece.
        To be read to its end whatever happens: a program waits while nobody reads."""
        try:
            while data := _read(self._drawn):                                # waits
                yield data                                                   # as it came
        finally:
            os.close(self._drawn)                                            # by the one that read it

    def type(self, data: bytes) -> None:
        """Type `data`, waiting until the console has all of it. Raises `OSError` once nobody reads it."""
        while data:                                                          # what is still to go
            data = data[os.write(self._keys, data):]                         # as much as it took

    def no_more_keys(self) -> None:
        """Nothing is typed from here on. Only once it is closed: a console that loses its keys ends."""
        os.close(self._keys)                                                 # by the one that typed

    def resize(self, cols: int, rows: int) -> None:
        """Give it another size; nothing once it is closed, or while it is being closed."""
        if not self._guard.acquire(blocking=False):                          # it is being closed: no wait on the loop
            return                                                           # nobody to tell
        try:
            if self._console:                                                # there still
                winapi.ResizePseudoConsole(self._console, winapi.Coord(cols, rows))  # its programs are told
        finally:
            self._guard.release()                                            # whatever it said

    def close(self) -> None:
        """Close it, once: every program still on it is told (`CTRL_CLOSE_EVENT`), and ended by the system when it does
        not leave; `output` ends after the last one. This library's call waits for none of them; an older one's may
        (https://learn.microsoft.com/en-us/windows/console/closepseudoconsole), so never on the loop."""
        with self._guard:                                                    # one at a time
            console, self._console = self._console, 0                        # never twice, never asked again
            if console:                                                      # not closed before
                winapi.ClosePseudoConsole(console)                           # gone


@contextlib.contextmanager
def _attributes(console: int) -> "Iterator[ctypes.Array[ctypes.c_char]]":
    """The list of a start's attributes, with one: the console the program is given."""
    size = winapi.ULONG_PTR()                                                # how long the list is
    with contextlib.suppress(OSError):                                       # «this initial call will return an error»
        winapi.InitializeProcThreadAttributeList(None, 1, 0, byref(size))    # it says the size alone
    room = ctypes.create_string_buffer(size.value)                           # so long
    winapi.InitializeProcThreadAttributeList(room, 1, 0, byref(size))        # an empty list
    try:
        winapi.UpdateProcThreadAttribute(room, 0, winapi.ON_CONSOLE, console, sizeof(winapi.HANDLE), None, None)
        yield room                                                           # for one start
    finally:
        winapi.DeleteProcThreadAttributeList(room)                           # before its room is


def _handle(fd: int) -> int:
    """The system's handle behind the descriptor `fd`."""
    import msvcrt                                                            # only that system's Python has it
    return msvcrt.get_osfhandle(fd)                                          # the same pipe


def _read(fd: int) -> bytes:
    """The next piece; empty once nobody can write any more."""
    try:
        return os.read(fd, PIECE)                                            # waits for the first byte
    except OSError:                                                          # broken off
        return b""                                                           # the end
