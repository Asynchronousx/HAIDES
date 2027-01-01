"""Contract of `adapters/macos/peer_lsof`, the second host's other way to know who owns a connection's client end: the
parser on WRITTEN `lsof` field output whose processes carry DIFFERENT uids, so that each answer names the process it
took; then `lsof` as a stand-in named in its full path's place, for the line it is given and its faults; then many who
ask at once, over runs that the test holds and lets end. The live case on a real connection is `real_peer.py`'s, on a
machine of that host. Every case here runs on either POSIX host: no real `lsof` is started."""
import asyncio                                                               # the reader is a coroutine
import ipaddress                                                             # the wanted values
import os                                                                    # this process, left out of the list

import pytest                                                                # parametrised look-alikes

from ade.adapters._process import Ran                                        # how a run that is held ended
from ade.adapters.macos import peer_lsof as peer                             # under test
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
OTHER_PORT = process(106, 2006, "127.0.0.1:50001->127.0.0.1:41235")          # the same client end, to another program


@pytest.mark.parametrize("decoy", [REVERSED, LISTENING, TWIN, OTHER_SERVER, OTHER_PORT],
                         ids=["reversed", "listening", "twin-address", "other-server", "other-port"])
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
    return asyncio.run(peer.Lsof().owner(*client, *SERVER))                  # the four values


def test_the_line_asked_names_the_app_s_address_and_leaves_this_process_out(lsof):
    # Catches: names looked up (slow, and a name is not an address), a warning read as a field, a volume that does not
    # answer waited for, a line that answers one connection alone (each would need a run of its own), or this process
    # listed too: it holds the server's end of every connection, so another account could fill the byte bound.
    record = lsof(stdout=THE_CLIENT)                                         # the client listed
    assert asked() == Owner(uid=2001)                                        # its account
    assert [c["argv"] for c in calls(record)] == [["-nP", "-b", "-w", "-F", "pun", "-p", f"^{os.getpid()}",
                                                   "-i", "TCP@127.0.0.1:41234"]]
    assert peer.argv("::1", 41234)[-1] == "TCP@[::1]:41234"                  # an IPv6 address in brackets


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


class Runs:
    """`lsof`'s runs, held: each waits until the test says what it printed."""

    def __init__(self, monkeypatch):
        """None has begun."""
        self.lines, self.under_way, self.most, self._end = [], 0, 0, None    # each run's line; how many at once
        monkeypatch.setattr(peer._process, "run", self._run)                 # where the one program is run

    async def _run(self, line, *_bounds) -> Ran:
        """One run, until its end is said or its caller goes."""
        self.lines.append(line)                                              # it began
        self.under_way += 1                                                  # beside any other
        self.most = max(self.most, self.under_way)                           # the most at one time
        self._end = asyncio.get_running_loop().create_future()               # not yet
        try:
            return await self._end                                           # said by the test
        finally:
            self.under_way -= 1                                              # over, or cut off

    async def begun(self, number: int) -> None:
        """Wait until this many have begun, and until everybody who can go on without another has."""
        while len(self.lines) < number:                                      # bounded by the check's own time
            await asyncio.sleep(0)                                           # the others' turn
        for _ in range(5):                                                   # whoever asks now has asked after it
            await asyncio.sleep(0)                                           # a few turns more

    def end(self, printed: str) -> None:
        """The one under way ends, having printed this."""
        self._end.set_result(Ran(0 if printed else 1, printed.encode(), b"", False))  # 1: none found


