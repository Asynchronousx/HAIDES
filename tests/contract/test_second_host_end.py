"""The second host's end of the backend on fed answers: what its kernel says of a process is written out here as that
system lays it out (the arguments counted, each ending with NUL; an exit said once by a watch; no watch on a process that
is gone or not reaped yet), each signal is recorded and none is sent. Its cases over real processes are the port's own:
`test_second_host.py` here, `test_backend_end.py` on that host."""
import asyncio                                                               # the end is async
import errno                                                                 # the kernel's refusals
import os                                                                    # `os.kill`, recorded
import signal                                                                # the one signal; a pidfd's, never asked
from types import SimpleNamespace                                            # the watch's library, made up

import pytest                                                                # the cases

from ade import __main__ as entry                                            # `haides --stop`
from ade.adapters import _process, host, hosted                              # never run here; the table
from ade.adapters.clock import Clock                                         # the bound: a short one
from ade.adapters.control_file import ControlInfo                            # a backend, made up
from ade.adapters.macos import backend_end as module                         # under test
from ade.adapters.macos.backend_end import MacBackendEnd
from ade.cli import ade as cli                                               # where `--stop` finds the backend
from tests.fakes.control_file import FakeControlFile                         # a control file in memory
from tests.macos import kernel                                               # how the arguments are laid out

PID = 4242                                                                   # the backend's number, made up
OWN = ["/x/.venv/bin/python3.14", "-m", "ade", "--no-window"]                # its line
FRAMEWORK = "/Library/Frameworks/Python.framework/Versions/3.14/Resources/Python.app/Contents/MacOS/Python"  # a program
TERM = ("signal", PID, signal.SIGTERM)                                       # the one signal, as recorded
GONE = ProcessLookupError(errno.ESRCH, "No such process")                    # no watch on it: gone, or not reaped yet
WHOLE = ["watch", "token", "look", "arguments", "look", TERM, "look", "closed"]  # an end from its first step to its last


class System:
    """What the end sees of the system. `argv`: the process's arguments, or the kernel's refusal to give them; `exits`:
    from which look on its exit is seen (None: when it gets the signal); `watch`: the refusal of the watch itself;
    `kill`: what `os.kill` raises. `did` is all of it, in order."""

    def __init__(self, monkeypatch, argv, exits=None, watch=None, kill=None):
        """All of it put in place of the system's."""
        self.did, self.argv, self.exits, self._watch, self._kill = [], argv, exits, watch, kill  # what is answered
        self.looks, self.over = 0, False                                     # looks so far; it has exited
        monkeypatch.setattr(module, "select", SimpleNamespace(               # the end's alone: on that host the event
            kqueue=lambda: self, kevent=lambda pid, *words: (pid, *words),   # loop has a watch of the same kind; this
            **kernel.NAMES))                                                 # very object, what is asked of it, its words
        monkeypatch.setattr(module, "_sysctl", self._sysctl)                 # the arguments
        monkeypatch.setattr(os, "kill", self._signal)                        # no signal leaves the test
        monkeypatch.setattr(signal, "pidfd_send_signal", self._never, raising=False)  # that system has none
        monkeypatch.setattr(_process, "run", self._never)                    # and no program is started

    def control(self, changes, most, timeout=None):
        """The watch registered, or asked whether the process has exited."""
        if changes:                                                          # registered
            self.did.append("watch")                                         # kept
            assert changes == [(PID, -5, 1 | 16, 0x80000000)] and most == 0  # its exit, once, and nothing read
            if self._watch is not None:                                      # refused
                raise self._watch                                            # as the kernel says it
            return []                                                        # nothing yet
        self.did.append("look")                                              # asked
        assert (most, timeout) == (1, 0)                                     # one event, never waited for
        self.looks += 1                                                      # one more
        self.over = self.over or (self.exits is not None and self.looks >= self.exits)  # by itself
        return ["exited"] if self.over else []                               # said, or not

    def close(self):
        """The watch let go."""
        self.did.append("closed")                                            # kept

    def _sysctl(self, names, size):
        """The arguments, laid out as that kernel does, or its refusal."""
        if names == [1, 8]:                                                  # how long they may be
            return kernel.sysctl(names, size)                                # one number
        assert names == [1, 49, PID] and size == kernel.ARGMAX               # this process's, whole
        self.did.append("arguments")                                         # kept
        if isinstance(self.argv, OSError):                                   # refused
            raise self.argv                                                  # as the kernel says it
        return kernel.laid_out([word.encode() for word in self.argv], (b"HAIDES=--no-window", b"PATH=/usr/bin"))

    def _signal(self, pid, sig):
        """A signal, kept."""
        self.did.append(("signal", pid, sig))                                # as asked
        if self._kill is not None:                                           # the system's answer
            raise self._kill                                                 # as it raises it
        self.over = self.exits is None                                       # it ends of it

    def _never(self, *_args):
        """What that system has no way for, or what the end has no need of."""
        raise AssertionError("a pidfd or a program was asked for")           # the test fails

    def end(self, proof=None, control=None, end_s=0.2) -> bool:
        """The second host's end of the made-up backend, run to its end; with no file named, there is none."""
        asked = proof or (lambda: self.did.append("token") or True)          # the token, answered
        return asyncio.run(MacBackendEnd(Clock(), end_s=end_s).end(PID, asked, control or FakeControlFile()))


