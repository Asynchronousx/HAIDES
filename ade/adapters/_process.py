"""One outside program run with no pty, bounded in time and in bytes, and always waited for: the private helper of
the adapters that run programs (`claude/cli`, `git_reader`, `font_lister`, `terminal_profiles`); the same for a list of
any length, read a line at a time and not kept (`run_by_line`: the process list); and the one streamed
run the app has (`stream`: the watcher's helper), whose lines are read as they come and which is ended,
always reaped, by closing its input, then `terminate`, then `kill` after `STREAM_END_S`.

No executable is named here (guard: each name has one home); the caller passes its argv. The program runs in a
session of its own, so a Ctrl+C at the launcher's terminal does not reach it, and stdin is closed. After the deadline,
or when the caller is cancelled, it is killed and reaped. What it started is left alone: a session's supervisor may be
among it. Not so for a line that only asks (`whole`): what that one started for its answer ends with it.

The end of the program is taken from the protocol's `process_exited`, not from `Process.wait()`: on this Python
`wait()` returns only once every pipe is closed, so a background descendant that kept stdout (the supervisor that
`claude --bg` may start) would hang the call, and the second `wait()` after a kill would hang with no bound. After
the end, the pipes are read for a short grace; a pipe still held then is drained by the loop and dropped, never left
full (its holder would block), until the holder lets go; the transport is closed at that moment.
"""
from __future__ import annotations

import asyncio                                                               # processes on the event loop
import collections                                                           # a streamed program's lines, in order
import os                                                                    # the PATH's folders; a process that stayed
import signal                                                                # its end
from dataclasses import dataclass                                            # the outcome
from typing import Callable, Mapping, Sequence                               # a line's reader; the line, the environment

from ade.adapters.liveness import alive                                      # whether one is still there

PIPE_GRACE_S = 2.0                                                           # pipes are read this long after the end
STDERR_MAX_BYTES = 64 * 1024                                                 # an error message, not a payload
HELD: set[asyncio.SubprocessTransport] = set()                               # transports whose pipes a descendant holds
STREAM_LINE_MAX_BYTES = 32 * 1024 * 1024                                     # one line of a streamed program, at most
STREAM_END_S = 2.0                                                           # a streamed program is killed this long
                                                                             # after `terminate`
PS = ("ps", "-eo", "pid=,ppid=")                                             # every process, and who started it
PS_S, PS_LINE_MAX_BYTES = 5.0, 256                                           # the whole list's time; one line's bytes
LEFT_S, LOOK_S = 1.0, 0.05                                                   # what is healthy ends with the program
                                                                             # that started it; between two looks


@dataclass(frozen=True)
class Ran:
    """How one program ended."""
    code: int | None                                                         # its exit code; None when killed at the deadline
    stdout: bytes                                                            # up to the bound
    stderr: bytes                                                            # up to `STDERR_MAX_BYTES`
    cut: bool                                                                # stdout passed its bound: the rest was dropped
                                                                             # (`run_by_line`: it did not come whole)


class _Sink:
    """What one pipe printed, kept up to a bound; the rest is dropped (the loop keeps reading, so no writer blocks)."""

    def __init__(self, limit: int):
        """Empty."""
        self.data, self.limit, self.cut, self.closed = bytearray(), limit, False, False  # its whole state

    def take(self, chunk: bytes) -> None:
        """Keep what fits; note a cut; keep nothing once the caller has taken its copy."""
        if self.closed:                                                      # the call already returned
            return                                                           # dropped
        room = self.limit - len(self.data)                                   # what still fits
        self.data += chunk[:max(room, 0)]                                    # kept
        self.cut = self.cut or len(chunk) > room                             # anything beyond was dropped


