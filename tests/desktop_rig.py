"""Shared by the tests of the app that starts with the desktop, without a window.

Every such test runs in folders of its own: `HOME` and the three XDG folders point under the test's
`tmp_path` before anything reads them, so no test can reach the person's backend, control file or autostart folder.
A child process gets an explicit environment built here (the PATH, the failing `claude` of `tests/conftest.py`
first, and those folders), never this process's as it is. Waits are bounded at 30 s and an end state is read after
the process exited.
"""
from __future__ import annotations

import asyncio                                                               # the fake app's process
import os                                                                    # the PATH a child gets
import signal                                                                # how a fake app is ended
import sys                                                                   # this interpreter
import time                                                                  # a bounded wait
import subprocess                                                            # `lsof`, where there is no `/proc`
import tempfile                                                              # a scratch home for `reads_runtime`
from pathlib import Path                                                     # folders

from ade.adapters import hosted                                              # the host's own reader of the folders
from ade.adapters.clock import Clock                                         # `host_backend_end`
from ade.adapters.control_file import FILE_NAME                              # the control file's name
from ade.adapters.env import AppDirs                                         # the app's folders

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
FOLDERS = {"HOME": "home", "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data", "XDG_RUNTIME_DIR": "run"}
BOUND_S = 30.0                                                               # a start on a loaded machine stays under it
ADDRESS = "ADDRESS "                                                         # the fake app's line when a window opens


def own_folders(monkeypatch, root: Path) -> "dict[str, str]":
    """Point `HOME` and the XDG folders at folders under `root` (not made: what writes makes them) and drop the
    calling session's id and Claude Code's config variable; the values set, by name."""
    values = {name: str(root / folder) for name, folder in FOLDERS.items()}  # the test's own
    for name, value in values.items():                                       # each variable
        monkeypatch.setenv(name, value)                                      # restored after the test
    for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CONFIG_DIR"):             # a script, with no config of its own
        monkeypatch.delenv(name, raising=False)                              # restored after the test
    return values                                                            # read by the test


def child_env(folders: "dict[str, str]") -> "dict[str, str]":
    """A child's whole environment: the PATH (the failing `claude` first) and the test's folders; nothing else."""
    return {"PATH": os.environ["PATH"], **folders}                           # explicit, never os.environ as it is


def app_dirs(folders: "dict[str, str]") -> AppDirs:
    """The app's folders over these variables, as the host's own reader names them (the XDG folders on one host,
    `$HOME/Library/Application Support/haides` on the other, which reads no `XDG_*` variable)."""
    return hosted.env(folders).app_dirs()                                    # never rebuilt from the names here


def control_path(folders: "dict[str, str]") -> Path:
    """Where a backend over these folders writes its control file: the runtime folder the host reads."""
    return app_dirs(folders).runtime / FILE_NAME                             # its usual place on this host


def reads_runtime(runtime: Path, scratch: Path) -> "dict[str, str]":
    """An environment under which the host's reader names `runtime` as its runtime folder: the XDG variables where
    the host reads them; otherwise a home under `scratch` whose app folder is a link to `runtime`."""
    xdg = {"XDG_RUNTIME_DIR": str(runtime.parent)}                           # `<run>/haides`, as the first host reads
    if hosted.env({"HOME": str(scratch), **xdg}).app_dirs().runtime == runtime:  # this host reads it
        return xdg                                                           # as it is
    home = Path(tempfile.mkdtemp(dir=scratch))                               # the person's home, made up
    folder = app_dirs({"HOME": str(home)}).runtime                           # the folder the host reads there
    folder.parent.mkdir(parents=True)                                        # `Library/Application Support`
    folder.symlink_to(runtime, target_is_directory=True)                     # the one folder both sides meet in
    return {"HOME": str(home)}                                               # the host reads nothing else


