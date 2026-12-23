"""Contract of `adapters/macos/backend_end`'s pure parts: the kernel's copy of a command line (`KERN_PROCARGS2`) read
from WRITTEN buffers, and a framework build's interpreter named for the first host's rule. Both run on either host.
The live end (the kqueue, the real `sysctl`, the one SIGTERM) is `tests/contract/test_backend_end.py`'s, through the
host's own class."""
import struct                                                                # the buffers' count

import pytest                                                                # the cases

from ade.adapters.backend_end import is_backend                              # the first host's rule
from ade.adapters.macos.backend_end import interpreter_named, parsed         # under test

FRAMEWORK = "/opt/homebrew/Cellar/python@3.14/3.14.10/Frameworks/Python.framework/Versions/3.14/Resources/" \
            "Python.app/Contents/MacOS/Python"                               # as Homebrew's runs, seen on macOS 26


def buffer(path: bytes, argv: list[bytes], env: list[bytes], padding: int = 3) -> bytes:
    """A `KERN_PROCARGS2` buffer: the count, the program's path, NUL padding, each argument and each variable."""
    return struct.pack("i", len(argv)) + path + b"\0" * padding + b"".join(a + b"\0" for a in argv + env)


def test_the_arguments_are_exactly_the_counted_ones():
    # Catches: the program's path taken for the first argument, the padding read as empty arguments, or the
    # environment read as more arguments (a `--no-window` there would pass the rule).
    raw = buffer(b"/x/python3", [b"/x/python3", b"-m", b"ade"], [b"HAIDES=--no-window", b"PATH=/usr/bin"])
    assert parsed(raw) == ["/x/python3", "-m", "ade"]                        # the three arguments, no more


def test_an_argument_may_hold_a_space_and_bytes_that_are_not_utf8():
    # Catches: arguments split on spaces (`ps -o args=` loses the boundaries), or a byte that is not UTF-8 failing.
    raw = buffer(b"/x/python3", [b"/x/my folder/python3", b"-c", b"\xff"], [])
    assert parsed(raw) == ["/x/my folder/python3", "-c", "\udcff"]           # as given, the byte kept


@pytest.mark.parametrize("raw", [b"", b"\x01\x00", buffer(b"/x/p", [b"/x/p", b"-m"], [])[:-6],
                                 struct.pack("i", 0) + b"/x/p\0\0"],
                         ids=["empty", "no-count", "cut", "no-argument"])
def test_a_buffer_of_another_form_is_no_command_line(raw):
    # Catches: a cut buffer read as a shorter command line (`python -m` would lose its program), or a crash.
    assert parsed(raw) == []                                                 # refused by the rule


def test_a_framework_interpreter_is_named_python_for_the_rule():
    # Catches: `haides --stop` refusing the real backend on macOS, where Homebrew's and python.org's Python run as
    # `…/Python.app/Contents/MacOS/Python` whatever name started them.
    assert is_backend([FRAMEWORK, "-m", "ade"]) is False                     # the first host's rule alone
    assert is_backend(interpreter_named([FRAMEWORK, "-m", "ade"])) is True   # `python -m ade`
    assert is_backend(interpreter_named([FRAMEWORK, "/x/.venv/bin/haides", "--no-window"])) is True  # the script


@pytest.mark.parametrize("argv", [["/x/Python", "-m", "ade"], ["/x/Python.app/Contents/MacOS/Other", "-m", "ade"],
                                  ["/x/Evil.app/Contents/MacOS/Python/x", "-m", "ade"], []])
def test_nothing_else_is_named_python(argv):
    # Catches: any program called `Python`, or any path holding the framework's folders, taken for the interpreter.
    assert interpreter_named(argv) == argv                                   # as it is