def test_however_many_ask_one_lsof_runs_at_a_time_and_nobody_waits_for_a_third(monkeypatch):
    # Catches: a program started for each connection that another account opens, or a line in which the person's own
    # window stands behind every one of them, until its page is given up.
    async def body():
        runs, way = Runs(monkeypatch), peer.Lsof()                           # one reader's
        flood = [asyncio.create_task(way.owner("127.0.0.1", port, *SERVER)) for port in range(52000, 52300)]
        await runs.begun(1)                                                  # the first one's run; the others wait
        mine = asyncio.create_task(way.owner(*CLIENT, *SERVER))              # the person's window, behind them all
        await asyncio.sleep(0)                                               # it has asked
        flood += [asyncio.create_task(way.owner("127.0.0.1", port, *SERVER)) for port in range(53000, 53300)]
        await runs.begun(1)                                                  # they too, and no other run began
        runs.end("")                                                         # nobody of this account
        await runs.begun(2)                                                  # one for all who came meanwhile
        runs.end(TWIN + THE_CLIENT)                                          # the window among them
        assert await mine == Owner(uid=2001)                                 # found: two runs, no more
        assert {await one for one in flood} == {Owner()}                     # nobody else is
        assert len(runs.lines) == 2 and runs.most == 1                       # 601 questions, never two at once
    asyncio.run(body())


def test_a_run_under_way_never_answers_who_asks_later(monkeypatch):
    # Catches: a client served on what `lsof` saw before it connected: its port may have been that of a program of the
    # person's then, and it may be another account's now.
    async def body():
        runs, way = Runs(monkeypatch), peer.Lsof()                           # one reader's
        early = asyncio.create_task(way.owner(*CLIENT, *SERVER))             # asked first
        await runs.begun(1)                                                  # its run is under way
        late = asyncio.create_task(way.owner(*CLIENT, *SERVER))              # the same four values, asked meanwhile
        await asyncio.sleep(0)                                               # it has asked
        runs.end(THE_CLIENT)                                                 # as it was when that run began
        assert await early == Owner(uid=2001)                                # its own answer
        await runs.begun(2)                                                  # the other gets a run of its own
        assert not late.done()                                               # and waits for it
        runs.end("")                                                         # as it is now
        assert await late == Owner()                                         # nobody
    asyncio.run(body())


def test_a_run_cut_off_answers_nobody_and_the_next_one_waiting_runs_its_own(monkeypatch):
    # Catches: those who wait left with the answer of the run before, or with none for ever, once the one who ran
    # `lsof` for all of them is gone.
    async def body():
        runs, way = Runs(monkeypatch), peer.Lsof()                           # one reader's
        first = asyncio.create_task(way.owner(*CLIENT, *SERVER))             # its run is the first
        await runs.begun(1)                                                  # under way
        gone, stays = (asyncio.create_task(way.owner(*CLIENT, *SERVER)) for _ in range(2))  # both asked before the next
        await asyncio.sleep(0)                                               # both have
        runs.end(THE_CLIENT)                                                 # the old answer
        assert await first == Owner(uid=2001)                                # for the first alone
        await runs.begun(2)                                                  # the next, for both
        gone.cancel()                                                        # cut off in the middle of it
        await runs.begun(3)                                                  # one more, for the one who stays
        runs.end("")                                                         # nobody by now
        assert await stays == Owner() and gone.cancelled()                   # not the old answer
        assert runs.most == 1                                                # never two at once
    asyncio.run(body())


def test_the_answer_about_another_address_is_not_taken(monkeypatch):
    # Catches: a client not found because the run it waited for was asked about another port of this process.
    async def body():
        runs, way = Runs(monkeypatch), peer.Lsof()                           # one reader's
        first = asyncio.create_task(way.owner(*CLIENT, *SERVER))             # about the one address
        await runs.begun(1)                                                  # under way
        other = asyncio.create_task(way.owner(*CLIENT, "127.0.0.3", 41234))  # about another
        again = asyncio.create_task(way.owner(*CLIENT, *SERVER))             # and about the first once more
        await asyncio.sleep(0)                                               # both have asked
        runs.end(THE_CLIENT)                                                 # the first address's client
        await runs.begun(2)                                                  # then the other address
        runs.end(OTHER_SERVER)                                               # its own client
        await runs.begun(3)                                                  # then the first one again
        runs.end(THE_CLIENT)                                                 # as before
        assert [(await one).uid for one in (first, other, again)] == [2001, 2005, 2001]  # each its own client
        assert [line[-1][4:] for line in runs.lines] == ["127.0.0.1:41234", "127.0.0.3:41234", "127.0.0.1:41234"]
    asyncio.run(body())
