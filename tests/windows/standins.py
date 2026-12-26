"""Stand-ins for the calls of `windows.winapi`, for the checks that run on any host: each refuses what the real one
refuses, with the system's own number. They prove branches, never that system."""
import ctypes                                                                # the memory an answer is written in
import errno                                                                 # a byte that is locked already
import os                                                                    # a descriptor for a made-up handle
import sys                                                                   # where a module of that system is put
import threading                                                             # an event of that system
import types                                                                 # that module
from dataclasses import dataclass, field                                     # one made-up process

from ade.adapters.windows import winapi                                      # the table they stand in for

ME, OTHER = b"\x01\x01made-up-me", b"\x01\x02another-one"                    # two accounts' identifiers, as bytes


def put(monkeypatch, **calls) -> None:
    """Each of `calls` in the place of the system's function of that name, until the test ends."""
    for name, call in calls.items():                                         # one by one
        assert name in winapi.DECLARED, name                                 # only a function the halves can call
        monkeypatch.setitem(vars(winapi), name, call)                        # found before the table is asked


def without_libraries(monkeypatch) -> None:
    """A host that has none of the system's libraries, whatever this one is, until the test ends."""
    monkeypatch.delattr(ctypes, "WinDLL", raising=False)                     # what loads one
    winapi._library.cache_clear(), winapi._found.cache_clear()               # and none is known already


def failure(number: int) -> OSError:
    """The error `ctypes` makes of the system's `number`, on any host."""
    kind = {winapi.ERROR_ACCESS_DENIED: PermissionError}.get(number, OSError)  # as Python maps them
    error = kind(number, f"the system's error {number}")                     # its words are the system's there
    error.winerror = number                                                  # where `winapi.code` looks
    return error                                                             # to raise


@dataclass
class Made:
    """One made-up process."""
    pid: int                                                                 # its number
    started: int = 100                                                       # when, in the system's units
    account: bytes = ME                                                      # whose it is
    program: str = "C:\\made\\made.exe"                                      # what it runs
    code: int | None = None                                                  # its exit code once it ended
    denied: bool = False                                                     # the system refuses to open it
    stubborn: bool = False                                                   # the system refuses to end it


