"""The second host's login entry of HAIDES: a per-person launch agent, `~/Library/LaunchAgents/haides.backend.plist`,
written, removed and read here (through the first host's `_write` and `_unlink`: one of the writers' modules does the
writing). launchd reads it at the next login and starts the backend without a window:

    ProgramArguments: <interpreter> -m ade --no-window     WorkingDirectory: <the folder that holds `ade`>
    EnvironmentVariables: [CLAUDE_CONFIG_DIR] PATH          RunAtLoad: true   LimitLoadToSessionType: Aqua
    ProcessType: Interactive

As on the first host, a login session's processes have neither the person's `CLAUDE_CONFIG_DIR` nor the folder of
`claude` on their PATH, so the agent carries those two values as they are when `on` runs; `on` refuses, in words,
when `ade` does not import with that interpreter from that folder (the first host's check). `X-Ade-Managed` marks
the agent as this app's (launchd ignores a key it does not know), and `off` removes no other.

The person can switch a login item off in System Settings (General, Login Items): launchd then lists its label as
disabled (`launchctl print-disabled gui/<uid>`, read bounded). `status` says so; `on` never switches it on again
behind the person's back, it says where to. Nothing is loaded or unloaded now: the agent counts from the next login.

`ProcessType` is said because the backend runs the person's sessions, their shells and builds: an agent that leaves it
out gets «light resource limits …, throttling its CPU usage and I/O bandwidth» (`man launchd.plist`), and what it starts
with it; `Interactive` is «the same resource limitations as apps, that is to say, none». There is no `KeepAlive`: a
backend that was ended (`haides --stop`) is not started again before the next login.
"""
from __future__ import annotations

import os                                                                    # the account's uid
import plistlib                                                              # the agent's file
import re                                                                    # a disabled label in launchctl's list
import subprocess                                                            # launchctl, bounded
from pathlib import Path                                                     # the agent's file

from ade.adapters.autostart import (FOREIGN, GONE, MANAGED, OFF, ON, PROGRAM, SWITCHED_OFF,  # the first host's
                                    Autostart, AutostartRefused, _bytes, _program, _shown, _unlink, _write)
from ade.adapters.env import APP_NAME                                        # the app's name

LABEL = f"{APP_NAME}.backend"                                                # launchd's name for the agent
LAUNCHCTL = "/bin/launchctl"                                                 # the system's, never the PATH's
LAUNCHCTL_S = 5.0                                                            # its answer, at most
SETTINGS = "System Settings, General, Login Items"                           # where a person switches it
_LAUNCHERS_FOLDER = ("Library", "LaunchAgents")                              # under the home


