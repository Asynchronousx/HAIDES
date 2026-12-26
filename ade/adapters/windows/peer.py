"""The third host's reader of who owns the client's end of a loopback connection.

The system's table names a process, not an account
(https://learn.microsoft.com/en-us/windows/win32/api/iphlpapi/nf-iphlpapi-getextendedtcptable), and a process's number
passes to another one when it ends: an account that is not this one could open a connection, hand its socket on, end,
and wait for its number to come to a process of ours. So the row's process is held, and it is the owner only if it
started BEFORE the connection was made, which the same row says
(https://learn.microsoft.com/en-us/windows/win32/api/tcpmib/ns-tcpmib-mib_tcprow_owner_module). Its account is then in
its token. Whatever cannot be read is no owner, and the page's guard serves no connection without one
(`api.access.same_account`).

A connection is found by all four values, as on the first host. Only IPv4 is read: the backend listens on `127.0.0.1`.
"""
from __future__ import annotations

import asyncio                                                               # the read, off the event loop
import ctypes                                                                # the table's room
import ipaddress                                                             # addresses, compared as values
from ctypes import byref                                                     # an answer's place

from ade.adapters.peer import Owner, PeerReader                              # the first host's reader; the answer
from ade.adapters.refusal import Refused                                     # a library that is not there
from ade.adapters.windows import process, winapi                             # the client's process; the table

IPV4 = 2                                                                     # `AF_INET`
FIRST_ROW = 8                                                                # after the count, where a row may begin
TABLE_TRIES, ROOM_MORE = 5, 4096                                             # it can grow between two calls


class WinPeerReader(PeerReader):
    """`PeerReader` over the system's table; `tables` is the first host's and is not read here."""

    def own(self) -> int:
        """This backend's own account, as `owner` gives one."""
        return process.own_account()                                         # the only account the page serves

    async def owner(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """The account that owns the client's end of the connection from `client_host:client_port` to
        `server_host:server_port`; no account when no row shows it, with the reason when something was not readable."""
        return await asyncio.to_thread(_owner, client_host, client_port, server_host, server_port)  # it asks the system


def _owner(client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
    """The answer of `WinPeerReader.owner`, on a thread of its own."""
    try:
        client, server = _packed(client_host), _packed(server_host)          # as a row holds them
    except ValueError:                                                       # not of that table: no row names it
        return Owner()                                                       # unlisted
    try:
        row = _row((client, client_port, server, server_port))               # the client's end alone
        return Owner() if row is None else _account(row.pid, row.created)    # its process's account
    except Refused as error:                                                 # a library that is not there
        return Owner(error=str(error))                                       # the sentence, for the log
    except OSError as error:                                                 # refused: protected, or a table not given
        return Owner(error=f"the connection's process: {error.strerror or type(error).__name__}")  # for the log


def _account(pid: int, made: int) -> Owner:
    """The account of the process `pid`, unless it started after the connection was `made`."""
    client = process.held(pid)                                               # its number stays its own from here
    if client is None:                                                       # it ended: the connection is closing
        return Owner()                                                       # nobody's
    with client:                                                             # given back at the end
        if client.started() > made:                                          # not there yet: the number passed on
            return Owner(error="the connection is older than its process")   # said in the log, never served
        return Owner(uid=client.account())                                   # from its token


def _row(wanted: tuple[bytes, int, bytes, int]) -> winapi.TcpRow | None:
    """The row whose local end is the client and whose remote end is the server, exactly; None when there is none. A
    connection that is over has no process (0) and is passed over."""
    for row in _table():                                                     # both ends of a loopback one are listed
        ends = (bytes(row.local_address), _port(row.local_port), bytes(row.remote_address), _port(row.remote_port))
        if row.pid != 0 and ends == wanted:                                  # all four, and a process
            return row                                                       # the client's end
    return None                                                              # not listed


def _table() -> list[winapi.TcpRow]:
    """Every IPv4 connection, each with its process and the moment it was made. Raises `OSError` when the system does
    not give it."""
    size = winapi.DWORD(0)                                                   # none yet: the first call says how much
    for _ in range(TABLE_TRIES):                                             # it may have grown since
        room = ctypes.create_string_buffer(size.value + ROOM_MORE)           # what was asked for, and some more
        size.value = len(room)                                               # what there is
        said = winapi.GetExtendedTcpTable(room, byref(size), False, IPV4, winapi.TCP_TABLE_OWNER_MODULE_CONNECTIONS, 0)
        if said == winapi.NO_ERROR:                                          # written
            count = winapi.DWORD.from_buffer(room).value                     # the first field
            return list((winapi.TcpRow * count).from_buffer(room, FIRST_ROW))  # the rows, one after the other
        if said != winapi.ERROR_INSUFFICIENT_BUFFER:                         # another failure
            raise OSError(said, f"the table of connections was not given ({said})")  # the system's number
    raise OSError(winapi.ERROR_INSUFFICIENT_BUFFER, "the table of connections kept growing")  # never without an end


def _packed(host: str) -> bytes:
    """The four bytes of the IPv4 address `host`, or of the one an IPv6 address maps; `ValueError` for any other."""
    value = ipaddress.ip_address(host)                                       # `ValueError`: no address
    return ipaddress.IPv4Address(getattr(value, "ipv4_mapped", None) or value.packed).packed  # and for a real IPv6


def _port(field: int) -> int:
    """A row's port: the low 16 bits, in network order (the high ones may hold anything)."""
    return (field & 0xFF) << 8 | field >> 8 & 0xFF                           # the two bytes exchanged
