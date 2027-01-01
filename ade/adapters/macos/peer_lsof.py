"""The second host's other way to know who owns a connection's client end: the system's `lsof`, asked who is connected
to the app, bounded in time, in bytes (`adapters/_process`) and in number: one runs at a time. `macos/peer` asks it
about each connection for which the kernel's list names no account.

`lsof -nP -b -w -F pun -p ^<pid> -i TCP@<server>:<port>` lists every process but this one that holds a socket with the
app's address and port at either end: `p<pid>`, `u<uid>`, then `f<fd>` and `n<local>-><remote>` for each such socket. As
on the first host, a connection is found by ALL FOUR values, exactly: the line whose local end is the client and whose
remote end is the server. The same two ends reversed and a listening socket (no `->`) are never taken.

One run answers everybody who asked BEFORE IT BEGAN; who asks while it is under way waits for the next one, with all who
come meanwhile. So another account that opens connections without end keeps one `lsof` busy, never two, and the person's
own window waits for two runs at most: the rest of one, then its own. This process holds the server's end of every
connection, another account's too: it is left out (`-p ^`), so what a run prints grows with the person's own programs
alone, and nobody else can drive it over the byte bound. `-b` spares it a `stat` of every mounted volume, where one that
does not answer would use up the time.

Run by an account that is not the system's, `lsof` lists only that account's own processes: a client of another
account is shown by no line, so it has no owner and the page's guard (`api.access.same_account`) refuses it. A fault
(`lsof` missing, its bound passed, an answer other than «found» or «none found», an answer of 1 that carries a
message on stderr, or more output than the byte bound) is an owner with no account and the reason, said in the log.
The program is named by its full path: a person's `PATH` never chooses it.
"""
from __future__ import annotations

import asyncio                                                               # one run at a time
import ipaddress                                                             # the addresses' two kinds
import os                                                                    # this process, left out of the list

from ade.adapters import _process                                            # one bounded run, always reaped
from ade.adapters.peer import Owner, address_value                           # the answer; an address as a value

EXECUTABLE = "/usr/sbin/lsof"                                                # the system's own, never the PATH's
TIMEOUT_S, MAX_BYTES = 2.0, 64 * 1024                                        # about 1,400 connections of one account
FOUND, NONE_FOUND = 0, 1                                                     # `lsof`'s two answers that are not faults
_Address = ipaddress.IPv4Address | ipaddress.IPv6Address                     # either family


def argv(server_host: str, server_port: int) -> list[str]:
    """`lsof`'s line for who else is connected to `server_host:server_port`: no name looked up, no volume's `stat`,
    no warning, fields only."""
    host = f"[{server_host}]" if ":" in server_host else server_host         # an IPv6 address in brackets
    return [EXECUTABLE, "-nP", "-b", "-w", "-F", "pun", "-p", f"^{os.getpid()}", "-i", f"TCP@{host}:{server_port}"]


class Lsof:
    """`lsof` for one reader's life: whoever asks, one run at a time answers all who asked before it began."""

    def __init__(self) -> None:
        """Nobody has asked yet."""
        self._turn, self._begun = asyncio.Lock(), 0                          # one run at a time; how many have begun
        self._last: tuple[list[str], str, str | None] | None = None          # its line, what it printed, its fault

    async def owner(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """The owner of the client's end of the connection from `client_host:client_port` to
        `server_host:server_port`, as `lsof` lists it; no account when no line shows it, and the fault, if any."""
        try:
            wanted = (address_value(client_host), client_port, address_value(server_host), server_port)  # as values
        except ValueError:                                                   # not an IP address: no line names it
            return Owner()                                                   # unlisted, and nothing run
        text, fault = await self._after_now(argv(server_host, server_port))  # shared with all who wait
        uid = owner_in(text, wanted)                                         # the line of exactly these four values
        return Owner(error=fault) if uid is None else Owner(uid=uid)         # nobody, and why; or its account

    async def _after_now(self, line: list[str]) -> tuple[str, str | None]:
        """What a run of `line` printed, and its fault: of a run that began after this call, never of an older one,
        which may show a client that has gone since and whose port is another account's by now."""
        before = self._begun                                                 # these runs know nothing of this question
        async with self._turn:                                               # the one under way ends first
            if self._begun == before or self._last is None or self._last[0] != line:  # none since that answers it
                self._begun, self._last = self._begun + 1, None              # it begins; cut off, it answers nobody
                self._last = (line, *await _run(line))                       # for all who wait by now
            return self._last[1:]                                            # its answer


async def _run(line: list[str]) -> tuple[str, str | None]:
    """One run of `lsof`: what it printed, and its fault. An output that may be cut short counts as none."""
    try:
        ran = await _process.run(line, None, None, TIMEOUT_S, MAX_BYTES)     # bounded
    except OSError as error:                                                 # missing, or not runnable
        return "", f"{EXECUTABLE}: {error.strerror or type(error).__name__}"  # said in the log
    if ran.code is None:                                                     # killed at the bound
        return "", f"{EXECUTABLE}: no answer within {TIMEOUT_S} s"           # said in the log
    if ran.cut:                                                              # more than the bound: its end is missing
        return "", f"{EXECUTABLE}: more than {MAX_BYTES} bytes"              # fail closed, said in the log
    text = ran.stdout.decode("ascii", errors="replace")                      # a line that shows the client counts
    if ran.code not in (FOUND, NONE_FOUND):                                  # a fault
        return text, f"{EXECUTABLE}: answered {ran.code}"                    # said in the log where no line shows it
    said = ran.stderr.decode("utf-8", errors="replace").strip()              # `lsof` exits 1 on faults as well
    if ran.code == NONE_FOUND and said:                                      # a fault, not «none found»
        return text, f"{EXECUTABLE}: answered 1: {said.splitlines()[0][:200]}"  # its first line
    return text, None                                                        # no fault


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
    return address_value(host.strip("[]")), int(port)                        # an IPv6 address without its brackets
