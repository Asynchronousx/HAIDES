"""The third host's list of who started which program, over a made-up snapshot on any host."""
import asyncio                                                               # the read

import pytest                                                                # the refusal

from ade.adapters.windows import parents                                      # under test
from tests.fakes.log import FakeLog                                          # in memory
from tests.windows.standins import put                                       # in the place of the system's calls

LISTED = [(9, 8), (8, 7), (7, 1)]                                            # a process, the one that started it


@pytest.fixture
def snapshot(monkeypatch):
    """A machine with those processes; what is closed is kept."""
    left, closed = list(LISTED), []

    def fill(_held, place):
        """The next one, or no more."""
        if not left:
            return 0
        entry = place._obj
        assert entry.size == 568                                             # said before the first is asked for
        entry.pid, entry.parent = left.pop(0)
        return 1
    put(monkeypatch, CreateToolhelp32Snapshot=lambda what, _pid: 77 if what == 2 else 0, Process32FirstW=fill,
        Process32NextW=fill, CloseHandle=closed.append)
    return closed


def test_every_process_is_read_and_the_snapshot_given_back(snapshot):
    # Catches: a list without its first or its last one, and a handle left open at every command from outside.
    assert asyncio.run(parents.WinParents(FakeLog()).of(9)) == (8, 7, 1) and snapshot == [77]
