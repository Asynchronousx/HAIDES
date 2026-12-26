"""The second host's environment reader: the first host's in every answer but the app's own folders, the last resort for
the person's shell and the end of a session's PATH; and its packaged start, which has nothing to put back.

On the second host an application's files go under `~/Library/Application Support/<name>` (Electron's `appData` and
`userData`; Apple's convention); nothing is written in `~/Library/Preferences` or `~/Library/Caches`. No `XDG_*`
variable is read there. The base is `<home>/Library/Application Support/haides`: the data folder is the base, the
config folder `<base>/config`, and the runtime files (the control file, the claim) go where the first host puts them
with no runtime folder: in the data folder (a per-user folder cleared at logout is not known there). The log stays in
the data folder, as on the first host. The shell's copy of this rule is `shell/paths.js`.

The shell is `$SHELL`, then the account's, as on the first host; when neither says, the one that every new account gets
there (Apple's support page 102360). `-l` makes that one a login shell too, as its own manual says. The PATH of every
`claude` the app runs and of every terminal ends with the folders of `macos/claude_place`.
"""
from __future__ import annotations

from ade.adapters.env import APP_NAME, AppDirs, Env                          # the first host's reader; the folders
from ade.adapters.macos.claude_place import with_places                      # where Claude Code is installed there

LIBRARY, SUPPORT = "Library", "Application Support"                          # under the home, as the system names them


def clean_library_path() -> None:
    """Nothing to put back: packaged there, PyInstaller's bootloader changes no search path of the libraries (it writes
    their places in the program instead, `bootloader/src/pyi_main.c`), and no AppImage ran. The first host's repair
    would take away an `LD_LIBRARY_PATH` that the person set."""


class MacEnv(Env):
    """`Env`, but the app's own folders are under the home's application support folder, the last shell is zsh, and
    Claude Code is looked for in its installers' folders too."""
    _LAST_SHELL = "/bin/zsh"                                                 # when neither the variable nor the account says

    def app_dirs(self) -> AppDirs:
        """The app's own folders under `<home>/Library/Application Support/haides`; no `XDG_*` variable is read."""
        home = self.home()                                                   # `$HOME`, else the account's
        base = home / LIBRARY / SUPPORT / APP_NAME                           # the app's one folder
        return AppDirs(config=base / "config", data=base, runtime=base, home=home)  # runtime: as with no runtime folder

    def pty_environment(self) -> dict[str, str]:
        """The first host's, its PATH followed by the folders where Claude Code's installers put it."""
        given = super().pty_environment()                                    # the launcher's own, cleaned
        return {**given, "PATH": with_places(given.get("PATH"), self.home())}  # the person's own folders first
