"""`haides --stop` on the third host: the app's own running backend told to end by its bell, after two proofs, then
waited for (bounded). No session is touched, and nothing is ever ended by force here.

The two proofs, before anything is sent: the backend answers its control file's token (`proof`), and the process of that
number has a bell (`signals.ring`), which only a backend of this app makes and which is gone with its process. The
process is held from before both, so its number cannot pass to another one in between. The packaged app's backend has a
bell too and is not rung: it serves a window, which would be left without one; the first host's words say so.
"""
from __future__ import annotations

import asyncio                                                               # the bounded wait
import ntpath                                                                # a program's name, whatever machine asks
from typing import Callable                                                  # the proof

from ade.adapters.backend_end import PAUSE_S, SCRIPT, WINDOW, BackendEnd, _checked, _removed, refused  # the first's
from ade.adapters.control_file import ControlFile                            # whether its file was removed
from ade.adapters.windows import process, signals                            # the process, held; its bell


class WinBackendEnd(BackendEnd):
    """`BackendEnd` by a bell: the same construction, the same signature, the same words. Which program the backend's
    interpreter runs is not asked: the bell says it."""

    async def end(self, pid: int, proof: Callable[[], bool], control: ControlFile) -> bool:
        """Ring the bell of `pid` once `proof()` is True, then wait until it is gone and `control` no longer names it:
        True when both happened within the bound, False when it is still ending. Raises `ValueError` before anything is
        sent for a pid it refuses, and the system's `OSError` when the system refuses."""
        _checked(pid)                                                        # one ordinary process, not this one
        held = process.held(pid)                                             # held from here; None: it is gone
        try:
            if not proof():                                                  # the token unanswered
                raise ValueError("the backend did not answer its control file's token: nothing was sent")
            if held is not None and held.runs() and _packaged(held):         # the app that is open
                raise ValueError(refused(pid, (WINDOW,)))                    # it ends with its window
            if held is not None and held.runs() and not signals.ring(pid) and held.runs():  # there, and with no bell
                raise ValueError(refused(pid, ()))                           # another program's number
            return await self._left(held, pid, control)                      # bounded
        finally:
            if held is not None:                                             # it was there
                held.close()                                                 # its number may pass on

    async def _left(self, held: process.Held | None, pid: int, control: ControlFile) -> bool:
        """Wait, on the app's clock, until the process has ended and its control file is removed (or names another)."""
        deadline = self._clock.monotonic() + self._end_s                     # the bound
        while (held is not None and held.runs()) or not _removed(control, pid):  # still ending
            if self._clock.monotonic() >= deadline:                          # past the bound
                return False                                                 # said by the caller
            await asyncio.sleep(PAUSE_S)                                     # a pause
        return True                                                          # ended, its file gone


def _packaged(held: process.Held) -> bool:
    """The process runs the packaged app's own program, `haides.exe`, which serves a window and nothing else. Any other
    backend is run by Python: the command `haides` of an install from source starts it and is not the backend."""
    try:
        return ntpath.basename(held.program()).lower() == f"{SCRIPT}.exe"    # by its name, in any case
    except OSError:                                                          # it ended meanwhile: there is no name to read
        return False                                                         # and nothing to refuse
