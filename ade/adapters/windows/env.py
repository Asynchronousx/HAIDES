"""The third host's environment: where the person's folders are, which shell a pane runs, and the two things done to the
process's own environment at a start.

- **Folders.** The home is `%USERPROFILE%`, never `%HOME%`, which is unset there or set by Git's shell to another place.
  Node reads the same one for the window (https://nodejs.org/api/os.html#oshomedir), and Claude Code's own folder is
  under it (https://code.claude.com/docs/en/authentication). The app's folders are under `%LOCALAPPDATA%\\haides`, which
  stays on this machine; `%APPDATA%` would carry the control file's token to every machine the person signs in to. As
  on the second host the data folder is the base, the settings are in `config` and the runtime files beside the data.
  No `XDG_*` variable is read. The shell's copy of this rule is `shell/paths.js`.
- **Names without case.** The system compares a variable's name without case, and Python hands its own copy out in
  capitals (https://docs.python.org/3.14/library/os.html#os.environ); a mapping given here is read the same way.
- **`SYSTEMROOT` is never missing.** A program started without it cannot load some of the system's own libraries
  (https://docs.python.org/3.14/library/subprocess.html#subprocess.Popen): Python itself then has no `asyncio`
  (`WinError 10106`, seen on GitHub's Windows Server 2025). `complete` puts it into every environment that is made here.
- **Long paths.** Without a mark the system takes 259 characters
  (https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation), and Claude Code writes a
  session's subagents some 80 characters below a folder named after the whole path of the checkout. `extended` puts the
  mark on a folder that such files lie under. The app's own folders carry it only where a file of theirs would be too
  long: their paths are in the words a person reads.
- **Claude Code's place.** Its installer puts `claude.exe` in `%USERPROFILE%\\.local\\bin`
  (https://code.claude.com/docs/en/setup, «Uninstall a native installation»; seen so on a real PC), a folder that is on
  no PATH until the person signs in again, or adds it. So it is looked in after every folder of the PATH.
- **The shell** is PowerShell where it is installed, else the PowerShell the system ships, else the command processor.
  It reads the person's profile by itself: there is no login flag.
"""
from __future__ import annotations

import ntpath                                                                # that system's paths, on every host
import os                                                                    # whether a file is there
from pathlib import Path                                                     # folders
from typing import Mapping                                                   # an environment

from ade.adapters.env import APP_NAME, AppDirs, Env                          # the first host's reader; the folders
from ade.adapters.log import Log                                             # what a start did, once
from ade.adapters.login_env import LOGIN_ENV_MAX_BYTES, LOGIN_ENV_S          # the contract's two bounds
from ade.adapters.refusal import Refused, refused                            # said when a variable is missing
from ade.adapters.windows import winapi                                      # the folder libraries are looked for in
from ade.model.path_form import WINDOWS, extended, inner                     # a path's written forms

NEW_SHELL, OLD_SHELL = "pwsh.exe", "powershell.exe"                          # the one installed; the system's own
OLD_SHELL_PLACE = ("System32", "WindowsPowerShell", "v1.0")                  # under the system's folder
QUIET = "-NoLogo"                                                            # no banner (`about_pwsh`)
ROOT = "SYSTEMROOT"                                                          # where the system is
NATIVE = (".local", "bin")                                                   # under the profile: the installer's
APART = "HAIDES_APART"                                                       # set for a backend started apart, alone
BELOW = 100                                                                  # the app's longest own file name, and more
INHERITED = "a program started from the desktop has the person's variables already"  # why no shell is asked


def clean_library_path() -> None:
    """Packaged: the folder of the bundle taken out of where libraries are looked for, so that no program the app
    starts loads one of the bundle's. PyInstaller's bootloader puts it there and its documentation asks for this call
    before another program is started (https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html, «Launching
    external programs from the frozen application»)."""
    winapi.SetDllDirectoryW(None)                                            # None: the system's own order again


def complete(environ: Mapping[str, str]) -> dict[str, str]:
    """`environ` as a program can be started with it: its names in capitals, one of each (the last one given), and
    `SYSTEMROOT` among them, this process's own when `environ` names none."""
    given = {name.upper(): value for name, value in environ.items()}         # compared as the system does
    own = Env().environment().get(ROOT, "")                                  # this process runs, so it has it there
    return given if given.get(ROOT) or not own else {**given, ROOT: own}     # none on a host without that variable


