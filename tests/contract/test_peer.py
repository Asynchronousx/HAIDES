"""Contract of `adapters.peer`, the reader of the TCP tables: the parser on WRITTEN tables whose lines carry
DIFFERENT uids, so that each answer names the line it took; then one live case, a loopback connection this check
opens itself on a free port, whose client end is this process's own account: asked of this host's own reader
(`adapters/hosted`), whichever host runs the suite.

The written lines use the kernel's columns, with an encoder of this file's own: each 32-bit word of an address in
the host's byte order, a port in plain hexadecimal (the live case proves the real tables are read the same way).
"""
import asyncio                                                               # the reader is a coroutine
import ipaddress                                                             # the encoder's addresses
import os                                                                    # this process's account
import socket                                                                # the live connection
import sys                                                                   # the host's byte order

import pytest                                                                # parametrised look-alikes

from ade.adapters import hosted                                              # this host's half, for the live case
from ade.adapters.peer import Owner, PeerReader                              # under test
from tests.fakes.peer import OWN_UID, FakePeerReader                         # the fake, the same answers

HEADER = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode"
CLIENT, SERVER = ("127.0.0.1", 50001), ("127.0.0.1", 41234)                  # the connection asked about


def word(host: str) -> str:
    """An address as the kernel prints it: each 32-bit word of its bytes in the host's order, in hexadecimal."""
    packed = ipaddress.ip_address(host).packed                               # 4 or 16 bytes, network order
    return "".join(f"{int.from_bytes(packed[i:i + 4], sys.byteorder):08X}" for i in range(0, len(packed), 4))


def line(local, remote, state: str, uid: int, inode: int) -> str:
    """One line of a TCP table in the kernel's columns (`sl local remote st … uid timeout inode …`)."""
    (local_host, local_port), (remote_host, remote_port) = local, remote     # both ends
    return (f"   0: {word(local_host)}:{local_port:04X} {word(remote_host)}:{remote_port:04X} {state} "
            f"00000000:00000000 00:00000000 00000000 {uid:5d}        0 {inode} 1 0000000000000000 20 4 30 10 -1")


THE_CLIENT = line(CLIENT, SERVER, "01", 2001, 1111)                          # the client's end: the one to find
REVERSED = line(SERVER, CLIENT, "01", 2002, 2222)                            # the server's accepted end
LISTENING = line(SERVER, ("0.0.0.0", 0), "0A", 2003, 3333)                   # the server's listening socket
TWIN = line(("127.0.0.2", CLIENT[1]), SERVER, "01", 2004, 4444)              # the same two ports, from 127.0.0.2
OTHER_SERVER = line(CLIENT, ("127.0.0.3", SERVER[1]), "01", 2006, 6666)      # the same two ports, to another address
CLOSING = line(CLIENT, SERVER, "06", 0, 0)                                   # a closing socket: uid 0, inode 0
MAPPED = line(("::ffff:127.0.0.1", CLIENT[1]), ("::ffff:127.0.0.1", SERVER[1]), "01", 2005, 5555)  # in tcp6
LOOK_ALIKES = {"reversed": REVERSED, "listening": LISTENING, "twin from 127.0.0.2": TWIN,
               "another server address": OTHER_SERVER, "closing": CLOSING}  # never to be taken


def tables(tmp_path, tcp: "list[str] | None", tcp6: "list[str] | None"):
    """The two table files written under `tmp_path` (None: that file does not exist), as the reader takes them."""
    paths = (tmp_path / "tcp", tmp_path / "tcp6")                            # the reader's parameter
    for path, lines in zip(paths, (tcp, tcp6)):                              # each table
        if lines is not None:                                                # written
            path.write_text("\n".join([HEADER, *lines]) + "\n", encoding="ascii")  # header first, as the kernel's
    return paths                                                             # for the constructor


def asked(paths, client=CLIENT, server=SERVER) -> Owner:
    """The real reader over `paths`, asked about the connection from `client` to `server`."""
    return asyncio.run(PeerReader(paths).owner(client[0], client[1], server[0], server[1]))  # one read


def test_the_clients_line_is_found_among_its_look_alikes(tmp_path):
    # Catches: a reader that matches on ports only (the twin comes first), takes the server's reversed end (the
    # backend's own uid), the listening line, a line to another server address, or a closing line.
    paths = tables(tmp_path, [*LOOK_ALIKES.values(), THE_CLIENT], [])        # every look-alike before it
    assert asked(paths) == Owner(uid=2001)                                   # the client's own line