class _ByLine(_Sink):
    """A stdout handed on a line at a time as it comes, and not kept: the bound is one line's, the whole has none. A
    line with no end is never handed on: the program was stopped in the middle of it."""

    def __init__(self, line_max: int, each: Callable[[bytes], None]):
        """`each` is given every whole line, without its end: of a longer one the first `line_max` bytes."""
        super().__init__(line_max)                                           # what is kept is the line begun
        self._each = each                                                    # who reads them

    def take(self, chunk: bytes) -> None:
        """Hand on every line that ends in this chunk; keep the one begun after them."""
        if self.closed:                                                      # the call already returned
            return                                                           # nobody reads any more
        *ends, begun = chunk.split(b"\n")                                    # each piece but the last ends a line
        for piece in ends:                                                   # in order
            super().take(piece)                                              # the line begun, now whole
            self._each(bytes(self.data))                                     # read
            self.data.clear()                                                # and dropped
        super().take(begun)                                                  # up to the bound


class _Collector(asyncio.SubprocessProtocol):
    """Collects both pipes and tells the program's end apart from the pipes' end."""

    def __init__(self, loop: asyncio.AbstractEventLoop, out: _Sink):
        """Nothing has happened yet; `out` takes what stdout says."""
        self.out, self.err = out, _Sink(STDERR_MAX_BYTES)                    # stdout, stderr
        self.exited, self.drained = loop.create_future(), loop.create_future()  # the program's end; the pipes' end
        self._open = {1, 2}                                                  # pipes still connected

    def pipe_data_received(self, fd: int, data: bytes) -> None:
        """Bytes from stdout (1) or stderr (2)."""
        (self.out if fd == 1 else self.err).take(data)                       # kept or dropped

    def pipe_connection_lost(self, fd: int, exc: Exception | None) -> None:
        """One pipe reached its end; both ended means drained."""
        self._open.discard(fd)                                               # this one is done
        if not self._open and not self.drained.done():                       # both
            self.drained.set_result(None)                                    # drained

    def process_exited(self) -> None:
        """The program ended and was reaped, whatever its pipes do."""
        if not self.exited.done():                                           # once
            self.exited.set_result(None)                                     # ended


async def _end(transport: asyncio.SubprocessTransport, proto: _Collector, timeout_s: float,
               whole: bool = False) -> int | None:
    """The exit code, or None after killing the program at the deadline; a cancelled caller kills it too. `whole`: and
    then all that it started."""
    try:
        await asyncio.wait_for(asyncio.shield(proto.exited), timeout_s)      # the normal end
        return transport.get_returncode()                                    # as the program left
    except (TimeoutError, asyncio.CancelledError) as stop:                   # a hang, or the caller gave up
        started: list[int] = []                                              # nobody asks for them, usually
        try:
            started = await _started_by(transport.get_pid()) if whole else []  # it still stands above them
        finally:                                                             # also when the caller goes meanwhile
            try:
                transport.kill()                                             # the program itself, not its group:
            except ProcessLookupError:                                       # a session supervisor may be in it
                pass                                                         # it ended meanwhile
        await proto.exited                                                   # reaped: no zombie
        await _gone(started)                                                 # and what it left
        if isinstance(stop, asyncio.CancelledError):                         # the caller's cancellation
            raise                                                            # goes on
        return None                                                          # «timed out»


async def above() -> dict[int, int] | None:
    """Every process of this computer → the one that started it, as the system lists them now; None when the list did
    not come whole. Raises `OSError` where there is nobody to ask."""
    found: dict[int, int] = {}

    def each(line: bytes) -> None:
        """One process."""
        words = line.split()
        if len(words) == 2 and all(word.isdigit() for word in words):
            found[int(words[0])] = int(words[1])
    ran = await run_by_line(PS, each, PS_S, PS_LINE_MAX_BYTES)
    return None if ran.cut or ran.code != 0 else found


async def _started_by(pid: int) -> list[int]:
    """The processes that `pid` started, and those that they did; none where the system does not say."""
    try:
        listed = await above() or {}
    except OSError:                                                          # no `ps`, or a system that refuses
        return []
    line = [pid]
    for one in line:                                                         # it grows as it is read
        line += [child for child, parent in listed.items() if parent == one and child not in line]
    return line[1:]


