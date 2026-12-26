"""One outside program run on the third host: `_process.run` and `_process.stream` with the same answers, and a start of
that system's kind.

- **By its full path.** The system looks a bare name up in its own way, beside this program and in the current folder
  first, and never in the PATH an environment is given
  (https://docs.python.org/3.14/library/subprocess.html#subprocess.Popen). So the name is looked up here, in the
  absolute folders of that PATH, as `<name>.exe`: a checkout that holds a `git.exe` is never asked.
- **Never a script.** A batch file reads its arguments as commands, a prompt among them
  (https://docs.python.org/3.14/library/subprocess.html#security-considerations). Where a script alone has the name, it
  is refused; but for one that npm wrote (`codex.cmd`), what it starts is read from it (`npm_script`) and started in its
  place, at each start again, the arguments as they are.
- **Apart.** No window is opened for it, and no Ctrl+C of this program's console reaches it: a session of its own is
  what the first host gives (https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags).
- **With a whole environment** (`env.complete`): one without `SYSTEMROOT` loads no network library.
- **A start that fails is an error, never a box.** For a file that is no program, or another machine's, the system puts
  a box on the screen, and the start returns when somebody has answered it: the loop would stand still at every read of
  the list (measured on GitHub's Windows Server 2025, `tests/windows/real_pty_bridge.py`). `NO_BOX` turns that off for
  the thread that starts, and what is started does not inherit it
  (https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-setthreaderrormode).
- **A file that is no program is said in this app's words.** The system's sentence for one keeps `%1` where the file's
  name belongs, and Python gives it as it is. `starting` names the file, for both ways of starting a program here.
- **Two starts, never one with a switch.** `_read` puts a job that only keeps track round one of Claude Code's lines
  that read (`READS`, a closed list), so that a `git.exe` it left behind is ended instead of holding a pipe for ever,
  and round a line of another CLI that only asks (`whole`), whose own server is ended with it when it must be ended.
  `_plain` is every other start, and knows no job: a launch or a resume must outlive this app, whatever happens here.
"""
from __future__ import annotations

import asyncio                                                               # processes on the event loop
import contextlib                                                            # what is said of a start that fails
import errno                                                                 # how a refusal is numbered
import os                                                                    # the PATH's folders
from typing import Iterator, Mapping, Sequence                               # a start; the line, the environment

from ade.adapters import _process                                            # the first host's collector and its end
from ade.adapters._process import Ran, Streamed                              # the two answers
from ade.adapters.claude.cli import EXECUTABLE, LIST_ARGS, LOGIN_ARGS, VERSION_ARGS  # the lines that only read
from ade.adapters.env import Env                                             # this process's own environment
from ade.adapters.windows import job, npm_script, winapi                     # what a run left; npm's; the start's flags
from ade.adapters.windows.env import complete                                # what a program can be started with

EXE, SCRIPTS = ".exe", (".cmd", ".bat", ".ps1")                              # a program; what is never run in its place
SCRIPT = "a script, not a program: a script could read a prompt as commands"  # said of one
NODE = "node"                                                                # what most of npm's scripts start
APART = {"creationflags": winapi.CREATE_NEW_PROCESS_GROUP | winapi.CREATE_NO_WINDOW}  # of every start here
READS = frozenset({(EXECUTABLE, *LIST_ARGS), (EXECUTABLE, *VERSION_ARGS), (EXECUTABLE, *LOGIN_ARGS)})  # Claude Code's
LEFT_S = 0.5                                                                 # after its end a run's pipes close at once
NOT_RUN = "not a program this computer can run"                              # said of a file, its path after it
# The system's numbers whose sentence is about a file it cannot run, each with `%1` for its name:
# https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-
NO_PROGRAM = frozenset({129, 182, *range(188, 196), 198, 201, 202, 216})     # 193 and 216 are the two seen


async def run(argv: Sequence[str], cwd: str | None, env: Mapping[str, str] | None, timeout_s: float,
              max_bytes: int, whole: bool = False) -> Ran:
    """As `_process.run`. Raises `OSError` when the program cannot start: `FileNotFoundError` naming it when no folder
    of the PATH has it, `PermissionError` when what is there is a script that npm did not write."""
    start = _read if whole or tuple(argv) in READS else _plain               # what only asks, or anything else
    return await start(argv, cwd, env, timeout_s, max_bytes)                 # one of the two


