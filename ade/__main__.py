"""`haides` (the console script) and `python -m ade`: with a command, the client; with none, the launcher.

Four flags (three for a backend that starts with the desktop, one for the desktop application), read only as the first argument
and with exactly their arguments (no command of the table begins with `--`; `haides --stop <session>` is refused, never
sent):
- `haides --no-window`: the backend without a window, started apart from this terminal (a session of its own); this
  command waits for its control file, says one line and ends. A backend already running is said, and kept.
- `haides --stop`: the running backend ended, after two proofs (its token answered, its command line its own), and
  waited for. Exit codes: 0 ended, 2 none ran (`EXIT_NO_BACKEND`), 1 refused or still ending after the bound.
- `haides --autostart on|off|status`: the desktop's autostart entry written, removed or reported.
- `haides --shell`: the backend as the child of a shell, in the foreground; `ade/shell_mode.py`.
`haides` alone keeps its behaviour: a window asked of the running backend, or a backend started with its window here.

`haides --help` (`-h`, `help`) and `haides --version` answer from source and packaged alike (`ade/cli/help.py`).

`haides --check-cli <cli> …` runs a coding CLI as the app would and says what the app can do with it, line by line
(`ade/cli/check_cli.py`, which reads the rest of the line itself). It asks no backend and starts none, and works in the
packaged app as from source: there `haides` is on the PATH of the app's own shells.

`ade --helper <name> …` runs one of the app's helpers (`adapters/self_exec.HELPERS`) by its own `main`: the
line the packaged app starts a helper with, accepted from source too; an unknown name is refused, exit code 2. In
the packaged app (`self_exec.is_packaged`) `--no-window`, `--stop` and `--autostart` serve the run from source only
and are refused in one line, and no argument at all prints the usage line (exit code 2): its backend is started by
its own window, as `--shell`. `--shell`, `--helper`, `--check-cli` and `<command> …` work as from source. Packaged, the
library path the bootloader changed is put back first, before anything runs (`env.clean_library_path`). A part this host
has no way for yet is refused in one line, by name (`adapters/refusal`), exit code 1.
"""
from __future__ import annotations

import asyncio                                                               # the bounded waits
import sys                                                                   # the arguments, the exit code
from typing import Sequence                                                  # the arguments

from ade import launcher                                                     # the composition root
from ade import shell_mode                                                   # `--shell`: a shell's child
from ade.adapters import hosted                                              # the host's halves, chosen in one place
from ade.adapters import self_exec                                           # packaged or not; the helpers
from ade.adapters.autostart import AutostartRefused                          # the desktop's autostart entry, refused
from ade.adapters.backend_end import END_S                                   # `--stop`'s bound
from ade.adapters.callers import session_variables                           # which session asks, if one does
from ade.adapters.clock import Clock                                         # the bound of a wait
from ade.adapters.control_file import ControlFile, ControlInfo               # whether a backend runs
from ade.adapters.env import Env                                             # its control file's folder
from ade.adapters.log import FILE_NAME as LOG_FILE                           # the log's name, never written twice
from ade.adapters.refusal import Refused                                     # a part with no way on this host
from ade.cli import ade as client                                            # `ade <command> …`
from ade.cli import help as told                                             # `--help`, `--version`
from ade.cli import check_cli                                                # `--check-cli`: what a coding CLI can do
from ade.model.start_lines import ended_line                                 # what `--stop` says at its end
from ade.model.state import LostState                                        # a session that stopped with the backend

FLAGS = {"--no-window": (), "--stop": (), "--autostart": ("on", "off", "status"), "--shell": ()}  # flag → its words
START_WAIT_S, PAUSE_S = 30.0, 0.1                                            # a backend's start, at most; a pause
SOURCE_ONLY = ("--no-window", "--stop", "--autostart")                       # refused in the packaged app
EXIT_USAGE = 2                                                               # a line `ade` cannot read
USAGE = ("usage: haides --shell | haides --helper <name> [<argument>…] | haides --check-cli <cli> [<argument>…] | "
         "haides <command> [<argument>…] | haides --help (the packaged app starts its backend from its own window)")  # with no argument