def host_backend_end() -> type:
    """The class `hosted.backend_end` builds on this host (read before a test puts its own in its place)."""
    return type(hosted.backend_end(Clock()))                                 # `BackendEnd`, or the second host's


def replace_backend_end(monkeypatch, make) -> None:
    """Put `make` where `hosted` builds the end of the backend, whichever host's class it reads by name."""
    for name in ("BackendEnd", "MacBackendEnd"):                             # each host reads its own name
        monkeypatch.setattr(hosted, name, make)                              # restored after the test


def stdio_targets(pid: int) -> "list[str]":
    """What descriptors 0, 1 and 2 of process `pid` are open on, by name (`/proc/<pid>/fd` where there is one,
    `lsof` where there is not)."""
    if Path("/proc/self/fd").exists():                                       # the kernel says it
        return [os.readlink(f"/proc/{pid}/fd/{n}") for n in (0, 1, 2)]       # one link each
    out = subprocess.run(["lsof", "-a", "-p", str(pid), "-d", "0,1,2", "-Fn"], capture_output=True, text=True,
                         check=False).stdout                                 # `f<fd>` then `n<name>` per descriptor
    return [line[1:] for line in out.splitlines() if line.startswith("n")]   # the names, in descriptor order


def open_descriptors() -> "set[str]":
    """The descriptors this process holds open, by number (`/proc/self/fd` where there is one, `/dev/fd` where not)."""
    folder = "/proc/self/fd" if Path("/proc/self/fd").exists() else "/dev/fd"  # one entry per descriptor in either
    return set(os.listdir(folder))                                           # listing opens one itself: callers compare sets


async def fake_app(env: "dict[str, str]", *scenes: str):
    """The fake app with these scenes, in the repository's root, with `env` alone; its output and error piped."""
    args = [arg for scene in scenes for arg in ("--scene", scene)]           # each scene asked for
    return await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", *args, cwd=str(REPO),
                                                env=env, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.PIPE)  # nothing inherited but the cwd


async def line(stream) -> str:
    """The next line of a stream, within the bound."""
    return (await asyncio.wait_for(stream.readline(), BOUND_S)).decode().rstrip("\n")  # a failure, not a hang


async def appears(path: Path, bound_s: float = BOUND_S) -> bool:
    """True once `path` exists, within `bound_s`."""
    end = time.monotonic() + bound_s                                         # bounded
    while time.monotonic() < end and not path.exists():                      # not yet
        await asyncio.sleep(0.05)                                            # a pause
    return path.exists()                                                     # seen, or not


async def ended(app, sig: int = signal.SIGTERM) -> "tuple[int, str, str]":
    """Send `sig` to the fake app (by its pid: never another worker's), then its exit code and the rest of its
    standard output and error, read after it exited."""
    app.send_signal(sig)                                                     # this run's own process
    out, err = await asyncio.wait_for(app.communicate(), BOUND_S)            # whole, after the end
    return app.returncode, out.decode(), err.decode()                        # read by the test


async def never_left(app) -> None:
    """A fake app still running at the end of a test is killed and reaped."""
    if app.returncode is None:                                               # still there
        app.kill()                                                           # this run's own process
        await app.wait()                                                     # reaped


def reaped(pid: int, bound_s: float = BOUND_S) -> "int | None":
    """Wait for a child of this process (started by an adapter here) to end: its exit status as `waitpid` gives it,
    or None when another reaper took it first."""
    end = time.monotonic() + bound_s                                         # bounded
    while time.monotonic() < end:                                            # not yet
        try:
            done, status = os.waitpid(pid, os.WNOHANG)                       # without blocking
        except ChildProcessError:                                            # reaped elsewhere (subprocess's own list)
            return None                                                      # ended all the same
        if done:                                                             # ended now
            return os.waitstatus_to_exitcode(status)                         # -15 for a SIGTERM
        time.sleep(0.05)                                                     # a pause
    raise TimeoutError(f"process {pid} did not end within {bound_s} s")     # a failure, not a hang
