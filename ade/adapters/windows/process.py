"""One process of the third host, held while it is asked about: whether it runs, when it started, whose it is, which
program it is; and its end.

A process is asked through a handle, never by its number alone: while a handle is open the system does not give that
number to another process, so two answers taken from one `Held` are about one process
(https://learn.microsoft.com/en-us/windows/win32/procthread/process-handles-and-identifiers). `os.kill` is never called
here: there it is no question, 0 is the code of Ctrl+C and any other number ends the process at once
(https://docs.python.org/3.14/library/os.html#os.kill).

An account is its security identifier read as one whole number (`Owner.uid` is an `int` on every host): the bytes begin
with a 1, the identifier's own revision, so no two identifiers give the same number.
"""
from __future__ import annotations

import ctypes                                                                # the room the answers are written in
from ctypes import byref                                                     # an answer's place
from types import TracebackType                                              # the `with` form's

from ade.adapters.windows import winapi                                      # the calls to the system

ASK = winapi.QUERY_LIMITED | winapi.SYNCHRONIZE                              # its times, program and token; its end
END_CODE = 1                                                                 # what a process ended from here says
_TOKEN_USER_BYTES = 128                                                      # 16 of `TOKEN_USER`, 68 of an identifier


class Held:
    """A process held by its handle. Used with `with`, or closed by its caller."""

    def __init__(self, handle: int, pid: int):
        """`handle` is given over: `close` closes it."""
        self.handle, self.pid = handle, pid                                  # the handle; its number, for a message

    def __enter__(self) -> "Held":
        """Itself."""
        return self                                                          # held already

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None,
                 trace: TracebackType | None) -> None:
        """Given back, whatever happened."""
        self.close()                                                         # the number may now pass on

    def close(self) -> None:
        """Give the handle back, once."""
        handle, self.handle = self.handle, 0                                 # never twice: it may be another's by then
        if handle:                                                           # still held
            winapi.CloseHandle(handle)                                       # given back

    def runs(self) -> bool:
        """True while the process has not ended."""
        return self.ended_within(0) is False                                 # asked without waiting

    def ended_within(self, ms: int) -> bool:
        """True once the process has ended, waiting for it at most `ms` milliseconds (never on the event loop). The
        handle itself says it: the exit code alone would not, since a program may leave with 259, the code that stands
        for «still running» (the remarks of `GetExitCodeProcess`)."""
        said = winapi.WaitForSingleObject(self.handle, ms)                   # 0, a time-out, or a failure
        if said == winapi.WAIT_FAILED:                                       # not a wait that ended
            raise ctypes.WinError(ctypes.get_last_error())                   # the system's words
        return said == winapi.WAIT_OBJECT_0                                  # it ended

    def exit_code(self) -> int:
        """The code it ended with; asked only once it has ended."""
        said = winapi.DWORD()                                                # the answer's place
        winapi.GetExitCodeProcess(self.handle, byref(said))                  # as the program left
        return said.value                                                    # 0 to 2^32 - 1

    def started(self) -> int:
        """When it started: hundreds of nanoseconds since 1601, as the connection table counts too."""
        made, *others = (winapi.FileTime() for _ in range(4))                # its start; end, kernel and user time
        winapi.GetProcessTimes(self.handle, byref(made), *map(byref, others))  # all four are asked for
        return made.high << 32 | made.low                                    # one number

    def account(self) -> int:
        """The account it runs as, one whole number. Raises the system's `OSError` when it may not be read."""
        return _account(self.handle)                                         # from its token

    def program(self) -> str:
        """The full path of its program."""
        room, size = ctypes.create_string_buffer(2 * winapi.NAME_CHARS), winapi.DWORD(winapi.NAME_CHARS)  # UTF-16
        winapi.QueryFullProcessImageNameW(self.handle, 0, room, byref(size))  # `size`: how many units it wrote
        return room.raw[:2 * size.value].decode("utf-16-le", "replace")      # that many

    def end(self) -> None:
        """End it at once, with nothing it could still do; a process that ended meanwhile is what was wanted."""
        try:
            winapi.TerminateProcess(self.handle, END_CODE)                   # needs the right `TERMINATE`
        except OSError:                                                      # refused: ended already, or not allowed
            if self.runs():                                                  # it is there: not allowed
                raise                                                        # said by the caller


def held(pid: int, rights: int = ASK) -> Held | None:
    """The process `pid` held with `rights`, or None when there is none. Raises the system's `OSError`
    (`PermissionError`) when there is one that this account may not open so."""
    try:
        return Held(winapi.OpenProcess(rights, False, pid), pid)             # not handed to children
    except OSError as error:                                                 # none, or refused
        if winapi.code(error) == winapi.ERROR_INVALID_PARAMETER:             # the system's «no such process»
            return None                                                      # gone, or never there
        raise                                                                # there, and not ours to ask


def own_account() -> int:
    """The account this process runs as."""
    return _account(winapi.GetCurrentProcess())                              # a handle that needs no closing


def alive(pid: int) -> bool:
    """True while a process of this account has the number `pid`."""
    try:
        process = held(pid)                                                  # held for both questions
        if process is None:                                                  # no such process
            return False                                                     # the backend is gone
        with process:                                                        # given back at the end
            return process.runs() and process.account() == own_account()     # a handle may outlive its process
    except OSError:                                                          # another account's process has it now
        return False                                                         # not this account's backend


def _account(process: int) -> int:
    """The account in the token of the process `process` (a handle), as one whole number."""
    token = winapi.HANDLE()                                                  # the token's place
    winapi.OpenProcessToken(process, winapi.TOKEN_QUERY, byref(token))       # to read it, nothing more
    try:
        room, used = ctypes.create_string_buffer(_TOKEN_USER_BYTES), winapi.DWORD()  # the answer's
        winapi.GetTokenInformation(token, winapi.TOKEN_USER, room, len(room), byref(used))  # who it is
        place = ctypes.cast(room, ctypes.POINTER(winapi.POINT))[0]           # its first field: where the identifier is
        return int.from_bytes(ctypes.string_at(place, winapi.GetLengthSid(place)), "big")  # its bytes, in order
    finally:
        winapi.CloseHandle(token)                                            # whatever was read
