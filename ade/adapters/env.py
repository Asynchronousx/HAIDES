"""The only reader of the process environment (guard): Claude Code's config directory, the app's own folders,
the caller's session id, and the environment a pty is given; and the whole of it, copied, for the
shell's mode to merge with the person's login shell's. Packaged, its one writer: the library path
the frozen app's bootloader changed, and the AppImage's folder its launcher put first, both put back once at the start
(`clean_library_path`).
"""
from __future__ import annotations

import os                                                                    # the process environment
from dataclasses import dataclass                                            # the app's folders
from pathlib import Path                                                     # folders
from typing import Mapping                                                   # an environment

from ade.adapters import self_exec                                           # whether the app is packaged

PTY_TERM: Mapping[str, str] = {"TERM": "xterm-256color", "COLORTERM": "truecolor"}  # what the widget implements
SESSION_NAMES = frozenset({                                                  # the seven variables Claude Code sets in a session
    "CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_JOB_DIR"})
TERMINAL_NAMES = frozenset({                                                 # how another terminal names itself
    "VTE_VERSION", "GNOME_TERMINAL_SCREEN", "GNOME_TERMINAL_SERVICE", "TERM_PROGRAM", "TERM_PROGRAM_VERSION",
    "TMUX", "TMUX_PANE", "STY", "WINDOWID", "KONSOLE_VERSION", "KONSOLE_DBUS_SESSION", "KONSOLE_DBUS_SERVICE",
    "KONSOLE_DBUS_WINDOW", "KITTY_WINDOW_ID", "KITTY_PID", "KITTY_PUBLIC_KEY", "WEZTERM_EXECUTABLE", "WEZTERM_PANE",
    "WEZTERM_UNIX_SOCKET", "ALACRITTY_SOCKET", "ALACRITTY_LOG", "ALACRITTY_WINDOW_ID", "WT_SESSION", "WT_PROFILE_ID",
    "ITERM_SESSION_ID", "ITERM_PROFILE", "LC_TERMINAL", "LC_TERMINAL_VERSION", "TERMINAL_EMULATOR", "TERMINATOR_UUID",
    "TILIX_ID", "GHOSTTY_RESOURCES_DIR", "GHOSTTY_BIN_DIR", "VSCODE_INJECTION", "VSCODE_GIT_IPC_HANDLE"})
TERMINAL_PREFIXES = ("VTE_", "GNOME_TERMINAL_", "KITTY_", "WEZTERM_", "ALACRITTY_", "KONSOLE_", "TMUX_", "VSCODE_")
CALLER_VARIABLE = "CLAUDE_CODE_SESSION_ID"                                   # what `ade <command>` passes on
_CONFIG_VARIABLE = "CLAUDE_CONFIG_DIR"                                        # Claude Code's config directory
# What says who is signed in to Claude Code, and which service it asks: keys, tokens, profiles, addresses and models by the
# beginning of their names, the providers by whole ones, as others that begin alike choose no service. Most of them go
# before the login of any config directory (https://code.claude.com/docs/en/authentication, …/docs/en/env-vars).
SERVICE_FAMILIES = ("ANTHROPIC_", "CLAUDE_CODE_OAUTH_")                      # with every name they hold, later ones too
SERVICE_NAMES = frozenset({"CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST"} | {       # a host that chooses the service itself
    f"CLAUDE_CODE_USE_{provider}" for provider in (                          # one asked in place of Anthropic's own
        "BEDROCK", "VERTEX", "FOUNDRY", "MANTLE", "ANTHROPIC_AWS", "ANTHROPIC_GOOGLE_CLOUD", "GATEWAY")})
_LIBRARY_PATH, _LIBRARY_PATH_ORIG = "LD_LIBRARY_PATH", "LD_LIBRARY_PATH_ORIG"  # set by the frozen app's bootloader
_APPDIR = "APPDIR"                                                           # the AppImage's folder, by its runtime
_APPDIR_LISTS = (_LIBRARY_PATH, "PATH", "XDG_DATA_DIRS", "GSETTINGS_SCHEMA_DIR")  # what its AppRun puts it first in
APP_NAME = "haides"                                                          # the last segment of each folder below