async def stream(argv: Sequence[str], cwd: str | None, env: Mapping[str, str] | None) -> Streamed:
    """As `_process.stream`: the program with its three pipes, its lines read as they come."""
    loop = asyncio.get_running_loop()                                        # the loop that reads the pipes
    transport, proto = await _started(lambda: _process._Lines(loop), argv, cwd, env, asyncio.subprocess.PIPE)
    return Streamed(transport, proto, argv[0])                               # running


def program(name: str, environ: Mapping[str, str]) -> str:
    """The full path of the program `name` in the absolute folders of `environ`'s PATH, in order; where there is none,
    of the script that npm wrote for it (`line` says what that starts); a name that is a path already is given back."""
    if os.path.dirname(name):                                                # the caller knows which one
        return name                                                          # as given
    own = _first((name if name.lower().endswith(EXE) else name + EXE,), environ)  # what the system runs
    if own is not None:                                                      # there
        return own                                                           # the one that runs
    script = _first([name + end for end in SCRIPTS], environ)                # the answer there, where no program is
    if script is None:                                                       # as a run says it on the first host
        raise FileNotFoundError(errno.ENOENT, "no such program on the PATH", name)
    if npm_script.behind(script) is None:                                    # nobody knows what it does
        raise PermissionError(errno.EACCES, SCRIPT, script)                  # never run
    return script                                                            # a name for what it starts


def line(argv: Sequence[str], environ: Mapping[str, str]) -> tuple[str, ...]:
    """`argv` as it is started: its program by its full path (`program`), its arguments as they are. For a script of
    npm's, what that starts now stands in its place: the package's program, or Node.js, its options and the package's
    file. Any other script is refused, given by its path too."""
    found = program(argv[0], environ)                                        # on the disk, at each start
    if not found.lower().endswith(SCRIPTS):                                  # a program
        return (found, *argv[1:])                                            # itself
    begun = npm_script.behind(found)                                         # as it stands now: an update moves it
    if begun is None:                                                        # not npm's
        raise PermissionError(errno.EACCES, SCRIPT, found)                   # never run
    if begun.options is None:                                                # the package's own program
        return (begun.file, *argv[1:])                                       # as the script starts it
    beside = os.path.join(os.path.dirname(found), NODE + EXE)                # where the script looks first
    node = beside if os.path.isfile(beside) else _first((NODE + EXE,), environ)  # then on the PATH
    if node is None:                                                         # a run says what is missing
        raise FileNotFoundError(errno.ENOENT, "no such program on the PATH", NODE)
    return (node, *begun.options, begun.file, *argv[1:])                     # the script's own order


def _first(names: Sequence[str], environ: Mapping[str, str]) -> str | None:
    """The first file with one of these names in the absolute folders of `environ`'s PATH, folder by folder; None when
    no folder has one."""
    for part in environ.get("PATH", "").split(os.pathsep):                   # in the person's order
        folder = part.strip('"')                                             # one may stand in quotes
        for name in names if os.path.isabs(folder) else ():                  # never the current folder
            if os.path.isfile(found := os.path.join(folder, name)):          # there
                return found                                                 # no later one is asked
    return None                                                              # nowhere


@contextlib.contextmanager
def starting(path: str) -> Iterator[None]:
    """A start of the program `path`: one that fails because the file is no program, or another machine's, raises an
    `OSError` whose words name it, as the callers say them; every other failure is raised as it is."""
    try:
        yield                                                                # it starts
    except OSError as error:                                                 # it did not
        if winapi.code(error) not in NO_PROGRAM:                             # the system's words are whole
            raise                                                            # as they are
        raise OSError(errno.ENOEXEC, f"{NOT_RUN}: {path}") from error        # the first host's number for the same


