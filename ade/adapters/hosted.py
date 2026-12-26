"""The one place where the host chooses a half (guard: the only importer of `adapters/host`): one table, a row per part
of the app that asks something of the system, a cell per host; then one small function per row, by which the launcher,
the client and the two entry points get what the table gives for the host this process runs on, or for the one a check
forces with the last argument.

A cell is `SAME` (the first host's half serves there too), a half of its own as `<module>:<name>` under `ade.adapters`,
imported only when that host is asked, or None: no half yet, and the row refuses by name (`adapters/refusal`) with the
error its callers already say in words. A half is added by its module and its cell here, and by nothing else.

On the first host each answer is today's class or function, built with today's arguments and read by its name at each
call (never kept in a default argument), so that a check may put its own in its place. The launcher's other adapters
are the same on every host: `EVERYWHERE` lists them (the names of `launcher.Adapters`' fields) under the reason.
"""
from __future__ import annotations

import importlib                                                             # another host's half, on that host alone
from dataclasses import dataclass                                            # a row
from pathlib import Path                                                     # the client's launcher's folder
from typing import Any, Awaitable, Callable, Mapping, Sequence               # the first halves; an environment; a line

from ade.adapters import _process, control_file, liveness, login_env, stop_signals  # modules whose function is a row
from ade.adapters import backend_start as apart
from ade.adapters import browser as browsers
from ade.adapters import client_launcher as client_file
from ade.adapters import env as environment
from ade.adapters import host as hosts                                       # the host's name, read here only
from ade.adapters import self_exec                                           # whether the app is packaged
from ade.adapters._process import Ran, Streamed                              # how a program's run is answered
from ade.adapters.attach_clients import AttachClients                        # the first host's halves, and their errors
from ade.adapters.autostart import Autostart, AutostartRefused
from ade.adapters.backend_end import BackendEnd
from ade.adapters.backend_start import BackendStart
from ade.adapters.browser import Browser, BrowserError
from ade.adapters.cli_lines import CliLines
from ade.adapters.client_launcher import Outcome
from ade.adapters.clock import Clock
from ade.adapters.control_file import Claim
from ade.adapters.default_app import DefaultApp, DefaultAppError
from ade.adapters.env import Env
from ade.adapters.file_manager import FileManager, FileManagerError
from ade.adapters.folder_dialog import FolderDialog
from ade.adapters.font_lister import FontLister, FontListError
from ade.adapters.fs_reader import FsReader
from ade.adapters.git_reader import GitProgram
from ade.adapters.log import Log
from ade.adapters.outlive import Outlive
from ade.adapters.parent_link import ParentLink
from ade.adapters.parents import Parents
from ade.adapters.peer import PeerReader
from ade.adapters.process_end import ProcessEnd
from ade.adapters.pty_bridge import Pty
from ade.adapters.refusal import Refused, missing                            # what stands where there is no half
from ade.adapters.terminal_profiles import TerminalProfiles                  # and the terminal's colour profiles

SAME = "="                                                                   # a cell: the first host's half serves there


@dataclass(frozen=True)
class Port:
    """One row: who serves a part of the app on each host, and what is said where nobody does yet."""
    first: Callable[[], Any]                                                 # today's class or function, by its name
    second: str | None                                                       # the second host's cell
    third: str | None                                                        # the third host's cell
    what: str = ""                                                           # what a None cell refuses, in the sentence
    refuses: tuple[str, ...] = ()                                            # by which methods; (): it is a function
    says: Callable[[str], object] = Refused                                  # its error, or the answer its callers read


