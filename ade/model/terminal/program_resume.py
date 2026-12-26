"""How the programs of one terminal can be brought back: OSC 7577 «Program Resume», revision 0.6 of 1 Dec 2026
(https://superlogical.com/rex/docs/build/program-resume), whose sections are named below. What comes out is a list of
arguments and a folder, never a line for a shell; nothing here runs anything.

A report asks for a command to be run later, and any text on a terminal can hold one. So the checksum comes before
anything else: it proves that the sender knows the token this terminal gave to its first process. Then the time, or a
recorded report could be shown again. A report that fails either is ignored, as if it had not come. One that passes both
and is not fit is rejected: it removes what its process had said before, for that no longer holds.

Where the specification leaves room, the reading that shows less:
- the time of a rejected report counts as well: no earlier one of the same process comes in after it;
- of several `time`, each must hold, or the report is ignored; of several `pid`, each one loses its record;
- a name with a backslash or a drive letter is refused on every system, and so are `.` and `..`;
- on Windows, a path to a device (`\\\\?\\`, `\\\\.\\`) is not one to a share.

Left to the caller: to make the token, random and new for every start, and to pass on no other; to take nothing with
raised rights; to see that a process lives, is this terminal's and still the same one, for its number is given out
again, and to call `gone` when it is not, or ends by itself; the folder of a process that sent none; to choose among
several; to show a command only through `safe_text.escaped`; to store each change at once, where no other user reads,
and to forget all when a person closes the terminal; to start nothing whose folder is gone, not to try twice, and to
hold what was brought back under the number of its new process.
"""
from __future__ import annotations

import hashlib                                                               # the checksum
import hmac                                                                  # compared in a time that tells nothing
import re                                                                    # numbers, names and paths
from dataclasses import dataclass, field                                     # a record, a terminal's records
from typing import Iterable                                                  # what is read

from ade.model.terminal.report import well_formed, words                     # a pair, a free text
from ade.model.terminal.stream import OSC, Sequence                          # what a program wrote

TOKEN_NAME = "OSC7577_TOKEN"                                                 # the variable that holds it, «Token …»
WINDOW = 60                                                                  # seconds between two clocks, «time»
RESUMES_MAX = 64                                                             # records kept for one terminal
_TIMES_MAX = 1024                                                            # processes whose last time is remembered
_PID_MAX = 2 ** 31 - 1                                                       # no process has a larger number
_KNOWN = frozenset(("pid", "time", "argv", "cwd", "clear", "need", "mac"))   # what `need` may ask for
_TOKEN = re.compile(r"[A-Za-z0-9_-]{22,64}")                                 # «Token environment variable»
_SIGNED = re.compile(rb"(.*):mac=([0-9a-f]{64})", re.DOTALL)                 # the checksum last, «mac»
_NUMBER = re.compile(r"[1-9][0-9]{0,15}")                                    # a pid, a time: more digits are neither
_BARE = re.compile(r"(?!-|[A-Za-z]:|\.\.?\Z)[^/\\]+")                        # a command looked up on PATH, «Keys»
_WINDOWS = re.compile(r"[A-Za-z]:[/\\]|\\\\[^/\\?.][^/\\]*\\[^/\\]")         # a drive or a share, «Conventions»


@dataclass(frozen=True)
class Resume:
    """How one process can be brought back. Its arguments may hold a secret, so no `repr` shows them."""
    pid: int                                                                 # its owner, while it lives
    argv: tuple[str, ...] = field(repr=False)                                # the program and its arguments
    cwd: str | None = field(default=None, repr=False)                        # the folder; None: it did not say


@dataclass(frozen=True)
class Resumes:
    """What one terminal holds; a new one holds nothing."""
    kept: tuple[Resume, ...] = ()                                            # one for a process, the latest last
    times: tuple[tuple[int, int], ...] = ()                                  # each process's last time


def is_token(text: str) -> bool:
    """Whether a text can be a terminal's token."""
    return bool(_TOKEN.fullmatch(text))                                      # its length and its alphabet


