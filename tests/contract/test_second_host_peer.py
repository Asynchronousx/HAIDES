"""The second host's reader of who owns a connection (`adapters/macos/peer`), on WRITTEN lists: the head, the rows and the
tail as that system's public headers declare them, field by field (`struct xinpgen`, `xtcpcb64` with its `xinpcb64` and
`xsocket64`, packed by four), a DIFFERENT account on each row, so that each answer names the row it took. Then the one
call of the C library, stood in for: a list that grows while it is asked, and one the system does not give. Then `lsof`,
its run made up and its answer read by the real reader (`adapters/macos/peer_lsof`): asked for every list that names no
account, whatever it looks like, and never where one was named; its own checks are `tests/macos/test_peer_lsof.py`.
The real list is read by `test_peer`'s live case, on a machine of that host."""
import asyncio                                                               # the reader is a coroutine
import ctypes                                                                # the rows' declarations; the call's errno
import errno                                                                 # the system's reasons
import ipaddress                                                             # the ends' addresses
import types                                                                 # a C library, made up

import pytest                                                                # one case a look-alike

from ade.adapters import _process, host, hosted                              # a program's run; what a caller gets
from ade.adapters._process import Ran                                        # how a made-up one ended
from ade.adapters.macos import peer as module                                # under test
from ade.adapters.peer import Owner                                          # the answer
from ade.api.access import same_account                                      # the page's account rule

U8, U16, U32, U64, I16, I32 = (ctypes.c_uint8, ctypes.c_uint16, ctypes.c_uint32, ctypes.c_uint64, ctypes.c_int16,
                               ctypes.c_int32)                               # the headers' types
CLIENT, SERVER = ("127.0.0.1", 50001), ("127.0.0.1", 41234)                  # the connection asked about
CUT, OTHER = "the list ends before its tail", "a row of another form"        # two reasons not to believe a list
EMPTY, NOBODY = "no row in it", "/usr/sbin/lsof: names nobody"               # the third; what `lsof` says of nobody
IPV4, IPV6 = 1, 2                                                            # the family's bits
OURS, ANOTHERS = 2010, 2011                                                  # who is served here; who never is


class Lsof:
    """The system's `lsof`, made up: how its next runs end, and the line of each run."""

    def __init__(self):
        """It lists nobody."""
        self.ran, self.lines = Ran(1, b"", b"", False), []                   # its answer for that; for the assertions

    def lists(self, uid: int) -> None:
        """From now on it lists a process of `uid` that holds the client's end of the connection asked about."""
        ends = "->".join(f"{address}:{port}" for address, port in (CLIENT, SERVER))  # as it writes them
        self.ran = Ran(0, f"p4242\nu{uid}\nf7\nn{ends}\n".encode(), b"", False)  # one process, one socket

    async def __call__(self, line, *_bounds) -> Ran:
        """One run."""
        self.lines.append(line)                                              # what it was asked
        return self.ran                                                      # its answer


@pytest.fixture(autouse=True)
def lsof(monkeypatch) -> Lsof:
    """In the place of the real one in every test here: no program is started."""
    made = Lsof()                                                            # to look at
    monkeypatch.setattr(_process, "run", made)                               # where the one program is run
    return made


def packed(name: str, *fields: "tuple[str, object]"):
    """A C structure of these fields in this order, packed by four as the headers say."""
    return type(name, (ctypes.Structure,), {"_pack_": 4, "_layout_": "ms", "_fields_": list(fields)})


HEAD = packed("xinpgen", ("xig_len", U32), ("xig_count", U32), ("xig_gen", U64), ("xig_sogen", U64))
BUFFER = packed("xsockbuf", *((name, U32) for name in ("sb_cc", "sb_hiwat", "sb_mbcnt", "sb_mbmax")),
                ("sb_lowat", I32), ("sb_flags", I16), ("sb_timeo", I16))
