"""`windows.peer` and `windows.process` against ANOTHER account of the machine: a client run by the system's own
account, through a task this file makes, starts and removes. It needs an administrator, so it runs only when it is
named, on a machine that is thrown away."""
import asyncio                                                               # the reader is a coroutine
import socket                                                                # the server the client connects to
import subprocess                                                            # the task
import sys                                                                   # the client's interpreter

from ade.adapters.windows import peer, process                               # under test
from ade.api.access import same_account                                      # the page's rule over the answer

TASK = "haides-check"                                                        # its name on that machine
CONNECTS = ("import socket, sys, time\nmade = socket.create_connection(('127.0.0.1', int(sys.argv[1])))\n"
            "time.sleep(20)\n")                                              # it stays while it is asked about


def task(*words):
    """One line of the system's task tool; its error when it fails."""
    ran = subprocess.run(["schtasks", *words], capture_output=True, text=True)  # nothing is asked of a person
    assert ran.returncode == 0, ran.stdout + ran.stderr                      # it says why


def test_a_client_of_another_account_is_not_served(tmp_path):
    # Catches: another account of the machine served by the page's guard, or a backend's number that passed to one of
    # its processes taken for the backend.
    script = tmp_path / "connects.py"                                        # the client
    script.write_text(CONNECTS, encoding="utf-8")                            # as above
    with socket.create_server(("127.0.0.1", 0)) as server:                   # what it connects to
        server.settimeout(40)                                                # a failure, not a hang
        line = f'"{sys.executable}" "{script}" {server.getsockname()[1]}'    # what the task runs
        task("/create", "/tn", TASK, "/tr", line, "/sc", "once", "/st", "00:00", "/ru", "SYSTEM", "/f")  # another one
        try:
            task("/run", "/tn", TASK)                                        # now
            accepted, address = server.accept()                              # its connection
            with accepted:                                                   # open while it is asked about
                said = asyncio.run(peer.WinPeerReader().owner(*address, *accepted.getsockname()))  # who is it
                pid = peer._row((b"\x7f\0\0\1", address[1], b"\x7f\0\0\1", server.getsockname()[1])).pid  # its process
                print("another account:", "an account" if said.uid else said.error)  # which of the two the system gives
                assert not same_account(said.uid, process.own_account())     # never served
                assert not process.alive(pid)                                # and no backend of ours, though it runs
        finally:
            task("/delete", "/tn", TASK, "/f")                               # nothing is left behind
