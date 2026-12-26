"""The second host's end of the running backend (`haides --stop`): the first host's two proofs, one SIGTERM and the
bounded wait, over the second host's own ways to hold a process and to read its command line.

- The process is held by a kqueue that watches its exit (`EVFILT_PROC`, `NOTE_EXIT`), registered before the proofs.
  The second host has no pidfd, so the signal goes by number (the first host's `os.kill`); but an exit between the
  registration and the signal is seen, and then no signal is sent: a number that passed to another process meanwhile
  is never signalled. A process that is gone already, or has ended and waits to be reaped, cannot be registered
  (`ProcessLookupError`): it counts as gone, as a zombie does on the first host.
- The command line is the kernel's own copy, `sysctl` `KERN_PROCARGS2` (the argument count, the program's path, then
  each argument ending with NUL: their own boundaries, as `/proc/<pid>/cmdline` gives them), read through the C
  library, bounded by `KERN_ARGMAX`. A process that is gone, or another account's, reads as empty: refused by the rule.
- A framework build of Python (Homebrew's, python.org's) runs as `…/Python.app/Contents/MacOS/Python`, whatever name
  started it; that program is named `python` for the rule (`is_backend`), which is the first host's.
"""
from __future__ import annotations

import ctypes                                                                # the C library's `sysctl`
import errno                                                                 # «no such call»
import os                                                                    # the system's words for an error
import select                                                                # the kqueue
import struct                                                                # the argument count
from pathlib import PurePosixPath                                            # the program's path

from ade.adapters.backend_end import BackendEnd, _term                       # the first host's end; its signal

CTL_KERN, KERN_ARGMAX, KERN_PROCARGS2 = 1, 8, 49                             # `<sys/sysctl.h>`
FRAMEWORK = ("Python.app", "Contents", "MacOS", "Python")                    # a framework build's interpreter
INTERPRETER = "python"                                                       # its name for the rule


class _Held:
    """A kqueue watching one process's exit, and whether the exit was seen (an event is read once)."""

    def __init__(self, queue: "select.kqueue | None", exited: bool):
        """`queue` None: nothing to watch (`exited` is then True)."""
        self.queue, self.exited = queue, exited                              # the watch; what it said


class MacBackendEnd(BackendEnd):
    """`BackendEnd` over a kqueue and the kernel's copy of the command line: the same construction and signature."""

    def _hold(self, pid: int) -> _Held:
        """The process's exit watched from here; a process that cannot be registered is gone (ended, or reaped)."""
        queue = select.kqueue()                                              # closed by `_release`
        watch = select.kevent(pid, select.KQ_FILTER_PROC, select.KQ_EV_ADD | select.KQ_EV_ONESHOT, select.KQ_NOTE_EXIT)
        try:
            queue.control([watch], 0)                                        # registered, nothing read
        except ProcessLookupError:                                           # gone, or a zombie
            queue.close()                                                    # nothing to watch
            return _Held(None, True)                                         # gone
        except BaseException:                                                # refused by the system
            queue.close()                                                    # not left open
            raise                                                            # as the system says it
        return _Held(queue, False)                                           # watched

    def _gone(self, pid: int, held: _Held) -> bool:
        """True once the watch has seen the exit (kept: the kqueue says it once)."""
        if not held.exited and held.queue is not None:                       # not seen yet
            held.exited = bool(held.queue.control(None, 1, 0))               # an event, without waiting
        return held.exited                                                   # ended

    def _command_line(self, pid: int) -> list[str]:
        """The kernel's copy of the command line, a framework interpreter named `python`; empty when unreadable."""
        return interpreter_named(procargs(pid))                              # as the rule reads it

    def _term(self, pid: int, held: _Held) -> None:
        """SIGTERM by number (`os.kill`, the first host's call), unless the watch saw the exit since the last look."""
        if not self._gone(pid, held):                                        # asked once more: the command line took time
            _term(pid, None)                                                 # gone meanwhile is fine

    def _release(self, held: _Held) -> None:
        """The kqueue, closed."""
        if held.queue is not None:                                           # opened here
            held.queue.close()                                               # released


def interpreter_named(argv: list[str]) -> list[str]:
    """`argv` with a framework build's interpreter (`…/Python.app/Contents/MacOS/Python`) named `python`."""
    if argv and PurePosixPath(argv[0]).parts[-len(FRAMEWORK):] == FRAMEWORK:  # the framework's program
        return [INTERPRETER, *argv[1:]]                                      # named as the rule knows it
    return argv                                                              # as it is


def procargs(pid: int) -> list[str]:
    """The command line of `pid` from `KERN_PROCARGS2`, one item per argument; empty when it cannot be read."""
    try:
        size = struct.unpack("i", _sysctl([CTL_KERN, KERN_ARGMAX], struct.calcsize("i")))[0]  # the bound
        return parsed(_sysctl([CTL_KERN, KERN_PROCARGS2, pid], size))        # the kernel's copy
    except OSError:                                                          # gone, another account's, or a zombie
        return []                                                            # refused by the rule


def parsed(raw: bytes) -> list[str]:
    """`KERN_PROCARGS2`'s buffer as arguments: the count, the program's path and its padding NULs, then `count`
    arguments each ending with NUL (the environment after them is never read). Empty for a buffer of another form."""
    if len(raw) < struct.calcsize("i"):                                      # no count
        return []                                                            # another form
    count = struct.unpack_from("i", raw)[0]                                  # how many arguments
    _path, _, rest = raw[struct.calcsize("i"):].partition(b"\0")             # the program's path, then padding
    words = rest.lstrip(b"\0").split(b"\0")                                  # the arguments, then the environment
    if count < 1 or len(words) <= count:                                     # cut, or not this form
        return []                                                            # another form
    return [word.decode("utf-8", "surrogateescape") for word in words[:count]]  # exactly the arguments


def _sysctl(names: list[int], size: int) -> bytes:
    """One `sysctl` read of `names` into `size` bytes. Raises `OSError` with the system's error."""
    ask = getattr(ctypes.CDLL(None, use_errno=True), "sysctl", None)         # from the C library of this process
    if ask is None:                                                          # a system without the call
        raise OSError(errno.ENOSYS, os.strerror(errno.ENOSYS))               # said as any refusal of the system
    ask.argtypes = (ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t),
                    ctypes.c_void_p, ctypes.c_size_t)                        # as its header declares it
    buffer, length = ctypes.create_string_buffer(size), ctypes.c_size_t(size)  # what may be written
    if ask((ctypes.c_int * len(names))(*names), len(names), buffer, ctypes.byref(length), None, 0) != 0:  # refused
        code = ctypes.get_errno()                                            # why
        raise OSError(code, os.strerror(code))                               # as the system says it
    return ctypes.string_at(buffer, length.value)                            # what it wrote, no more
