"""A folder kept in the cloud, made by the system's own calls (`cldapi.dll`, the ones a program such as OneDrive uses:
https://learn.microsoft.com/en-us/windows/win32/cfapi/build-a-cloud-file-sync-engine). Its files are there by name,
size and time; their text is given by this process when somebody reads one, and every such time is kept, with who it
was. So a check can say of each thing the app does whether it fetches.

The process that keeps such a folder sees the marks in it, which the system hides from most others (seen on Windows
Server 2025, and said on that page): what the app sees is asked in a process of its own.

The folder is registered with the system while a check runs: for a machine that is thrown away afterwards. The layouts
are those of Microsoft's own bindings (https://github.com/microsoft/windows-rs, `Win32/Storage/CloudFilters`)."""
import contextlib                                                            # made for a check, then let go
import ctypes                                                                # the calls and their records
import ntpath                                                                # a program's name
import threading                                                             # who asks is another thread
from ctypes import POINTER, Structure, c_byte, c_int32, c_int64, c_ubyte, c_uint16, c_uint32, c_void_p, c_wchar_p
from pathlib import Path                                                     # the folder

from ade.adapters.windows import winapi                                      # a file's handle

FULL, ALWAYS_FULL = 2, 3                                                     # a file comes whole; every name is there
MARKED, IN_SYNC, NAMES_THERE = 4, 2, 1                                       # the folder's flag; a name's two
SAY_WHO = 2                                                                  # tells which program reads
IN_SYNC_ALREADY, TEXT_AWAY, BOTH = 1, 2, 0xC0000000                          # a file's two flags; read and write
FETCH, NOTHING_MORE = 0, -1                                                  # what is answered here; the list's end
TRANSFER = 0                                                                 # «here is the text»
DIRECTORY, NORMAL = 0x10, 0x80                                               # a name's attributes
WHEN = 134_000_000_000_000_000                                               # a time in 2025, as the system counts


class Registration(Structure):
    """Who keeps the folder."""
    _fields_ = [("size", c_uint32), ("name", c_wchar_p), ("version", c_wchar_p), ("root", c_void_p),
                ("root_length", c_uint32), ("file", c_void_p), ("file_length", c_uint32), ("provider", c_byte * 16)]


class Policies(Structure):
    """How its files and its names come."""
    _fields_ = [("size", c_uint32), ("files", c_uint16), ("files_more", c_uint16), ("names", c_uint16),
                ("names_more", c_uint16), ("in_sync", c_uint32), ("hard_links", c_int32), ("management", c_int32)]


class Name(Structure):
    """One name to make, with what the system says of it before anything was fetched."""
    _fields_ = [("name", c_wchar_p), ("created", c_int64), ("read", c_int64), ("written", c_int64),
                ("changed", c_int64), ("attributes", c_uint32), ("size", c_int64), ("identity", c_void_p),
                ("identity_length", c_uint32), ("flags", c_int32), ("result", c_int32), ("usn", c_int64)]


class Process(Structure):
    """The program that reads."""
    _fields_ = [("size", c_uint32), ("pid", c_uint32), ("image", c_wchar_p), ("package", c_wchar_p),
                ("application", c_wchar_p), ("line", c_wchar_p), ("session", c_uint32)]


class Asked(Structure):
    """What is wanted, and of which file."""
    _fields_ = [("size", c_uint32), ("connection", c_int64), ("context", c_void_p), ("volume", c_wchar_p),
                ("drive", c_wchar_p), ("serial", c_uint32), ("root_id", c_int64), ("root", c_void_p),
                ("root_length", c_uint32), ("file_id", c_int64), ("file_size", c_int64), ("identity", c_void_p),
                ("identity_length", c_uint32), ("path", c_wchar_p), ("transfer", c_int64), ("hint", c_ubyte),
                ("vector", c_void_p), ("process", POINTER(Process)), ("request", c_int64)]


class Operation(Structure):
    """Which question is answered."""
    _fields_ = [("size", c_uint32), ("kind", c_int32), ("connection", c_int64), ("transfer", c_int64),
                ("vector", c_void_p), ("status", c_void_p), ("request", c_int64)]


class Data(Structure):
    """The text itself."""
    _fields_ = [("flags", c_int32), ("status", c_int32), ("buffer", c_void_p), ("offset", c_int64), ("length", c_int64)]


class Answer(Structure):
    """The answer around it."""
    _fields_ = [("size", c_uint32), ("data", Data)]


ANSWERS = ctypes.CFUNCTYPE(None, POINTER(Asked), c_void_p)                   # called from the system's own threads


class Row(Structure):
    """One kind of question, and who answers it."""
    _fields_ = [("kind", c_int32), ("answers", ANSWERS)]


