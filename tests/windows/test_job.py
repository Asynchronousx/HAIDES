"""`windows.job` on any host: what a job is allowed, and what is ended of the processes a run left. The machine is made
up (`standins.Jobs`)."""
import pytest                                                                # one case per refusal

from ade.adapters.windows import job, winapi                                 # under test
from tests.windows.standins import Jobs, Made, failure, put                  # a made-up machine

CLAUDE, GIT = "C:\\made\\Claude.EXE", "C:\\Program Files\\Git\\cmd\\git.exe"  # two programs, one in odd capitals


@pytest.fixture
def machine(monkeypatch):
    """A machine where process 10 has just been started."""
    return Jobs().add(Made(10, program=CLAUDE)).put(monkeypatch)             # to look at


def left(machine, *made):
    """A job round process 10, which has ended, and `made`, which it started."""
    kept = job.track(10)                                                     # as a run makes it
    machine.add(*made).processes[10].code = 0                                # it ended
    machine.on(kept._handle).update(one.pid for one in made)                 # what the system puts in it
    return kept                                                              # to ask


def test_a_job_keeps_track_and_nothing_more(machine):
    # Catches: the limit that ends every process of a job with it (the window closed, every session gone), or a handle
    # on the run's process kept for ever.
    kept = job.track(10)                                                     # round it
    assert machine.kept == [winapi.BREAKAWAY_OK] and machine.on(kept._handle) == {10}  # one thing allowed, one process
    assert list(machine.handles) == [kept._handle]                           # the job alone is open
    kept.close(), kept.close()                                               # twice is harmless
    assert machine.handles == {} and machine.processes[10].code is None      # and the process goes on


def test_what_a_run_left_is_ended_and_nobody_else(machine):
    # Catches: a leftover that holds the run's pipe for ever, or the process that got the number of one that ended.
    kept = left(machine, Made(11, program=GIT), Made(12, program=GIT, code=0), Made(13, program=CLAUDE))
    machine.on(kept._handle).discard(13)                                     # 13 is another's: its number passed on
    plain = kept._listed                                                     # yet the list, read before, names it
    kept._listed = lambda: [*plain(), 13]                                    # as a slow reader would have it
    assert kept.end_left("claude.exe") == [11]                               # the one that is there and in the job
    assert machine.processes[11].code == 1 and machine.processes[13].code is None  # ended; left alone
    assert list(machine.handles) == [kept._handle]                           # every process given back


def test_nothing_is_ended_beside_claude_codes_own_program(machine):
    # Catches: the background service ended by a read of the list, and every session with it; or its children taken
    # from under it.
    kept = left(machine, Made(11, program=GIT), Made(12, program=CLAUDE))    # both are there
    assert kept.end_left("claude.exe") == []                                 # whatever its capitals
    assert machine.processes[11].code is machine.processes[12].code is None  # both go on


@pytest.mark.parametrize("made", [Made(11, denied=True), Made(11, stubborn=True)])
def test_a_process_that_may_not_be_looked_at_or_ended_is_left(machine, made):
    # Catches: a crash of the poll, or a guess about a program that could not be read.
    kept = left(machine, made, Made(12, program=CLAUDE, code=0))             # one that is not ours to touch
    assert kept.end_left("claude.exe") == [] and made.code is None           # nothing done
    assert list(machine.handles) == [kept._handle]                           # and nothing kept


def test_a_run_with_more_processes_than_the_first_room_is_read_whole(machine):
    # Catches: a list cut at the room's length, or read for ever.
    many = [Made(100 + at, program=GIT) for at in range(3 * job.ROOM)]       # three times as many
    assert left(machine, *many).end_left("claude.exe") == [one.pid for one in many]  # each of them


@pytest.mark.parametrize("call", ["CreateJobObjectW", "SetInformationJobObject", "AssignProcessToJobObject"])
def test_a_run_goes_on_without_a_job(machine, monkeypatch, call):
    # Catches: the list that cannot be read because the system gives no job.
    def refused(*_):
        """The system's answer."""
        raise failure(winapi.ERROR_ACCESS_DENIED)                            # not allowed
    put(monkeypatch, **{call: refused})                                      # one of the three calls
    assert job.track(10) is None and machine.handles == {}                   # none, and nothing left open


def test_another_failure_of_the_list_ends_nothing(machine, monkeypatch):
    # Catches: a loop that asks for ever, or a poll that crashes.
    kept = left(machine, Made(11, program=GIT))                              # one left
    put(monkeypatch, QueryInformationJobObject=lambda *_: (_ for _ in ()).throw(failure(6)))  # «the handle is invalid»
    assert kept.end_left("claude.exe") == [] and machine.processes[11].code is None  # nothing done
