"""`windows.winapi` against the real system: every declared function is there, a failure carries the system's number."""
import os                                                                    # this process

import pytest                                                                # one case per function

from ade.adapters.windows import winapi                                      # under test


@pytest.mark.parametrize("name", winapi.DECLARED)
def test_every_declared_function_is_in_its_library(name):
    # Catches: a name misspelt, or put in a library that does not hold it: the half that uses it would fail at its use.
    function = getattr(winapi, name)                                         # found now
    assert function.argtypes == winapi.DECLARED[name].takes                  # with its types


def test_a_failure_carries_the_systems_number():
    # Catches: a last error read too late (another call's), or a failure that raises nothing.
    with pytest.raises(OSError) as said:                                     # documented: 0 is refused as a parameter
        winapi.OpenProcess(winapi.QUERY_LIMITED, False, 0)                   # the idle process
    assert winapi.code(said.value) == winapi.ERROR_INVALID_PARAMETER         # the number the page gives


def test_this_process_is_opened_and_closed():
    # Catches: a handle cut to 32 bits, or a call whose types do not match.
    handle = winapi.OpenProcess(winapi.QUERY_LIMITED | winapi.SYNCHRONIZE, False, os.getpid())  # itself
    assert handle and winapi.WaitForSingleObject(handle, 0) == winapi.WAIT_TIMEOUT  # it runs
    assert winapi.CloseHandle(handle)                                        # given back
