"""Contract of `adapters/macos/peer`, the second host's reader of who owns a connection's client end: the parser on
WRITTEN `lsof` field output whose processes carry DIFFERENT uids, so that each answer names the process it took;
then `lsof` as a stand-in named in its full path's place, for the line it is given and its faults. The live case on a
real connection is `tests/contract/test_peer.py`'s, through the host's own reader. Every case here runs on either
host: no real `lsof` is started."""
import asyncio                                                               # the reader is a coroutine
import ipaddress                                                             # the wanted values

import pytest                                                                # parametrised look-alikes

from ade.adapters.macos import peer                                          # under test
from ade.adapters.peer import Owner                                          # the answer
from tests.contract.standins import calls, standin                           # a stand-in `lsof`

CLIENT, SERVER = ("127.0.0.1", 50001), ("127.0.0.1", 41234)                  # the connection asked about


def process(pid: int, uid: int, *names: str) -> str:
    """One process of `lsof -F pun`: its pid, its account, then a descriptor and a name per socket."""
    return "".join([f"p{pid}\n", f"u{uid}\n", *(f"f{3 + i}\nn{name}\n" for i, name in enumerate(names))])


def wanted(client=CLIENT, server=SERVER) -> tuple:
    """The four values the reader looks for, as values."""
    return (ipaddress.ip_address(client[0]), client[1], ipaddress.ip_address(server[0]), server[1])


THE_CLIENT = process(101, 2001, "127.0.0.1:50001->127.0.0.1:41234")          # the client's end: the one to find
REVERSED = process(102, 2002, "127.0.0.1:41234->127.0.0.1:50001")            # the server's accepted end
LISTENING = process(103, 2003, "127.0.0.1:41234")                            # the server's listening socket
TWIN = process(104, 2004, "127.0.0.2:50001->127.0.0.1:41234")                # the same two ports, from 127.0.0.2
OTHER_SERVER = process(105, 2005, "127.0.0.1:50001->127.0.0.3:41234")        # the same two ports, to another address


@pytest.mark.parametrize("decoy", [REVERSED, LISTENING, TWIN, OTHER_SERVER],
                         ids=["reversed", "listening", "twin-address", "other-server"])
def test_only_the_line_of_all_four_values_is_taken(decoy):
    # Catches: a match on ports alone, on one end alone, or the server's own socket taken for the client's.
    assert peer.owner_in(decoy + THE_CLIENT, wanted()) == 2001               # the decoy first, never taken
    assert peer.owner_in(decoy, wanted()) is None                            # alone, it names nobody


def test_the_account_is_the_one_of_the_process_holding_the_socket():
    # Catches: a uid kept from the process before (a socket read under the wrong account).
    text = process(201, 2101, "127.0.0.1:60000->127.0.0.1:41234") + "p202\n" + "f3\nn127.0.0.1:50001->127.0.0.1:41234\n"
    assert peer.owner_in(text, wanted()) is None                             # a process with no account names none
    assert peer.owner_in(process(203, 2103, "127.0.0.1:7->127.0.0.1:8", "127.0.0.1:50001->127.0.0.1:41234"),
                         wanted()) == 2103                                   # its second socket, its account


def test_ipv6_and_a_state_after_the_name_are_read():
    # Catches: brackets read as part of the address, or a name with a word after it never matched.
    text = process(301, 2201, "[::1]:50001->[::1]:41234 (ESTABLISHED)")      # as some versions print it
    assert peer.owner_in(text, wanted(("::1", 50001), ("::1", 41234))) == 2201  # found
    assert peer.owner_in("p1\nu1\nf3\nnnot-an-address->x\n\n", wanted()) is None  # another form: nobody