def clean_library_path() -> None:
    """Packaged: the process's own `LD_LIBRARY_PATH` put back as its parent gave it, so that no
    program the app starts (`claude`, a pty's shell, the login shell, `git`, the opener) gets the bundle's libraries
    first. PyInstaller's bootloader prepends the bundle's folder and keeps the value it found in
    `LD_LIBRARY_PATH_ORIG` (none when there was none); its documentation asks for this before a system program is
    started. Then, in the AppImage (`APPDIR` an absolute folder), every entry that is
    that folder or lies under it leaves `LD_LIBRARY_PATH`, `PATH`, `XDG_DATA_DIRS` and `GSETTINGS_SCHEMA_DIR`, where
    electron-builder's `AppRun` put it for the whole tree; a variable left with no entry is removed. A child given an
    environment (`environment()`, `pty_environment()` copy this one) and a child that inherits it both start clean;
    the app run again by itself (`--helper`) gets its folder from its own bootloader. From source nothing changes.
    Called once, first, by `__main__.main`."""
    if not self_exec.is_packaged():                                          # no bootloader ran
        return                                                               # the environment is the person's
    original = os.environ.pop(_LIBRARY_PATH_ORIG, None)                      # the parent's value, if it gave one
    if original is None:                                                     # the parent set none
        os.environ.pop(_LIBRARY_PATH, None)                                  # so none
    else:                                                                    # the parent set one
        os.environ[_LIBRARY_PATH] = original                                 # that one, as given
    appdir = os.environ.get(_APPDIR, "")                                     # set by the AppImage's runtime
    if os.path.isabs(appdir):                                                # a folder: not empty, not relative
        for name in _APPDIR_LISTS:                                           # each list AppRun changed
            _drop_under(name, os.path.normpath(appdir))                      # its entries gone


def _drop_under(name: str, folder: str) -> None:
    """Remove from the colon-separated variable `name` every entry that is `folder` or lies under it (by path, not
    by text: a sibling named alike stays); the variable is removed when no entry is left."""
    if name not in os.environ:                                               # nothing to look at
        return                                                               # unset stays unset
    kept = [entry for entry in os.environ[name].split(os.pathsep)            # every entry, in order
            if not (os.path.isabs(entry) and (os.path.normpath(entry) + os.sep).startswith(folder + os.sep))]
    if any(kept):                                                            # an entry is left
        os.environ[name] = os.pathsep.join(kept)                             # the rest, as they were
    else:                                                                    # none
        del os.environ[name]                                                 # no empty list left behind


@dataclass(frozen=True)
class AppDirs:
    """The only places the app writes, and the person's home."""
    config: Path                                                             # `${XDG_CONFIG_HOME:-~/.config}/haides`: settings, keys, themes
    data: Path                                                               # `${XDG_DATA_HOME:-~/.local/share}/haides`: logs, layout
    runtime: Path                                                            # `$XDG_RUNTIME_DIR/haides`, else `data`: the control file
    home: Path                                                               # the home folder: where the list is read from


def _of_a_service(name: str) -> bool:
    """Whether the variable `name` says who is signed in to Claude Code, or which service it asks and where."""
    return name.startswith(SERVICE_FAMILIES) or name in SERVICE_NAMES        # as written: the third host's are capitals