SOCKET = packed("xsocket64", ("xso_len", U32), ("xso_so", U64), ("so_type", I16), ("so_options", I16), ("so_linger", I16),
                ("so_state", I16), ("so_pcb", U64), ("xso_protocol", I32), ("xso_family", I32), ("so_qlen", I16),
                ("so_incqlen", I16), ("so_qlimit", I16), ("so_timeo", I16), ("so_error", U16), ("so_pgid", I32),
                ("so_oobmark", U32), ("so_rcv", BUFFER), ("so_snd", BUFFER), ("so_uid", U32))
DEPENDS6 = packed("inp_depend6", ("inp6_hlim", U8), ("inp6_cksum", I32), ("inp6_ifindex", U16), ("inp6_hops", I16))
END = packed("xinpcb64", ("xi_len", U64), ("xi_inpp", U64), ("inp_fport", U8 * 2), ("inp_lport", U8 * 2),
             ("inp_list", U64 * 2), ("inp_ppcb", U64), ("inp_pcbinfo", U64), ("inp_portlist", U64 * 2), ("inp_phd", U64),
             ("inp_gencnt", U64), ("inp_flags", I32), ("inp_flow", U32), ("inp_vflag", U8), ("inp_ip_ttl", U8),
             ("inp_ip_p", U8), ("foreign", U32 * 4), ("local", U32 * 4), ("inp4_ip_tos", U8), ("inp_depend6", DEPENDS6),
             ("xi_socket", SOCKET), ("xi_alignment_hack", U64))
ROW = packed("xtcpcb64", ("xt_len", U32), ("xt_inpcb", END), ("t_segq", U64), ("t_dupacks", I32), ("t_timer", I32 * 4),
             ("t_state", I32), ("the_rest", U8 * 180), ("xt_alignment_hack", U64))  # its other fields are not read


def row(local, foreign, uid: int, family: int = IPV4, socket: bool = True, record: int = ctypes.sizeof(SOCKET)) -> bytes:
    """One connection as the kernel writes it: its two ends in network order, its family, its socket's account
    (`socket` False: none left), and the length its socket's record gives for itself."""
    one = ROW(xt_len=ctypes.sizeof(ROW))                                     # every other field 0
    pcb = one.xt_inpcb                                                       # the part with the two ends
    for (address, port), where, number in ((local, pcb.local, pcb.inp_lport), (foreign, pcb.foreign, pcb.inp_fport)):
        packed_address = ipaddress.ip_address(address).packed                # 4 or 16 bytes
        ctypes.memmove(where, packed_address.rjust(16, b"\0"), 16)           # IPv4: in the last word
        ctypes.memmove(number, port.to_bytes(2, "big"), 2)                   # network order
    pcb.inp_vflag = family                                                   # what the addresses are
    if socket:                                                               # not closed yet
        pcb.xi_socket.xso_len, pcb.xi_socket.so_uid = record, uid            # its own length; its account
    return bytes(one)                                                        # as copied out


def listed(*rows: bytes, count: "int | None" = None) -> bytes:
    """A whole list: the head, the rows, the tail; `count`: how many the head says there are, when not these."""
    ends = HEAD(xig_len=ctypes.sizeof(HEAD), xig_count=len(rows) if count is None else count)  # both are of one form
    return bytes(ends) + b"".join(rows) + bytes(ends)                        # nothing after the tail


THE_CLIENT = row(CLIENT, SERVER, 2001)                                       # the client's end: the one to find
LOOK_ALIKES = {                                                              # never to be taken
    "another server port": row(CLIENT, (SERVER[0], SERVER[1] + 1), 2010),     # the same client end, to another program
    "reversed": row(SERVER, CLIENT, 2002),                                   # the server's accepted end
    "listening": row(SERVER, ("0.0.0.0", 0), 2003),                          # its listening socket
    "twin from 127.0.0.2": row(("127.0.0.2", CLIENT[1]), SERVER, 2004),      # the same two ports, another address
    "another server address": row(CLIENT, ("127.0.0.3", SERVER[1]), 2006),   # the same, to another address
    "the port in the other order": row((CLIENT[0], int.from_bytes(CLIENT[1].to_bytes(2, "little"), "big")), SERVER, 2008),
    "closing": row(CLIENT, SERVER, 0, socket=False),                         # no socket left, so no account
}


