"""`windows.peer` on any host, over a made-up table and made-up processes: which row is the client's end, and when its
process is its owner. Each row has a process of its own, so that an answer names the row it took."""
import asyncio                                                               # the reader is a coroutine
import ipaddress                                                             # an address's four bytes

import pytest                                                                # one case per look-alike

from ade.adapters.peer import Owner                                          # the answer
from ade.adapters.refusal import refused                                     # on a host without the libraries
from ade.adapters.windows import peer, winapi                                # under test
from tests.windows.standins import ME, OTHER, Made, System, put, without_libraries  # a made-up machine

CLIENT, SERVER = ("127.0.0.1", 50001), ("127.0.0.1", 41234)                  # the connection asked about
MADE = 1000                                                                  # when it was made, in the system's units


def number(account):
    """An account as the reader says it."""
    return int.from_bytes(account, "big")                                    # its identifier's bytes, one number


def row(local, remote, pid, created=MADE, high=0):
    """One row as the system writes it: ports in network order, the 16 bits above them left as they are found."""
    out = winapi.TcpRow(state=5, pid=pid, created=created)                   # 5: established
    addresses = [ipaddress.ip_address(end[0]).packed for end in (local, remote)]  # four bytes each
    ports = [int.from_bytes(end[1].to_bytes(2, "big"), "little") | high for end in (local, remote)]  # exchanged
    out.local_address[:], out.remote_address[:] = addresses                  # both ends
    out.local_port, out.remote_port = ports                                  # and theirs
    return out                                                               # to put in a table


class Table:
    """The system's table: too small a room is refused with the size it needs; it can grow between two calls."""

    def __init__(self, *rows, grows=0):
        """`grows` rows more are there at each call, `grows` times."""
        self.rows, self.grows, self.calls = list(rows), grows, 0             # what is there; how often it was asked

    def __call__(self, room, size, order, family, kind, reserved):
        """`GetExtendedTcpTable`."""
        assert (order, family, kind, reserved) == (False, 2, 7, 0)           # IPv4, with the process and the time
        self.calls += 1                                                      # counted
        if self.grows:                                                       # more connections meanwhile
            self.grows, self.rows = self.grows - 1, self.rows * 2            # twice as many
        need = 8 + len(self.rows) * 160                                      # the count, then the rows
        if size._obj.value < need:                                           # not enough room
            size._obj.value = need                                           # what it takes now
            return 122                                                       # said, never raised
        winapi.DWORD.from_buffer(room).value = len(self.rows)                # how many
        (winapi.TcpRow * len(self.rows)).from_buffer(room, 8)[:] = self.rows  # one after the other
        return 0                                                             # written


THE_CLIENT = row(CLIENT, SERVER, 20)                                         # the client's end: the one to find
LOOK_ALIKES = {"the server's end": row(SERVER, CLIENT, 21), "over, no process": row(CLIENT, SERVER, 0),
               "a twin from 127.0.0.2": row(("127.0.0.2", 50001), SERVER, 21),
               "another server address": row(CLIENT, ("127.0.0.3", 41234), 21),
               "another port": row(("127.0.0.1", 50002), SERVER, 21)}        # never to be taken


@pytest.fixture
def asked(monkeypatch):
    """Asks the reader over the rows given; the machine's processes are all older than the connection."""
    system = System().add(Made(20), Made(21, account=OTHER), Made(22, denied=True), Made(23, started=MADE + 1),
                          Made(24, started=MADE)).put(monkeypatch)           # this account's, and four others

    def ask(*rows, client=CLIENT, server=SERVER, grows=0):
        """One question."""
        put(monkeypatch, GetExtendedTcpTable=Table(*rows, grows=grows))      # what the system has
        answer = asyncio.run(peer.WinPeerReader().owner(*client, *server))   # as the page's guard asks
        assert system.handles == {}, "a process or a token is still held"    # after every answer
        return answer                                                        # an account, or none
    return ask                                                               # for the checks


def test_the_clients_row_is_found_among_its_look_alikes(asked):
    # Catches: ports alone compared (another account connects from 127.0.0.2 with the same two), the server's own end
    # taken (it is always ours), or a port read in this processor's order.
    assert asked(*LOOK_ALIKES.values(), THE_CLIENT) == Owner(uid=number(ME)) == Owner(uid=peer.WinPeerReader().own())


@pytest.mark.parametrize("name", sorted(LOOK_ALIKES))
def test_a_look_alike_alone_is_never_taken(asked, name):
    # Catches: the same wrong rows, each alone, named by the case.
    assert asked(LOOK_ALIKES[name]) == Owner()                               # no row shows the connection


def test_another_accounts_client_is_that_account(asked):
    # Catches: every client taken for this account.
    assert asked(row(CLIENT, SERVER, 21)) == Owner(uid=number(OTHER))        # the page's guard refuses it


def test_a_process_younger_than_its_connection_is_not_its_owner(asked):
    # Catches: an account that opened a connection, ended, and waited for its number to pass to a process of ours.
    late = asked(row(CLIENT, SERVER, 23))                                    # it started after the connection was made
    assert late.uid is None and "older" in late.error                        # nobody's, and said in the log
    assert asked(row(CLIENT, SERVER, 24)).uid == number(ME)                  # at the same moment: it made it


def test_a_process_that_is_gone_or_protected_is_no_owner(asked):
    # Catches: a connection served because its process could not be asked.
    assert asked(row(CLIENT, SERVER, 99)) == Owner()                         # its number is nobody's now
    protected = asked(row(CLIENT, SERVER, 22))                               # the system refuses to open it
    assert protected.uid is None and protected.error.startswith("the connection's process: ")  # said in the log


@pytest.mark.parametrize("client, found", [("::ffff:127.0.0.1", True), ("::1", False), ("localhost", False)])
def test_only_an_ipv4_client_is_looked_for(asked, client, found):
    # Catches: an error at an address of another family (the page would get no answer), or a mapped one not found.
    assert (asked(THE_CLIENT, client=(client, 50001)).uid is not None) is found  # its row, or none


def test_the_ports_other_bits_are_left_aside(asked):
    # Catches: a port compared with the bits above it, which the system does not set.
    assert asked(row(CLIENT, SERVER, 20, high=0x7FFF0000)).uid == number(ME)  # the low 16 alone


def test_a_table_that_grows_is_asked_again_and_not_for_ever(asked):
    # Catches: a busy machine whose clients are refused, or a read with no end.
    assert asked(*[LOOK_ALIKES["another port"]] * 40, THE_CLIENT, grows=2).uid == number(ME)  # twice as many, twice
    endless = asked(*[THE_CLIENT] * 40, grows=9)                             # more than it is asked for
    assert endless.uid is None and "kept growing" in endless.error           # given up, with its reason


def test_a_table_that_is_not_given_is_said(asked, monkeypatch):
    # Catches: «not listed» said when the system refused the table: the cause is lost from the log.
    System().put(monkeypatch)                                                # nothing else matters here
    put(monkeypatch, GetExtendedTcpTable=lambda *_: 50)                      # «not supported»
    said = peer._owner(*CLIENT, *SERVER)                                     # asked
    assert said.uid is None and "(50)" in said.error                         # its number


def test_without_the_libraries_no_connection_has_an_owner_and_that_is_said(monkeypatch):
    # Catches: a request that ends in an error, or is refused with no word of why, where nothing could be asked.
    without_libraries(monkeypatch)                                           # nothing stands in here
    said = asyncio.run(peer.WinPeerReader().owner(*CLIENT, *SERVER))         # asked all the same
    assert said == Owner(error=refused("the system's library iphlpapi"))     # by name, as the answer its caller reads