class Env:
    """The process environment, read here and nowhere else."""
    _LAST_SHELL = "/bin/sh"                                                  # when neither the variable nor the account says

    def __init__(self, environ: Mapping[str, str] | None = None):
        """With None, the process's own environment."""
        self._environ: Mapping[str, str] = os.environ if environ is None else environ  # read lazily by each method

    def config_dir(self) -> Path:
        """Claude Code's config directory: `$CLAUDE_CONFIG_DIR`, else `~/.claude` (never assume the default)."""
        value = self._environ.get(_CONFIG_VARIABLE, "")                       # set on this machine (CONTEXT)
        return Path(value) if value else self.home() / ".claude"             # taken as written; empty counts as unset

    def app_dirs(self) -> AppDirs:
        """The app's own folders by the XDG variables, with their fallbacks."""
        home = self.home()                                                   # the fallbacks' base
        config = self._xdg("XDG_CONFIG_HOME") or home / ".config"            # settings, keys, themes
        data = self._xdg("XDG_DATA_HOME") or home / ".local" / "share"       # logs, layout
        runtime = self._xdg("XDG_RUNTIME_DIR")                               # the control file, when there is one
        return AppDirs(config=config / APP_NAME, data=data / APP_NAME,       # each with the app's own segment
                       runtime=(runtime / APP_NAME) if runtime else data / APP_NAME, home=home)  # no runtime folder: data

    def extended(self, path: Path, room: int = 0) -> Path:
        """`path` as the disk is asked about it, and about what lies under it at most `room` characters further, however
        long that is: itself, on a host that has no such limit."""
        return path                                                          # as it is

    def caller_session_id(self) -> str | None:
        """`CLAUDE_CODE_SESSION_ID` when present: the session that runs `ade <command>`."""
        return self._environ.get(CALLER_VARIABLE) or None                    # an empty value names no session

    def environment(self) -> dict[str, str]:
        """A copy of the whole mapping this environment reads (the process's own with None): the shell's mode
        merges it with the login shell's, then reads the result through `Env(merged)`."""
        return dict(self._environ)                                           # a copy: the source is never changed

    def pty_environment(self) -> dict[str, str]:
        """The environment of a pty and of every `claude` the app runs: the launcher's own, plus `PTY_TERM`, minus
        `TERMINAL_NAMES`, every name starting with one of `TERMINAL_PREFIXES`, and `SESSION_NAMES`."""
        kept = {name: value for name, value in self._environ.items()         # a copy: the source is never changed
                if name not in TERMINAL_NAMES and name not in SESSION_NAMES   # another terminal's or a session's
                and not name.startswith(TERMINAL_PREFIXES)}                  # a whole family of a terminal's names
        return {**kept, **PTY_TERM}                                          # what the widget implements, last

    def temp_folders(self) -> tuple[str, ...]:
        """The folders of scratch files that only the environment names, beside the ones known by their path
        (`model.worked_folders.SCRATCH_FOLDERS`): none on this host."""
        return ()                                                            # all of them are known

    def for_account(self, folder: str) -> "Env":
        """This environment for one more account of Claude Code, whose config directory is `folder`: the same reader over
        a copy of the mapping as it is now, with that directory set and nothing of a service (`_of_a_service`). With a
        key, a token or a provider left in, every account would be one and the same; with the address alone left in, the
        login of this one would be sent to a service set up for another. What it needs of them stands in the settings of
        its own folder. This environment itself is not changed."""
        kept = {name: value for name, value in self._environ.items() if not _of_a_service(name)}  # a copy
        return type(self)({**kept, _CONFIG_VARIABLE: folder})                # this system's own reader

    def credentials(self) -> tuple[str, ...]:
        """Which variables of a service are set here, by name and in the alphabet's order: what `for_account` takes out.
        Never a value."""
        return tuple(sorted(name for name, value in self._environ.items() if value and _of_a_service(name)))  # one set

    def shell_program(self) -> str:
        """The person's own shell: `$SHELL` when it is an absolute path, else the account's shell in the
        password database, else `/bin/sh`. Read, never run here."""
        value = self._environ.get("SHELL", "")                               # the usual source
        if os.path.isabs(value):                                             # a relative one would run from the cwd
            return value                                                     # as set
        from ade.adapters.posix import account                               # here: this module imports on every host
        own = account.shell()                                                # the account's own
        return own if os.path.isabs(own) else self._LAST_SHELL               # the last resort

    def shell_line(self) -> tuple[str, ...]:
        """The line a pane's shell is started with: `shell_program()` as a login shell (`-l`); interactive by itself,
        its input being a terminal."""
        return (self.shell_program(), "-l")                                  # the program first

    def home(self) -> Path:
        """The person's home: `$HOME` when it is an absolute path, else the account's home from the password
        database. As written: a link in it is not followed here (resolving on disk is `FsReader.resolve`'s)."""
        value = self._environ.get("HOME", "")                                # the usual source
        if os.path.isabs(value):                                             # never the cwd
            return Path(value)                                               # as set
        from ade.adapters.posix import account                               # here: this module imports on every host
        return Path(account.home())                                          # the account's own

    def _xdg(self, name: str) -> Path | None:
        """An XDG base directory variable, or None when it is unset, empty or relative (the XDG specification:
        a relative path is invalid and ignored)."""
        value = self._environ.get(name, "")                                  # as set
        return Path(value) if os.path.isabs(value) else None                 # only an absolute path counts
