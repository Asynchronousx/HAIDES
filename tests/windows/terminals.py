"""Made-up pseudoconsoles for the checks that run on any host: the system's calls about them, over real pipes, refusing
what the real ones refuse and waiting where they wait. It proves branches, never that system."""
from __future__ import annotations

import ctypes                                                                # where a list is
import os                                                                    # the console's side of the pipes
import sys                                                                   # where that system's module is put
import threading                                                             # who closed it
import types                                                                 # that module

from ade.adapters.windows import winapi                                      # the calls they stand in for
from tests.windows.standins import Made, System, failure, put                # the made-up machine

LIST = 48                                                                    # the bytes of a list with one attribute


class Screen:
    """What a check holds of one pseudoconsole: its side of both pipes, what was asked of it, and its program, which the
    check plays."""

    def __init__(self, size: "tuple[int, int]", keys: int, drawing: int):
        """Made, with nothing on it: it takes copies of the two descriptors, as the real one does."""
        self.size, self.sizes = size, []                                     # as given; each later one
        self.started, self.program = None, None                              # what `CreateProcessW` got; its process
        self.stays, self.shared = False, False                               # it outlives the hangup; others are on it
        self.last = b""                                                      # what the console draws once it is closed
        self.closed, self.closer = threading.Event(), ""                     # the console is no more; whose doing
        self.given_up = False                                                # nobody read its output to the end
        self._keys, self._drawing, self._typed = os.dup(keys), os.dup(drawing), b""  # what was typed so far
        os.set_blocking(self._keys, False)                                   # looked at, never waited for
        self._guard, self._gone = threading.Lock(), False                    # a piece is drawn whole, then it may go

    def says(self, *pieces: bytes) -> None:
        """The program writes, waiting while nobody reads; nothing once its console is gone."""
        for piece in pieces:                                                 # in order
            with self._guard:                                                # one piece, whole
                if self._gone:                                               # nobody draws it any more
                    continue                                                 # dropped
                try:
                    os.write(self._drawing, piece)                           # as it is
                except OSError:                                              # its reader has left before it
                    self.given_up = True                                     # the real one would wait, or end them all

    def typed(self) -> bytes:
        """All that was typed so far."""
        try:
            self._typed += os.read(self._keys, 1 << 20)                      # what came since
        except BlockingIOError:                                              # nothing
            pass                                                             # as before
        return self._typed                                                   # from the first key

    def ends(self, code: int) -> None:
        """The program ends; the console stays until it is closed."""
        self.program.code = code                                             # as it left
        if self.closed.is_set() and not self.shared:                         # the last one on a closed console
            self.leaves()                                                    # it goes too

    def draws_and_leaves(self) -> None:
        """What was still to be drawn when the console was closed, a moment later; then it goes."""
        threading.Event().wait(0.05)                                         # its own time: the caller has gone on
        self.says(self.last), self.leaves()                                  # to its end

    def leaves(self) -> None:
        """The console goes: nobody draws or reads keys any more."""
        with self._guard:                                                    # after the piece that is being drawn
            self._gone = True                                                # nothing more
            os.close(self._keys), os.close(self._drawing)                    # its copies