def main(argv: Sequence[str] | None = None) -> int:
    """`ade <command> …` sends one command to the running backend; `ade` alone starts the backend and opens the
    window (when a backend already runs, it is asked to open a window instead; when another
    start holds the runtime folder, that one is waited for and asked). A flag of `FLAGS` as the first argument is
    this module's. A part that is not built yet is said, not hidden. `--helper` and the packaged app's rules: the
    module's docstring."""
    try:
        hosted.clean_library_path()                                          # packaged: the parent's library path
        return _main(list(sys.argv[1:] if argv is None else argv), self_exec.is_packaged())  # without the program's name
    except Refused as error:                                                 # a part this host has no way for yet
        print(f"haides: {error}", file=sys.stderr)                           # by its name
        return client.EXIT_REFUSED                                           # 1


def _main(args: list[str], packaged: bool) -> int:
    """`main` with whether the app is packaged given (read once, in `self_exec`)."""
    said = told.asked(args[0], packaged) if args else None                   # the help, or the version
    if said is not None:
        return said                                                          # no backend asked, none started
    if args and args[0] == self_exec.HELPER_FLAG:                            # one of the app's helpers
        return _helper(args[1:])                                             # never through `_flag`: it takes any word
    if args and args[0] == check_cli.FLAG:                                   # what the app can do with a coding CLI
        return check_cli.main(args[1:])                                      # nor this one: it takes any CLI
    if packaged and (not args or args[0] in SOURCE_ONLY):                    # the run from source only
        return _not_packaged(args[0] if args else None)                      # said, nothing done
    try:
        if args and args[0] in FLAGS:                                        # one of the four flags
            return _flag(args[0], args[1:])                                  # with exactly its arguments
        if args:                                                             # a command
            return client.main(args)                                         # the client
        running = _running(hosted.env())                                     # one backend per user
        if running is not None:                                              # it runs and answers
            return _ask_for_window(running)                                  # a window of it
        code = launcher.run(launcher.build())                                # a backend, with its window, here
        return _window_of_another() if code == launcher.ANOTHER_RUNS else code  # lost the claim: the other's
    except NotImplementedError as error:                                     # a part not built yet
        print(f"haides: not built yet: {error}", file=sys.stderr)            # which one, and whose it is
        return 1                                                             # not a clean end


def _helper(rest: list[str]) -> int:
    """`ade --helper <name> …`: the helper's own `main` with the rest of the line, its exit code; a broken pipe (the
    backend stopped reading) is a clean end, as in the helper's own entry; an unknown name is refused, code 2."""
    try:
        run = self_exec.helper_main(rest[0] if rest else "")                 # its `main`, imported now
    except self_exec.UnknownHelper as error:                                 # not one of the closed tuple
        print(f"haides: --helper: {error}", file=sys.stderr)                 # said
        return EXIT_USAGE                                                    # nothing run
    try:
        return run(rest[1:])                                                 # the helper's whole life
    except BrokenPipeError:                                                  # the backend went while it spoke
        return client.EXIT_OK                                                # nobody to tell


def _not_packaged(flag: str | None) -> int:
    """The packaged app's refusal of a flag of the run from source, or its usage line with no argument at all."""
    if flag is None:                                                         # `ade` alone: no backend of its own
        print(USAGE, file=sys.stderr)                                        # what it takes
        return EXIT_USAGE                                                    # not a clean end
    print(f"haides: not in the packaged app: {flag} (it serves the run from source only): nothing was done",
          file=sys.stderr)                                                   # said
    return client.EXIT_REFUSED                                               # 1, nothing done


def _flag(flag: str, rest: list[str]) -> int:
    """Run `flag` when `rest` is exactly what it takes; else refuse in words, with nothing done."""
    words = FLAGS[flag]                                                      # what it takes
    if (len(rest) != 1 or rest[0] not in words) if words else rest:          # too few, too many, or another word
        takes = f"one of {', '.join(words)}" if words else "no argument"     # said plainly
        print(f"haides: {flag} takes {takes}: nothing was done", file=sys.stderr)  # refused
        return client.EXIT_REFUSED                                           # 1, nothing sent
    if flag == "--stop":                                                     # the backend ended
        return _stop()                                                       # after its proofs
    if flag == "--no-window":                                                # a backend with no window
        return _no_window()                                                  # apart from this terminal
    if flag == "--shell":                                                    # a shell's child
        return shell_mode.run()                                              # in the foreground, until its input ends
    return _autostart(rest[0])                                               # the entry


