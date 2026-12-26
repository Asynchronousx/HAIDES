"""Where `haides` is, for the sessions of this app: its whole path. The bare name may reach the other one on a computer
with two HAIDES."""
from __future__ import annotations

import os                                                                    # what parts the PATH; a file that runs
import sys                                                                   # where this one runs from
from pathlib import Path                                                     # its folder

from ade.adapters.env import APP_NAME, Env                                   # the command's name; the environment
from ade.model.own_program import Program                                    # what is told
from ade.model.path_form import MACOS, WINDOWS                               # the hosts whose shells are others


NAMES = (APP_NAME, f"{APP_NAME}.exe")                                        # as one host or another calls it


def own_command(env: Env, host: str) -> Program:
    """From source the one beside this interpreter; packaged the one that the app wrote and put first on the `PATH`."""
    beside = [str(Path(sys.executable).parent)] if sys.executable else []
    for folder in [*beside, *env.environment().get("PATH", "").split(os.pathsep)]:
        for name in NAMES:
            if folder and os.access(path := Path(folder) / name, os.X_OK) and path.is_file():
                return Program(str(path), host == WINDOWS)
    return Program(windows=host == WINDOWS)


def finds(env: Env, program: Program, host: str, outside: bool) -> bool:
    """Whether the bare name reaches that program in a session's shell: by the `PATH` that HAIDES gives to what it
    starts, or, for one begun `outside` it (`model.begun`), by the person's own, without the folders that HAIDES put
    there. No process is asked: the one of a session in the background is Claude Code's service, which another terminal
    may have started, while the session's shell has the `PATH` of the terminal that it was sent from
    (https://code.claude.com/docs/en/agent-view). On the second host never: whether a session's shell keeps the `PATH`
    there was not seen yet, and the whole path always works."""
    if host == MACOS:
        return False
    given = (env.environment() if outside else env.pty_environment()).get("PATH", "")
    put = (env.app_dirs().data / "bin", Path(program.path).parent) if outside else ()  # by HAIDES
    ours = {os.path.realpath(one) for one in put}
    folders = [one for one in given.split(os.pathsep) if one and os.path.realpath(one) not in ours]
    places = (Path(folder) / name for folder in folders for name in NAMES)
    found = next((one for one in places if os.access(one, os.X_OK)), None)   # as a shell looks
    return found is not None and os.path.realpath(found) == os.path.realpath(program.path)  # not the other HAIDES
