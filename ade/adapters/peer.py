"""The one reader of the kernel's TCP tables: which account owns the client's end of a loopback connection.

The page's guard asks it once per connection, so that a client run by another account of the machine is refused
whatever it learned (a one-time code read from a browser's command line, say). A connection is found by ALL FOUR
values, exactly: the client's address and port (the server's `peername`) as the line's local end, the server's
address and port (its `sockname`) as the line's remote end. Ports alone are not enough: another account can connect
from `127.0.0.2` with the same two ports. So the server's accepted socket (the same ports, reversed) and a listening
line are never taken.

`/proc/self/net/tcp` and `/proc/self/net/tcp6` are read each apart (the reader's own network namespace, still shown
where `/proc` hides other processes): a missing `tcp6` (IPv6 switched off) is an empty table; a client written as an
IPv4-mapped IPv6 address is found in `tcp6`; a line whose inode is 0 (a closing socket, shown with uid 0) is skipped.
Each 32-bit word of an address is printed in the host's byte order, a port in plain hexadecimal. The read is off the
event loop. No network module is imported: addresses are compared as `ipaddress` values.
"""
from __future__ import annotations

import asyncio                                                               # the read, off the event loop
import ipaddress                                                             # addresses, compared as values
import os                                                                    # this process's own account
import sys                                                                   # the byte order the kernel prints in
from dataclasses import dataclass                                            # the answer
from pathlib import Path                                                     # the two tables

from ade.adapters.refusal import refused                                     # a host with no tables to read

TABLES = (Path("/proc/self/net/tcp"), Path("/proc/self/net/tcp6"))          # IPv4, then IPv6; this namespace's
_LOCAL, _REMOTE, _UID, _INODE = 1, 2, 7, 9                                   # the fields of a line, split on spaces
_Address = ipaddress.IPv4Address | ipaddress.IPv6Address                     # either family


@dataclass(frozen=True)
class Owner:
    """What the tables say about one connection's client end: `uid`, its owner's account; or `uid` None and `error`
    None, no line shows it; or `uid` None and `error` the reason the IPv4 table (or an IPv6 table that exists)
    could not be read."""
    uid: int | None = None                                                   # the account that owns the client's end
    error: str | None = None                                                 # why a table could not be read, for the log


class PeerReader:
    """Reads the TCP tables; writes nothing, starts nothing."""

    def __init__(self, tables: tuple[Path, Path] = TABLES):
        """`tables` are the IPv4 and the IPv6 table (the kernel's by default; a check gives files it wrote)."""
        self._tables = tables                                                # read at each call, never kept

    def own(self) -> int:
        """This backend's own account: the uid the kernel writes on the sockets it makes (the effective one)."""
        return os.geteuid()                                                  # the only account the page serves

    async def owner(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """The owner of the client's end of the connection from `client_host:client_port` to
        `server_host:server_port`, read off the loop (each read walks the kernel's tables)."""
        return await asyncio.to_thread(self._read, client_host, client_port, server_host, server_port)

    def _read(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """The IPv4 table first, then the IPv6 table only when the IPv4 one shows no such line."""
        try:
            client, server = address_value(client_host), address_value(server_host)  # as values, a mapped one as IPv4
        except ValueError:                                                   # not an IP address: no line names it
            return Owner()                                                   # unlisted
        wanted = (client, client_port, server, server_port)                  # the four values, in a line's order
        for number, table in enumerate(self._tables):                        # tcp, then tcp6
            try:
                text = table.read_text(encoding="ascii", errors="replace")   # the kernel writes it whole on each read
            except FileNotFoundError:                                        # no such table (IPv6 off)
                if number == 0:                                              # the IPv4 table is always there
                    return Owner(error=f"{table}: no such file")             # unreadable: said in the log
                continue                                                     # an empty table
            except OSError as error:                                         # refused, or not a file
                return Owner(error=f"{table}: {error.strerror or type(error).__name__}")  # unreadable
            uid = _owner_in(text, wanted)                                    # the line of exactly these four values
            if uid is not None:                                              # found
                return Owner(uid=uid)                                        # its account
        return Owner()                                                       # no line shows this connection


class NoTables(PeerReader):
    """For a host whose connections' owners cannot be read yet: no owner and the refusal as its reason, so the page's
    guard serves nobody (`api.access.same_account`) and says why in the log."""

    def own(self) -> int:
        """No account's number."""
        return -1                                                            # nobody's: equal to no owner

    async def owner(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """No account, and the refusal as the reason."""
        return Owner(error=refused("the owner of a connection"))             # nothing read


def address_value(host: str) -> _Address:
    """`host` as an address value; an IPv4-mapped IPv6 address as the IPv4 address it maps. `ValueError` otherwise."""
    value = ipaddress.ip_address(host.split("%", 1)[0])                      # an IPv6 scope is not part of the value
    mapped = getattr(value, "ipv4_mapped", None)                             # `::ffff:127.0.0.1` → `127.0.0.1`
    return mapped if mapped is not None else value                           # one form for both tables


def _decoded(field: str) -> tuple[_Address, int]:
    """A table's `ADDRESS:PORT` as (address, port): each 32-bit word of the address in the host's byte order, the
    port plain hexadecimal; an IPv4-mapped address as IPv4. `ValueError` for anything else."""
    word_text, port_text = field.split(":")                                  # `0100007F:C3BD`
    if len(word_text) not in (8, 32):                                        # one word (IPv4) or four (IPv6)
        raise ValueError(f"not an address of a TCP table: {field!r}")        # a header, or a line of another form
    raw = b"".join(int(word_text[i:i + 8], 16).to_bytes(4, sys.byteorder)    # each word back to network order
                   for i in range(0, len(word_text), 8))                     # in its place
    value = ipaddress.ip_address(raw)                                        # 4 bytes: IPv4; 16 bytes: IPv6
    mapped = getattr(value, "ipv4_mapped", None)                             # a mapped client in tcp6
    return (mapped if mapped is not None else value), int(port_text, 16)     # one form for both tables


def _owner_in(text: str, wanted: tuple[_Address, int, _Address, int]) -> int | None:
    """The uid on the first line of `text` whose local end is the client and remote end the server, exactly, and
    whose inode is not 0 (a closing socket); None when there is none. Lines of another form are passed over."""
    for line in text.splitlines():                                           # the header line among them
        fields = line.split()                                                # `sl local remote st … uid timeout inode`
        if len(fields) <= _INODE:                                            # too short to be a socket's line
            continue                                                         # the next line
        try:
            local, remote = _decoded(fields[_LOCAL]), _decoded(fields[_REMOTE])  # both ends as values
            uid, inode = int(fields[_UID]), int(fields[_INODE])              # its owner; its socket
        except ValueError:                                                   # the header, or another form
            continue                                                         # the next line
        if inode != 0 and (*local, *remote) == wanted:                       # a live socket, all four values equal
            return uid                                                       # the account of the client's end
    return None                                                              # not listed
