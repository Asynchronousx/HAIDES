"""The second host's reader of who owns a connection's client end: the kernel's own list of TCP connections, read whole at
each call by the C library's `sysctlbyname("net.inet.tcp.pcblist64")`, with no process started and no privilege asked;
and the system's `lsof` (`macos/peer_lsof`) for a connection that this list names no account for.

The list is a head (`struct xinpgen`), one row a connection (`struct xtcpcb64`), and a tail as long as the head, each
beginning with its own length. The system's public headers declare them, packed by four, alike in the kernels published
for its last four versions; what is read of a row is where each field lies in them. A connection is found as the first
host's reader finds it: by ALL FOUR values, the client's end as the row's local one. Its account is the socket's
(`so_uid`, the effective one of the process that made it); a row with no socket left (a closing connection) is skipped.

An account that the list names, this one or another, is the answer: `lsof` is not asked and never overrules it. No
account named is no answer, whatever the list looks like. The guard asks about a connection that it holds open and whose
two ends are on this machine: its client's end is there, and a list without it does not show everything. The published
kernels give the list to every account, whole; on macOS 27 the packaged app gets one without the client's end, which
another process holds (seen on 27.0.1, where a Python started from a shell still got it). So `lsof` is asked
for a list that the system does not give, that ends too early, that holds no row or one of another form (a later system
may write it otherwise), and for one that was read and does not show the connection. The count in the head tells
nothing more: it counts closing connections too, which have no row.

Where neither way names an account there is none, so the page's guard (`api.access.same_account`) serves nobody rather
than somebody it could not name. `error` then says what each of the two had to say; it is None where both were read
without a fault and neither shows the connection.
"""
from __future__ import annotations

import asyncio                                                               # the read, off the event loop
import ctypes                                                                # the one call of the C library
import errno                                                                 # «it grew», «no such call»
import functools                                                             # the other way, made once a reader
import ipaddress                                                             # addresses, compared as values
import os                                                                    # the system's words for a number
import struct                                                                # a row's fields

from ade.adapters.macos import peer_lsof                                     # the other way, where this names nobody
from ade.adapters.peer import Owner, PeerReader, address_value               # the first host's reader; the answer; its rule

LIST = "net.inet.tcp.pcblist64"                                              # the list's name, in the log's line too
_HEAD_BYTES, _SOCKET_BYTES = 24, 108                                         # `struct xinpgen`; `struct xsocket64`
_PORTS, _FAMILY, _FOREIGN, _LOCAL, _SOCKET, _UID = 20, 96, 100, 116, 148, 252  # where each lies in a row
_IPV4 = 0x1                                                                  # the family's bit: the last word is the address
_TRIES, _ROOM = 3, 64 * 1024                                                 # it may grow while it is asked: about 120 rows