# Where the second host's cell is `SAME`, all that the first host's half asks of its system is documented for that one
# too: by Python's library for every Unix (locks, signals, sessions, pipes, a pty's pair, the flags of `os.open`,
# `/bin/sh`), or by the program's own manual (`ps -ww`, `-e`, `-o`, `-p` with `pid=,args=`; `env -0`; a login shell's
# `-l -i -c`).
PORTS: Mapping[str, Port] = {
    # the person's folders and environment, and the disk
    "env": Port(lambda: Env, "macos.env:MacEnv", "windows.env:WinEnv"),
    "clean_library_path": Port(lambda: environment.clean_library_path, "macos.env:clean_library_path",
                               "windows.env:clean_library_path"),
    "login_environment": Port(lambda: login_env.login_environment, SAME, "windows.env:login_environment"),
    "fs": Port(lambda: FsReader, "macos.files:MacFsReader", "windows.files:WinFsReader"),
    # the programs the app runs
    "run": Port(lambda: _process.run, SAME, "windows.run:run"),
    "stream": Port(lambda: _process.stream, SAME, "windows.run:stream"),
    "installed": Port(lambda: _process.installed, SAME, "windows.run:installed"),
    "git_program": Port(lambda: GitProgram, "macos.git_program:MacGitProgram", SAME),
    # terminals, and the processes in them
    "new_pty": Port(lambda: Pty, SAME, "windows.pty_bridge:WinPty"),
    "clients": Port(lambda: AttachClients, SAME, "attach_clients:NoProcessList"),
    "parents": Port(lambda: Parents, SAME, "windows.parents:WinParents"),
    "process_end": Port(lambda: ProcessEnd, SAME, None, "ending a session of another terminal", ("hang_up",)),
    "outlive": Port(lambda: Outlive, SAME, SAME),
    # the backend's own life: who may ask it, one per person, its start and its end
    "peer": Port(lambda: PeerReader, "macos.peer:MacPeerReader", "windows.peer:WinPeerReader"),
    "claim": Port(lambda: control_file.claim, SAME, "windows.claim:claim"),
    "alive": Port(lambda: liveness.alive, SAME, "windows.process:alive"),
    "on_stop_signal": Port(lambda: stop_signals.on_stop_signal, SAME, "windows.signals:on_stop_signal"),
    "parent": Port(lambda: ParentLink, SAME, "windows.parent_link:WinParentLink"),
    "backend_start": Port(lambda: BackendStart, SAME, "windows.backend_start:WinBackendStart"),
    "leads_its_session": Port(lambda: apart.leads_its_session, SAME, "windows.backend_start:leads_its_session"),
    "backend_end": Port(lambda: BackendEnd, "macos.backend_end:MacBackendEnd", "windows.backend_end:WinBackendEnd",
                        "stopping the backend", ("end",)),
    "client_launcher": Port(lambda: client_file.write, SAME, "windows.client_launcher:write"),
    # the desktop
    "autostart": Port(lambda: Autostart, "macos.autostart:MacAutostart", None, "starting with the desktop",
                      ("path", "read", "status", "said", "on", "off"), AutostartRefused),
    "browser": Port(lambda: Browser, "macos.browser:MacBrowser", "windows.desktop:WinBrowser", "opening an address",
                    ("open_window",), BrowserError),
    "address_opener": Port(lambda: browsers.open_default, "macos.browser:open_default", "windows.desktop:open_default",
                           "opening an address", says=BrowserError),
    "file_manager": Port(lambda: FileManager, "macos.desktop:MacFileManager", "windows.desktop:WinFileManager",
                         "showing a file in its folder", ("reveal",), FileManagerError),
    "default_app": Port(lambda: DefaultApp, "macos.default_app:MacDefaultApp", "windows.desktop:WinDefaultApp",
                        "opening a file with its program", ("open",), DefaultAppError),
    "dialog": Port(lambda: FolderDialog, "macos.folder_dialog:MacFolderDialog", SAME),  # none where its helper is missing
    "profiles": Port(lambda: TerminalProfiles, "terminal_profiles:NoProfiles", "terminal_profiles:NoProfiles"),
    "fonts": Port(lambda: FontLister, "macos.fonts:MacFontLister", "windows.desktop:WinFontLister",
                  "the list of the installed fonts", ("monospace_families", "system_monospace"),
                  lambda why: FontListError(why, "")),
}
EVERYWHERE: Mapping[str, str] = {                                            # why one serves every host → which adapters
    "the interpreter's own clocks": "clock",
    "a file in the folders `env` gives": "log store seen diff_seen ready groups lead lines carry first record added places "
                                         "starts control",  # its claim is a row
    "files read in the folder `env` gives": "transcripts forks",
    "a program found on the PATH `env` gives, started by `run`": "cli git accounts",
    "files in the folders `env` gives, short lines started by `run`, and `outlive`, a row of its own": "held",
    "text, coloured in Python": "highlighter",
    "a library with a half of its own per system, its helper started by `stream`, and a slow poll beside it": "watch",
}


def half(name: str, host: str | None = None) -> Any:
    """The class or the function that serves the row `name` on `host` (None: the host this process runs on): the first
    host's, another host's own, imported now, or the first host's with its calls refused by name."""
    port, asked = PORTS[name], hosts.host() if host is None else host        # the row; the host, read at each call
    cell = {hosts.MACOS: port.second, hosts.WINDOWS: port.third}.get(asked, SAME)  # every other name is the first host
    if cell == SAME:                                                         # the first host, or one served like it
        return port.first()                                                  # today's, by its name
    if cell is None:                                                         # nobody serves it there yet
        return missing(port.first(), port.what, port.refuses, port.says)     # refused by name
    module, _, attribute = cell.partition(":")                               # where that host's half is
    return getattr(importlib.import_module(f"ade.adapters.{module}"), attribute)  # loaded on that host alone


def name(host: str | None = None) -> str:
    """The system's name, for the rules that read its paths and its keys (`model.path_form`, `model.keymap_hosts`)."""
    return hosts.host() if host is None else host                            # one of the three


def env(environ: Mapping[str, str] | None = None, host: str | None = None) -> Env:
    """The environment reader over `environ` (None: the process's own), handed on unchanged."""
    return half("env", host)(environ)                                        # the folders and the shell differ


def clean_library_path(host: str | None = None) -> None:
    """Packaged: the process's own environment put back as its parent gave it; from source nothing is asked."""
    if self_exec.is_packaged():                                              # a bootloader ran before this
        half("clean_library_path", host)()                                   # what that host's bootloader changed