def asked(monkeypatch, rows: bytes, client=CLIENT, server=SERVER) -> Owner:
    """What a caller gets on the second host over these rows, asked about the connection from `client` to `server`."""
    monkeypatch.setattr(module, "connections", lambda: rows)                 # no call of the C library
    return asyncio.run(hosted.peer(host.MACOS).owner(client[0], client[1], server[0], server[1]))  # one read


def test_the_clients_row_is_found_among_its_look_alikes(monkeypatch):
    # Catches: a reader that matches on ports only (the twin comes first), takes the server's reversed end (the
    # backend's own account), a listening row, a closing one, or a field one place aside.
    rows = listed(*LOOK_ALIKES.values(), THE_CLIENT)                         # every look-alike before it
    assert asked(monkeypatch, rows) == Owner(uid=2001)                       # the client's own row
    assert asked(monkeypatch, rows, ("127.0.0.2", CLIENT[1])) == Owner(uid=2004)  # two addresses, each on its own end


@pytest.mark.parametrize("name", sorted(LOOK_ALIKES))
def test_a_look_alike_alone_is_never_taken(monkeypatch, name):
    # Catches: the same wrong matches, each alone, named by the case.
    assert asked(monkeypatch, listed(LOOK_ALIKES[name])) == Owner()          # no row shows the connection


@pytest.mark.parametrize("family", [IPV4, IPV6])
def test_a_client_of_an_ipv6_socket_connected_to_an_ipv4_address_is_found(monkeypatch, family):
    # Catches: a client whose ends are written `::ffff:127.0.0.1` missed, whichever of the two families its row says.
    mapped = [(f"::ffff:{address}", port) for address, port in (CLIENT, SERVER)]  # both ends
    assert asked(monkeypatch, listed(row(*mapped, 2005, family))) == Owner(uid=2005)  # the mapped client's row


def test_an_ipv6_client_is_found_and_no_ipv4_end_is_read_in_it(monkeypatch):
    # Catches: an IPv6 address cut to its last word: `::7f00:1` is not `127.0.0.1`.
    v6 = row(("::1", CLIENT[1]), ("::1", SERVER[1]), 2007, IPV6)             # a client of ::1 to ::1
    assert asked(monkeypatch, listed(v6), ("::1", CLIENT[1]), ("::1", SERVER[1])) == Owner(uid=2007)
    cut = row(("::7f00:1", CLIENT[1]), ("::7f00:1", SERVER[1]), 2009, IPV6)  # the same last word as 127.0.0.1's
    assert asked(monkeypatch, listed(cut)) == Owner()                        # another address


@pytest.mark.parametrize("rows, why", [
    (b"", CUT),                                                              # nothing was written
    (listed(LOOK_ALIKES["reversed"])[:-24], CUT),                            # no tail
    (listed(THE_CLIENT)[:ctypes.sizeof(HEAD) + 200], CUT),                   # it ends inside a row, before its account
    (listed(bytes(ctypes.sizeof(ROW)), THE_CLIENT), CUT),                    # a row of no length: never a loop
    (listed(row(CLIENT, SERVER, 2001, record=112), THE_CLIENT), OTHER),      # its fields lie somewhere else
    (listed(bytes(HEAD(xig_len=40)) + bytes(16), THE_CLIENT), OTHER),        # too short to hold them
])
def test_a_list_of_another_form_is_not_believed(monkeypatch, rows, why):
    # Catches: a field read where a later system keeps something else (another account's client could be served), or a
    # cut list taken for one that does not show the connection: the log would say the wrong cause.
    assert asked(monkeypatch, rows) == Owner(error=f"net.inet.tcp.pcblist64: {why}; {NOBODY}")  # none; the reasons