@pytest.mark.parametrize("name", sorted(LOOK_ALIKES))
def test_a_look_alike_alone_is_never_taken(tmp_path, name):
    # Catches: the same wrong matches, each alone, named by the case.
    assert asked(tables(tmp_path, [LOOK_ALIKES[name]], [])) == Owner()       # no line shows the connection


def test_a_client_written_as_an_ipv4_mapped_address_is_found_in_tcp6(tmp_path):
    # Catches: a reader that looks for an IPv4 client in the IPv4 table only (an IPv6 socket connected to
    # ::ffff:127.0.0.1 is listed in tcp6, while the server sees a plain IPv4 peer).
    assert asked(tables(tmp_path, [REVERSED, LISTENING], [MAPPED])) == Owner(uid=2005)  # the mapped client's line


def test_a_native_ipv6_client_is_found_in_tcp6(tmp_path):
    # Catches: an IPv6 address read in the wrong byte order, or a reader that never reads tcp6.
    v6 = line(("::1", CLIENT[1]), ("::1", SERVER[1]), "01", 2007, 7777)      # a client of ::1 to ::1
    assert asked(tables(tmp_path, [], [v6]), ("::1", CLIENT[1]), ("::1", SERVER[1])) == Owner(uid=2007)


def test_no_tcp6_file_still_answers(tmp_path):
    # Catches: a machine with IPv6 switched off (no tcp6) refused whole, its client's line in tcp all the same.
    assert asked(tables(tmp_path, [THE_CLIENT], None)) == Owner(uid=2001)    # found in tcp
    (tmp_path / "second").mkdir()                                            # a second pair of tables
    assert asked(tables(tmp_path / "second", [REVERSED], None)) == Owner()   # not listed: no line, not unreadable


def test_an_unreadable_tcp_is_the_third_case_with_its_cause(tmp_path):
    # Catches: an unreadable table taken for «no line» (its cause lost from the log), or for an answer.
    missing = asked((tmp_path / "absent", tmp_path / "absent6"))             # no tcp at all
    assert missing.uid is None and "absent" in missing.error                 # unreadable, the file named
    (tmp_path / "folder").mkdir()                                            # a table that is not a file
    folder = asked((tmp_path / "folder", tmp_path / "absent6"))              # refused by the system
    assert folder.uid is None and "folder" in folder.error                   # unreadable, the file named


def test_a_tcp6_that_exists_but_cannot_be_read_is_unreadable_only_when_tcp_has_no_line(tmp_path):
    # Catches: a broken tcp6 hiding a client found in tcp, or a broken tcp6 taken for «no line».
    tcp = tables(tmp_path, [THE_CLIENT], None)[0]                            # the client in tcp
    (tmp_path / "tcp6").mkdir()                                              # tcp6 there, not readable as a file
    assert asked((tcp, tmp_path / "tcp6")) == Owner(uid=2001)                # tcp answers first
    other = asked((tcp, tmp_path / "tcp6"), ("127.0.0.1", 50002))            # a client tcp does not list
    assert other.uid is None and "tcp6" in other.error                       # unreadable, the file named


def test_a_real_loopback_connection_is_this_process_s_own_account():
    # Catches: a format read wrong on this machine (byte order, columns, the /proc path, where a field lies in a row):
    # the kernel's real tables are read.
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)            # the server's socket
    listener.bind(("127.0.0.1", 0))                                          # a free port, opened here
    listener.listen(1)                                                       # one connection
    client = socket.create_connection(listener.getsockname(), timeout=5)     # the client's end
    accepted, _ = listener.accept()                                          # the server's end
    try:
        own_host, own_port = client.getsockname()                            # the client's address and port
        reader = hosted.peer()                                               # the kernel's tables, by this host's half
        answer = asyncio.run(reader.owner(own_host, own_port, *listener.getsockname()))  # the four values
        assert answer == Owner(uid=os.geteuid()) and answer.uid == reader.own()  # this process's own account
    finally:
        for end in (accepted, client, listener):                             # every socket opened here
            end.close()                                                      # closed


def test_the_fake_answers_in_the_adapter_s_shape():
    # Catches: a fake whose answers a guard could not read as the adapter's (another type, no record of the read).
    fake = FakePeerReader(answers=[Owner()], error=None)                     # one scripted answer, then its own
    assert asyncio.run(fake.owner("127.0.0.1", 1, "127.0.0.1", 2)) == Owner()  # the scripted one
    assert asyncio.run(fake.owner("127.0.0.1", 3, "127.0.0.1", 2)) == Owner(uid=OWN_UID)  # then the standing one
    assert fake.asked == [("127.0.0.1", 1, "127.0.0.1", 2), ("127.0.0.1", 3, "127.0.0.1", 2)] and fake.own() == OWN_UID
