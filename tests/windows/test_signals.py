"""`windows.signals` on any host: what ends the backend, from the console and from another process, told on its loop.
The console and the events are made up (`standins.Bells`)."""
import asyncio                                                               # the loop it is told on
import os                                                                    # this process's own bell
import threading                                                             # who calls, and that nobody is left
import time                                                                  # how long a handler stays

import pytest                                                                # one case per event

from ade.adapters.windows import signals, winapi                             # under test
from tests.windows.standins import Bells                                     # a made-up machine

OWN = signals.BELL.format(pid=os.getpid())                                   # this process's bell


@pytest.fixture
def machine(monkeypatch):
    """The made-up machine; no handler of another test; every bell rung at the end, so that no thread is left."""
    monkeypatch.setattr(signals, "_KEPT", [])                                # this test's own
    monkeypatch.setattr(signals, "STAYS_S", 0.2)                             # not the four and a half seconds
    made = Bells().put(monkeypatch)                                          # to look at
    yield made
    for bell in made.bells.values():                                         # whoever still waits
        bell.set()                                                           # goes on
    for one in threading.enumerate():                                        # each thread of the half
        if one.name == "stop-bell":                                          # that one
            one.join(5)                                                      # leaves
            assert not one.is_alive()                                        # it did


def told(act) -> list:
    """What the callback was told, and on which thread, while `act()` ran in another thread of the same process."""
    seen = []                                                                # one entry a call

    async def run():
        signals.on_stop_signal(lambda: seen.append(threading.current_thread() is threading.main_thread()))
        await asyncio.to_thread(act)                                         # from elsewhere, as the system does
        await asyncio.sleep(0.05)                                            # its turn
    asyncio.run(run())                                                       # the backend's loop
    return seen                                                              # True: on the loop


@pytest.mark.parametrize("kind, stays", [(0, False), (1, False), (2, True), (5, True), (6, True)])
def test_every_event_of_the_console_is_told_on_the_loop(machine, kind, stays):
    # Catches: a backend that dies at Ctrl+C with its control file left behind, or whose clean end is cut because the
    # handler returned: the system ends the process then.
    took = []                                                                # how long the handler stayed

    def event():
        """The system calls the last handler that was added."""
        begun = time.monotonic()                                             # from here
        assert machine.heard[-1](kind) == 1                                  # heard: nobody else is asked
        took.append(time.monotonic() - begun)                                # to here
    assert told(event) == [True]                                             # once, on the loop
    assert (took[0] >= 0.2) is stays                                         # only where the end follows
    assert signals._KEPT == machine.heard                                    # it is there for the next one


def test_the_bell_of_this_process_is_rung_by_another_and_heard_once(machine):
    # Catches: a `--stop` that ends nothing, or a bell of another backend taken for this one's.
    assert told(lambda: signals.ring(os.getpid())) == [True]                 # rung, heard
    assert machine.asked == [("ring", OWN)] and "Global\\" in OWN            # one name, for every session
    assert signals.ring(4242) is False                                       # no such backend: nobody was told
    assert [what for what, _ in machine.handles.values()] == [machine.bells[OWN]]  # the backend's own handle alone


def test_a_bell_that_somebody_else_has_is_not_waited_for(machine):
    # Catches: a backend that another program can end, or one that does not start because a name is taken.
    machine.bells[OWN] = threading.Event()                                   # made before this process asked
    assert told(machine.bells[OWN].set) == [] and machine.handles == {}      # rung: nobody here heard; nothing kept
    machine.closed = True                                                    # made by another account
    assert told(lambda: machine.heard[-1](0)) == [True]                      # the console's events are heard still
    with pytest.raises(PermissionError):                                     # said by the caller in the system's words
        signals.ring(os.getpid())


def test_an_event_after_the_end_is_quiet(machine):
    # Catches: an error on the console while the process is already leaving.
    assert told(lambda: None) == []                                          # nothing happened, and the loop is closed
    assert machine.heard[-1](0) == 1                                         # a late one
    machine.bells[OWN].set()                                                 # and a late ring
    assert winapi.INFINITE == 0xFFFFFFFF                                     # its thread waited without end
