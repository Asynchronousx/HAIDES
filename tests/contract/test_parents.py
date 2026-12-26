"""Who started a program (`adapters/parents`): the rule over made-up lists, and once the real `ps` over processes of the
test's own."""
import asyncio                                                               # the read
import os                                                                    # this process
import subprocess                                                            # a program under a program

import pytest                                                                # cases

from ade.adapters import parents as module                                   # under test
from ade.adapters._process import Ran                                        # what a run returns
from ade.adapters.parents import Parents, line_of
from tests.fakes.log import FakeLog                                          # in memory


@pytest.mark.parametrize("pid, line", [(9, (8, 7)), (7, ()), (5, ()), (3, (4,)), (99, ())])
def test_the_line_ends_at_haides_and_never_goes_round(pid, line):
    # Catches: a session that HAIDES was started from, taken for the caller; a number used again, and a walk with no end.
    assert line_of(pid, {9: 8, 8: 7, 7: 6, 6: 1, 5: 0, 3: 4, 4: 3}, 6) == line


def test_a_program_of_a_program_is_found_in_the_real_list():
    with subprocess.Popen(["/bin/sh", "-c", "sleep 30 & echo $!; wait"], stdout=subprocess.PIPE) as shell:
        inner = int(shell.stdout.readline())
        try:
            assert asyncio.run(Parents(FakeLog()).of(inner)) == (shell.pid,)  # and not this process
        finally:
            os.kill(inner, 15)


@pytest.mark.parametrize("ran", [Ran(1, b"", b"", False), Ran(None, b"", b"", True), OSError("none")])
def test_a_list_that_cannot_be_read_is_not_nobody(monkeypatch, ran):
    # Catches: a session taken for the person's terminal because `ps` failed.
    async def run_by_line(*_args):
        if isinstance(ran, OSError):
            raise ran
        return ran
    monkeypatch.setattr(module._process, "run_by_line", run_by_line)
    log = FakeLog()
    parents = Parents(log)
    assert [asyncio.run(parents.of(5)) for _ in range(2)] == [None, None] and len(log.events) == 1
