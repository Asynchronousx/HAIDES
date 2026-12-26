"""Every process of this machine, for the checks on the third host: asked of the system itself, which answers at once
and needs no right (https://learn.microsoft.com/en-us/windows/win32/toolhelp/taking-a-snapshot-and-viewing-processes).
Its own tools for that ask a service of the machine first."""
import ctypes                                                                # the system's calls
from ctypes import wintypes                                                  # its own names for numbers

EVERY_ONE = 0x00000002                                                       # `TH32CS_SNAPPROCESS`


class Entry(ctypes.Structure):
    """`PROCESSENTRY32W`: one process of a snapshot."""
    _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
                ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                ("parent", wintypes.DWORD), ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
                ("name", ctypes.c_wchar * 260)]


def running() -> "dict[int, tuple[int, str]]":
    """Each process: its number → its parent's, its program's name. Kept by who asks, never written."""
    calls = ctypes.WinDLL("kernel32", use_last_error=True)                   # the system's
    calls.CreateToolhelp32Snapshot.restype = wintypes.HANDLE                 # not an int: a handle is wider
    calls.CloseHandle.argtypes = [wintypes.HANDLE]                           # the same
    for name in ("Process32FirstW", "Process32NextW"):                       # the two that read it
        getattr(calls, name).argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]  # one entry at a time
    shot, one, found = calls.CreateToolhelp32Snapshot(EVERY_ONE, 0), Entry(size=ctypes.sizeof(Entry)), {}  # as of now
    if shot == wintypes.HANDLE(-1).value:                                    # `INVALID_HANDLE_VALUE`
        raise ctypes.WinError(ctypes.get_last_error())                       # the system's words
    try:
        more = calls.Process32FirstW(shot, ctypes.byref(one))                # the first
        while more:                                                          # until there is no other
            found[one.pid] = (one.parent, one.name)                          # kept
            more = calls.Process32NextW(shot, ctypes.byref(one))             # the next
    finally:
        calls.CloseHandle(shot)                                              # given back
    return found                                                             # by number