@pytest.fixture
def lsof(tmp_path, monkeypatch):
    """`lsof`'s stand-in, named in the module's place; `make(**spec)` writes it and returns its record."""
    record = tmp_path / "lsof.jsonl"                                         # its calls
    monkeypatch.setattr(peer, "EXECUTABLE", str(tmp_path / "bin" / "lsof"))  # restored after the test
    monkeypatch.setattr(peer, "TIMEOUT_S", 10.0)                             # a stand-in's first start may be slow

    def make(**spec):
        standin(tmp_path / "bin", "lsof", record=record, **spec)             # written as the test says
        return record                                                        # its calls
    return make


def asked(client=CLIENT) -> Owner:
    """The reader's answer for `client` to the server."""
    return asyncio.run(peer.MacPeerReader().owner(*client, *SERVER))         # the four values


def test_the_line_asked_names_the_client_s_address_and_port(lsof):
    # Catches: names looked up (slow, and a name is not an address), a warning read as a field, or the server's
    # address asked for (every connection to the app would be listed).
    record = lsof(stdout=THE_CLIENT)                                         # the client listed
    assert asked() == Owner(uid=2001)                                        # its account
    assert [c["argv"] for c in calls(record)] == [["-nP", "-w", "-F", "pun", "-i", "TCP@127.0.0.1:50001"]]
    assert peer.argv("::1", 50001)[-1] == "TCP@[::1]:50001"                  # an IPv6 address in brackets


def test_none_found_is_no_owner_and_a_fault_is_said(lsof):
    # Catches: a fault taken for «nobody» (said nowhere), or «nobody» said as a fault in the log at each request.
    record = lsof(code=1)                                                    # `lsof` found nothing
    assert asked() == Owner()                                                # no account, no fault
    lsof(code=2, stderr="made-up fault")                                     # another answer, nothing listed
    assert asked() == Owner(error=f"{peer.EXECUTABLE}: answered 2")          # no account, the reason
    before = len(calls(record))                                              # the calls so far
    assert asked(("not-an-address", 1)) == Owner()                           # not an address: nothing run
    assert len(calls(record)) == before                                      # nothing started


def test_a_missing_or_hung_lsof_is_no_owner_with_its_reason(lsof, tmp_path, monkeypatch):
    # Catches: a backend that serves the page when the check could not run, or a request held past the bound.
    missing = asked()                                                        # no stand-in written yet
    assert missing.uid is None and "lsof" in missing.error                   # unreadable, the program named
    monkeypatch.setattr(peer, "TIMEOUT_S", 0.5)                              # a short bound for the check
    lsof(sleep=5, stdout=THE_CLIENT)                                         # answers too late
    assert asked() == Owner(error=f"{peer.EXECUTABLE}: no answer within 0.5 s")  # killed at the bound


def test_an_answer_of_one_with_a_message_is_a_fault_and_without_one_is_none_found(lsof):
    # Catches: `lsof`'s error exit (1, a message on stderr) taken for «nobody», so a fault is never said in the log.
    lsof(code=1, stderr="lsof: WARNING: can't stat() made-up\nsecond line")  # an error, also exit 1
    assert asked() == Owner(error=f"{peer.EXECUTABLE}: answered 1: lsof: WARNING: can't stat() made-up")  # first line
    lsof(code=1, stderr="  \n")                                              # blank: nothing said
    assert asked() == Owner()                                                # none found
    lsof(code=1, stderr="x" * 500)                                           # a long message
    assert asked().error == f"{peer.EXECUTABLE}: answered 1: " + "x" * 200   # cut at 200 characters


def test_an_answer_cut_at_the_byte_bound_is_a_fault(lsof, monkeypatch):
    # Catches: a long list cut short and parsed, so that the client's line may be missing: it must fail closed.
    monkeypatch.setattr(peer, "MAX_BYTES", 64)                               # a small bound
    lsof(stdout=THE_CLIENT * 20)                                             # more than the bound, client listed
    assert asked() == Owner(error=f"{peer.EXECUTABLE}: more than 64 bytes")  # no account, the reason