@pytest.mark.parametrize("argv", [OWN, OWN[:3], [FRAMEWORK, *OWN[1:]], [FRAMEWORK, "/x/.venv/bin/haides"],
                                  ["/x/a folder/.venv/bin/python", "-m", "ade"]])
def test_the_backends_process_gets_one_term_after_the_token_and_the_look(argv, monkeypatch):
    # Catches: a backend refused because of the name its interpreter has there or of a space in its folder, a process
    # watched only after its proofs, a signal sent before them, a second signal, one of another kind, or a watch left open.
    system = System(monkeypatch, argv)                                       # it runs, and ends of the signal
    assert system.end() is True and system.did == WHOLE                      # in this order, and nothing else


@pytest.mark.parametrize("argv", [[FRAMEWORK, "-m", "ade", "state"], ["vim", "ade/launcher.py"], ["python"],
                                  ["/x/.venv/bin/haides", "-m", "ade"], ["/x/.venv/bin/python -m ade"],
                                  OSError(errno.EINVAL, "Invalid argument"), PermissionError(errno.EPERM, "Not permitted")],
                         ids=["client", "editor", "bare", "script", "one word", "not given", "another account's"])
def test_any_other_process_is_refused_and_nothing_is_sent(argv, monkeypatch):
    # Catches: a signal to an editor, a client or a program that got the number, to one whose one argument reads like the
    # backend's line, or to one whose arguments the system does not give: a signal sent on a guess.
    system = System(monkeypatch, argv)                                       # what the kernel says of the number
    with pytest.raises(ValueError, match=f"process {PID} is not haides's backend: nothing was sent"):  # as the first's
        system.end()
    assert system.did == ["watch", "token", "look", "arguments", "closed"]   # one look, no signal


@pytest.mark.parametrize("app", ["/Applications", "/x/a folder"])
def test_the_backend_of_the_packaged_window_is_refused_and_said_to_be_the_apps(app, monkeypatch):
    # Catches: the person told that the backend of the app in their Dock is no backend of it, or a signal that would leave
    # that window with nothing behind it.
    system = System(monkeypatch, [f"{app}/x.app/Contents/Resources/backend/ade", "--shell"])  # as the app starts it
    with pytest.raises(ValueError, match=f"in the app's window .process {PID}.; quit the app to end it: nothing was sent"):
        system.end()                                                         # by `haides --stop` of a run from source
    assert TERM not in system.did and system.did[-1] == "closed"             # no signal


@pytest.mark.parametrize("exits, did", [(1, ["watch", "token", "look", "closed"]),
                                        (2, ["watch", "token", "look", "arguments", "look", "closed"])],
                         ids=["before the look", "between the look and the signal"])
def test_a_backend_that_ends_by_itself_meanwhile_gets_no_signal(exits, did, monkeypatch):
    # Catches: a signal to a number that another process may have by then: the exit since the watch began is what tells.
    system = System(monkeypatch, OWN, exits=exits)                           # it ends while it is being looked at
    assert system.end() is True and system.did == did                        # ended all the same, and no signal


