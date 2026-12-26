"""A job of the third host that only keeps track: which programs one run started, and which of them are still there.

Claude Code's list, asked every few seconds, can leave a stopped `git.exe` behind that holds the run's output open for
ever (https://github.com/anthropics/claude-code/issues/101182: 268 of them in an afternoon; none in the 258 reads made
on a real PC). A process started by one in a job is in it too, so the job says which processes those are
(https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

**It ends nobody by itself.** The limit that ends its processes when a job goes (`KILL_ON_JOB_CLOSE`) is never set, so
closing it ends nothing, and neither does the end of this app. What a run left is ended one by one, by `end_left` alone,
and nothing is when one of them runs Claude Code's own program: it could be the service every background session hangs
on. Only `windows/run` makes a job, and only round a line that reads: a launch, a resume, an attach, a shell take none.
"""
from __future__ import annotations

import ctypes                                                                # the room the list is written in
import ntpath                                                                # that system's paths, on every host
from ctypes import byref                                                     # an answer's place

from ade.adapters.windows import process, winapi                             # one process held; the calls to the system

ROOM = 64                                                                    # processes asked for at first; doubled
HEAD = 2                                                                     # two numbers of 32 bits before the list


class Job:
    """The processes of one run, for as long as it is asked about."""

    def __init__(self, handle: int):
        """`handle` is given over: `close` closes it."""
        self._handle = handle                                                # the job, with no name and no child's

    def close(self) -> None:
        """Forget them, once. Nobody is ended."""
        handle, self._handle = self._handle, 0                               # never twice
        if handle:                                                           # still kept
            winapi.CloseHandle(handle)                                       # it goes with its last process

    def end_left(self, spared: str) -> list[int]:
        """End every process still there and give their numbers; none when one of them runs the program `spared` (its
        file's name), or cannot be looked at: what it is would be a guess."""
        held: list[process.Held] = []                                        # each one's number stays its own meanwhile
        try:
            for pid in self._listed():                                       # what the job knows
                found = process.held(pid, process.ASK | winapi.TERMINATE)    # there still?
                held += [] if found is None else [found]                     # it ended meanwhile
            left = [one for one in held if self._holds(one) and one.runs()]  # a number may have passed on before that
            if any(ntpath.basename(one.program()).lower() == spared.lower() for one in left):  # Claude Code's own
                return []                                                    # it and what it started are its own
            for one in left:                                                 # what nobody waits for any more
                one.end()                                                    # one by one
            return [one.pid for one in left]                                 # for whoever says it
        except OSError:                                                      # not allowed to look, or to end
            return []                                                        # left as it is
        finally:
            for one in held:                                                 # whatever happened
                one.close()                                                  # given back

    def _holds(self, one: process.Held) -> bool:
        """Whether the process held is one of the job's."""
        said = winapi.BOOL()                                                 # the answer's place
        winapi.IsProcessInJob(one.handle, self._handle, byref(said))         # by both handles
        return bool(said.value)                                              # yes or no

    def _listed(self) -> list[int]:
        """The numbers of the processes in the job now."""
        room = ROOM                                                          # more than a run ever has
        while True:                                                          # until all of them fit
            said = (winapi.DWORD * (HEAD + 2 * room))()                      # the head, then a number of 64 bits each
            try:
                winapi.QueryInformationJobObject(self._handle, winapi.JOB_PROCESS_IDS, said, ctypes.sizeof(said), None)
            except OSError as error:                                         # they do not fit, or a real failure
                if winapi.code(error) != winapi.ERROR_MORE_DATA:             # not a matter of room
                    raise                                                    # as the system says it
                room *= 2                                                    # twice as many
                continue                                                     # asked again
            return [said[HEAD + 2 * at] for at in range(said[1])]            # a process number fits in its low half


def track(pid: int) -> Job | None:
    """A job round the process `pid`, just started, and round all it starts from now on; None when the system does not
    give one: the run goes on without."""
    try:
        job = Job(winapi.CreateJobObjectW(None, None))                       # with no name: nobody else opens it
    except OSError:                                                          # none to be had
        return None                                                          # not tracked
    try:
        limits = winapi.JobLimits(flags=winapi.BREAKAWAY_OK)                 # a program that asks to leave may: without
        winapi.SetInformationJobObject(job._handle, winapi.JOB_LIMITS, byref(limits), ctypes.sizeof(limits))  # this its
        found = process.held(pid, winapi.SET_QUOTA | winapi.TERMINATE)       # start would fail; the two rights it takes
        if found is not None:                                                # it runs, or its handle is still held
            with found:                                                      # given back
                winapi.AssignProcessToJobObject(job._handle, found.handle)   # it, and its children to come
            return job                                                       # kept by the run
    except OSError:                                                          # refused
        pass                                                                 # not tracked
    job.close()                                                              # nothing is in it
    return None                                                              # the run goes on