def library(monkeypatch, *answers: "tuple[int, bytes]"):
    """The process's C library with a `sysctlbyname` that gives these answers, one a call: (errno, 0 for none; what it
    writes). Returns the lengths it was asked with (None: only how long the list is)."""
    left, seen = list(answers), []                                           # in order; for the assertions

    def sysctlbyname(name, rows, size, _new, _new_size):
        """One call, as the system's."""
        assert name == b"net.inet.tcp.pcblist64"                             # the list, and no other setting
        length = ctypes.cast(size, ctypes.POINTER(ctypes.c_size_t)).contents  # read, then written
        seen.append(None if rows is None else length.value)                  # what was asked
        code, data = left.pop(0)                                             # the next answer
        if code == 0 and rows is not None:                                   # the list itself
            ctypes.memmove(rows, data, len(data))                            # written
        length.value = len(data)                                             # how long it is
        ctypes.set_errno(code)                                               # as a failed call leaves it
        return -1 if code else 0                                             # the C convention
    monkeypatch.setattr(ctypes, "CDLL", lambda name, use_errno: types.SimpleNamespace(sysctlbyname=sysctlbyname))
    return seen                                                              # filled as it is asked


def test_a_list_that_grows_while_it_is_asked_is_asked_again(monkeypatch):
    # Catches: the app refusing everybody because a connection opened between the two calls, or a list handed on with
    # what the buffer held after it.
    whole = listed(THE_CLIENT)                                               # what it has in the end
    seen = library(monkeypatch, (0, b"x" * 9), (errno.ENOMEM, b""), (0, whole), (0, whole))  # it grew, then not
    assert module.connections() == whole                                     # these bytes and no more
    room = 50 * ctypes.sizeof(ROW)                                           # a page opens a few connections at once
    assert seen[0] is None and seen[1] > 9 + room and seen[3] > len(whole) + room  # each time with room to spare


@pytest.mark.parametrize("answers, why", [
    ([(errno.EPERM, b"")], "Operation not permitted"),                       # the system says no
    ([(0, b"x"), (errno.ENOMEM, b"")] * 3, "Cannot allocate memory"),        # it grows each time
])
def test_a_list_the_system_does_not_give_serves_nobody_and_says_why(monkeypatch, answers, why):
    # Catches: a refused read taken for «not listed», a loop with no end, or a crash in the page's guard in place of a
    # refusal: the owner is None, so nobody is served, and the log has the system's own words.
    library(monkeypatch, *answers)                                           # as that system would
    reader = hosted.peer(host.MACOS)                                         # what the app gets there
    owner = asyncio.run(reader.owner(*CLIENT, *SERVER))                      # a connection to the app's port
    assert owner == Owner(error=f"net.inet.tcp.pcblist64: {why}; {NOBODY}")  # the reason; nobody named elsewhere
    assert same_account(owner.uid, reader.own()) is False                    # so the page's guard refuses it


def test_a_system_without_the_call_serves_nobody_and_says_why(monkeypatch):
    # Catches: the second host's reader run where the call is not there, ending the request with an error of Python's.
    monkeypatch.setattr(ctypes, "CDLL", lambda name, use_errno: types.SimpleNamespace())  # a library without it
    owner = asyncio.run(hosted.peer(host.MACOS).owner(*CLIENT, *SERVER))     # asked all the same
    assert owner == Owner(error=f"net.inet.tcp.pcblist64: Function not implemented; {NOBODY}")  # said as a refusal


def test_a_name_that_is_no_address_is_not_listed(monkeypatch):
    # Catches: a crash on a peer without an address, as the first host's reader never does.
    assert asked(monkeypatch, listed(THE_CLIENT), ("localhost", CLIENT[1])) == Owner()  # no row names it