class MacPeerReader(PeerReader):
    """`PeerReader` over the kernel's list of connections, and over `lsof` where that list names no account; `own` is
    the first host's (the effective uid)."""

    @functools.cached_property
    def _lsof(self) -> peer_lsof.Lsof:
        """The other way, one for this reader's life: it lets one `lsof` run at a time, whoever asks."""
        return peer_lsof.Lsof()                                              # made at the first question it gets

    async def owner(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """The owner of the client's end of the connection from `client_host:client_port` to
        `server_host:server_port`: the account that the kernel's list names, read off the loop (each read copies it),
        else the one that `lsof` names; with none from either, `error` holds the words of both, unless neither had a
        fault."""
        try:
            wanted = (address_value(client_host), client_port, address_value(server_host), server_port)  # as values
        except ValueError:                                                   # not an IP address: nobody lists it
            return Owner()                                                   # unlisted
        listed = await asyncio.to_thread(_read, wanted)                      # the kernel's list
        if listed.uid is not None:                                           # it names an account, this one or another
            return listed                                                    # and that is the answer
        asked = await self._lsof.owner(client_host, client_port, server_host, server_port)  # bounded, one at a time
        if asked.uid is not None or not (listed.error or asked.error):       # an account; or read twice and not there
            return asked                                                     # the answer
        why = (listed.error or f"{LIST}: not in it", asked.error or f"{peer_lsof.EXECUTABLE}: names nobody")
        return Owner(error="; ".join(why))                                   # nobody, and what each way had to say


def _read(wanted: tuple) -> Owner:
    """The list read once and searched for exactly these four values."""
    try:
        return Owner(uid=owner_in(connections(), wanted))                    # its account, or none
    except (OSError, ValueError) as error:                                   # refused by the system; not to be believed
        return Owner(error=f"{LIST}: {getattr(error, 'strerror', None) or error}")  # said in the log


def connections() -> bytes:
    """The kernel's list, whole; `OSError` with the system's reason when it does not give it."""
    ask = getattr(ctypes.CDLL(None, use_errno=True), "sysctlbyname", None)   # from the C library of this process
    if ask is None:                                                          # a system without the call
        raise OSError(errno.ENOSYS, os.strerror(errno.ENOSYS))               # said as any refusal of the system
    ask.argtypes = (ctypes.c_char_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p, ctypes.c_size_t)
    code = 0                                                                 # the system's number for a failure
    for _ in range(_TRIES):                                                  # bounded
        size = ctypes.c_size_t(0)                                            # filled by the call
        if ask(LIST.encode(), None, ctypes.byref(size), None, 0) == 0:       # how long it is now
            rows = ctypes.create_string_buffer(size.value + _ROOM)           # with room for those that open meanwhile
            size.value = len(rows)                                           # what may be written
            if ask(LIST.encode(), rows, ctypes.byref(size), None, 0) == 0:   # the list itself
                return ctypes.string_at(rows, size.value)                    # what was written, no more
        code = ctypes.get_errno()                                            # why not
        if code != errno.ENOMEM:                                             # refused, or not there
            break                                                            # asking again would not change it
    raise OSError(code, os.strerror(code))                                   # the last reason


def owner_in(rows: bytes, wanted: tuple) -> int | None:
    """The uid on the row of `rows` whose local end is the client and foreign end the server (`wanted`: client address
    and port, server address and port), exactly; None when there is none. `ValueError` when the list ends before its
    tail, when a row is not of the known form (what such a row says is not believed), or when there is no row at all:
    the process that asks holds a connection, so its own is missing."""
    first = at = _length(rows, 0)                                            # past the head
    while (size := _length(rows, at)) > _HEAD_BYTES:                         # a row; the tail is as short as the head
        held = _number(rows, at + _SOCKET) if size >= _UID + 4 else None     # the length of its socket's record
        if held not in (_SOCKET_BYTES, 0):                                   # its own proof that the fields lie as known
            raise ValueError("a row of another form")                        # no field of it is read
        foreign_port, local_port = struct.unpack_from("!HH", rows, at + _PORTS)  # in network order
        if held and (local_port, foreign_port) == (wanted[1], wanted[3]):    # a live socket, the same two ports
            mapped = rows[at + _FAMILY] & _IPV4                              # an IPv4 address, whatever the socket's family
            if (_end(rows, at + _LOCAL, mapped), _end(rows, at + _FOREIGN, mapped)) == (wanted[0], wanted[2]):
                return _number(rows, at + _UID)                              # all four equal: the account of that end
        at += size                                                           # the next row
    if at == first:                                                          # the tail right after the head
        raise ValueError("no row in it")                                     # withheld as a whole
    return None                                                              # not listed


def _number(rows: bytes, at: int) -> int:
    """The 32-bit number at `at`, in the host's byte order."""
    return struct.unpack_from("=I", rows, at)[0]                             # one word


def _length(rows: bytes, at: int) -> int:
    """The length that the head, a row or the tail at `at` gives for itself; `ValueError` when it is not all there."""
    size = _number(rows, at) if at + 4 <= len(rows) else 0                   # its first word; 0: nothing is there
    if size < _HEAD_BYTES or at + size > len(rows):                          # it would never advance, or it is cut
        raise ValueError("the list ends before its tail")                    # not whole
    return size                                                              # how far the next one is


def _end(rows: bytes, at: int, ipv4: int) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    """The address of one end, sixteen bytes at `at`: the last four alone for IPv4, else IPv6 (a mapped one as IPv4)."""
    raw = rows[at + 12:at + 16] if ipv4 else rows[at:at + 16]                # in network order, both
    return address_value(str(ipaddress.ip_address(raw)))                     # one form, as the wanted ends