@dataclass
class System:
    """A made-up machine behind the calls about processes. `handles`: what is held now, handle → (process, rights)."""
    processes: "dict[int, Made]" = field(default_factory=dict)               # by number
    handles: "dict[int, tuple[object, int]]" = field(default_factory=dict)   # open ones
    asked: "list[tuple]" = field(default_factory=list)                       # each opening and each end, in order
    last: int = 0                                                            # the last handle given

    def add(self, *made: Made) -> "System":
        """These processes are there."""
        self.processes.update({one.pid: one for one in made})                # by number
        return self                                                          # chained

    def give(self, what: object, rights: int = 0) -> int:
        """A new handle on `what`."""
        self.last += 4                                                       # as the system counts
        self.handles[self.last] = (what, rights)                             # open
        return self.last                                                     # its number

    def on(self, handle, right: int = 0):
        """What `handle` holds; refused when it is not open (6) or does not carry `right` (5)."""
        number = getattr(handle, "value", handle)                            # a handle, or a place that holds one
        if number not in self.handles:                                       # closed, or never given
            raise failure(6)                                                 # «the handle is invalid»
        what, rights = self.handles[number]                                  # as it was opened
        if right & ~rights:                                                  # not asked for at the opening
            raise failure(winapi.ERROR_ACCESS_DENIED)                        # as the system says it
        return what                                                          # the process, or its token

    def open_process(self, rights: int, inherit: bool, pid: int) -> int:
        """`OpenProcess`: 87 for a number no process has, 5 for one that is not this account's to open."""
        assert inherit is False, "a handle a child could inherit"            # no half may ask for one
        self.asked.append(("open", pid, rights))                             # kept
        made = self.processes.get(pid)                                       # its process
        if made is None:                                                     # none
            raise failure(winapi.ERROR_INVALID_PARAMETER)                    # the system's word for it
        if made.denied:                                                      # another account's, protected
            raise failure(winapi.ERROR_ACCESS_DENIED)                        # refused
        return self.give(made, rights)                                       # held

    def close(self, handle) -> None:
        """`CloseHandle`: a second one of the same handle fails, as there."""
        self.on(handle)                                                      # open still
        del self.handles[getattr(handle, "value", handle)]                   # given back

    def wait(self, handle, ms: int) -> int:
        """`WaitForSingleObject`: an ended process is signalled."""
        return winapi.WAIT_OBJECT_0 if self.on(handle, winapi.SYNCHRONIZE).code is not None else winapi.WAIT_TIMEOUT

    def exit_code(self, handle, said) -> None:
        """`GetExitCodeProcess`, of a process that ended."""
        said._obj.value = self.on(handle, winapi.QUERY_LIMITED).code         # as it left

    def times(self, handle, made, *others) -> None:
        """`GetProcessTimes`: the start alone is made up."""
        started = self.on(handle, winapi.QUERY_LIMITED).started              # one number
        made._obj.high, made._obj.low = started >> 32, started & 0xFFFFFFFF  # in two halves

    def end(self, handle, code: int) -> None:
        """`TerminateProcess`: refused (5) for one that has ended, and for one the system protects."""
        made = self.on(handle, winapi.TERMINATE)                             # the right is asked for
        self.asked.append(("end", made.pid, code))                           # kept, refused or not
        if made.code is not None or made.stubborn:                           # nothing to end, or not allowed
            raise failure(winapi.ERROR_ACCESS_DENIED)                        # the same number for both
        made.code = code                                                     # it ended

    def token(self, handle, rights: int, place) -> None:
        """`OpenProcessToken`."""
        made = handle if isinstance(handle, Made) else self.on(handle, winapi.QUERY_LIMITED)  # this one, or one held
        place._obj.value = self.give(made, rights)                           # a handle of its own

    def user(self, token, kind: int, room, size: int, used) -> None:
        """`GetTokenInformation` of the user: a place that points behind itself, then the identifier."""
        assert kind == winapi.TOKEN_USER, kind                               # nothing else is asked
        account = self.on(token, winapi.TOKEN_QUERY).account                 # whose it is
        ctypes.memmove(ctypes.addressof(room) + 16, account, len(account))   # behind the two fields
        ctypes.c_uint64.from_buffer(room).value = ctypes.addressof(room) + 16  # the first one: where it is
        self.length = len(account)                                           # `GetLengthSid`'s answer

    def image(self, handle, flags: int, room, size) -> None:
        """`QueryFullProcessImageNameW`: the path in the system's 16-bit units, and how many they are."""
        path = self.on(handle, winapi.QUERY_LIMITED).program.encode("utf-16-le")  # its units
        room[:len(path)], size._obj.value = path, len(path) // 2             # written, and counted

    def put(self, monkeypatch, own: int = 1) -> "System":
        """In the place of the system's calls about processes, this process being number `own`."""
        self.processes.setdefault(own, Made(own))                            # this one is there
        put(monkeypatch, OpenProcess=self.open_process, CloseHandle=self.close, WaitForSingleObject=self.wait,
            GetProcessTimes=self.times, TerminateProcess=self.end, OpenProcessToken=self.token,
            GetTokenInformation=self.user, QueryFullProcessImageNameW=self.image,
            GetCurrentProcess=lambda: self.processes[own], GetLengthSid=lambda place: self.length,
            GetExitCodeProcess=self.exit_code)                               # each one above
        return self                                                          # chained


class Jobs(System):
    """A made-up machine with jobs too: each a set of process numbers. `kept`: what every job was allowed."""

    def limit(self, handle, kind: int, limits, size: int) -> None:
        """`SetInformationJobObject`: the limit that ends a job's processes with it may never be asked for."""
        assert (kind, size) == (winapi.JOB_LIMITS, 144), (kind, size)        # the one structure that is written
        self.on(handle)                                                      # a job that is open
        self.kept = getattr(self, "kept", []) + [limits._obj.flags]          # what is allowed

    def assign(self, handle, process) -> None:
        """`AssignProcessToJobObject`: both rights are needed on the process."""
        self.on(handle).add(self.on(process, winapi.SET_QUOTA | winapi.TERMINATE).pid)  # one more

    def listed(self, handle, kind: int, room, size: int, used) -> None:
        """`QueryInformationJobObject`: refused (234) when they do not fit, as there."""
        assert kind == winapi.JOB_PROCESS_IDS and used is None, kind         # nothing else is asked
        pids = sorted(self.on(handle))                                       # in a fixed order
        if 8 + 8 * len(pids) > size:                                         # two numbers, then one of 64 bits each
            raise failure(winapi.ERROR_MORE_DATA)                            # a longer room is needed
        room[0], room[1] = len(pids), len(pids)                              # how many there are, how many are written
        for at, pid in enumerate(pids):                                      # each in its place
            room[2 + 2 * at] = pid                                           # its low half

    def holds(self, process, handle, said) -> None:
        """`IsProcessInJob`."""
        said._obj.value = self.on(process, winapi.QUERY_LIMITED).pid in self.on(handle)  # yes or no

    def put(self, monkeypatch, own: int = 1) -> "Jobs":
        """In the place of the system's calls about processes and jobs."""
        super().put(monkeypatch, own)                                        # the processes
        put(monkeypatch, CreateJobObjectW=lambda security, name: self.give(set()), SetInformationJobObject=self.limit,
            AssignProcessToJobObject=self.assign, QueryInformationJobObject=self.listed, IsProcessInJob=self.holds)
        return self                                                          # chained


