"""The calls the third host's halves make to the system: one table, a row per function with its library, its types and
the page that documents it; the structures those calls fill; the numbers they are given. Declarations and nothing else:
what a call is for is said by the half that makes it.

`winapi.OpenProcess(…)` finds the function at its first use, declares its types and gives it back checked: a result that
means «failed» becomes the system's own `OSError`, with its number (`code`). A library is loaded from the system's own
folder alone (`LOAD_LIBRARY_SEARCH_SYSTEM32`), so a file of the same name beside a program is never taken for it.

This module imports on every host, and so does every half that uses it: on a system without these libraries a call
refuses by name. A check puts its own function in the place of one here, by name.

Sizes are written out (`c_uint32`, a UTF-16 unit as `c_uint16`), never `ctypes.wintypes`, whose `DWORD` and `WCHAR` are
wider on the first host: a structure has the documented size on any 64-bit system, where its check runs.
"""
from __future__ import annotations

import ctypes                                                                # the calls, their types, their errors
import functools                                                             # each library and function found once
import importlib.util                                                        # where a package's own library is
import os                                                                    # its path
from ctypes import POINTER, c_int16, c_int32, c_int64, c_uint8, c_uint16, c_uint32, c_uint64, c_void_p, c_wchar_p
from dataclasses import dataclass                                            # a row
from typing import Any, Callable, Mapping                                    # a function; the table

from ade.adapters.refusal import Refused, refused                            # said on a system without these libraries

PAGES = "https://learn.microsoft.com/en-us/windows/win32/api/"               # what every row's page comes after
CONSOLE = "../../console/"                                                   # the console's own pages, seen from there
THREADS = "processthreadsapi/nf-processthreadsapi-"                          # the pages of one header
SYSTEM32, BESIDE = 0x00000800, 0x00000100                                    # where a library is looked for
KERNEL, SECURITY, NETWORK = "kernel32", "advapi32", "iphlpapi"               # processes, files; accounts; the net
SHELL, COM, SHORT, FONTS = "shell32", "ole32", "shlwapi", "gdi32"            # Explorer; its objects; file kinds; fonts
CONPTY = "winpty/conpty.dll"                                                 # Microsoft's, in the package `pywinpty`

HANDLE, POINT, TEXT = c_void_p, c_void_p, c_wchar_p                          # a handle; an address; a text in UTF-16
BOOL, INT, WORD, DWORD = c_int32, c_int32, c_uint16, c_uint32                # the documented widths, on every host
ULONG_PTR = c_uint64                                                         # an address's width: 64-bit systems

# what a result says
ZERO = "zero"                                                                # 0 or no handle: failed, see last error
INVALID = "invalid"                                                          # the handle of all ones: failed too
ANSWER = "answer"                                                            # a code or an answer: its caller's
INVALID_HANDLE = 2 ** 64 - 1                                                 # `INVALID_HANDLE_VALUE`

# rights asked for (each function's page names the page of its rights)
SYNCHRONIZE = 0x00100000                                                     # to wait for its end
QUERY_LIMITED = 0x1000                                                       # its start, its program, its token
TERMINATE, SET_QUOTA = 0x0001, 0x0100                                        # to end it; to put it in a job
TOKEN_QUERY = 0x0008                                                         # to read who a process belongs to
EVENT_MODIFY_STATE = 0x0002                                                  # to set an event, nothing more

# answers and errors
WAIT_OBJECT_0, WAIT_TIMEOUT, WAIT_FAILED = 0x00000000, 0x00000102, 0xFFFFFFFF  # of a wait
INFINITE = 0xFFFFFFFF                                                        # a wait with no end
NO_ERROR, ERROR_FILE_NOT_FOUND, ERROR_ACCESS_DENIED = 0, 2, 5                # done; no such name; not allowed
ERROR_INVALID_PARAMETER, ERROR_INSUFFICIENT_BUFFER = 87, 122                 # no such process; a table grew
ERROR_ALREADY_EXISTS = 183                                                   # a name taken
ERROR_SHARING_VIOLATION, ERROR_MORE_DATA = 32, 234                           # a file another program holds; a list cut