def _running(env: Env) -> ControlInfo | None:
    """The backend that runs and answers, or None: no control file, or one whose backend is gone (said on standard
    error: it is not followed, and the new backend writes its own file over it)."""
    try:
        return client.find_backend(ControlFile(env))                         # its file, its process, its port
    except client.NoBackend:                                                 # none runs
        return None                                                          # start one
    except client.StaleBackend as error:                                     # a file left behind
        print(f"haides: {error}; a new backend starts", file=sys.stderr)     # reported, never the token
        return None                                                          # start one


def _ask_for_window(info: ControlInfo) -> int:
    """`open-window` sent to the running backend, which opens the browser itself on a fresh one-time code; one line
    says so with the port (never an address, the token or a code), or why not."""
    answer = client.send(info, "open-window", {}, session_variables(hosted.env()))  # the table's command
    if answer.get("ok") is not True:                                         # refused, or no window could open
        print(f"haides: the running backend opened no window: {answer.get('error')}", file=sys.stderr)  # its words
        return client.EXIT_REFUSED                                           # not done
    print(f"haides already runs on {launcher.HOST}, port {_port(info)}; a new window was asked for.", flush=True)
    return client.EXIT_OK                                                    # done


def _window_of_another() -> int:
    """`ade` alone whose start found the runtime folder held by another backend still starting (the one started at
    login, say): wait, bounded, for that one's control file, then ask it for a window."""
    info = asyncio.run(_reached(ControlFile(hosted.env()), None))            # its file, once it answers
    if info is None:                                                         # never reachable
        print(f"haides: another backend holds the runtime folder and could not be reached within {START_WAIT_S:.0f} s: "
              "no window was opened", file=sys.stderr)                       # said
        return client.EXIT_REFUSED                                           # not done
    return _ask_for_window(info)                                             # its window


def _no_window() -> int:
    """`ade --no-window`. In a process that leads its own session (the one this flag starts, or one a service
    manager started), serve here with no window. Elsewhere: a backend that runs is said and kept; else the backend
    is started apart and waited for (bounded) until it answers, then one line says how to open and end it."""
    if hosted.leads_its_session():                                           # nothing to detach from
        adapters = launcher.real_adapters()                                  # the real ones
        adapters.window = False                                              # no window until `ade` asks
        code = launcher.run(launcher.build(adapters))                        # served until a signal
        return client.EXIT_OK if code == launcher.ANOTHER_RUNS else code     # another runs: said, not a failure
    env = hosted.env()                                                       # the runtime folder's
    running = _running(env)                                                  # one backend per person
    if running is None:                                                      # none: start one apart
        started = hosted.backend_start().start()                             # its own session, no terminal
        running = asyncio.run(_reached(ControlFile(env), started))           # its control file, answering
        if running is None:                                                  # never reachable
            return _not_reached(env, started.poll())                         # said
        if running.pid == started.pid:                                       # the one started here
            print(launcher.no_window_line(int(_port(running))), flush=True)  # one line
            return client.EXIT_OK                                            # done
    print(f"haides already runs on {launcher.HOST}, port {_port(running)}; `haides` opens its window.", flush=True)
    return client.EXIT_OK                                                    # kept as it is


def _not_reached(env: Env, code: int | None) -> int:
    """Say that the backend started apart could not be reached, and where its log is."""
    how = f"it ended with exit code {code}" if code is not None else "it still runs, silent"  # what is known
    log = env.app_dirs().data / LOG_FILE                                     # the app's own log
    print(f"haides: the backend started without a window could not be reached within {START_WAIT_S:.0f} s ({how}); "
          f"its log is {log}", file=sys.stderr)                              # said, no value of a session
    return client.EXIT_REFUSED                                               # not done


