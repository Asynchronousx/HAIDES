"""`windows.winapi`: the declarations of the system's calls, on any host: the documented sizes, one closed table, a
refusal by name where the libraries are missing, and what a declared function does with its result."""
import ctypes                                                                # sizes; the loader put in place
import re                                                                    # a call, by its name
from pathlib import Path                                                     # the halves' own text

import pytest                                                                # one case per structure

from ade.adapters.refusal import Refused                                     # said without the libraries
from ade.adapters.windows import winapi                                      # under test

SIZES = {"ProcessEntry": 568, "FileTime": 8, "TcpRow": 160, "Acl": 8, "JobLimits": 144, "LogFont": 92, "Coord": 4,
         "StartupInfo": 112, "ProcessInfo": 24}                              # bytes on a 64-bit system, by its headers


class Library:
    """A loaded library: any function asked of it, each with the result it was given."""

    def __init__(self, result):
        """`result` is what every function of it answers."""
        self._result = result                                                # one for all

    def __getattr__(self, name):
        """A function that keeps the types declared on it and answers as told."""
        class Function:
            """What `ctypes` gives: types set as attributes, the result handed to `errcheck`."""
            restype = argtypes = errcheck = None                             # as undeclared

            def __call__(self, *args):
                """The result, checked as `ctypes` checks it."""
                return self.errcheck(self.owner._result, self, args) if self.errcheck else self.owner._result
        made = Function()                                                    # one object a name
        made.owner = self                                                    # whose result
        setattr(self, name, made)                                            # found again
        return made                                                          # declared by `winapi`


@pytest.fixture
def loaded(monkeypatch):
    """A system with the libraries: each load is kept; `loaded.result` is what the calls answer."""
    class Loads(list):
        """The loads, and the answer of every function."""
        result = 1                                                           # a call that worked
    loads = Loads()                                                          # (name, keywords)
    monkeypatch.setattr(ctypes, "WinDLL", lambda name, **how: loads.append((name, how)) or Library(loads.result),
                        raising=False)                                       # not here on this host
    monkeypatch.setattr(ctypes, "get_last_error", lambda: 5, raising=False)  # «access is denied»
    monkeypatch.setattr(ctypes, "WinError", lambda number: OSError(13, f"said {number}"), raising=False)
    for cache in (winapi._library, winapi._found):                           # nothing found before
        cache.cache_clear()                                                  # nor kept after, below
    yield loads                                                              # the test runs
    for cache in (winapi._library, winapi._found):                           # the stand-ins are forgotten
        cache.cache_clear()                                                  # the next call asks again


@pytest.mark.parametrize("name, size", SIZES.items())
def test_a_structure_has_the_documented_size(name, size):
    # Catches: a field left out, or one of a width that differs between hosts: the system would write past the
    # structure, or a table's second row would be read from the middle of the first.
    assert ctypes.sizeof(getattr(winapi, name)) == size                      # as the system's own headers give it


def test_every_row_names_a_library_of_the_system_and_its_page():
    # Catches: a function declared from memory, with no page to check it against, or one of a library that is not the
    # system's own, but for the console's, which its package brings.
    assert winapi.PAGES.startswith("https://learn.microsoft.com/")           # the primary source
    known = {"kernel32", "advapi32", "iphlpapi", "shell32", "ole32", "shlwapi", "gdi32", winapi.CONPTY}  # no other
    for name, row in winapi.DECLARED.items():                                # each function
        assert row.library in known and (row.library == winapi.CONPTY) is ("PseudoConsole" in name), name  # its own
        assert row.page.replace("/", "-").rpartition("-")[2] == name.lower(), name  # its own page, not a neighbour's
        assert row.says in (winapi.ZERO, winapi.INVALID, winapi.ANSWER), name  # one of the three


def test_every_row_is_called_by_a_half():
    # Catches: a function of the system that is declared and used by nothing: one more to check, for no reason.
    halves = "".join(path.read_text("utf-8") for path in Path(winapi.__file__).parent.glob("*.py"))  # all their code
    assert [name for name in winapi.DECLARED if not re.search(rf"\bwinapi\.{name}\b", halves)] == []  # none


