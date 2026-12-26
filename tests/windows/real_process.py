"""`windows.process` on the real system, over children this file starts and the system's own processes."""
import ctypes                                                                # how many handles this process holds
import subprocess                                                            # the children
import sys                                                                   # their program

import pytest                                                                # a protected process

from ade.adapters.windows import process, winapi                             # under test

WAITS = [sys.executable, "-c", "import sys; sys.stdin.read(); sys.exit(3)"]  # a child that runs until its input ends


def handles():
    """How many handles this process holds now."""
    said = ctypes.c_uint32()                                                 # the answer's place
    system = ctypes.WinDLL("kernel32")                                       # asked directly
    assert system.GetProcessHandleCount(ctypes.c_void_p(-1), ctypes.byref(said))  # -1: this process
    return said.value                                                        # a number


@pytest.fixture
def child():
    """A child that runs until the test lets it end."""
    with subprocess.Popen(WAITS, stdin=subprocess.PIPE) as made:             # waited for at the end
        yield made                                                           # it runs
        made.stdin.close()                                                   # its input ends, and so does it


def test_a_child_is_alive_until_it_ends(child):
    # Catches: any answer that is not about this very process.
    assert process.alive(child.pid)                                          # it waits for its input
    with process.held(child.pid) as one:                                     # held past its end
        assert one.account() == process.own_account()                        # this account's
        assert one.started() > 13 * 10 ** 16                                 # later than the year 2012, in its units
        child.stdin.close()                                                  # it may end
        assert one.ended_within(20_000) and one.exit_code() == 3             # as the child leaves
        assert not process.alive(child.pid)                                  # though a handle holds its number


def test_an_exit_code_of_259_is_an_end():
    # Catches: a program that leaves with the number that stands for «still running» and is waited for ever.
    with subprocess.Popen([sys.executable, "-c", "import os; os._exit(259)"]) as made:  # that very code
        with process.held(made.pid) as one:                                  # held while it ends
            assert one.ended_within(20_000) and one.exit_code() == 259       # both are said


def test_a_held_process_is_ended_from_here(child):
    # Catches: an end that is not one, or one that fails because the process is gone.
    with process.held(child.pid, process.ASK | winapi.TERMINATE) as one:     # with the right to
        one.end()                                                            # at once
        assert one.ended_within(20_000) and one.exit_code() == process.END_CODE  # and it says by whom
        one.end()                                                            # a second time: no error


def test_its_program_is_named_by_its_full_path(child):
    # Catches: a path cut, or one of another form than Python's own.
    with process.held(child.pid) as one:                                     # the interpreter that runs this
        assert one.program().lower() == getattr(sys, "_base_executable", sys.executable).lower()  # not a launcher's


def test_the_systems_own_processes_are_not_this_accounts():
    # Catches: the number of a process of the system taken for a backend of this account.
    said = {pid: process.alive(pid) for pid in (0, 4)}                       # the two that are always there
    assert said == {0: False, 4: False}                                      # neither is ours, and neither is an error
    assert not process.alive(2 ** 31 - 4)                                    # nor is a number nobody has


def test_nothing_is_left_open(child):
    # Catches: a handle or a token kept at each question: the list is read every second and a half.
    process.alive(child.pid), process.own_account()                          # the libraries are loaded now
    before = handles()                                                       # counted
    for _ in range(50):                                                      # as a minute of use
        process.alive(child.pid)                                             # asked
        with process.held(child.pid) as one:                                 # held and asked
            one.account(), one.started(), one.program()                      # every answer
    assert handles() <= before + 2                                           # none was kept (Python may open its own)
