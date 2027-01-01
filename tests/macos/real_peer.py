"""Who owns a real connection, asked on the system itself, in both ways: the kernel's list, then `lsof`. The client is a
process of its own, as the app's window is: a system may give a process the rows of its own connections alone. What the
list held is printed in numbers, with the way that named the account and the time it took: no address, no port, no
account, so that the lines can be sent to somebody else. With no window on the screen; run on a machine of that host, by
its name (`pytest -s tests/macos/real_peer.py`)."""
import asyncio                                                               # both ways are asked on a loop
import contextlib                                                            # a connection, held for a while
import os                                                                    # this account
import socket                                                                # a real connection
import struct                                                                # the count in the list's head
import subprocess                                                            # the client, a process of its own
import sys                                                                   # this Python, for the client
import time                                                                  # how long each takes

import pytest                                                                # one case a kind of address

from ade.adapters.macos import peer, peer_lsof                               # both under test
from ade.adapters.peer import Owner, address_value                           # the answer; an address as a value

CLIENT = ("import socket, sys\n"
          "held = socket.create_connection((sys.argv[1], int(sys.argv[2])))\n"
          "print(*held.getsockname()[:2], flush=True)\n"
          "sys.stdin.read()\n")                                              # it holds its end until it is let go


@contextlib.contextmanager
def connected(family: int, host: str):
    """A port of this process and a client of it, another process of this account: the connection's four values, the
    client's end first. This process holds the server's end, as the app does."""
    with socket.socket(family) as server:                                    # a port on this machine alone
        server.bind((host, 0)), server.listen()                              # any free one
        client = subprocess.Popen([sys.executable, "-I", "-c", CLIENT, host, str(server.getsockname()[1])],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)  # on its own
        try:
            with server.accept()[0]:                                         # the server's end
                address, port = client.stdout.readline().split()             # the client's, as it sees it
                yield (address, int(port), *server.getsockname()[:2])        # the four values
        finally:
            client.communicate()                                             # its input ends, and so does it


def the_list(ends) -> str:
    """What the kernel's list holds for this process, in numbers, and whether the client's row is in it."""
    try:
        rows = peer.connections()                                            # as the app reads it
    except OSError as error:                                                 # a system that gives none
        return f"not given ({error.strerror})"                               # why
    at, number = peer._HEAD_BYTES, 0                                         # past the head
    while at + 4 <= len(rows) and (size := peer._number(rows, at)) > peer._HEAD_BYTES:  # as far as they go
        at, number = at + size, number + 1                                   # one more row
    try:
        wanted = (address_value(ends[0]), ends[1], address_value(ends[2]), ends[3])  # as values
        there = "there" if peer.owner_in(rows, wanted) is not None else "not there"  # the client's own
    except ValueError as error:                                              # not to be believed
        there = f"not there ({error})"                                       # why
    count = struct.unpack_from("=I", rows, 4)[0] if len(rows) >= 8 else "nothing"  # what its head says there are
    return f"{len(rows)} bytes, {number} rows, its head counts {count}; the client's row is {there}"


@pytest.mark.parametrize("family, host", [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")], ids=["4", "6"])
def test_a_client_in_another_process_is_known_in_both_ways(family, host):
    # Catches: an app that refuses its own window: a field of the list read one place aside, a line of `lsof` asked in a
    # form it does not take, or other processes' rows kept back by the system and taken for «nobody».
    with connected(family, host) as ends:                                    # a client of this account
        print("\nthe list:", the_list(ends))                                 # what the system gives this process
        reader = peer.MacPeerReader()                                        # one, as the app has it
        for name, way in (("the app's reader", reader.owner), ("lsof alone", peer_lsof.Lsof().owner)):
            begun = time.monotonic()                                         # from here
            owner = asyncio.run(way(*ends))                                  # asked
            took = f"{1000 * (time.monotonic() - begun):.0f} ms"             # part of the answer
            print(f"{name}: {'this account' if owner.uid == os.geteuid() else owner.error or 'nobody'}, in {took}")
            assert owner == Owner(uid=os.geteuid())                          # this account
        print("the app's reader had it from", "lsof" if "_lsof" in vars(reader) else "the list")  # made when asked
        absent = asyncio.run(peer.MacPeerReader().owner(host, 1, *ends[2:]))  # a client that nobody ever was
        print("a client that nobody is:", absent.error or "in neither, and no fault")  # as the log would say it
        assert absent.uid is None                                            # named by neither


def test_the_other_way_serves_the_app_when_the_list_is_not_understood(monkeypatch):
    # Catches: an app that refuses its own page after an update of the system.
    monkeypatch.setattr(peer, "_SOCKET_BYTES", 112)                          # as if each row had another form
    with connected(socket.AF_INET, "127.0.0.1") as ends:                     # a client of this account
        owner = asyncio.run(peer.MacPeerReader().owner(*ends))               # asked once
    print("\nwith rows of another form:", "this account" if owner.uid == os.geteuid() else owner.error or "nobody")
    assert owner == Owner(uid=os.geteuid())                                  # served all the same
