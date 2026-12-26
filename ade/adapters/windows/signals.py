"""What ends the backend cleanly on the third host: the console's events, and a bell that `haides --stop` rings.

- **The console's events** each come on a thread the system makes for it: Ctrl+C, Ctrl+Break, the console's window
  closed, a sign-out, a shutdown (https://learn.microsoft.com/en-us/windows/console/handlerroutine). After one of the
  last three the system ends the process as soon as the handler returns, and after five seconds at the latest: so the
  handler stays there while the backend ends by itself.
- **The bell** is an event of the system, named after this process. One process has no signal to send to another there:
  `os.kill` ends it at once (https://docs.python.org/3.14/library/os.html#os.kill). It is made with the access list this
  account gives by default, so no other account can ring it, and it is there as long as its process is: a bell with a
  process's number says that the process is a backend. It is in the namespace that every session of the machine shares,
  for a person who signs in from elsewhere
  (https://learn.microsoft.com/en-us/windows/win32/termserv/kernel-object-namespaces).
"""
from __future__ import annotations

import asyncio                                                               # the running loop
import os                                                                    # this process's number
import threading                                                             # who waits for the bell
from typing import Any, Callable                                             # what each of them calls

from ade.adapters.windows import winapi                                      # the console's events, the bell

BELL = "Global\\haides-end-{pid}"                                            # one for each backend
LAST = (2, 5, 6)                                                             # the window closed, a sign-out, a shutdown
STAYS_S = 4.5                                                                # under the five seconds the system gives
_KEPT: list[Any] = []                                                        # the handlers: the system calls them later


def on_stop_signal(callback: Callable[[], None]) -> None:
    """Call `callback` on the running loop at each of the console's events and at the bell, from now on: none of them
    ends the process by itself."""
    loop = asyncio.get_running_loop()                                        # the backend's

    def told() -> None:
        """`callback` on the loop, from any thread."""
        try:
            loop.call_soon_threadsafe(callback)                              # at its next turn
        except RuntimeError:                                                 # the loop is closed
            pass                                                             # it has ended already

    def heard(kind: int) -> bool:
        """On the system's own thread: told, and nobody after this handler is asked."""
        told()                                                               # the clean end begins
        if kind in LAST:                                                     # the system ends the process after this
            threading.Event().wait(STAYS_S)                                  # it ends by itself meanwhile
        return True                                                          # heard
    handler = winapi.ConsoleCall(heard)                                      # as the system calls it
    winapi.SetConsoleCtrlHandler(handler, True)                              # asked before Python's own
    _KEPT.append(handler)                                                    # as long as this process
    bell = _bell(BELL.format(pid=os.getpid()))                               # this process's
    if bell is not None:                                                     # nobody else has the name
        threading.Thread(target=_waits, args=(bell, told), name="stop-bell", daemon=True).start()  # holds up no exit


def ring(pid: int) -> bool:
    """Ring the bell of the backend `pid`; False when there is none by that name: that process is no backend. Raises
    the system's `PermissionError` when this account may not ring it."""
    try:
        bell = winapi.OpenEventW(winapi.EVENT_MODIFY_STATE, False, BELL.format(pid=pid))  # to set it, nothing more
    except OSError as error:                                                 # none, or not for this account
        if winapi.code(error) == winapi.ERROR_FILE_NOT_FOUND:                # no such name
            return False                                                     # nobody heard anything
        raise                                                                # said by the caller
    try:
        winapi.SetEvent(bell)                                                # rung, for good
    finally:
        winapi.CloseHandle(bell)                                             # whatever happened
    return True                                                              # its thread was woken


def _bell(name: str) -> int | None:
    """A new event of that name, or None when it cannot be this process's own: whoever made one decides who rings it."""
    try:
        bell = winapi.CreateEventW(None, True, False, name)                  # once rung it stays so
    except OSError:                                                          # another account's, or no event
        return None                                                          # the console's events are still heard
    if winapi.last() == winapi.ERROR_ALREADY_EXISTS:                         # somebody had it before
        winapi.CloseHandle(bell)                                             # not ours to wait for
        return None                                                          # the same
    return bell                                                              # kept as long as this process


def _waits(bell: int, told: Callable[[], None]) -> None:
    """The bell's thread: it waits for the one ring."""
    winapi.WaitForSingleObject(bell, winapi.INFINITE)                        # the lock is let go meanwhile
    told()                                                                   # the clean end begins
