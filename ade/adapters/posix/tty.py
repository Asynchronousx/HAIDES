"""The pseudo-terminal's four calls: a new pair, its size, the child's controlling terminal, and which processes have it
in front. `adapters/pty_bridge` holds everything else (the child, what is read and written, the end) and is the only one
that writes to it (guard). The modules `pty`, `termios` and `fcntl` are not on every host: this one is imported inside
the calls that need it, before the child is forked (an import between the fork and the program's start could wait for
ever)."""
from __future__ import annotations

import fcntl                                                                 # the two requests to the terminal
import os                                                                    # who has it in front
import pty                                                                   # openpty
import signal                                                                # what the keys of a terminal send
import struct                                                                # struct winsize
import termios                                                               # TIOCSWINSZ, TIOCSCTTY

from ade.adapters.refusal import Refused, refused                            # an interpreter without the request

_GIVEN = (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP, signal.SIGHUP)      # by Ctrl+C, Ctrl+\ and Ctrl+Z; at the
                                                                             # terminal's end


def pair() -> tuple[int, int]:
    """A new pseudo-terminal: the descriptors of its master side and of its slave side. Raises `Refused`, with nothing
    opened, where this interpreter has not the request of `make_controlling`: `termios` holds it only when the system's
    headers named it as Python was built, and without it no Ctrl+C and no change of size would reach the child."""
    if getattr(termios, "TIOCSCTTY", None) is None:                          # asked here, where it can still be said
        raise Refused(refused("a terminal"))                                 # nothing opened, nothing started
    return pty.openpty()                                                     # both the caller's to close


def set_size(fd: int, cols: int, rows: int) -> None:
    """TIOCSWINSZ on the master; the kernel signals SIGWINCH to the pty's foreground group."""
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))  # rows first, as the struct is


def in_front(fd: int) -> int | None:
    """The process group that has the terminal in front, asked of the master side: the shell's own while it waits at its
    prompt, a command's while that runs. None: nobody can say."""
    try:
        return os.tcgetpgrp(fd)
    except OSError:                                                          # its last process went meanwhile
        return None


def make_controlling() -> None:
    """In the child, after setsid: the three signals typed at a terminal act again, and the one that comes at its end (a
    program that a script started with `&` has two of the first ignored, one started with `nohup` the last, and each
    hands that on to all it starts), then the pty's slave (fd 0) becomes the controlling terminal."""
    for one in _GIVEN:                                                       # whatever started the app
        signal.signal(one, signal.SIG_DFL)                                   # as a terminal gives them
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)                                     # so the child gets SIGHUP and SIGWINCH