async def _gone(pids: list[int]) -> None:
    """Have these processes ended: each by itself, or after `LEFT_S` by the one signal that a program which stands still
    hears as well (OpenCode's own server for one question, with no file watcher left on the computer: 150 MB each)."""
    try:
        for _ in range(round(LEFT_S / LOOK_S)):                              # a number is not given out again so soon
            if not (pids := [pid for pid in pids if alive(pid)]):            # all of them, usually
                return
            await asyncio.sleep(LOOK_S)
    finally:                                                                 # also when the caller goes meanwhile
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):                    # it ended, or it is not ours to end
                pass


def _close_when_drained(transport: asyncio.SubprocessTransport, proto: _Collector) -> None:
    """Close the transport now if its pipes ended, else when its holder lets go (kept in `HELD` meanwhile)."""
    if proto.drained.done():                                                 # the usual case
        transport.close()                                                    # nothing left open
        return                                                               # done
    HELD.add(transport)                                                      # still read, in the background
    proto.drained.add_done_callback(lambda _: (HELD.discard(transport), transport.close()))  # then closed


def installed(name: str, environ: Mapping[str, str], followed: bool = True) -> str | None:
    """The program a run of `name` with `environ` would start now: in its PATH (`os.defpath` with none, as a run's own
    lookup), each absolute folder in order, the first file of that name that may be executed, its links followed or, not
    `followed`, the path found there as it is; None when none is. Read on the disk: nothing is run."""
    for folder in environ.get("PATH", os.defpath).split(os.pathsep):         # in the order a run looks
        candidate = os.path.join(folder, name)                               # `<folder>/<name>`
        if os.path.isabs(folder) and os.path.isfile(candidate) and os.access(candidate, os.X_OK):  # what would run
            return os.path.realpath(candidate) if followed else candidate    # what it leads to, or itself
    return None                                                              # none on the PATH


async def run(argv: Sequence[str], cwd: str | None, env: Mapping[str, str] | None, timeout_s: float,
              max_bytes: int, whole: bool = False) -> Ran:
    """Run `argv` in `cwd` with `env` (None: inherited). Raises `OSError` (e.g. `FileNotFoundError` naming the
    executable or the folder) when it cannot start; every other end is a `Ran`. `whole`, for a line that only asks: when
    it has to be ended here, what it started ends with it."""
    return (await _run(argv, cwd, env, timeout_s, _Sink(max_bytes), whole))[0]  # kept up to the bound


async def run_by_line(argv: Sequence[str], each: Callable[[bytes], None], timeout_s: float, line_max: int) -> Ran:
    """`run`, in the inherited folder and environment, for a program that lists one thing a line and may list any
    number: `each` is given every whole line as it comes, without its end (of a longer one its first `line_max` bytes),
    and nothing is kept, so only the time bounds the whole. In the answer `stdout` is empty, and `cut` is True when the
    list did not come whole: the program was stopped at the deadline, or its output did not reach its end."""
    ran, ended = await _run(argv, None, None, timeout_s, _ByLine(line_max, each))  # read as it comes
    return Ran(ran.code, b"", ran.stderr, ran.code is None or not ended)     # a line begun is not the caller's


async def _run(argv: Sequence[str], cwd: str | None, env: Mapping[str, str] | None, timeout_s: float,
               out: _Sink, whole: bool = False) -> tuple[Ran, bool]:
    """The one run behind both: its outcome, with what `out` kept, and whether its pipes reached their end."""
    loop = asyncio.get_running_loop()                                        # the loop that reads the pipes
    transport, proto = await loop.subprocess_exec(
        lambda: _Collector(loop, out), *argv, cwd=cwd, env=None if env is None else dict(env),
        stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        start_new_session=True)                                              # no shell, its own session
    try:
        code = await _end(transport, proto, timeout_s, whole)                # bounded
    finally:                                                                 # every path, cancellation included
        await asyncio.wait([proto.drained], timeout=PIPE_GRACE_S)            # pipes end with the program, usually
        _close_when_drained(transport, proto)                                # now, or when the holder lets go
    ran = Ran(code, bytes(proto.out.data), bytes(proto.err.data), proto.out.cut)  # the copies handed out
    proto.out.closed = proto.err.closed = True                               # later bytes are dropped
    return ran, proto.drained.done()                                         # the outcome; False: a pipe is still held