# what is asked for
SNAP_PROCESSES = 0x00000002                                                  # `TH32CS_SNAPPROCESS`: every process
TOKEN_USER = 1                                                               # `TokenUser` of TOKEN_INFORMATION_CLASS
AF_INET = 2                                                                  # the family the page is served on
TCP_TABLE_OWNER_MODULE_CONNECTIONS = 7                                       # each with its process and its time
JOB_PROCESS_IDS, JOB_LIMITS = 3, 9                                           # `JobObjectBasicProcessIdList`; the limits
BREAKAWAY_OK = 0x00000800                                                    # a child that asks to leave a job may
GENERIC_READ, SHARE_ALL, OPEN_EXISTING = 0x80000000, 0x7, 3                  # read; nobody stopped; no new file
SE_FILE_OBJECT, DACL_INFORMATION = 1, 0x00000004                             # a file's or folder's access list
OWNER_INFORMATION, PROTECTED_DACL = 0x00000001, 0x80000000                   # who owns it; nothing taken from above
APARTMENT = 0x2                                                              # `COINIT_APARTMENTTHREADED`
ANY_CHARSET, PITCHES, FIXED_PITCH = 1, 0x03, 1                               # `DEFAULT_CHARSET`; a font of one width
CREATE_NEW_PROCESS_GROUP, CREATE_NO_WINDOW = 0x00000200, 0x08000000          # apart from the console's keys; no window
CREATE_UNICODE_ENVIRONMENT, EXTENDED_STARTUPINFO_PRESENT = 0x00000400, 0x00080000  # UTF-16; a `StartupInfo` whole
USE_STREAMS, ON_CONSOLE = 0x00000100, 0x00020016                             # its streams are given; its console is
CREATE_DEFAULT_ERROR_MODE, NO_BOX = 0x04000000, 0x0001                       # not this one's; `SEM_FAILCRITICALERRORS`
NAME_CHARS = 32768                                                           # the longest path the system hands out


class FileTime(ctypes.Structure):
    """`FILETIME`: hundreds of nanoseconds since 1601, in two halves."""
    _fields_ = [("low", DWORD), ("high", DWORD)]


class TcpRow(ctypes.Structure):
    """`MIB_TCPROW_OWNER_MODULE`: one connection, its process and the moment it was made."""
    _fields_ = [("state", DWORD), ("local_address", c_uint8 * 4), ("local_port", DWORD),
                ("remote_address", c_uint8 * 4), ("remote_port", DWORD), ("pid", DWORD),
                ("created", c_int64), ("module", c_uint64 * 16)]


class Acl(ctypes.Structure):
    """`ACL`: the head of an access list."""
    _fields_ = [("revision", c_uint8), ("zero", c_uint8), ("size", WORD), ("count", WORD), ("zero_too", WORD)]


class JobLimits(ctypes.Structure):
    """`JOBOBJECT_EXTENDED_LIMIT_INFORMATION`: what a job limits; only `flags` is ever set here."""
    _fields_ = [("process_time", c_int64), ("job_time", c_int64), ("flags", DWORD), ("sets", ULONG_PTR * 2),
                ("processes", DWORD), ("affinity", ULONG_PTR), ("priority", DWORD), ("scheduling", DWORD),
                ("counted", c_uint64 * 6), ("memory", ULONG_PTR * 4)]


class Coord(ctypes.Structure):
    """`COORD`: a console's size, in characters."""
    _fields_ = [("cols", c_int16), ("rows", c_int16)]


class StartupInfo(ctypes.Structure):
    """`STARTUPINFOEXW`: how a program starts; only what is used has a name of its own."""
    _fields_ = [("size", DWORD), ("texts", POINT * 3), ("place", DWORD * 7), ("flags", DWORD), ("show", WORD),
                ("more", WORD), ("more_at", POINT), ("streams", HANDLE * 3), ("attributes", POINT)]


class ProcessInfo(ctypes.Structure):
    """`PROCESS_INFORMATION`: a program that was started, held, with its first thread."""
    _fields_ = [("process", HANDLE), ("thread", HANDLE), ("pid", DWORD), ("tid", DWORD)]


class ProcessEntry(ctypes.Structure):
    """`PROCESSENTRY32W`: one process of a snapshot; the numbers of its program and its threads are not used."""
    _fields_ = [("size", DWORD), ("usage", DWORD), ("pid", DWORD), ("heap", ULONG_PTR), ("module", DWORD),
                ("threads", DWORD), ("parent", DWORD), ("priority", INT), ("flags", DWORD), ("file", c_uint16 * 260)]