OWN_ROWS = (LOOK_ALIKES["reversed"], LOOK_ALIKES["listening"])               # what a process is given of itself alone
UNNAMED = {                                                                  # lists with no account, and why, if known
    "no row": (listed(), EMPTY),                                             # 48 bytes: the head and the tail
    "no row, and a head that counts 270": (listed(count=270), EMPTY),        # said to be there, and not given
    "the asking process's own rows": (listed(*OWN_ROWS), None),              # the server's end, never the client's
    "its own rows, and a head that counts 273": (listed(*OWN_ROWS, count=273), None),  # the same, partly given
    "every look-alike": (listed(*LOOK_ALIKES.values()), None),               # rows of all kinds, not this one
    "cut before the tail": (listed(*OWN_ROWS)[:-24], CUT),                   # it may have gone on
    "cut inside the client's row": (listed(THE_CLIENT)[:ctypes.sizeof(HEAD) + 200], CUT),  # before its account
    "nothing written": (b"", CUT),                                           # not even a head
    "rows of another form": (listed(row(CLIENT, SERVER, 2001, record=112)), OTHER),  # what they say is not read
}


@pytest.mark.parametrize("name", UNNAMED)
def test_where_the_list_names_no_account_lsof_says_who_it_is(monkeypatch, lsof, name):
    # Catches: the app refusing its own window on a system that keeps the rows back, all of them or the other
    # processes' alone, or that writes them otherwise; the connection asked about with its ends turned; an account
    # taken from a row that is not understood; or another account served because it was `lsof` that named it.
    lsof.lists(OURS)                                                         # the client is a program of this account
    owner = asked(monkeypatch, UNNAMED[name][0])                             # the list says nothing of it
    assert owner == Owner(uid=OURS) and same_account(owner.uid, OURS)        # served
    assert [line[-1] for line in lsof.lines] == ["TCP@127.0.0.1:41234"]      # one run, about the app's own address
    lsof.lists(ANOTHERS)                                                     # the client is another account's
    owner = asked(monkeypatch, UNNAMED[name][0])                             # the same list
    assert owner == Owner(uid=ANOTHERS) and not same_account(owner.uid, OURS)  # refused


@pytest.mark.parametrize("name", UNNAMED)
def test_where_neither_names_an_account_nobody_is_served_and_the_log_can_tell_why(monkeypatch, lsof, name):
    # Catches: somebody served whom nobody could name; or a refusal whose reason in the log is the same for a list with
    # no row, for a list without this connection, and for an `lsof` that did not answer.
    rows, why = UNNAMED[name]                                                # the list, and what is wrong with it
    nobody = Owner() if why is None else Owner(error=f"net.inet.tcp.pcblist64: {why}; {NOBODY}")  # with no fault: none
    assert asked(monkeypatch, rows) == nobody                                # `lsof` was asked, and names nobody
    lsof.ran = Ran(None, b"", b"", False)                                    # ended at its bound
    late = "/usr/sbin/lsof: no answer within 2.0 s"                          # its own reason
    assert asked(monkeypatch, rows) == Owner(error=f"net.inet.tcp.pcblist64: {why or 'not in it'}; {late}")  # both
    assert len(lsof.lines) == 2                                              # asked each time


@pytest.mark.parametrize("count", [None, 0, 270])
def test_an_account_that_the_list_names_is_the_answer(monkeypatch, lsof, count):
    # Catches: `lsof` asked for a second opinion where the list names another account (it could then be served), a
    # program started at every connection of the page, or a count in the head believed more than the row itself.
    lsof.lists(OURS)                                                         # whatever it would say
    others = asked(monkeypatch, listed(row(CLIENT, SERVER, ANOTHERS), count=count))  # the client's four values
    assert others == Owner(uid=ANOTHERS) and not same_account(others.uid, OURS)  # another account: refused
    mine = listed(*LOOK_ALIKES.values(), row(CLIENT, SERVER, OURS), count=count)  # this account's client
    assert asked(monkeypatch, mine) == Owner(uid=OURS)                       # its own row
    assert asked(monkeypatch, mine, ("localhost", CLIENT[1])) == Owner()     # no address: nobody can list it
    assert lsof.lines == []                                                  # nothing was run