def installed(name: str, environ: Mapping[str, str], followed: bool = True) -> str | None:
    """The program that a run of `name` would start now, its links followed, or not `followed` its path as it is found
    (for a CLI that npm installed: npm's script, which `run` and a terminal take for what it starts); None when there is
    none, or another script alone. Read on the disk: nothing is run."""
    try:
        found = program(name, environ)                                       # as a run looks for it
        return os.path.realpath(line((found,), environ)[-1]) if followed else found  # as the disk has it
    except OSError:                                                          # nowhere, or never run
        return None                                                          # a run says which of the two


async def _plain(argv: Sequence[str], cwd: str | None, env: Mapping[str, str] | None, timeout_s: float,
                 max_bytes: int) -> Ran:
    """A run that nothing here keeps track of: a launch, a resume, a stop, git, any other program."""
    loop = asyncio.get_running_loop()                                        # the loop that reads the pipes
    transport, proto = await _started(lambda: _process._Collector(loop, _process._Sink(max_bytes)),
                                      argv, cwd, env,
                                      asyncio.subprocess.DEVNULL)            # its input is empty
    return await _collected(transport, proto, timeout_s, None)               # to its end


async def _read(argv: Sequence[str], cwd: str | None, env: Mapping[str, str] | None, timeout_s: float,
                max_bytes: int) -> Ran:
    """A run of a line that only asks, tracked: what it leaves behind is ended when it holds the run's pipes, and when
    the line itself had to be ended."""
    loop = asyncio.get_running_loop()                                        # the loop that reads the pipes
    transport, proto = await _started(lambda: _process._Collector(loop, _process._Sink(max_bytes)),
                                      argv, cwd, env,
                                      asyncio.subprocess.DEVNULL)            # its input is empty
    return await _collected(transport, proto, timeout_s, job.track(transport.get_pid()))  # right after its start


async def _started(protocol, argv: Sequence[str], cwd: str | None, env: Mapping[str, str] | None,
                   stdin: int) -> tuple[asyncio.SubprocessTransport, asyncio.SubprocessProtocol]:
    """`argv` started apart, by its full path, its output and its errors read by `protocol`."""
    given = None if env is None else complete(env)                           # None: this process's own, whole already
    whole = await asyncio.to_thread(line, argv, Env().environment() if given is None else given)  # the disk
    winapi.SetThreadErrorMode(winapi.NO_BOX, None)                           # the loop's thread, which starts it now
    with starting(whole[0]):                                                 # a failure names the file
        return await asyncio.get_running_loop().subprocess_exec(
            protocol, *whole, cwd=cwd, env=given, stdin=stdin, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, **APART)                         # no shell, ever


async def _collected(transport: asyncio.SubprocessTransport, proto: _process._Collector, timeout_s: float,
                     tracked: job.Job | None) -> Ran:
    """The end of a run and what it printed, as `_process.run` gives them."""
    code = None                                                              # as for one whose caller gives up
    try:
        code = await _process._end(transport, proto, timeout_s)              # bounded
    finally:                                                                 # every path, cancellation included
        if tracked is not None:                                              # it only asked
            await _left(proto, tracked, code is None)                        # what it started, and nobody waits for
        await asyncio.wait([proto.drained], timeout=_process.PIPE_GRACE_S)   # pipes end with the program, usually
        _process._close_when_drained(transport, proto)                       # now, or when the holder lets go
    ran = Ran(code, bytes(proto.out.data), bytes(proto.err.data), proto.out.cut)  # the copies handed out
    proto.out.closed = proto.err.closed = True                               # later bytes are dropped
    return ran                                                               # the outcome


async def _left(proto: _process._Collector, tracked: job.Job, ended: bool) -> None:
    """End what a line left behind, when it holds the line's pipes or the line was `ended` here; then forget the job."""
    try:
        if ended:                                                            # what is healthy ends by itself with it
            await asyncio.sleep(LEFT_S)
        else:                                                                # nobody holds them, usually
            await asyncio.wait([proto.drained], timeout=LEFT_S)
        if ended or not proto.drained.done():                                # somebody does
            tracked.end_left(EXECUTABLE + EXE)                               # but never Claude Code's own program
    finally:
        tracked.close()                                                      # nobody is ended by this
