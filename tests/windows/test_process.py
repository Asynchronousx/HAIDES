"""`windows.process` on any host, over made-up processes: what is asked, what an answer means, what is given back."""
import ctypes                                                                # a wait that fails

import pytest                                                                # one case per process

from ade.adapters.refusal import Refused                                     # on a host without the libraries
from ade.adapters.windows import process, winapi                             # under test
from tests.windows.standins import ME, OTHER, Made, System, failure, put, without_libraries  # a made-up machine


@pytest.fixture
def system(monkeypatch):
    """This process, one of this account that runs, one that ended, one of another account, one that is protected."""
    made = System().add(Made(20, started=5 << 32 | 7, program="C:\\è\\x.exe"), Made(21, code=259))  # this account's
    return made.add(Made(22, account=OTHER), Made(23, denied=True)).put(monkeypatch)  # others'


@pytest.mark.parametrize("pid, runs", [(20, True), (21, False), (22, False), (23, False), (99, False)])
def test_alive_is_a_process_of_this_account_that_has_not_ended(system, pid, runs):
    # Catches: another account's process taken for the backend whose number it got, an exit code of 259 read as «still
    # running», an error at a protected process, or a handle left open at each question.
    assert process.alive(pid) is runs                                        # asked
    assert system.handles == {}                                              # and nothing is still held


def test_alive_never_sends_a_signal(system, monkeypatch):
    # Catches: `os.kill(pid, 0)`, which is Ctrl+C there: the question would end the backend.
    monkeypatch.setattr("os.kill", lambda *_: pytest.fail("a signal was sent"))  # never
    assert process.alive(20) and not process.alive(99)                       # both answers
    assert {rights for what, _, rights in system.asked} == {process.ASK}     # and no right that could end it


def test_a_held_process_answers_about_itself(system):
    # Catches: a start time with its two halves exchanged, a path read as bytes, or an account that is not a number.
    with process.held(20) as one:                                            # held once, asked four times
        assert (one.runs(), one.started(), one.program()) == (True, 5 << 32 | 7, "C:\\è\\x.exe")  # as made
        assert one.account() == int.from_bytes(ME, "big") == process.own_account()  # this account's
    assert system.handles == {}                                              # its token given back too


def test_the_exit_code_is_the_programs_whatever_it_is(system):
    # Catches: an ended process that is waited for ever because it left with 259.
    with process.held(21) as one:                                            # ended with that very code
        assert one.ended_within(0) and one.exit_code() == 259                # it ended, and said so


def test_ending_needs_its_right_and_a_process_gone_meanwhile_is_no_error(system):
    # Catches: an end that is an error because the process ended first, one refused in silence, or a second closing.
    with process.held(20, process.ASK | winapi.TERMINATE) as one:            # the right is asked for
        one.end()                                                            # ended
        one.end()                                                            # gone already: what was wanted
        assert not one.runs() and one.exit_code() == process.END_CODE        # it is gone
        one.close()                                                          # given back early
    assert system.handles == {}                                              # once: the second closing asked nothing
    system.processes[24] = Made(24, stubborn=True)                           # one the system will not end
    with process.held(24, process.ASK | winapi.TERMINATE) as one:            # held all the same
        with pytest.raises(PermissionError):                                 # said to the caller
            one.end()                                                        # refused, and it runs


def test_what_the_system_refuses_is_raised_and_no_process_is_none(system):
    # Catches: «there is none» said of a process that is there and may not be opened (a caller would take its place).
    assert process.held(99) is None                                          # no such process
    with pytest.raises(PermissionError):                                     # there, and not ours to ask
        process.held(23)                                                     # protected


def test_a_wait_that_fails_is_an_error_never_an_answer(system, monkeypatch):
    # Catches: a failed wait read as «it runs» or «it ended».
    put(monkeypatch, WaitForSingleObject=lambda handle, ms: winapi.WAIT_FAILED)  # the system could not wait
    monkeypatch.setattr(ctypes, "get_last_error", lambda: 6, raising=False)  # why
    monkeypatch.setattr(ctypes, "WinError", failure, raising=False)          # as an error
    with process.held(20) as one, pytest.raises(OSError):                    # raised
        one.runs()                                                           # asked


def test_without_the_libraries_a_question_refuses_by_name(monkeypatch):
    # Catches: «the backend has ended» said on a host where nothing could be asked: `ValueError` is no `OSError`.
    without_libraries(monkeypatch)                                           # nothing stands in here
    with pytest.raises(Refused, match="kernel32"):                           # by name
        process.alive(20)                                                    # asked all the same
