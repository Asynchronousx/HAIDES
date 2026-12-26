"""What the second host's kernel gives its end of the backend, stood in for on a system that has neither: a kqueue that
says a process's exit, over a pidfd; a process's arguments as `KERN_PROCARGS2` lays them out, from `/proc`. So the port's
own cases run the second host's half over real processes here too. This shows the half's branches, not that kernel: there
nothing is stood in for (`contract/test_backend_end.py` asks that host's half itself)."""
import errno                                                                 # what the kernel answers for a gone process
import os                                                                    # the pidfd, taken before a test hides it
import select                                                                # the kqueue's names; a pidfd that is readable
import struct                                                                # the count before the arguments

from ade.adapters.macos import backend_end                                   # the half that asks

NAMES = {"KQ_FILTER_PROC": -5, "KQ_EV_ADD": 1, "KQ_EV_ONESHOT": 16, "KQ_NOTE_EXIT": 0x80000000}  # `<sys/event.h>`
ARGMAX = 1024 * 1024                                                         # as that system says it
HOLD = getattr(os, "pidfd_open", None)                                       # this system's way to hold a process


def _over(held: int) -> bool:
    """The process has exited: its pidfd is readable."""
    return bool(select.select([held], [], [], 0)[0])                         # asked, never waited for


class Queue:
    """One kqueue: the exit of the one process registered with it, said once."""

    def __init__(self):
        """Nothing is watched."""
        self.held, self.said, self.closed = None, False, False               # the process; its exit; as `close` left it

    def control(self, changes, most, timeout=None):
        """`changes` registered; at most `most` events, never waited for. A process that is gone or has exited cannot be
        registered: «No such process», as that kernel answers."""
        for pid in changes or ():                                            # what `kevent` below gave
            self.held = HOLD(pid)                                            # `ProcessLookupError` when it is gone
            if _over(self.held):                                             # ended, not reaped yet
                raise ProcessLookupError(errno.ESRCH, os.strerror(errno.ESRCH))  # not there any more, for that kernel
        if not most or self.said or not _over(self.held):                    # nothing asked for, or nothing new
            return []                                                        # no event
        self.said = True                                                     # an event is read once
        return ["exited"]                                                    # it

    def close(self):
        """What it holds, given back."""
        self.closed = True                                                   # read by a test
        if self.held is not None:                                            # a process
            os.close(self.held)                                              # let go
            self.held = None                                                 # once


def laid_out(argv: "list[bytes]", env: "tuple[bytes, ...]" = (), path: bytes = b"/made/program", padding: int = 5) -> bytes:
    """A `KERN_PROCARGS2` buffer: the count, the program's path, NUL padding, each argument, each variable."""
    return struct.pack("i", len(argv)) + path + b"\0" * padding + b"".join(word + b"\0" for word in (*argv, *env))


def sysctl(names: "list[int]", size: int) -> bytes:
    """The two answers the half asks for; `OSError` for a process that is not there, or that has exited."""
    if names == [backend_end.CTL_KERN, backend_end.KERN_ARGMAX]:             # how long a line may be
        return struct.pack("i", ARGMAX)                                      # one number
    try:
        with open(f"/proc/{names[2]}/cmdline", "rb") as handle:              # this system's copy
            argv = handle.read().split(b"\0")[:-1]                           # each argument ends with NUL
    except FileNotFoundError:                                                # no such process
        argv = []                                                            # nothing to lay out
    if not argv:                                                             # gone, or a zombie
        raise OSError(errno.EINVAL, os.strerror(errno.EINVAL))               # as that kernel answers
    return laid_out(argv, (b"HAIDES=--shell",))[:size]                       # with a variable behind them


def stand_in(monkeypatch) -> None:
    """Both, in the kernel's place, where this system has no kqueue; elsewhere the real ones are asked."""
    if hasattr(select, "kqueue"):                                            # the second host itself
        return                                                               # nothing is stood in for
    monkeypatch.setattr(select, "kqueue", Queue, raising=False)              # restored after the test
    monkeypatch.setattr(select, "kevent", lambda pid, *_words: pid, raising=False)  # all the queue needs of it
    for name, value in NAMES.items():                                        # the constants
        monkeypatch.setattr(select, name, value, raising=False)              # as that system's library has them
    monkeypatch.setattr(backend_end, "_sysctl", sysctl)                      # and the arguments