def test_a_process_that_cannot_be_watched_any_more_has_ended(monkeypatch):
    # Catches: a wait to the bound for a backend that is gone or that nobody has reaped yet, or its number signalled.
    system = System(monkeypatch, OWN, watch=GONE)                            # the kernel knows no such process
    assert system.end() is True and system.did == ["watch", "closed", "token"]  # nothing asked, nothing sent


def test_a_watch_the_system_refuses_is_said_in_its_words(monkeypatch):
    # Catches: a refusal of the system taken for an end, or a descriptor left open by it.
    system = System(monkeypatch, OWN, watch=PermissionError(errno.EACCES, "Permission denied"))  # not this one
    with pytest.raises(PermissionError, match="Permission denied"):          # as raised
        system.end()
    assert system.did == ["watch", "closed"]                                 # nothing asked, nothing sent


def test_the_exit_is_kept_once_the_watch_has_said_it(monkeypatch):
    # Catches: an exit forgotten while the control file is still there: a watch says it once, and the wait would then go
    # to its bound for a process that has ended.
    system = System(monkeypatch, OWN)                                        # it ends of the signal
    told = iter([["exited"]])                                                # the kernel says it once
    monkeypatch.setattr(System, "control", lambda self, changes, most, timeout=None:
                        next(told, []) if self.over and not changes else [])  # and never again
    control = FakeControlFile(pid=PID)                                       # a file naming it …
    control.write("http://127.0.0.1:4321", "made-up-token")                  # … there for some looks more
    read, times = control.read, []                                           # how often it was looked at
    monkeypatch.setattr(control, "read", lambda: times.append(1) or (read() if len(times) < 4 else None))  # then removed
    assert system.end(control=control, end_s=5) is True and len(times) == 4  # ended, as soon as the file is gone


def test_a_backend_still_there_after_the_bound_is_said(monkeypatch):
    # Catches: «ended» said of a backend that runs on.
    system = System(monkeypatch, OWN, exits=10 ** 6)                         # it ignores the signal
    assert system.end() is False and system.did.count(TERM) == 1             # still ending; asked once


def test_a_signal_the_system_refuses_is_said_in_its_words(monkeypatch):
    # Catches: a refusal of the system taken for an end.
    system = System(monkeypatch, OWN, kill=PermissionError(errno.EPERM, "Operation not permitted"))  # another account's
    with pytest.raises(PermissionError, match="Operation not permitted"):    # as the first host's end raises it
        system.end()
    assert system.did[-1] == "closed"                                        # nothing left open


@pytest.mark.parametrize("argv, code, out, err", [
    (OWN, 0, "haides's backend has ended; the sessions keep running.\n", ""),
    (["vim", "notes.txt"], 1, "", f"haides: process {PID} is not haides's backend: nothing was sent\n")],
    ids=["ended", "refused"])
def test_stop_on_the_second_host_says_how_it_went_in_one_line(argv, code, out, err, tmp_path, monkeypatch, capsys):
    # Catches: `haides --stop` ending in a traceback on the second host, saying nothing, or a refusal that ends with
    # code 0 (a script would take it for an end).
    monkeypatch.setenv("HOME", str(tmp_path))                                # never the person's folders
    monkeypatch.setattr(host, "host", lambda: host.MACOS)                    # this process on the second host
    found = ControlInfo(address="http://127.0.0.1:41234", token="made-up-token", pid=PID)  # a backend, made up
    monkeypatch.setattr(cli, "find_backend", lambda control: found)          # the real one asks its port
    monkeypatch.setattr(cli, "send", lambda *_args: {"ok": True})            # it answers its token
    System(monkeypatch, argv)                                                # the kernel's answers, the signals
    assert type(hosted.backend_end(Clock())) is MacBackendEnd                # the half that is asked
    assert entry.main(["--stop"]) == code                                    # its exit code
    said = capsys.readouterr()                                               # what the person sees
    assert (said.out, said.err) == (out, err) and list(tmp_path.iterdir()) == []  # one line; nothing made in the home
