"""Who owns a real connection, asked in both ways on the system itself: the kernel's list and `lsof` must name this
account for a connection this process made, and nobody for one that is not there. With no window on the screen; run on a
machine of that host, by its name (`pytest tests/macos/real_peer.py`)."""
import asyncio                                                               # both ways are asked on a loop
import os                                                                    # this account
import socket                                                                # a real connection
import time                                                                  # how long each takes

from ade.adapters.macos import peer, peer_lsof                               # both under test
from ade.adapters.peer import Owner                                          # nobody


def test_both_ways_name_the_same_account():
    # Catches: a field of the system's list read one place aside, a line of `lsof` asked in a form it does not take, or
    # two ways that do not agree: the second would then refuse or serve what the first does not.
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):  # both kinds of address
        with socket.socket(family) as server:                                # a port on this machine alone
            server.bind((host, 0)), server.listen()                          # any free one
            with socket.create_connection((host, server.getsockname()[1])) as client:  # a client of this account
                ends = (*client.getsockname()[:2], *server.getsockname()[:2])  # the four values
                for name, way in (("the list", peer.MacPeerReader().owner), ("lsof", peer_lsof.owner)):  # each alone
                    begun = time.monotonic()                                 # from here
                    owner = asyncio.run(way(*ends))                          # asked
                    print(f"{host}, {name}: {owner} in {1000 * (time.monotonic() - begun):.1f} ms")  # part of the answer
                    assert owner == Owner(uid=os.geteuid())                  # this account
                    absent = asyncio.run(way(host, 1, *ends[2:]))            # a client nobody ever was
                    assert absent == Owner()                                 # listed by neither, and no fault


def test_the_other_way_serves_the_app_when_the_list_is_not_understood(monkeypatch):
    # Catches: an app that refuses its own page after an update of the system.
    monkeypatch.setattr(peer, "_SOCKET_BYTES", 112)                          # as if each row had another form
    with socket.socket() as server:                                          # a port on this machine alone
        server.bind(("127.0.0.1", 0)), server.listen()                       # any free one
        with socket.create_connection(server.getsockname()) as client:       # a client of this account
            owner = asyncio.run(peer.MacPeerReader().owner(*client.getsockname(), *server.getsockname()))  # asked once
    print("with rows of another form:", owner)                               # part of the answer
    assert owner == Owner(uid=os.geteuid())                                  # served all the same