def apply(resumes: Resumes, sequences: Iterable[Sequence], token: str, now: float, windows: bool = False) -> Resumes:
    """The records after what a program wrote. `token` is what the terminal's first process was given, `now` the clock
    in seconds since the epoch, `windows` whether paths are that system's. No other sequence, reset or prompt changes
    anything, «Records»: any text can hold one, and none is signed."""
    for found in sequences:                                                  # one after the other
        if found.kind == OSC and found.body[:5] == b"7577;":                 # a report, perhaps
            said = _signed(found.body[5:], token)                            # first of all: is it from inside?
            resumes = resumes if said is None else _taken(resumes, said, now, windows)
    return resumes


def gone(resumes: Resumes, pid: int) -> Resumes:
    """The records without that of a process that has ended by itself, or that is none of this terminal's, «pid»."""
    return Resumes(tuple(one for one in resumes.kept if one.pid != pid), resumes.times)


def _signed(text: bytes, token: str) -> list[tuple[str, str, str]] | None:
    """The pairs of a report whose checksum is right, without the checksum; None for any other, «mac»."""
    whole = _SIGNED.fullmatch(text)                                          # cut at the last `:mac=`
    if whole is None or not is_token(token):                                 # an empty token would sign for anyone
        return None
    proof = hashlib.sha256(whole[1] + b":" + token.encode()).hexdigest()     # the very bytes that came
    if not hmac.compare_digest(proof.encode(), whole[2]):                    # not the same token, or not the same text
        return None
    return [pair.partition("=") for pair in whole[1].decode("latin-1").split(":")]  # one byte, one character


def _taken(resumes: Resumes, said: list[tuple[str, str, str]], now: float, windows: bool) -> Resumes:
    """After a report that is signed: ignored for its time, or its owner's record replaced or removed."""
    owners = {pid for key, _, value in said if key == "pid" and 0 < (pid := _number(value)) <= _PID_MAX}  # one, or
    #                                                                          none when it is no process at all
    times = [_number(value) for key, _, value in said if key == "time"]      # one, or it cannot be checked
    last = dict(resumes.times)                                               # what each process said last, and when
    if not times or any(not time or abs(time - now) > WINDOW or time < last.get(pid, 0)  # no time, another minute, or
                        for time in times for pid in owners or {0}):         # one before the last of that process
        return resumes                                                       # «time»: no effect at all
    fresh = _resume(said, windows) if owners else None                       # None: cleared or rejected
    kept = [one for one in resumes.kept if one.pid not in owners]            # in each case the old one goes, «Records»
    kept += [fresh] if fresh else []                                         # and the new one is the latest
    for pid in owners:                                                       # also after a rejected one
        last.pop(pid, None)                                                  # moved to the end
        last[pid] = max(times)                                               # nothing earlier from now on
    still = {one.pid for one in kept[-RESUMES_MAX:]}                         # who has a record
    fits = [one for one in last.items() if one[0] in still or one[1] >= now - WINDOW]  # the others: once it is too old
    return Resumes(tuple(kept[-RESUMES_MAX:]), tuple(fits[-_TIMES_MAX:]))    # the oldest make room


def _resume(said: list[tuple[str, str, str]], windows: bool) -> Resume | None:
    """The record a report makes; None when it only removes: `clear`, or something in it that is not fit, «Syntax»."""
    keys = {key: value for key, _, value in said}                            # by name
    if len(keys) < len(said) or "mac" in keys or not all(well_formed(*pair) for pair in said):
        return None                                                          # a key twice, or a malformed pair
    if not _KNOWN.issuperset(keys.get("need", "pid").split(",")):            # it cannot do without a key that is not
        return None                                                          # known here, or that has no name
    if "argv" not in keys or "clear" in keys:                                # `clear`, or neither, or both
        return None
    argv = [words(value) for value in keys["argv"].split(",")]               # each on its own; one may be empty
    cwd = words(keys["cwd"]) if "cwd" in keys else None                      # may be absent
    if None in argv or not (_BARE.fullmatch(argv[0]) or _absolute(argv[0], windows)):  # no text, or no program
        return None
    if "cwd" in keys and not _absolute(cwd or "", windows):                  # no text, or a folder relative to another
        return None
    return Resume(_number(keys["pid"]), tuple(argv), cwd)


def _absolute(path: str, windows: bool) -> bool:
    """Whether a path says where it is by itself, «Conventions»."""
    return bool(_WINDOWS.match(path)) if windows else path.startswith("/")


def _number(text: str) -> int:
    """A pid or a time; 0 for what is neither, or is too large to be one."""
    return int(text) if _NUMBER.fullmatch(text) else 0
