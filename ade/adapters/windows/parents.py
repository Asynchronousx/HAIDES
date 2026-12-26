"""The third host's half of `adapters/parents`: the system's own snapshot of the processes, each with the number of the
one that started it.
"""
from __future__ import annotations

import asyncio                                                               # the read, off the event loop
from ctypes import byref, sizeof                                             # a structure handed over; its size

from ade.adapters.parents import Parents                                     # the contract
from ade.adapters.windows import winapi                                      # the system's functions


class WinParents(Parents):
    """`Parents` over a snapshot."""

    async def _read(self) -> dict[int, int] | None:
        """Every process → the one that started it."""
        return await asyncio.to_thread(snapshot)


def snapshot() -> dict[int, int]:
    """Every process → the one that started it, as the system has them now. Raises its `OSError`."""
    above: dict[int, int] = {}
    held = winapi.CreateToolhelp32Snapshot(winapi.SNAP_PROCESSES, 0)
    try:
        entry = winapi.ProcessEntry(size=sizeof(winapi.ProcessEntry))        # the system asks for its size first
        there = winapi.Process32FirstW(held, byref(entry))
        while there:                                                         # until the last one
            above[int(entry.pid)] = int(entry.parent)
            there = winapi.Process32NextW(held, byref(entry))
    finally:
        winapi.CloseHandle(held)
    return above