class LogFont(ctypes.Structure):
    """`LOGFONTW`: a font asked for, or found."""
    _fields_ = [("height", INT), ("width", INT), ("escapement", INT), ("orientation", INT), ("weight", INT),
                ("italic", c_uint8), ("underline", c_uint8), ("strike", c_uint8), ("charset", c_uint8),
                ("out_precision", c_uint8), ("clip_precision", c_uint8), ("quality", c_uint8), ("pitch", c_uint8),
                ("face", c_uint16 * 32)]


FontCall = ctypes.CFUNCTYPE(INT, POINTER(LogFont), POINT, DWORD, c_int64)    # `FONTENUMPROCW`
ConsoleCall = ctypes.CFUNCTYPE(BOOL, DWORD)                                  # `HandlerRoutine`: a console's event


@dataclass(frozen=True)
class Call:
    """One row: a function of the system."""
    library: str                                                             # which of its libraries
    result: Any                                                              # what it answers; None: nothing
    takes: tuple[Any, ...]                                                   # the types of its arguments, in order
    says: str                                                                # `ZERO`, `INVALID` or `ANSWER`
    page: str                                                                # its documentation, after `PAGES`


_FT = POINTER(FileTime)                                                      # written once, used four times
DECLARED: Mapping[str, Call] = {
    # a process: opened by its number, asked, waited for, ended
    "OpenProcess": Call(KERNEL, HANDLE, (DWORD, BOOL, DWORD), ZERO,
                        "processthreadsapi/nf-processthreadsapi-openprocess"),
    "GetCurrentProcess": Call(KERNEL, HANDLE, (), ANSWER, "processthreadsapi/nf-processthreadsapi-getcurrentprocess"),
    "CloseHandle": Call(KERNEL, BOOL, (HANDLE,), ZERO, "handleapi/nf-handleapi-closehandle"),
    "WaitForSingleObject": Call(KERNEL, DWORD, (HANDLE, DWORD), ANSWER, "synchapi/nf-synchapi-waitforsingleobject"),
    "GetExitCodeProcess": Call(KERNEL, BOOL, (HANDLE, POINTER(DWORD)), ZERO,
                               "processthreadsapi/nf-processthreadsapi-getexitcodeprocess"),
    "GetProcessTimes": Call(KERNEL, BOOL, (HANDLE, _FT, _FT, _FT, _FT), ZERO,
                            "processthreadsapi/nf-processthreadsapi-getprocesstimes"),
    "TerminateProcess": Call(KERNEL, BOOL, (HANDLE, DWORD), ZERO,
                             "processthreadsapi/nf-processthreadsapi-terminateprocess"),
    "QueryFullProcessImageNameW": Call(KERNEL, BOOL, (HANDLE, DWORD, POINT, POINTER(DWORD)), ZERO,
                                       "winbase/nf-winbase-queryfullprocessimagenamew"),
    # every process there is, and which one started it
    "CreateToolhelp32Snapshot": Call(KERNEL, HANDLE, (DWORD, DWORD), INVALID,
                                     "tlhelp32/nf-tlhelp32-createtoolhelp32snapshot"),
    "Process32FirstW": Call(KERNEL, BOOL, (HANDLE, POINTER(ProcessEntry)), ZERO,
                            "tlhelp32/nf-tlhelp32-process32firstw"),
    "Process32NextW": Call(KERNEL, BOOL, (HANDLE, POINTER(ProcessEntry)), ANSWER,
                           "tlhelp32/nf-tlhelp32-process32nextw"),
    # a job: processes kept track of together
    "CreateJobObjectW": Call(KERNEL, HANDLE, (POINT, TEXT), ZERO, "jobapi2/nf-jobapi2-createjobobjectw"),
    "SetInformationJobObject": Call(KERNEL, BOOL, (HANDLE, INT, POINT, DWORD), ZERO,
                                    "jobapi2/nf-jobapi2-setinformationjobobject"),
    "AssignProcessToJobObject": Call(KERNEL, BOOL, (HANDLE, HANDLE), ZERO,
                                     "jobapi2/nf-jobapi2-assignprocesstojobobject"),
    "QueryInformationJobObject": Call(KERNEL, BOOL, (HANDLE, INT, POINT, DWORD, POINT), ZERO,
                                      "jobapi2/nf-jobapi2-queryinformationjobobject"),
    "IsProcessInJob": Call(KERNEL, BOOL, (HANDLE, HANDLE, POINTER(BOOL)), ZERO, "jobapi/nf-jobapi-isprocessinjob"),
    # an event: a bell one process rings and another hears
    "CreateEventW": Call(KERNEL, HANDLE, (POINT, BOOL, BOOL, TEXT), ZERO, "synchapi/nf-synchapi-createeventw"),
    "OpenEventW": Call(KERNEL, HANDLE, (DWORD, BOOL, TEXT), ZERO, "synchapi/nf-synchapi-openeventw"),
    "SetEvent": Call(KERNEL, BOOL, (HANDLE,), ZERO, "synchapi/nf-synchapi-setevent"),
    # a program started on a pseudoconsole
    "CreatePseudoConsole": Call(CONPTY, INT, (Coord, HANDLE, HANDLE, DWORD, POINTER(HANDLE)), ANSWER,
                                CONSOLE + "createpseudoconsole"),
    "ResizePseudoConsole": Call(CONPTY, INT, (HANDLE, Coord), ANSWER, CONSOLE + "resizepseudoconsole"),
    "ClosePseudoConsole": Call(CONPTY, None, (HANDLE,), ANSWER, CONSOLE + "closepseudoconsole"),
    "InitializeProcThreadAttributeList": Call(KERNEL, BOOL, (POINT, DWORD, DWORD, POINTER(ULONG_PTR)), ZERO,
                                              THREADS + "initializeprocthreadattributelist"),
    "UpdateProcThreadAttribute": Call(KERNEL, BOOL, (POINT, DWORD, ULONG_PTR, POINT, ULONG_PTR, POINT, POINT), ZERO,
                                      THREADS + "updateprocthreadattribute"),
    "DeleteProcThreadAttributeList": Call(KERNEL, None, (POINT,), ANSWER,
                                          THREADS + "deleteprocthreadattributelist"),
    "CreateProcessW": Call(KERNEL, BOOL, (TEXT, POINT, POINT, POINT, BOOL, DWORD, POINT, TEXT, POINTER(StartupInfo),
                                          POINTER(ProcessInfo)), ZERO, THREADS + "createprocessw"),
    # whether this thread waits behind a box of the system's when a program cannot be run
    "SetThreadErrorMode": Call(KERNEL, BOOL, (DWORD, POINTER(DWORD)), ZERO,
                               "errhandlingapi/nf-errhandlingapi-setthreaderrormode"),
    # the console's keys, for this process and whatever it starts
    "SetConsoleCtrlHandler": Call(KERNEL, BOOL, (POINT, BOOL), ZERO, CONSOLE + "setconsolectrlhandler"),
    # files and where libraries are looked for
    "CreateFileW": Call(KERNEL, HANDLE, (TEXT, DWORD, DWORD, POINT, DWORD, DWORD, HANDLE), INVALID,
                        "fileapi/nf-fileapi-createfilew"),
    "SetDllDirectoryW": Call(KERNEL, BOOL, (TEXT,), ZERO, "winbase/nf-winbase-setdlldirectoryw"),
    "LocalFree": Call(KERNEL, POINT, (POINT,), ANSWER, "winbase/nf-winbase-localfree"),
    # accounts: who a process belongs to, who may read a file
    "OpenProcessToken": Call(SECURITY, BOOL, (HANDLE, DWORD, POINTER(HANDLE)), ZERO,
                             "processthreadsapi/nf-processthreadsapi-openprocesstoken"),
    "GetTokenInformation": Call(SECURITY, BOOL, (HANDLE, INT, POINT, DWORD, POINTER(DWORD)), ZERO,
                                "securitybaseapi/nf-securitybaseapi-gettokeninformation"),
    "GetLengthSid": Call(SECURITY, DWORD, (POINT,), ANSWER, "securitybaseapi/nf-securitybaseapi-getlengthsid"),
    "GetNamedSecurityInfoW": Call(SECURITY, DWORD, (TEXT, INT, DWORD, POINT, POINT, POINTER(POINTER(Acl)), POINT,
                                                    POINTER(POINT)), ANSWER, "aclapi/nf-aclapi-getnamedsecurityinfow"),
    "SetNamedSecurityInfoW": Call(SECURITY, DWORD, (TEXT, INT, DWORD, POINT, POINT, POINT, POINT), ANSWER,
                                  "aclapi/nf-aclapi-setnamedsecurityinfow"),
    # connections
    "GetExtendedTcpTable": Call(NETWORK, DWORD, (POINT, POINTER(DWORD), BOOL, DWORD, INT, DWORD), ANSWER,
                                "iphlpapi/nf-iphlpapi-getextendedtcptable"),
    # the desktop
    "CoInitializeEx": Call(COM, INT, (POINT, DWORD), ANSWER, "combaseapi/nf-combaseapi-coinitializeex"),
    "CoUninitialize": Call(COM, None, (), ANSWER, "combaseapi/nf-combaseapi-couninitialize"),
    "CoTaskMemFree": Call(COM, None, (POINT,), ANSWER, "combaseapi/nf-combaseapi-cotaskmemfree"),
    "SHParseDisplayName": Call(SHELL, INT, (TEXT, POINT, POINTER(POINT), DWORD, POINTER(DWORD)), ANSWER,
                               "shlobj_core/nf-shlobj_core-shparsedisplayname"),
    "SHOpenFolderAndSelectItems": Call(SHELL, INT, (POINT, DWORD, POINT, DWORD), ANSWER,
                                       "shlobj_core/nf-shlobj_core-shopenfolderandselectitems"),
    "AssocIsDangerous": Call(SHORT, BOOL, (TEXT,), ANSWER, "shlwapi/nf-shlwapi-associsdangerous"),
    "CreateCompatibleDC": Call(FONTS, HANDLE, (HANDLE,), ZERO, "wingdi/nf-wingdi-createcompatibledc"),
    "DeleteDC": Call(FONTS, BOOL, (HANDLE,), ZERO, "wingdi/nf-wingdi-deletedc"),
    "EnumFontFamiliesExW": Call(FONTS, INT, (HANDLE, POINTER(LogFont), FontCall, c_int64, DWORD), ANSWER,
                                "wingdi/nf-wingdi-enumfontfamiliesexw"),
}