def test_without_the_libraries_a_call_refuses_by_name(monkeypatch):
    # Catches: a half that crashes (`module 'ctypes' has no attribute 'WinDLL'`) where the libraries are missing.
    monkeypatch.delattr(ctypes, "WinDLL", raising=False)                     # as on every other host
    with pytest.raises(Refused, match="^not available on this system: the system's library kernel32$"):
        winapi.OpenProcess(1, 0, 4242)                                       # any function of the table


def test_a_name_that_is_not_declared_is_no_function():
    # Catches: a call made with no declared types (an address would be cut to 32 bits).
    with pytest.raises(AttributeError, match="CreateRemoteThread"):          # not in the table
        winapi.CreateRemoteThread                                            # noqa: B018 the read is the check


def test_a_function_is_loaded_from_the_systems_folder_with_its_types(loaded):
    # Catches: a library taken from the program's own folder (a file put beside it would run in the backend), or a
    # function called with guessed types.
    assert winapi.OpenProcess(1, 0, 4242) == 1                               # its result, as given
    assert loaded == [("kernel32", {"use_last_error": True, "winmode": 0x800})]  # the system's folder alone
    row, function = winapi.DECLARED["OpenProcess"], winapi.OpenProcess       # what the table says; what was made
    assert (function.restype, function.argtypes) == (row.result, row.takes)  # its types
    assert winapi.OpenProcess is function and len(loaded) == 1               # found once


def test_the_consoles_library_is_the_one_its_package_brings(loaded, monkeypatch, tmp_path):
    # Catches: the system's own older console used in its place without a word, a library found by its name alone, or a
    # package whose code is run to find a file in it.
    place = tmp_path / "winpty"                                              # as it is installed
    place.mkdir(), (place / "__init__.py").write_text("raise AssertionError('it was run')")  # never imported
    monkeypatch.syspath_prepend(str(tmp_path))                               # found from here
    winapi.ClosePseudoConsole(1)                                             # any of its three
    (path, how), = loaded                                                    # one library
    assert path == str(place / "conpty.dll")                                 # by its whole path
    assert how == {"use_last_error": True, "winmode": 0x900}                 # with what is beside it, and the system's
    monkeypatch.setattr(winapi.importlib.util, "find_spec", lambda name: None)  # not installed
    winapi._library.cache_clear(), winapi._found.cache_clear()               # asked anew
    with pytest.raises(Refused, match="^not available on this system: the system's library winpty/conpty.dll$"):
        winapi.ClosePseudoConsole(1)                                         # refused by name


@pytest.mark.parametrize("name, result, raised", [
    ("CloseHandle", 0, True), ("OpenProcess", None, True), ("CreateFileW", 2 ** 64 - 1, True),
    ("CreateFileW", None, False), ("WaitForSingleObject", 0, False), ("GetExtendedTcpTable", 0, False)])
def test_a_result_that_means_failed_raises_the_systems_error(loaded, name, result, raised):
    # Catches: a failure read as an answer (no handle, then a call made on it), or an answer of 0 taken for a failure
    # (a wait that ended, a table that was read).
    loaded.result = result                                                   # what the system gives back
    if raised:                                                               # this one failed
        with pytest.raises(OSError, match="said 5"):                         # the last error, read at once
            getattr(winapi, name)()                                          # called
    else:                                                                    # this one answered
        assert getattr(winapi, name)() == result                             # handed on


def test_a_text_ends_at_its_first_zero_and_an_error_gives_its_number():
    # Catches: a program's name followed by what a longer name left in the same array, or an error of Python's own (no
    # number) that breaks the caller that asks for one.
    units = (ctypes.c_uint16 * 16)(*"claude.exe".encode("utf-16-le")[::2], 0, *b"rest")  # left by a longer name
    assert winapi.text(units) == "claude.exe"                                # up to the zero
    error = OSError(13, "no")                                                # as this host makes it
    assert winapi.code(error) == 0                                           # it carries none
    error.winerror = 5                                                       # as that host makes it
    assert winapi.code(error) == 5                                           # the system's number