async def _reached(control: ControlFile, started) -> ControlInfo | None:
    """The backend of `control` once it runs and answers, within `START_WAIT_S`, or None. `started` (a process, or
    None) ending with a code other than 0 ends the wait early: it failed. Ending with 0 means another backend held
    the folder: that one is waited for."""
    clock = Clock()                                                          # the app's clock (guard)
    deadline = clock.monotonic() + START_WAIT_S                              # the bound
    while True:                                                              # until found, failed or past the bound
        info = _found(control)                                               # answering, or None
        failed = started is not None and started.poll() not in (None, 0)     # it ended, not because another ran
        if info is not None or failed or clock.monotonic() >= deadline:      # done waiting
            return info                                                      # found, or None
        await asyncio.sleep(PAUSE_S)                                         # a pause


def _found(control: ControlFile) -> ControlInfo | None:
    """The backend of `control` that runs and answers, or None (nothing said: a start is under way)."""
    try:
        return client.find_backend(control)                                  # its file, its process, its port
    except (client.NoBackend, client.StaleBackend):                          # not yet
        return None                                                          # looked at again


def _stop() -> int:
    """`ade --stop`: the running backend ended after its two proofs, and waited for; one line says how it went."""
    env = hosted.env()                                                       # the runtime folder's
    control = ControlFile(env)                                               # its control file
    try:
        info = client.find_backend(control)                                  # a backend that runs and answers
    except (client.NoBackend, client.StaleBackend) as error:                 # none
        print(f"haides: {error}; nothing was stopped", file=sys.stderr)      # said, never the token
        return client.EXIT_NO_BACKEND                                        # 2
    lost: list[LostState] = []                                               # the sessions that end with it

    def proven() -> bool:
        """The first proof, asked before anything is sent; those sessions with it, while there is somebody to ask."""
        lost[:] = _would_lose(info, env)
        return _answers_token(info, env)
    try:
        ended = asyncio.run(hosted.backend_end(Clock()).end(info.pid, proven, control))  # in three steps
    except (ValueError, OSError) as error:                                   # refused before anything was sent
        print(f"haides: {error}", file=sys.stderr)                           # its words
        return client.EXIT_REFUSED                                           # 1
    if not ended:                                                            # past the bound
        print(f"haides: the backend was asked to end and is still ending after {END_S:.0f} s (its process or its "
              "control file is still there)", file=sys.stderr)               # said
        return client.EXIT_REFUSED                                           # 1
    client.in_utf8()                                                         # a session's name may hold any letter
    print(ended_line(lost), flush=True)                                      # one line
    return client.EXIT_OK                                                    # 0


def _would_lose(info: ControlInfo, env: Env) -> list[LostState]:
    """The sessions that end with the backend and lose something by it, as it tells its pages; none from one that does not
    say. Nothing is asked of a person: whoever types `--stop` means it."""
    try:
        state = client.send(info, "state", {}, session_variables(env)).get("result")  # read now
    except client.StaleBackend:                                              # it answered a moment ago
        return []
    return state.get("closing", []) if isinstance(state, dict) else []


def _answers_token(info: ControlInfo, env: Env) -> bool:
    """The first proof: the backend at the control file's address answers `commands` with the file's token."""
    try:
        return client.send(info, "commands", {}, session_variables(env)).get("ok") is True  # the table's answer
    except client.StaleBackend:                                              # nothing answered
        return False                                                         # not proven


def _autostart(word: str) -> int:
    """`ade --autostart on|off|status`: the entry written, removed or reported, in one line; a refusal in words."""
    entry = hosted.autostart(hosted.env())                                   # under `$XDG_CONFIG_HOME/autostart`
    try:
        said = asyncio.run(entry.on()) if word == "on" else entry.off() if word == "off" else entry.said()
    except AutostartRefused as error:                                        # refused, nothing changed
        print(f"haides: {error}", file=sys.stderr)                           # its words
        return client.EXIT_REFUSED                                           # 1
    print(said, flush=True)                                                  # one line
    return client.EXIT_OK                                                    # 0


def _port(info: ControlInfo) -> str:
    """The port of a control file's address (`http://127.0.0.1:<port>`)."""
    return info.address.rsplit(":", 1)[1]                                    # after the last colon


if __name__ == "__main__":                                                   # `python -m ade`
    sys.exit(main())                                                         # its exit code is the result
