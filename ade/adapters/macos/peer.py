"""The second host's reader of who owns a connection's client end: the system's `lsof`, asked for the sockets of the
client's own address and port, bounded in time and in bytes (`adapters/_process`).

The second host has no TCP table in a file. `lsof -nP -w -F pun -i TCP@<client>:<port>` lists every process that
holds a socket with that address and port at either end: `p<pid>`, `u<uid>`, then `f<fd>` and `n<local>-><remote>`
for each such socket. As on the first host, a connection is found by ALL FOUR values, exactly: the line whose local
end is the client and whose remote end is the server. The server's accepted socket (the same two ends, reversed) and
a listening socket (no `->`) are never taken.

Run by an account that is not the system's, `lsof` lists only that account's own processes: a client of another
account is shown by no line, so it has no owner and the page's guard (`api.access.same_account`) refuses it. A fault
(`lsof` missing, its bound passed, an answer other than «found» or «none found», an answer of 1 that carries a
message on stderr, or more output than the byte bound) is an owner with no account and the reason, said in the log.
The program is named by its full path: a person's `PATH` never chooses it.
"""
from __future__ import annotations

import ipaddress                                                             # the addresses' two kinds

from ade.adapters import _process                                            # one bounded run, always reaped
from ade.adapters.peer import Owner, PeerReader, _address                    # the first host's reader; the answer

EXECUTABLE = "/usr/sbin/lsof"                                                # the system's own, never the PATH's
TIMEOUT_S, MAX_BYTES = 2.0, 64 * 1024                                        # one connection's few lines, at most
FOUND, NONE_FOUND = 0, 1                                                     # `lsof`'s two answers that are not faults
_Address = ipaddress.IPv4Address | ipaddress.IPv6Address                     # either family


def argv(client_host: str, client_port: int) -> list[str]:
    """`lsof`'s line for the sockets of `client_host:client_port`: no name looked up, no warning, fields only."""
    host = f"[{client_host}]" if ":" in client_host else client_host         # an IPv6 address in brackets
    return [EXECUTABLE, "-nP", "-w", "-F", "pun", "-i", f"TCP@{host}:{client_port}"]  # one argument each


class MacPeerReader(PeerReader):
    """`PeerReader` that asks `lsof` instead of reading a table: `own` is the first host's (the effective uid). The
    construction is the first host's; its tables are never read here."""

    async def owner(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """The owner of the client's end of the connection from `client_host:client_port` to
        `server_host:server_port`, as `lsof` lists it; no account when no line shows it."""
        try:
            wanted = (_address(client_host), client_port, _address(server_host), server_port)  # as values
        except ValueError:                                                   # not an IP address: no line names it
            return Owner()                                                   # unlisted
        try:
            ran = await _process.run(argv(client_host, client_port), None, None, TIMEOUT_S, MAX_BYTES)  # bounded
        except OSError as error:                                             # missing, or not runnable
            return Owner(error=f"{EXECUTABLE}: {error.strerror or type(error).__name__}")  # said in the log
        if ran.code is None:                                                 # killed at the bound
            return Owner(error=f"{EXECUTABLE}: no answer within {TIMEOUT_S} s")  # said in the log
        if ran.cut:                                                          # more than the bound: maybe cut short
            return Owner(error=f"{EXECUTABLE}: more than {MAX_BYTES} bytes")  # fail closed, said in the log
        uid = owner_in(ran.stdout.decode("ascii", errors="replace"), wanted)  # the line of exactly these four values
        if uid is not None:                                                  # found
            return Owner(uid=uid)                                            # its account
        if ran.code not in (FOUND, NONE_FOUND):                              # a fault, and nothing found
            return Owner(error=f"{EXECUTABLE}: answered {ran.code}")         # said in the log
        said = ran.stderr.decode("utf-8", errors="replace").strip()          # `lsof` exits 1 on faults as well
        if ran.code == NONE_FOUND and said:                                  # a fault, not «none found»
            return Owner(error=f"{EXECUTABLE}: answered 1: {said.splitlines()[0][:200]}")  # its first line
        return Owner()                                                       # no line shows this connection


def owner_in(text: str, wanted: tuple[_Address, int, _Address, int]) -> int | None:
    """The uid of the process whose socket's local end is the client and remote end the server, exactly, in `lsof`'s
    field output `text`; None when there is none. A process with no `u` line, or lines of another form, give none."""
    uid = None                                                               # the account of the process being read
    for line in text.splitlines():                                           # one field a line
        tag, value = line[:1], line[1:]                                      # its letter, then its value
        if tag == "p":                                                       # a new process
            uid = None                                                       # its account not read yet
        elif tag == "u":                                                     # its account
            uid = int(value) if value.isdigit() else None                    # a number, or none
        elif tag == "n" and uid is not None and _ends(value) == wanted:      # this process holds the client's end
            return uid                                                       # the account of the client's end
    return None                                                              # not listed


def _ends(name: str) -> tuple[_Address, int, _Address, int] | None:
    """`<local>-><remote>` (an IPv6 address in brackets) as four values; None for a listening socket or another form."""
    words = name.split()                                                     # an address, perhaps a state after it
    local, arrow, remote = words[0].partition("->") if words else ("", "", "")  # the two ends, when there are two
    if not arrow:                                                            # a listening socket, or nothing
        return None                                                          # never the client's end
    try:
        return (*_end(local), *_end(remote))                                 # both ends as values
    except ValueError:                                                       # a port that is not a number, say
        return None                                                          # another form


def _end(text: str) -> tuple[_Address, int]:
    """`<address>:<port>` as (address, port); `ValueError` for another form."""
    host, _, port = text.rpartition(":")                                     # the port after the last colon
    return _address(host.strip("[]")), int(port)                             # an IPv6 address without its brackets
