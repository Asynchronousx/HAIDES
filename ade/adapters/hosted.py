"""The one place where the host chooses a half (guard: the only importer of `adapters/host`): the app's folders and
the process environment (`env`), the owner of a connection (`peer`), the end of the backend (`backend_end`), the
browser (`browser`, `open_default`), the file manager (`file_manager`), a file's default program (`default_app`), the
entry that starts the backend at login (`autostart`) and the folder dialog (`folder_dialog`), each built for the host this process runs on, or for the one a check forces with the last argument.

On the first host each answer is today's class, built with today's arguments. A class is read by its name in this
module at each call (never kept in a default argument), so that a check may put its own in its place.
"""
from __future__ import annotations

from typing import Mapping                                                   # an environment

from ade.adapters import browser as browsers                                 # the first host's default browser
from ade.adapters import host as hosts                                       # the host's name, read here only
from ade.adapters.autostart import Autostart                                 # the first host's halves
from ade.adapters.backend_end import BackendEnd
from ade.adapters.browser import Browser
from ade.adapters.clock import Clock
from ade.adapters.default_app import DefaultApp
from ade.adapters.env import Env
from ade.adapters.file_manager import FileManager
from ade.adapters.folder_dialog import FolderDialog
from ade.adapters.log import Log
from ade.adapters.macos import browser as mac_browsers                       # the second host's default browser
from ade.adapters.macos.autostart import MacAutostart                        # the second host's halves
from ade.adapters.macos.backend_end import MacBackendEnd
from ade.adapters.macos.browser import MacBrowser
from ade.adapters.macos.default_app import MacDefaultApp
from ade.adapters.macos.env import MacEnv
from ade.adapters.macos.file_manager import MacFileManager
from ade.adapters.macos.folder_dialog import MacFolderDialog
from ade.adapters.macos.peer import MacPeerReader
from ade.adapters.peer import PeerReader


def _second(host: str | None) -> bool:
    """True on the second host: the one forced, or with None the one this process runs on."""
    return (hosts.host() if host is None else host) == hosts.MACOS           # every other name is the first host


def env(environ: Mapping[str, str] | None = None, host: str | None = None) -> Env:
    """The environment reader over `environ` (None: the process's own), handed on unchanged."""
    return MacEnv(environ) if _second(host) else Env(environ)                # the folders differ, nothing else


def peer(host: str | None = None) -> PeerReader:
    """The reader of who owns a connection's client end."""
    return MacPeerReader() if _second(host) else PeerReader()                # the kernel's tables, or `lsof`


def backend_end(clock: Clock, host: str | None = None) -> BackendEnd:
    """The end of the running backend (`--stop`), bounded on `clock`."""
    return MacBackendEnd(clock) if _second(host) else BackendEnd(clock)      # its proofs and signal, or a refusal


def browser(host: str | None = None) -> Browser:
    """The opener of the app's windows: an app-mode Chrome, else the default browser."""
    return MacBrowser() if _second(host) else Browser()                      # `flatpak`/the PATH, or `open -a`


def open_default(url: str, host: str | None = None) -> None:
    """Open `url` in the person's default browser (`BrowserError` as the host's half raises it)."""
    (mac_browsers if _second(host) else browsers).open_default(url)          # `xdg-open`, or `open`


def file_manager(home: str, host: str | None = None) -> FileManager:
    """The file manager, reading a `~/…` path from `home`."""
    return MacFileManager(home) if _second(host) else FileManager(home)      # the desktop's call, or `open -R`


def default_app(host: str | None = None) -> DefaultApp:
    """A file's default program."""
    return MacDefaultApp() if _second(host) else DefaultApp()                # `xdg-open`, or `open`


def autostart(env: Env, host: str | None = None) -> Autostart:
    """The entry that starts the backend at login, over `env`'s folders."""
    return MacAutostart(env) if _second(host) else Autostart(env)            # a desktop entry, or a launch agent


def folder_dialog(log: Log, host: str | None = None) -> FolderDialog:
    """The system's folder dialog, its failures said in `log`."""
    return MacFolderDialog(log) if _second(host) else FolderDialog(log)      # GTK's, or `osascript`'s