class Failed(RuntimeError):
    """A listing program that ran and gave no readable answer; `raw` is what it printed."""

    def __init__(self, message: str, raw: str):
        """`message` says what failed; `raw` is the output, shown as written."""
        super().__init__(message)                                            # the message
        self.raw = raw                                                       # never hidden


async def output_text(argv: Sequence[str], timeout_s: float, max_bytes: int) -> str | None:
    """The stdout of a program that lists something (`fc-list`, `dconf dump`), as UTF-8 text; None when the
    program itself is missing. Raises `Failed` when it cannot start, fails, hangs, overflows the bound or prints
    something that is not UTF-8: an outside failure never looks like an empty answer."""
    try:
        ran = await run(argv, None, None, timeout_s, max_bytes)              # inherited folder and environment
    except FileNotFoundError as error:                                       # the program is not installed
        if error.filename in (argv[0], None):                                # the program, not something else
            return None                                                      # the caller's «not available»
        raise Failed(f"{argv[0]} could not start: {error}", "") from error   # stated
    except OSError as error:                                                 # there, but cannot run
        raise Failed(f"{argv[0]} could not start: {error}", "") from error   # stated
    raw = ran.stdout.decode("utf-8", "replace")                              # for the message, whatever it is
    if ran.code != 0 or ran.cut:                                             # failed, hung, or too long to trust
        said = ran.stderr.decode("utf-8", "replace").strip()                 # its own words
        raise Failed(f"{argv[0]} failed (exit code {ran.code})" + (f": {said}" if said else ""), raw)
    try:
        return ran.stdout.decode("utf-8")                                    # strict: nothing is guessed
    except UnicodeDecodeError as error:                                      # unreadable output
        raise Failed(f"{argv[0]} printed something that is not UTF-8", raw) from error


class _Lines(asyncio.SubprocessProtocol):
    """A streamed program's stdout cut into lines as it comes, its stderr kept up to a bound, and its end."""

    def __init__(self, loop: asyncio.AbstractEventLoop):
        """Nothing received yet."""
        self.lines: collections.deque[bytes] = collections.deque()           # complete lines not taken yet
        self.partial: list[bytes] = []                                       # the line being received, in pieces
        self.partial_size, self.over, self.out_ended = 0, False, False       # its size; a line past the bound; EOF
        self.err = _Sink(STDERR_MAX_BYTES)                                   # its own words, when it fails
        self.exited = loop.create_future()                                   # the program ended and was reaped
        self.changed = asyncio.Event()                                       # a line, the end of stdout, the exit

    def pipe_data_received(self, fd: int, data: bytes) -> None:
        """Bytes from stdout (1), cut at each line end, or from stderr (2)."""
        if fd != 1:                                                          # its words
            self.err.take(data)                                              # kept up to the bound
            return                                                           # nothing to cut
        *done, rest = data.split(b"\n")                                      # the line ends in this chunk
        if done:                                                             # at least one line ends here
            self.lines.append(b"".join([*self.partial, done[0]]))            # the line begun before ends
            self.lines.extend(done[1:])                                      # whole lines
            self.partial, self.partial_size = [], 0                          # nothing pending
        if rest:                                                             # a line begun, not ended
            self.partial.append(rest)                                        # kept for the next chunk
            self.partial_size += len(rest)                                   # its size so far
        if self.partial_size > STREAM_LINE_MAX_BYTES:                        # a line past the bound
            self.over, self.partial, self.partial_size = True, [], 0         # dropped, and said
        self.changed.set()                                                   # a reader may go on

    def pipe_connection_lost(self, fd: int, exc: Exception | None) -> None:
        """A pipe reached its end; stdout's is the stream's end."""
        if fd == 1:                                                          # stdout
            self.out_ended = True                                            # no more lines
            self.changed.set()                                               # a reader learns it

    def process_exited(self) -> None:
        """The program ended and was reaped, whatever its pipes do."""
        if not self.exited.done():                                           # once
            self.exited.set_result(None)                                     # ended
        self.changed.set()                                                   # a reader may go on