class Locks:
    """The module `msvcrt` as a claim and a reader use it, over this host's own descriptors: a byte of a file is locked
    by one descriptor at a time, and a made-up handle is a descriptor already."""
    LK_NBLCK, LK_UNLCK = 2, 0                                                # the two modes that are asked for

    def __init__(self, monkeypatch):
        """Nothing is locked."""
        self.held: "dict[tuple[int, int], int]" = {}                         # the file → the descriptor that holds it
        self.fails = 0                                                       # an errno that every call fails with
        module = types.SimpleNamespace(locking=self.locking, open_osfhandle=lambda handle, flags: handle,
                                       LK_NBLCK=self.LK_NBLCK, LK_UNLCK=self.LK_UNLCK)  # as much as is used
        monkeypatch.setitem(sys.modules, "msvcrt", module)                   # found by the import inside a call

    def locking(self, fd: int, mode: int, count: int) -> None:
        """`msvcrt.locking` of the first byte: `EACCES` for one that another descriptor holds, or that is not held."""
        assert count == 1 and os.lseek(fd, 0, os.SEEK_CUR) == 0, "not the first byte alone"  # the same for everybody
        if self.fails:                                                       # a disk that cannot
            raise OSError(self.fails, "made up")                             # as told
        file = (os.fstat(fd).st_dev, os.fstat(fd).st_ino)                    # which file it is
        if mode == self.LK_NBLCK and file not in self.held:                  # free
            self.held[file] = fd                                             # locked
        elif mode == self.LK_UNLCK and self.held.get(file) == fd:            # its own
            del self.held[file]                                              # let go
        else:                                                                # another's, or not locked
            raise OSError(errno.EACCES, "Permission denied")                 # one number for both, as there


class Bells(System):
    """A made-up machine whose processes hear the console's events and named events. `bells`: name → the event."""

    def __init__(self):
        """Nobody has a bell."""
        super().__init__()                                                   # its processes and handles
        self.bells: "dict[str, threading.Event]" = {}                        # by name
        self.heard: "list[object]" = []                                      # what the console's events call, in order
        self.closed, self.number = False, 0                                  # all refused; the last call's number

    def made(self, security, manual: bool, rung: bool, name: str) -> int:
        """`CreateEventW`: an event of that name is given to whoever asks, with 183 as the last number."""
        assert security is None and manual and not rung, "not a bell that is rung once"  # as the half asks for it
        if self.closed:                                                      # another account made it
            raise failure(winapi.ERROR_ACCESS_DENIED)                        # refused
        self.number = winapi.ERROR_ALREADY_EXISTS if name in self.bells else 0  # not a failure
        return self.give(self.bells.setdefault(name, threading.Event()), winapi.EVENT_MODIFY_STATE | winapi.SYNCHRONIZE)

    def opened(self, rights: int, inherit: bool, name: str) -> int:
        """`OpenEventW`: 2 for a name nobody made, 5 for one that is not this account's."""
        assert not inherit and rights == winapi.EVENT_MODIFY_STATE, rights   # to ring it, nothing more
        if self.closed:                                                      # there, and not for this account
            raise failure(winapi.ERROR_ACCESS_DENIED)                        # refused
        if name not in self.bells:                                           # nobody made one
            raise failure(winapi.ERROR_FILE_NOT_FOUND)                       # the system's word for it
        self.asked.append(("ring", name))                                    # kept
        return self.give(self.bells[name], rights)                           # held

    def wait(self, handle, ms: int) -> int:
        """`WaitForSingleObject` of a bell waits for its ring; of a process it answers at once."""
        what = self.on(handle, winapi.SYNCHRONIZE)                           # one or the other
        if not isinstance(what, threading.Event):                            # a process
            return super().wait(handle, ms)                                  # as before
        rung = what.wait(None if ms == winapi.INFINITE else ms / 1000)       # it waits here too
        return winapi.WAIT_OBJECT_0 if rung else winapi.WAIT_TIMEOUT         # rung, or not in time

    def put(self, monkeypatch, own: int = 1) -> "Bells":
        """In the place of the system's calls about processes, events and the console."""
        super().put(monkeypatch, own)                                        # the processes
        put(monkeypatch, CreateEventW=self.made, OpenEventW=self.opened,
            SetEvent=lambda handle: self.on(handle, winapi.EVENT_MODIFY_STATE).set(),
            SetConsoleCtrlHandler=lambda handler, add: self.heard.append(handler) if add else None)
        monkeypatch.setattr(winapi, "last", lambda: self.number)             # as the last call left it
        return self                                                          # chained