class Terminals(System):
    """The machine, its processes, and its pseudoconsoles. `refuses`: the error a start fails with; `none`: the answer
    of a system that makes no pseudoconsole."""

    def __init__(self):
        """No pseudoconsole yet."""
        super().__init__()                                                   # its processes and handles
        self.screens: "list[Screen]" = []                                    # in the order they were made
        self.lists: "dict[int, object]" = {}                                 # where a list is → the console in it
        self.refuses, self.none = 0, 0                                       # both work
        self.said: "list[tuple]" = []                                        # what a child inherits, as it was set
        self.modes: "list[tuple]" = []                                       # how this thread hears of a failed start

    def wait(self, handle, ms: int) -> int:
        """`WaitForSingleObject`; one with no end waits here too."""
        while ms == winapi.INFINITE and super().wait(handle, 0) != winapi.WAIT_OBJECT_0:  # it runs
            threading.Event().wait(0.002)                                    # a little
        return super().wait(handle, 0)                                       # as it is now

    def end(self, handle, code: int) -> None:
        """`TerminateProcess`: a console whose last program was ended goes too."""
        super().end(handle, code)                                            # refused, or ended
        for screen in self.screens:                                          # whichever it was on
            if screen.program is self.on(handle):                            # that one
                screen.ends(code)                                            # as if by itself

    def create(self, size, keys: int, drawing: int, flags: int, place) -> int:
        """`CreatePseudoConsole`: an HRESULT, negative when none was made."""
        assert flags == 0 and size.cols > 0 and size.rows > 0, "not a plain console of some size"  # as documented
        if self.none:                                                        # it cannot
            return self.none                                                 # its answer
        self.screens.append(Screen((size.cols, size.rows), keys, drawing))   # the newest last
        place._obj.value = self.give(self.screens[-1])                       # its number
        return 0                                                             # «S_OK»

    def resize(self, console, size) -> int:
        """`ResizePseudoConsole`: of one that is there (a closed one is freed memory)."""
        self.on(console).sizes.append((size.cols, size.rows))                # told
        return 0                                                             # «S_OK»

    def close_console(self, console) -> None:
        """`ClosePseudoConsole`: never twice; its program is told, and leaves unless it stays."""
        screen = self.on(console)                                            # fails for a second time
        self.close(console)                                                  # no more
        screen.closer = threading.current_thread().name                      # who did it
        if screen.program is not None and screen.program.code is None and not screen.stays:  # told by its console
            screen.program.code = 0xC000013A                                 # `STATUS_CONTROL_C_EXIT`
        screen.closed.set()                                                  # gone for the app
        if not screen.shared and (screen.program is None or screen.program.code is not None):  # nobody is on it
            late = threading.Thread(target=screen.draws_and_leaves)          # it has something left to draw
            late.start() if screen.last else screen.leaves()                 # then its pipes break

    def make_list(self, room, count: int, flags: int, size) -> None:
        """`InitializeProcThreadAttributeList`: without a room it fails, and says how much it needs."""
        assert (count, flags) == (1, 0)                                      # one attribute
        size._obj.value = LIST                                               # so many bytes
        if room is None or len(room) < LIST:                                 # the first of the two calls
            raise failure(winapi.ERROR_INSUFFICIENT_BUFFER)                  # by design
        self.lists[ctypes.addressof(room)] = None                            # empty

    def fill_list(self, room, flags: int, attribute: int, value, size: int, before, needed) -> None:
        """`UpdateProcThreadAttribute`: which console a program is given."""
        assert (flags, attribute, size, before, needed) == (0, 0x00020016, 8, None, None)  # by its header's number
        self.lists[ctypes.addressof(room)] = self.on(value)                  # one that is there

    def start(self, path, line, one, two, inherit, flags: int, block, cwd: str, how, made) -> None:
        """`CreateProcessW` of a program on the console of its list."""
        assert one is None and two is None and not inherit, "a handle a child could inherit"  # none is asked for
        assert self.said, "started before what a child inherits was set"     # whether it hears Ctrl+C
        assert self.modes and self.modes[-1] == (0x0001, None), "a failure would wait behind a box"  # by its number
        start = how._obj                                                     # `STARTUPINFOEXW`
        assert (start.size, start.flags, flags) == (112, 0x100, 0x04080400), "not a start on a console"  # as measured
        assert list(start.streams) == [None] * 3, "a stream of this process"  # its console's own
        if self.refuses:                                                     # not a program, or not allowed
            raise failure(self.refuses)                                      # the system's words
        screen = self.lists[start.attributes]                                # its list is still there
        screen.program = Made(100 + len(self.screens), program=path)         # its process
        self.add(screen.program)                                             # there
        screen.started = (path, line.value, cwd, block[:])                   # as given
        made._obj.process, made._obj.thread = self.give(screen.program, 0x1FFFFF), self.give("its thread")  # both held
        made._obj.pid = screen.program.pid                                   # its number

    def put(self, monkeypatch, own: int = 1) -> "Terminals":
        """The machine's calls, in the place of the real ones."""
        super().put(monkeypatch, own)                                        # the processes
        put(monkeypatch, CreatePseudoConsole=self.create, ResizePseudoConsole=self.resize, CreateProcessW=self.start,
            ClosePseudoConsole=self.close_console, InitializeProcThreadAttributeList=self.make_list,
            UpdateProcThreadAttribute=self.fill_list,
            DeleteProcThreadAttributeList=lambda room: self.lists.pop(ctypes.addressof(room)),
            SetConsoleCtrlHandler=lambda handler, ignore: self.said.append((handler, ignore)),
            SetThreadErrorMode=lambda mode, before: self.modes.append((mode, before)))
        monkeypatch.setitem(sys.modules, "msvcrt", types.SimpleNamespace(get_osfhandle=lambda fd: fd))  # a pipe here
        return self                                                          # chained