class Streamed:
    """A program started by `stream`: its lines as they come (`line`), its words (`said`), its end (`end`)."""

    def __init__(self, transport: asyncio.SubprocessTransport, proto: _Lines, name: str):
        """Running; `name` names it in a refusal."""
        self._transport, self._proto, self._name = transport, proto, name    # the process, its pipes, its name
        self._ended = False                                                  # `end` not called yet

    @property
    def pid(self) -> int:
        """Its process id."""
        return self._transport.get_pid()                                     # as started

    async def line(self) -> bytes | None:
        """The next line of its stdout, without its end; None once stdout ended. Raises `Failed` for a line past
        `STREAM_LINE_MAX_BYTES` (dropped, never held)."""
        while True:                                                          # until a line or the end
            if self._proto.lines:                                            # one is waiting
                return self._proto.lines.popleft()                           # in order
            if self._proto.over:                                             # one was too long
                raise Failed(f"{self._name} printed a line over {STREAM_LINE_MAX_BYTES} bytes", self.said())
            if self._proto.out_ended:                                        # nothing more will come
                return None                                                  # the end
            self._proto.changed.clear()                                      # no yield before the wait: no race
            await self._proto.changed.wait()                                 # the next chunk, EOF or exit

    def said(self) -> str:
        """What it wrote on stderr so far (up to the bound), as text."""
        return bytes(self._proto.err.data).decode("utf-8", "replace").strip()  # its own words

    async def end(self) -> int | None:
        """End it: close its input, then `terminate`, then `kill` after `STREAM_END_S`; reaped either way, the
        transport closed. Its exit code, None when killed by a signal. Calling it again only answers the code."""
        if not self._ended:                                                  # the first call
            self._ended = True                                               # once
            try:
                await self._stop()                                           # input, terminate, kill
            finally:                                                         # cancelled too
                self._transport.close()                                      # kills a program still running; pipes shut
        code = self._transport.get_returncode()                              # as it left
        return code if code is not None and code >= 0 else None              # a signal is no code

    async def _stop(self) -> None:
        """Close its input, then `terminate`, then `kill` after the bound; wait for it to be reaped."""
        stdin = self._transport.get_pipe_transport(0)                        # its input
        if stdin is not None:                                                # still open
            stdin.close()                                                    # a helper that reads it ends by itself
        if self._proto.exited.done():                                        # already gone
            return                                                           # reaped
        try:
            self._transport.terminate()                                      # SIGTERM
        except ProcessLookupError:                                           # it ended meanwhile
            pass                                                             # reaped below
        try:
            await asyncio.wait_for(asyncio.shield(self._proto.exited), STREAM_END_S)  # the usual end
        except TimeoutError:                                                 # it ignored the signal
            try:
                self._transport.kill()                                       # SIGKILL
            except ProcessLookupError:                                       # it ended meanwhile
                pass                                                         # reaped below
            await self._proto.exited                                         # reaped: no zombie


async def stream(argv: Sequence[str], cwd: str | None, env: Mapping[str, str] | None) -> Streamed:
    """Start `argv` in `cwd` with `env` (None: inherited), in a session of its own, with its three pipes; its lines
    are read as they come. Raises `OSError` when it cannot start. The caller ends it with `Streamed.end`."""
    loop = asyncio.get_running_loop()                                        # the loop that reads the pipes
    transport, proto = await loop.subprocess_exec(
        lambda: _Lines(loop), *argv, cwd=cwd, env=None if env is None else dict(env),
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        start_new_session=True)                                              # no shell, its own session
    return Streamed(transport, proto, argv[0])                               # running
