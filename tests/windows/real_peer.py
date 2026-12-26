"""`windows.peer` on the real system: loopback connections this file opens, from this process and from a child."""
import asyncio                                                               # the reader is a coroutine
import contextlib                                                            # sockets closed whatever happens
import socket                                                                # both ends
import subprocess                                                            # a client of its own
import sys                                                                   # its interpreter

from ade.adapters.peer import Owner                                          # the answer
from ade.adapters.windows import peer, process                               # under test
from ade.api.access import same_account                                      # the page's rule over the answer

CONNECTS = ("import socket, sys; made = socket.create_connection(('127.0.0.1', int(sys.argv[1])));"
            "sys.stdin.read()")                                              # a client that connects as it starts


@contextlib.contextmanager
def listening():
    """A server's socket on a free port of the loopback."""
    with socket.create_server(("127.0.0.1", 0)) as server:                   # closed at the end
        yield server                                                         # to connect to


def owner(client, server):
    """What the reader says of the connection between these two ends."""
    return asyncio.run(peer.WinPeerReader().owner(*client, *server))         # one question


def test_a_connection_of_this_process_is_this_accounts():
    # Catches: a table read wrong here (a port's bytes, a row's width, the time's unit): nothing would be served.
    with listening() as server, socket.create_connection(server.getsockname()) as client:  # both ends are ours
        accepted, address = server.accept()                                  # as the backend sees it
        with accepted:                                                       # open while it is asked about
            said = owner(address, accepted.getsockname())                    # the client's end
            assert said.uid == peer.WinPeerReader().own() and same_account(said.uid, process.own_account())  # served
            assert owner((address[0], address[1] ^ 1), accepted.getsockname()) == Owner()  # no such client
        assert client                                                        # held until here


def test_a_client_that_connects_as_it_starts_is_older_than_its_connection():
    # Catches: a clock too coarse for the rule «the process started first»: a quick client would be refused.
    with listening() as server:                                              # what it connects to
        line = [sys.executable, "-c", CONNECTS, str(server.getsockname()[1])]  # it does nothing before
        with subprocess.Popen(line, stdin=subprocess.PIPE) as child:         # waited for at the end
            accepted, address = server.accept()                              # its connection
            with accepted:                                                   # open while it is asked about
                said = owner(address, accepted.getsockname())                # another process, the same account
                row = peer._row((b"\x7f\0\0\1", address[1], b"\x7f\0\0\1", server.getsockname()[1]))  # its row
                with process.held(child.pid) as held:                        # and its start
                    print(f"started {(row.created - held.started()) / 10_000:.1f} ms before it connected")  # how near
            child.stdin.close()                                              # it may end
    assert row.pid == child.pid and said == Owner(uid=process.own_account())  # its own row, and served