class Cloud:
    """The folder `root`, kept in the cloud from `connected` on; `fetched` holds what was read of it, and by whom."""

    def __init__(self, root: Path):
        """`root` is an empty folder of an NTFS disk."""
        self.root, self.fetched, self._texts, self._lock = root, [], {}, threading.Lock()  # nothing yet
        self._calls = ctypes.WinDLL("cldapi")                                # from Windows 10 (1709) and Server 2016
        self._answers = ANSWERS(self._given)                                 # kept while the system may call it
        self._rows = (Row * 2)(Row(FETCH, self._answers), Row(NOTHING_MORE, ANSWERS()))  # one kind of question
        self._key = c_int64()                                                # the connection

    def _do(self, call: str, *args) -> None:
        """One call; `OSError` when it is refused."""
        function = getattr(self._calls, call)                                # by its name
        function.restype = ctypes.HRESULT                                    # an error is raised by itself
        function(*args)                                                      # done

    @contextlib.contextmanager
    def connected(self):
        """Register the folder and answer for it, until the end of the block."""
        who = Registration(size=ctypes.sizeof(Registration), name="made up", version="1")  # nobody's program
        how = Policies(size=ctypes.sizeof(Policies), files=FULL, names=ALWAYS_FULL)  # as a check needs it
        self._do("CfRegisterSyncRoot", c_wchar_p(str(self.root)), ctypes.byref(who), ctypes.byref(how), MARKED)
        try:
            self._do("CfConnectSyncRoot", c_wchar_p(str(self.root)), self._rows, None, SAY_WHO, ctypes.byref(self._key))
            try:
                yield self                                                   # the check
            finally:                                                         # whatever it said
                self.gone()                                                  # nobody is asked any more
        finally:
            self._do("CfUnregisterSyncRoot", c_wchar_p(str(self.root)))      # an ordinary folder again

    def gone(self) -> None:
        """Stop answering: who keeps the folder does not run, as before it has started or when it was ended."""
        if self._key.value:                                                  # it answers still
            self._do("CfDisconnectSyncRoot", self._key)                      # not any more
            self._key = c_int64()                                            # once

    def folder(self, name: str) -> Path:
        """Make the folder `name` (`a/b`: in `a`); its path."""
        return self._made(name, DIRECTORY, b"")                              # its names are all there

    def file(self, name: str, text: str) -> Path:
        """Make the file `name`, whose `text` is not on the disk; its path."""
        return self._made(name, NORMAL, text.encode())                       # its size is said

    def freed(self, name: str) -> None:
        """Take the text of `name`, a file that was written here, off the disk: as when the system needs the room."""
        path, identity = self.root / name, name.encode()                     # the file, and what the system says back
        self._texts[name] = path.read_bytes()                                # kept by who keeps the folder
        handle = winapi.CreateFileW(str(path), BOTH, 0, None, winapi.OPEN_EXISTING, 0, None)  # nobody else has it open
        try:
            self._do("CfConvertToPlaceholder", c_void_p(handle), identity, len(identity),
                     IN_SYNC_ALREADY | TEXT_AWAY, None, None)                # its name, size and times stay
        finally:
            winapi.CloseHandle(handle)                                       # given back

    def _made(self, name: str, attributes: int, text: bytes) -> Path:
        """One name, there and empty."""
        path = self.root / name                                              # where
        identity = ctypes.create_string_buffer(name.encode())                # what the system says back
        self._texts[name] = text                                             # given when it is asked for
        made = Name(name=path.name, created=WHEN, read=WHEN, written=WHEN, changed=WHEN, attributes=attributes,
                    size=len(text), identity=ctypes.addressof(identity), identity_length=len(name.encode()),
                    flags=IN_SYNC | (NAMES_THERE if attributes == DIRECTORY else 0))  # as after a sync
        self._do("CfCreatePlaceholders", c_wchar_p(str(path.parent)), ctypes.byref(made), 1, 1, None)
        return path                                                          # there

    def _given(self, asked, _more) -> None:
        """Somebody reads a file: its text, whole, and a line about who it was."""
        what = asked.contents                                                # the question
        name = ctypes.string_at(what.identity, what.identity_length).decode()  # which file
        with self._lock:                                                     # the system may ask twice at once
            self.fetched.append((name, ntpath.basename(what.process.contents.image or "?"), what.process.contents.pid))
        text = ctypes.create_string_buffer(self._texts[name], len(self._texts[name]))  # its bytes
        this = Operation(size=ctypes.sizeof(Operation), kind=TRANSFER, connection=what.connection,
                         transfer=what.transfer, vector=what.vector, request=what.request)  # that question
        data = Data(buffer=ctypes.addressof(text), offset=0, length=len(self._texts[name]))  # from its start to its end
        self._do("CfExecute", ctypes.byref(this), ctypes.byref(Answer(size=ctypes.sizeof(Answer), data=data)))
