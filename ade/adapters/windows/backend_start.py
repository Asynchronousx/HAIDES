"""The start of a backend without a window on the third host: apart from the console it was typed in.

A console closed there ends every program attached to it. So the backend is given a console of its own that has no
window (`CREATE_NO_WINDOW`), rather than none: what it runs later attaches to that one, and opens no window either
(https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags).

How a process knows that it was started so: by a variable (`env.APART`), which its starter sets and no pane inherits
(`WinEnv.pty_environment`). The system could be asked who shares this process's console, but the Python of a virtual
environment there is two processes, a small one that starts the real one: each would take itself for one that was typed
in a terminal, and start another, without end.
"""
from __future__ import annotations

import subprocess                                                            # a process not waited for

from ade.adapters.backend_start import BackendStart                          # the contract, what it runs
from ade.adapters.env import Env                                             # this process's own environment
from ade.adapters.windows import winapi                                      # the flags of a start
from ade.adapters.windows.env import APART, complete                         # the mark; what a program is started with

FLAGS = winapi.CREATE_NEW_PROCESS_GROUP | winapi.CREATE_NO_WINDOW            # no Ctrl+C of this console; no window


def leads_its_session() -> bool:
    """True when this process was started apart by `WinBackendStart`."""
    return bool(Env().environment().get(APART))                              # its starter's word


class WinBackendStart(BackendStart):
    """Starts the backend with no window, apart, and leaves it running."""

    def start(self) -> subprocess.Popen:
        """Start it on a console of its own without a window, its three standard streams on the null device; not waited
        for. Raises the system's `OSError` when it cannot start."""
        given = Env().environment() if self._env is None else self._env      # this process's, or the test's
        return subprocess.Popen([self._interpreter, *self._program], cwd=str(self._folder),  # `-m` reads from here
                                env={**complete(given), APART: "1"},         # it knows that it serves where it is
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,  # nothing read, nothing written
                                stderr=subprocess.DEVNULL, creationflags=FLAGS)  # apart