class MacAutostart(Autostart):
    """`Autostart` over a launch agent: the same construction and signature, written by `on`, removed by `off`."""

    def path(self) -> Path:
        """`<home>/Library/LaunchAgents/haides.backend.plist`, read at each call."""
        return self._env.home().joinpath(*_LAUNCHERS_FOLDER, f"{LABEL}.plist")  # the person's own agents

    def read(self) -> dict[str, str] | None:
        """The agent's text values by key, and `Program`, its first argument; None when there is no agent, `{}` for
        a file that is not a property list (no mark: another program's)."""
        raw = _bytes(self.path())                                            # bounded
        if raw is None:                                                      # no file
            return None                                                      # off
        try:
            data = plistlib.loads(raw)                                       # XML or binary
        except (plistlib.InvalidFileException, ValueError, OverflowError):   # not a property list
            return {}                                                        # unmarked
        if not isinstance(data, dict):                                       # a list, a value
            return {}                                                        # unmarked
        keys = {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)}  # the text values
        arguments = data.get("ProgramArguments")                             # the command line
        if isinstance(arguments, list) and arguments and isinstance(arguments[0], str):  # as written
            keys["Program"] = arguments[0]                                   # the interpreter
        return keys                                                          # by name

    def status(self) -> str:
        """`ON`; `OFF` (no agent); `SWITCHED_OFF` (launchd lists its label as disabled); `GONE` (its interpreter is
        not a program any more); `FOREIGN` (an agent this app did not write)."""
        keys = self.read()                                                   # the agent, or None
        if keys is None:                                                     # no file
            return OFF                                                       # off
        if keys.get(MANAGED) != "true":                                      # not this app's
            return FOREIGN                                                   # left as it is
        if _disabled(os.getuid()):                                           # switched off by the person
            return SWITCHED_OFF                                              # in the system's settings
        return ON if _program(keys.get("Program", "")) else GONE             # its interpreter, still there?

    def said(self) -> str:
        """`status` in one line, for `haides --autostart status`."""
        state, where = self.status(), _shown(self.path(), self._env)         # the state; the agent as `~/…`
        return {ON: f"on: haides starts at login, without a window ({where}).",
                OFF: "off: haides does not start at login.",
                SWITCHED_OFF: f"on, but switched off in {SETTINGS} ({where}): switch it on there.",
                GONE: f"on, but its interpreter is gone ({where}): `haides --autostart on` writes it again.",
                FOREIGN: f"an agent not written by haides is there ({where}): haides leaves it as it is."}[state]

    async def on(self) -> str:
        """Write the agent (its folder made when missing; whole) after the import check, or leave an identical one as
        it is; the words. Raises `AutostartRefused` for a value that cannot be written, an interpreter with which
        `ade` does not import from the folder, or an agent this app did not write."""
        text = agent_text(self._interpreter, self._folder, self._carried())  # refused here when it cannot be
        where = _shown(self.path(), self._env)                               # the agent as `~/…`
        if self.status() == FOREIGN:                                         # another program's agent
            raise AutostartRefused(f"an agent not written by haides is there ({where}): it is left as it is; "
                                   "nothing was written")
        await self._check()                                                  # `ade` imports there, or refused
        unchanged = _bytes(self.path()) == text.encode("utf-8")              # the same agent already
        if not unchanged:                                                    # new, or another
            _write(self.path(), text)                                        # whole, or not at all
        said = (f"haides already starts at login ({where}): the agent is unchanged." if unchanged else
                f"haides starts at login from the next one, without a window ({where}); "
                "`haides --autostart off` switches it off.")                 # what was done
        if self.status() == SWITCHED_OFF:                                    # the person switched it off
            said += f" It is switched off in {SETTINGS}: switch it on there."  # never behind their back
        return said                                                          # the words

    def off(self) -> str:
        """Remove the agent when this app wrote it; the words. Raises `AutostartRefused` for an agent it did not
        write (left as it is)."""
        state, where = self.status(), _shown(self.path(), self._env)         # what is there
        if state == OFF:                                                     # nothing to remove
            return "haides does not start at login: there was no agent."
        if state == FOREIGN:                                                 # not this app's
            raise AutostartRefused(f"the agent {where} was not written by haides: it is left as it is")
        _unlink(self.path())                                                 # this app's own
        return f"haides no longer starts at login: its agent was removed ({where})."


def agent_text(interpreter: str, folder: Path, carried: dict[str, str]) -> str:
    """The whole agent `on` writes, as XML, or `AutostartRefused` for a value that cannot be written (a relative or
    empty interpreter, a control character in any value: a property list cannot hold most of them)."""
    if not interpreter or not os.path.isabs(interpreter):                    # unknown, or relative
        raise AutostartRefused(f"the interpreter's path must be absolute, not {interpreter!r}: nothing was written")
    named = {"the interpreter's path": interpreter, "the folder": str(folder), **carried}  # every value written
    for name, value in named.items():                                        # each one
        if any(ord(c) < 0x20 or ord(c) == 0x7F for c in value):             # a newline, a tab, another control
            raise AutostartRefused(f"{name} holds a newline or another control character, which a launch agent "
                                   "cannot hold: nothing was written")
    agent = {"Label": LABEL, "ProgramArguments": [interpreter, *PROGRAM], "WorkingDirectory": str(folder),
             "EnvironmentVariables": dict(carried), "RunAtLoad": True, "LimitLoadToSessionType": "Aqua",
             "ProcessType": "Interactive", MANAGED: "true"}                  # launchd's keys, then this app's mark
    return plistlib.dumps(agent, fmt=plistlib.FMT_XML, sort_keys=True).decode("utf-8")  # one form, always the same


def _disabled(uid: int) -> bool:
    """True when launchd lists `LABEL` as disabled for this account; False when it does not, or cannot be asked."""
    try:
        done = subprocess.run([LAUNCHCTL, "print-disabled", f"gui/{uid}"], stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=LAUNCHCTL_S, check=False)  # read only, bounded
    except (OSError, subprocess.TimeoutExpired):                             # no launchctl, or no answer in time
        return False                                                         # not known to be switched off
    pattern = rf'^\s*"{re.escape(LABEL)}"\s*=>\s*(disabled|true)\s*$'         # `"label" => disabled` (older: true)
    return re.search(pattern, done.stdout.decode("utf-8", "replace"), re.MULTILINE) is not None
