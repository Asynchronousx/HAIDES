"""The adapter that reads who else attaches (`adapters/attach_clients`). The real `ps` is never run
here (a real `claude attach` runs on this machine): a made-up program prints the list, or the run is stood in for."""
import asyncio                                                               # the adapter is async

from ade.adapters import attach_clients as module                            # under test
from ade.adapters._process import Ran                                        # what a run returns
from tests.fakes.log import FakeLog                                          # in memory

LISTING = b"  700 claude attach 0000000a\n  701 claude attach 0000000a\n  702 claude attach made-up name\n"
OTHERS = b"  600 /usr/bin/made-up --with an argument\n  601 claude attach 0000000b\n"  # nobody of this session


def stood_in(monkeypatch, answer) -> list:
    """`_process.run_by_line` replaced: each call recorded; `answer` is a `Ran` to return, its made-up output given
    line by line first, or an error to raise."""
    calls = []                                                               # (argv, timeout, one line's bytes)

    async def run_by_line(argv, each, timeout_s, line_max):
        """The stand-in: recorded, then answered."""
        calls.append((tuple(argv), timeout_s, line_max))                     # what was asked
        if isinstance(answer, BaseException):                                # a `ps` that cannot start
            raise answer                                                     # as `_process.run_by_line` raises it
        for line in answer.stdout.split(b"\n")[:-1]:                         # each whole line
            each(line)                                                       # as it comes
        return Ran(answer.code, b"", answer.stderr, answer.cut)              # as `_process.run_by_line` returns it
    monkeypatch.setattr(module._process, "run_by_line", run_by_line)         # what the adapter calls
    return calls                                                             # read by the test


def printing(monkeypatch, listing, text: bytes, then: str = "") -> None:
    """A real program in the place of `ps`: it prints `text`, kept in the file `listing`, then does `then`."""
    listing.write_bytes(text)                                                # what it prints
    monkeypatch.setattr(module, "PS", ("sh", "-c", f'cat "$1"; {then}', "sh", str(listing)))  # run as `ps` is


def test_one_bounded_ps_and_only_the_pids_of_the_other_clients(monkeypatch):
    # Catches: a read with no bound in time (a hung `ps` blocking the pane's note for good), another listing command, or
    # the pane's own client counted.
    calls = stood_in(monkeypatch, Ran(0, LISTING, b"", False))               # a made-up listing
    log = FakeLog()                                                          # nothing said yet
    pids = asyncio.run(module.AttachClients(log).others("0000000a", "Made-Up Name", 700))
    assert pids == [701, 702] and log.events == []                           # pids only, nothing logged
    assert calls == [(("ps", "-ww", "-eo", "pid=,args="), 5.0, 64 * 1024)]          # one read, five seconds, 64 KB a line


def test_the_newest_process_of_a_large_machine_is_seen(monkeypatch, tmp_path):
    # Catches: a list read up to a size: the newest processes are its last lines, so the client that has just attached
    # is the first one to be left out, and nothing says so. 32,768 processes of 131 bytes, the wanted one after them.
    crowd = b"".join(b"%7d /usr/lib/made-up/program --option-%s\n" % (n, b"x" * 88) for n in range(32768))  # all others
    assert len(crowd) == 32768 * 131                                         # over 4 MB; the bound was 64 KB
    printing(monkeypatch, tmp_path / "listing", crowd + b"4194000 /home/user/.local/bin/claude attach 0000000a\n")
    log = FakeLog()                                                          # nothing to say
    assert asyncio.run(module.AttachClients(log).others("0000000a", None, None)) == [4194000] and log.events == []


def test_a_list_that_did_not_come_whole_is_not_nobody(monkeypatch, tmp_path):
    # Catches: «nobody else shows this session» said of a list of which only a part was read: the client may be in the
    # rest. The same list, whole, says nobody.
    log = FakeLog()                                                          # one log for all three
    ask = lambda: asyncio.run(module.AttachClients(log).others("0000000a", None, None))  # one adapter each
    printing(monkeypatch, tmp_path / "listing", OTHERS)                      # the whole list
    assert ask() == [] and log.events == []                                  # nobody
    printing(monkeypatch, tmp_path / "listing", OTHERS, "exec sleep 60")     # the same lines, and no end
    monkeypatch.setattr(module, "TIMEOUT_S", 0.5)                            # stopped then
    assert ask() is None                                                     # not known
    stood_in(monkeypatch, Ran(0, OTHERS, b"", True))                         # ended, its output not read to its end
    assert ask() is None                                                     # not known
    assert log.events == [("clients.unread", {"error": "the list did not come whole"})] * 2  # why, in the log


def test_a_client_seen_before_the_list_was_cut_is_one_and_half_a_line_is_not(monkeypatch, tmp_path):
    # Catches: a client that was read thrown away with the rest of its list, or half a line read as a whole one
    # (`claude attach 0000000` matching nothing, or something else).
    printing(monkeypatch, tmp_path / "listing", LISTING + b"  703 claude attach 0000000a", "exec sleep 60")  # no end
    monkeypatch.setattr(module, "TIMEOUT_S", 0.5)                            # stopped in its last line
    log = FakeLog()                                                          # nothing to say: somebody is there
    assert asyncio.run(module.AttachClients(log).others("0000000a", None, None)) == [700, 701] and log.events == []


def test_a_ps_that_fails_or_cannot_start_is_not_known_and_said_once_without_a_command_line(monkeypatch):
    # Catches: a failing `ps` read as a client or as «nobody», said at every ask (ten seconds apart, for ever), or its
    # output logged.
    log = FakeLog()                                                          # one log for both
    stood_in(monkeypatch, Ran(1, b"  9 claude attach 0000000a\n", b"made-up failure", False))
    adapter = module.AttachClients(log)                                      # one adapter
    assert asyncio.run(adapter.others("0000000a", None, None)) is None       # not known
    stood_in(monkeypatch, FileNotFoundError(2, "No such file or directory", "ps"))
    assert asyncio.run(adapter.others("0000000a", None, None)) is None       # not known
    assert log.events == [("clients.unread", {"error": "exit code 1"})]      # once, no command line in it