async def login_environment(shell: str, own: Mapping[str, str], log: Log, host: str | None = None) -> dict[str, str]:
    """`own` (the process's environment) merged with what the person's login shell `shell` prints."""
    return await half("login_environment", host)(shell, own, log)            # one bounded run


def fs(host: str | None = None) -> FsReader:
    """The disk, read-only."""
    return half("fs", host)()                                                # one for every use case


def run(host: str | None = None) -> Callable[..., Awaitable[Ran]]:
    """What runs one program to its end, bounded: the function itself."""
    return half("run", host)                                                 # called by the adapters that run one


def stream(host: str | None = None) -> Callable[..., Awaitable[Streamed]]:
    """What starts a program whose lines are read as they come: the function itself."""
    return half("stream", host)                                              # called by the watcher


def installed(host: str | None = None) -> Callable[..., str | None]:
    """What says which program a name stands for, a link followed or not: the function itself."""
    return half("installed", host)                                           # on the PATH of an environment


def git_program(host: str | None = None) -> GitProgram:
    """What says which program stands for git."""
    return half("git_program", host)()                                       # nothing asked yet


def new_pty(host: str | None = None) -> Callable[[], Pty]:
    """What makes one unopened pty per attach, launch or shell: the class itself."""
    return half("new_pty", host)                                             # called by the use cases


def clients(log: Log, host: str | None = None) -> AttachClients:
    """Who else attaches to a session."""
    return half("clients", host)(log)                                        # the process list, or none


def parents(log: Log, host: str | None = None) -> Parents:
    """Which processes started a program."""
    return half("parents", host)(log)                                        # the process list


def process_end(log: Log, host: str | None = None) -> ProcessEnd:
    """The hang-up of a session of another terminal."""
    return half("process_end", host)(log)                                    # after its refusals


def outlive(lines: CliLines, host: str | None = None) -> Outlive:
    """What starts a CLI's server so that it goes on without the app; `lines` runs its line."""
    return half("outlive", host)(lines)                                      # built, nothing run yet


def peer(host: str | None = None) -> PeerReader:
    """The reader of who owns a connection's client end."""
    return half("peer", host)()                                              # the kernel's tables, or a refusal


def claim(env: Env, host: str | None = None) -> Claim | None:
    """The runtime folder claimed for one backend, or None when another holds it."""
    return half("claim", host)(env)                                          # held until released


def alive(pid: int, host: str | None = None) -> bool:
    """True while a process of this account has the number `pid`."""
    return half("alive", host)(pid)                                          # asks, sends nothing


def on_stop_signal(callback: Callable[[], None], host: str | None = None) -> None:
    """Call `callback` on the running loop when the person or the system asks the backend to end."""
    half("on_stop_signal", host)(callback)                                   # from now on


def parent(log: Log, host: str | None = None) -> ParentLink:
    """The lines between the backend and the window that started it."""
    return half("parent", host)(log)                                         # standard input and output


def backend_start(host: str | None = None) -> BackendStart:
    """The start of a backend with no window, apart from this terminal."""
    return half("backend_start", host)()                                     # this program, by this interpreter


def leads_its_session(host: str | None = None) -> bool:
    """True when this process was started apart already: there is no terminal to leave."""
    return half("leads_its_session", host)()                                 # asked of the system


def backend_end(clock: Clock, host: str | None = None) -> BackendEnd:
    """The end of the running backend (`--stop`), bounded on `clock`."""
    return half("backend_end", host)(clock)                                  # its proofs and signal, or a refusal


def client_launcher(folder: Path, argv: Sequence[str] | None, host: str | None = None) -> Outcome:
    """The client's launcher written in `folder` for the line `argv`, and how it went."""
    return half("client_launcher", host)(folder, argv)                       # never raises


def autostart(env: Env, host: str | None = None) -> Autostart:
    """The entry that starts the backend with the desktop."""
    return half("autostart", host)(env)                                      # nothing written yet


def browser(host: str | None = None) -> Browser:
    """What opens a window on an address."""
    return half("browser", host)()                                           # nothing started yet


def address_opener(host: str | None = None) -> Callable[[str], None]:
    """What opens an outside address in the person's default browser, for the window's own mode."""
    return half("address_opener", host)                                      # the function itself


def file_manager(home: str, host: str | None = None) -> FileManager:
    """What shows a path in the person's file manager; a `~/…` path is read from `home`."""
    return half("file_manager", host)(home)                                  # nothing started yet


def default_app(host: str | None = None) -> DefaultApp:
    """What opens a file with the person's default program."""
    return half("default_app", host)()                                       # nothing started yet


def dialog(log: Log, host: str | None = None) -> FolderDialog:
    """The system's folder dialog."""
    return half("dialog", host)(log)                                         # nothing started yet


def profiles(host: str | None = None) -> TerminalProfiles:
    """The reader of GNOME Terminal's colour profiles; none, and nobody asked, on a system that has no such terminal."""
    return half("profiles", host)()                                          # nothing run yet


def fonts(host: str | None = None) -> FontLister:
    """The installed monospace families."""
    return half("fonts", host)()                                             # nothing run yet