def __getattr__(name: str) -> Callable[..., Any]:
    """The function `name` of the table, found at its first use: `winapi.OpenProcess(…)`."""
    if name not in DECLARED:                                                 # not one of the table's
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")  # as any module says it
    return _found(name)                                                      # with its types, checked


def code(error: OSError) -> int:
    """The system's number for `error`; 0 for an error that carries none."""
    return getattr(error, "winerror", None) or 0                             # only this system's errors have one


def last() -> int:
    """The system's number for the last call made on this thread: a name that was taken is no failure."""
    return ctypes.get_last_error()                                           # kept apart from Python's own


def text(units: Any) -> str:
    """The text in an array of UTF-16 units, up to its first zero."""
    return bytes(units).decode("utf-16-le", "replace").partition("\0")[0]    # the rest is what an earlier name left


@functools.cache
def _library(name: str) -> Any:
    """The system's library `name`, from the system's own folder, or `<package>/<file>`, from the folder of a package
    this app is installed with; refused by name where it is not there."""
    load = getattr(ctypes, "WinDLL", None)                                   # what only this system's `ctypes` has
    package, _, file = name.partition("/")                                   # the system's have no folder
    place = importlib.util.find_spec(package) if file and load else None     # found, never run
    if load is None or (file and place is None):                             # another system; not installed
        raise Refused(refused(f"the system's library {name}"))               # by name, never a crash
    if not file:                                                             # the system's own
        return load(name, use_last_error=True, winmode=SYSTEM32)             # its errors kept apart from Python's own
    path = os.path.join(place.submodule_search_locations[0], file)           # by its whole path
    return load(path, use_last_error=True, winmode=SYSTEM32 | BESIDE)        # with what is beside it


@functools.cache
def _found(name: str) -> Callable[..., Any]:
    """The function of the row `name`, its types declared, its failures raised."""
    row = DECLARED[name]                                                     # what the documentation says of it
    function = getattr(_library(row.library), name)                          # an older system may lack it
    function.restype, function.argtypes = row.result, row.takes              # never guessed: an address is 64 bits wide
    if row.says != ANSWER:                                                   # its result says whether it worked
        function.errcheck = _checked(INVALID_HANDLE if row.says == INVALID else 0)  # read after every call
    return function                                                          # one object a process


def _checked(failed: int) -> Callable[[Any, Any, Any], Any]:
    """What reads a result: `failed` (0 stands for no handle too) raises the system's last error."""
    def read(result: Any, _function: Any, _arguments: Any) -> Any:
        """The result as given, or the error."""
        if (result or 0) == failed:                                          # no handle comes as None
            raise ctypes.WinError(ctypes.get_last_error())                   # an `OSError` with the system's words
        return result                                                        # a handle, or true
    return read                                                              # kept by the function
