"""`windows.backend_start` and `windows.backend_end` on any host: a backend started apart that knows it, and one told to
end by its bell. The machine is made up (`standins.Bells`)."""
import asyncio                                                               # the end is waited for
import subprocess                                                            # what a start asks for
import threading                                                             # a backend that answers its bell

import pytest                                                                # one case per refusal

from ade.adapters.backend_start import FOLDER, PROGRAM                       # what is started, and where
from ade.adapters.clock import Clock                                         # the real one
from ade.adapters.windows import backend_end, backend_start, env, signals    # under test
from tests.fakes.control_file import FakeControlFile                         # its file, made up
from tests.windows.standins import Bells, Made                               # a made-up machine

PID = 4242                                                                   # the backend's number


@pytest.fixture
def machine(monkeypatch):
    """A machine where the backend runs and has a bell."""
    made = Bells().add(Made(PID)).put(monkeypatch)                           # to look at
    made.bells[signals.BELL.format(pid=PID)] = threading.Event()             # as `on_stop_signal` makes it
    return made


def ended(proof=lambda: True, control=None, pid=PID, end_s=5.0) -> bool:
    """One call of the half, run to its end."""
    ender = backend_end.WinBackendEnd(Clock(), end_s=end_s)                  # the first host's construction
    return asyncio.run(ender.end(pid, proof, control or FakeControlFile()))  # no file: nothing to wait for


def test_a_backend_is_rung_after_its_token_and_waited_for(machine):
    # Catches: a bell rung on the file's word alone, a process looked up by its number after the proof (another one may
    # have it by then), an answer before it has ended, or a handle kept.
    def proof() -> bool:
        """The token answered; the process is held by now, and nothing was rung."""
        assert machine.asked == [("open", PID, backend_end.process.ASK)]     # held first
        return True                                                          # it is the file's
    bell = machine.bells[signals.BELL.format(pid=PID)]                       # its own
    threading.Thread(target=lambda: (bell.wait(5), setattr(machine.processes[PID], "code", 0))).start()  # it answers
    assert ended(proof) is True and bell.is_set()                            # rung, then gone
    assert machine.handles == {} and [one[0] for one in machine.asked] == ["open", "ring"]  # nobody was ended by force


@pytest.mark.parametrize("proof, bell, words", [
    (False, True, "the backend did not answer its control file's token: nothing was sent"),
    (True, False, f"process {PID} is not haides's backend: nothing was sent")])
def test_without_both_proofs_nothing_is_sent(machine, proof, bell, words):
    # Catches: another program told to end because it has the number of a backend that crashed.
    if not bell:                                                             # a program that is no backend
        machine.bells.clear()                                                # has none
    with pytest.raises(ValueError, match=words):                             # the first host's words
        ended(lambda: proof)
    assert not any(one[0] == "ring" for one in machine.asked) and machine.handles == {}  # nothing sent, nothing kept


def test_the_backend_of_the_packaged_window_is_not_rung(machine, monkeypatch):
    # Catches: `haides --stop` of a run from source that takes the backend from under the window of the installed app,
    # which then says that it broke; or the app's own backend called somebody else's.
    machine.processes[PID].program = "C:\\Users\\made\\AppData\\Local\\Programs\\haides\\resources\\backend\\HAIDES.exe"
    with pytest.raises(ValueError, match=f"in the app's window .process {PID}.; quit the app to end it: nothing was sent"):
        ended()                                                              # its token answered, its bell there
    assert not machine.bells[signals.BELL.format(pid=PID)].is_set() and machine.handles == {}  # not rung, nothing kept
    monkeypatch.setattr(backend_end.process.Held, "program", lambda _held: (_ for _ in ()).throw(OSError(31, "gone")))
    machine.processes[PID].program, bell = "", machine.bells[signals.BELL.format(pid=PID)]  # no name to read any more
    threading.Thread(target=lambda: (bell.wait(5), setattr(machine.processes[PID], "code", 0))).start()  # it answers
    assert ended() is True                                                   # an end, no error of the system


def test_one_that_does_not_end_in_time_is_said_and_left(machine):
    # Catches: a `--stop` that waits for ever, one that says «ended» of a backend still there, or one that ends it by
    # force with its control file left behind.
    assert ended(end_s=0.2) is False and machine.processes[PID].code is None  # it goes on
    machine.processes[PID].code = 0                                          # it has ended, and yet
    stale = FakeControlFile(pid=PID)                                         # its file names it
    stale.write("http://127.0.0.1:4321", "made-up-token")                    # that nobody removes
    assert ended(control=stale, end_s=0.2) is False                          # the next start would follow it


def test_one_that_has_gone_is_an_end(machine):
    # Catches: a backend that ended by itself meanwhile reported as a refusal.
    machine.processes[PID].code = 0                                          # a handle may keep its number
    machine.bells.clear()                                                    # its bell went with it
    assert ended() is True                                                   # as wanted
    del machine.processes[PID]                                               # nobody has the number
    assert ended() is True                                                   # the same


@pytest.mark.parametrize("pid", [0, 1, -5, True, "4242", None])
def test_a_pid_that_is_not_one_process_is_refused_before_anything(machine, pid):
    # Catches: a number that is none looked up on the machine.
    with pytest.raises(ValueError, match="nothing was sent"):                # the first host's refusal
        ended(lambda: pytest.fail("the proof was asked"), pid=pid)           # before the proof
    assert machine.asked == []                                               # and before the system


def test_a_start_apart_has_no_window_and_knows_it(machine, monkeypatch):
    # Catches: a backend that ends with the console it was typed in, that opens one of its own, or that starts another
    # one instead of serving, without end.
    seen = {}                                                                # what the system is asked for
    monkeypatch.setattr(subprocess, "Popen", lambda line, **how: seen.update(how, line=line))  # nothing runs
    monkeypatch.setenv("SYSTEMROOT", "C:\\Windows")                          # as every process there has it
    assert backend_start.leads_its_session() is False                        # this one was typed
    backend_start.WinBackendStart(interpreter="C:\\made\\haides.exe", env={"Path": "C:\\x"}).start()  # by name
    assert seen["line"] == ["C:\\made\\haides.exe", *PROGRAM] and seen["cwd"] == str(FOLDER)  # the first host's line
    assert seen["creationflags"] == 0x08000200                               # `CREATE_NO_WINDOW`, a group of its own
    assert seen["env"] == {"PATH": "C:\\x", "SYSTEMROOT": "C:\\Windows", env.APART: "1"}  # whole, and marked
    assert {seen[name] for name in ("stdin", "stdout", "stderr")} == {subprocess.DEVNULL}  # nothing read or written
    backend_start.WinBackendStart().start()                                  # with this process's own environment
    assert seen["env"]["PATH"] and seen["env"][env.APART] == "1"             # the same
    monkeypatch.setenv(env.APART, "1")                                       # in the process that was started so
    assert backend_start.leads_its_session() is True                         # it serves where it is


def test_a_pane_of_a_backend_started_apart_is_not_one():
    # Catches: `haides --no-window` typed in a pane that serves there, and ends with the pane.
    given = env.WinEnv({"Path": "C:\\x", "Haides_Apart": "1"}).pty_environment()  # in any case of its letters
    assert env.APART not in given and given["PATH"] == "C:\\x"               # taken out, the rest kept
