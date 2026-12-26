"""The rows a console itself holds, and where its cursor is: a process of its own joins the console of another one for a
moment and reads them (`python tests/windows/console_rows.py <pid>`, one line of JSON). Nothing is written to it.
https://learn.microsoft.com/en-us/windows/console/attachconsole
https://learn.microsoft.com/en-us/windows/console/readconsoleoutputcharacter"""
import ctypes                                                                # the calls
import json                                                                  # the answer
import sys                                                                   # whose console
from ctypes.wintypes import _COORD, DWORD, HANDLE, LPCWSTR, LPDWORD, LPWSTR, SMALL_RECT, WORD

READ_WRITE, SHARED, THERE = 0xC0000000, 0x3, 3                               # as the console asks for its own buffer


class Info(ctypes.Structure):
    """`CONSOLE_SCREEN_BUFFER_INFO`."""
    _fields_ = [("size", _COORD), ("cursor", _COORD), ("colours", WORD), ("window", SMALL_RECT), ("largest", _COORD)]


def read(pid: int) -> dict:
    """The rows in the window of the console of `pid`, without the blanks at their end; its cursor's column and row."""
    system = ctypes.WinDLL("kernel32", use_last_error=True)                  # found here: only that system has it
    system.CreateFileW.argtypes = (LPCWSTR, DWORD, DWORD, HANDLE, DWORD, DWORD, HANDLE)
    system.CreateFileW.restype = HANDLE
    system.GetConsoleScreenBufferInfo.argtypes = (HANDLE, ctypes.POINTER(Info))
    system.ReadConsoleOutputCharacterW.argtypes = (HANDLE, LPWSTR, DWORD, _COORD, LPDWORD)
    system.FreeConsole()                                                     # its own, if it has one
    done = lambda ok: ok or sys.exit(str(ctypes.WinError(ctypes.get_last_error())))  # noqa: E731 said, and the end
    done(system.AttachConsole(pid))                                          # that one's
    screen, info = system.CreateFileW("CONOUT$", READ_WRITE, SHARED, None, THERE, 0, None), Info()
    done(system.GetConsoleScreenBufferInfo(screen, ctypes.byref(info)))      # its size, its window, its cursor
    rows = []                                                                # from the top
    for y in range(info.window.Top, info.window.Bottom + 1):                 # what is in sight
        text, got = ctypes.create_unicode_buffer(info.size.X + 1), DWORD()   # one row
        done(system.ReadConsoleOutputCharacterW(screen, text, info.size.X, _COORD(0, y), ctypes.byref(got)))
        rows.append(text.value.rstrip())                                     # as text
    return {"rows": rows, "at": [info.cursor.X, info.cursor.Y - info.window.Top], "cols": info.size.X}


if __name__ == "__main__":
    print(json.dumps(read(int(sys.argv[1]))))