async def login_environment(shell: str, own: Mapping[str, str], log: Log, timeout_s: float = LOGIN_ENV_S,
                            max_bytes: int = LOGIN_ENV_MAX_BYTES) -> dict[str, str]:
    """`own` as it is, and one log event that says so: no shell is run. A program started from the desktop inherits the
    person's variables and the system's, so nothing is missing here that a shell's start would add
    (https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables)."""
    log.event("start.login_environment", state="own", reason=INHERITED)      # beside the other host's two states
    return dict(own)                                                         # a copy


class WinEnv(Env):
    """`Env`, with this host's folders and shells, and its variables read without case."""

    def __init__(self, environ: Mapping[str, str] | None = None):
        """With None, the process's own environment, whose names Python gives in capitals already."""
        super().__init__(None if environ is None else complete(environ))     # a mapping: read as that system would

    def home(self) -> Path:
        """`%USERPROFILE%`, an absolute path; refused by name when it is not one (never the current folder)."""
        value = self._environ.get("USERPROFILE", "")                         # set at every sign-in
        if not ntpath.isabs(value):                                          # unset, or a relative one
            raise Refused(refused("the person's home: USERPROFILE names no folder"))  # which variable to look at
        return Path(value)                                                   # as set

    def app_dirs(self) -> AppDirs:
        """The app's own folders under `%LOCALAPPDATA%\\haides`, or under `AppData\\Local` of the home without it."""
        home = self.home()                                                   # also the fallback's base
        value = self._environ.get("LOCALAPPDATA", "")                        # this machine's own, never the roaming one
        local = Path(value) if ntpath.isabs(value) else home / "AppData" / "Local"  # where it is by default
        base = self.extended(local / APP_NAME, BELOW)                        # the app's one folder
        return AppDirs(config=base / "config", data=base, runtime=base, home=home)  # as on the second host

    def extended(self, path: Path, room: int = 0) -> Path:
        """`path` with the mark that lifts the system's limit, when it would pass it with `room` characters more
        (`model.path_form.extended`). For the disk alone: never for a person, nor for another program."""
        return Path(extended(inner(str(path), WINDOWS), WINDOWS, room))      # its slashes one way, its `..` folded

    def pty_environment(self) -> dict[str, str]:
        """The first host's, its PATH followed by the folder where Claude Code's installer puts it; never `APART`: a
        `haides --no-window` typed in a pane is not one that was started apart."""
        given, home = super().pty_environment(), self._environ.get("USERPROFILE", "")  # cleaned; the profile
        given.pop(APART, None)                                               # this process's own
        folders = [folder for folder in given.get("PATH", "").split(";") if folder]  # the person's own, first
        place = ntpath.join(home, *NATIVE)                                   # the installer's
        known = {ntpath.normcase(folder).rstrip("\\") for folder in folders}  # compared without case
        if not ntpath.isabs(home) or ntpath.normcase(place) in known:        # no profile, or on it already
            return given                                                     # as it is
        return {**given, "PATH": ";".join([*folders, place])}                # after all the others

    def temp_folders(self) -> tuple[str, ...]:
        """Where programs put their scratch files: `%TEMP%` and `%TMP%`, absolute, each once. There no such folder has a
        fixed path (https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-gettemppath2w)."""
        named = (self._environ.get(name, "") for name in ("TEMP", "TMP"))    # the two that are set at every sign-in
        return tuple(dict.fromkeys(folder for folder in named if ntpath.isabs(folder)))  # as set: turned by who reads

    def shell_program(self) -> str:
        """The person's shell by its full path: the first `pwsh.exe` on the PATH, else the PowerShell the system ships,
        else `%COMSPEC%`; refused by name when none of them is there."""
        root = self._environ.get(ROOT, "")                                   # `C:\\Windows`
        places = [ntpath.join(folder, NEW_SHELL) for folder in self._environ.get("PATH", "").split(";")]  # in order
        places += [ntpath.join(root, *OLD_SHELL_PLACE, OLD_SHELL), self._environ.get("COMSPEC", "")]  # the system's
        for place in places:                                                 # the first that is there
            if ntpath.isabs(place) and os.path.isfile(place):                # a relative one would run from the folder
                return place                                                 # never searched for again by the system
        raise Refused(refused("the person's shell: neither PowerShell nor COMSPEC is there"))  # by name

    def shell_line(self) -> tuple[str, ...]:
        """The line a pane's shell is started with: PowerShell without its banner, or the command processor alone."""
        program = self.shell_program()                                       # its full path
        quiet = ntpath.basename(program).lower() in (NEW_SHELL, OLD_SHELL)   # the flag is PowerShell's
        return (program, QUIET) if quiet else (program,)                     # its input is a terminal: interactive
