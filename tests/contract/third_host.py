"""A start of the app on a machine that is not here: run in a process of its own by `test_third_host.py`, never by
itself. The host is forced to the third; the modules only a POSIX system has are refused, as are the names of `os` and
`signal` that are its alone; then the whole package is imported, the backend built as the launcher builds it, each part
with no half yet asked once, and the entry point given each of its flags. What each said goes out as one JSON line."""
import asyncio                                                               # the interpreter's and the dependencies'
import contextlib                                                            # own halves for this system: loaded before
import http.client                                                           # noqa: F401 the refusals, never through ade
import importlib
import importlib.abc
import io
import json
import os
import pkgutil
import shutil                                                                # noqa: F401
import signal
import subprocess                                                            # noqa: F401
import sys
import tempfile                                                              # noqa: F401
import urllib.request                                                        # noqa: F401
from pathlib import Path

import aiohttp.web                                                           # noqa: F401
import pygments.formatters                                                   # noqa: F401
import pygments.lexers                                                       # noqa: F401
import watchfiles                                                            # noqa: F401

ABSENT = ("pwd", "grp", "fcntl", "pty", "termios", "resource")               # not on the third host
UNIX_NAMES = {os: ("getuid", "geteuid", "getgid", "getegid", "getsid", "setsid", "getpgid", "killpg", "fork", "forkpty",
                   "openpty", "pidfd_open", "O_NONBLOCK", "O_CLOEXEC"),      # nor these names of the two modules
              signal: ("SIGHUP", "SIGKILL", "pidfd_send_signal")}
OTHERS = ("ade.adapters.posix", "ade.adapters.macos")                        # the modules of the other two hosts


class Refused(importlib.abc.MetaPathFinder):
    """Asked before every other finder: the six modules are not there."""

    def find_spec(self, name, path=None, target=None):
        """No module of that name, or no answer: the next finder's."""
        if name in ABSENT:                                                   # as on a machine without it
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return None                                                          # any other module


class Said:
    """A log that keeps its lines."""
    lines: list = []                                                         # (event, fields)

    def event(self, name, **fields):
        """Kept."""
        self.lines.append((name, fields))                                    # read at the end


def forced() -> None:
    """From here this process is on the third host, for `ade` and for every import still to come."""
    for name in ABSENT:                                                      # loaded by the interpreter's own modules
        sys.modules.pop(name, None)                                          # asked again when `ade` imports it
    sys.meta_path.insert(0, Refused())                                       # before the built-in ones
    for module, names in UNIX_NAMES.items():                                 # what `os` and `signal` lack there
        for name in names:                                                   # each of them
            if hasattr(module, name):                                        # this interpreter has it
                delattr(module, name)                                        # gone
    from ade.adapters import host                                            # the one that names the system
    host.host = lambda: host.WINDOWS                                         # read by the table at each call


def imported() -> "list[str]":
    """Every module of the package imported, but the other two hosts' own; their names."""
    import ade                                                               # the package itself
    names = [m.name for m in pkgutil.walk_packages(ade.__path__, "ade.", onerror=lambda name: None)
             if not m.name.startswith(OTHERS)]                               # each of the others on its own host
    for name in names:                                                       # one by one
        importlib.import_module(name)                                        # an absent module fails here
    return names                                                             # counted by the test


def built() -> "tuple[object, list[str]]":
    """The whole backend over the launcher's own adapters (nothing read, started or served); the adapters' classes."""
    from ade import launcher                                                 # the composition root
    from ade.adapters import hosted                                          # the table

    class Homed(hosted.half("env")):
        """The refused environment with a home, which the launcher reads when it builds."""

        def home(self):
            """A made-up one."""
            return Path("/made")                                             # never looked at
    backend = launcher.build(launcher.adapters_over(Homed({})))              # every adapter, every use case, the routes
    return backend, sorted({type(value).__name__ for value in vars(backend.adapters).values()})  # for the test


def starts(adapters) -> "dict[str, str]":
    """Whose way each of the four parts that start a program was given, and whose paths the watcher says."""
    given = {"claude": adapters.cli._run, "installed": adapters.cli._installed, "git": adapters.git._run,
             "watch": adapters.watch._start}                                 # as the launcher built them
    return {**{part: call.__module__ for part, call in given.items()}, "paths": adapters.watch._host}  # each one's home


def asked(call) -> "list[str]":
    """What `call` said: its error's kind and words, or its answer's kind and text."""
    try:
        answer = call()                                                      # a plain call's, or a coroutine
        answer = asyncio.run(answer) if asyncio.iscoroutine(answer) else answer  # to its end
    except Exception as error:                                               # noqa: BLE001 the refusal, or a crash
        return [type(error).__name__, str(error)]                            # compared by the test
    return [type(answer).__name__, str(answer)]                              # an answer its callers read


async def within(call) -> None:
    """`call` made while a loop runs, as the backend makes it."""
    call()                                                                   # its answer is not asked


def halves() -> "dict[str, list[str]]":
    """Each part of the table asked once, through its own function, as the app asks it."""
    from ade.adapters import hosted                                          # the table
    from ade.adapters.cli_lines import CliLines                              # what runs a server's line
    from ade.adapters.clock import Clock                                     # the end's bound
    from ade.model.command_line import CommandLine                           # that line
    log, env, here = Said(), hosted.env({}), Path("/made/notes.txt")         # what the calls are given
    calls = {"env.home": env.home, "env.app_dirs": env.app_dirs, "env.shell_program": env.shell_program,
             "env.shell_line": env.shell_line, "env.config_dir": env.config_dir, "env.temp_folders": env.temp_folders,
             "login_environment": lambda: hosted.login_environment("/made/shell", {}, log),
             "fs.read_text": lambda: hosted.fs().read_text("/made", 1),
             "run": lambda: hosted.run()(["made"], None, {}, 1.0, 1), "stream": lambda: hosted.stream()(["made"], None, {}),
             "installed": lambda: hosted.installed()("made", {}), "git_program.now": lambda: hosted.git_program().now({}),
             "new_pty.open": lambda: hosted.new_pty()().open(["made"], "/", {}, 80, 24),
             "parents.of": lambda: hosted.parents(log).of(1),
             "clients.others": lambda: hosted.clients(log).others("made", None, None),
             "process_end.hang_up": lambda: hosted.process_end(log).hang_up(4242, "made"),
             "outlive.start": lambda: hosted.outlive(CliLines()).start(CommandLine(("made",), "/"), {}, 1.0, "made"),
             "peer.owner": lambda: hosted.peer().owner("127.0.0.1", 1, "127.0.0.1", 2), "peer.own": hosted.peer().own,
             "claim": lambda: hosted.claim(env), "alive": lambda: hosted.alive(4242),
             "on_stop_signal": lambda: within(lambda: hosted.on_stop_signal(lambda: None)),
             "parent.listen": lambda: hosted.parent(log).listen(lambda: None, lambda: None),
             "backend_start.start": lambda: type(hosted.backend_start())(interpreter="/made/python").start(),
             "leads_its_session": hosted.leads_its_session,
             "backend_end.end": lambda: hosted.backend_end(Clock()).end(4242, lambda: True, None),
             "client_launcher": lambda: hosted.client_launcher(here, ["/made/haides"]),
             "autostart.said": lambda: hosted.autostart(env).said(), "autostart.on": lambda: hosted.autostart(env).on(),
             "browser.open_window": lambda: hosted.browser().open_window("http://127.0.0.1:1/"),
             "address_opener": lambda: hosted.address_opener()("https://made.example/"),
             "profiles.dump_raw": lambda: hosted.profiles().dump_raw(),
             "file_manager.reveal": lambda: hosted.file_manager("/made").reveal(here),
             "file_manager.exists": lambda: hosted.file_manager("/made").exists(here),
             "default_app.open": lambda: hosted.default_app().open(here),
             "dialog.available": lambda: hosted.dialog(log).available(),
             "fonts.monospace_families": lambda: hosted.fonts().monospace_families()}
    sys.frozen = True                                                        # packaged: the start's repair is asked
    calls["clean_library_path"] = hosted.clean_library_path                  # from source it is not
    said = {name: asked(call) for name, call in calls.items()}               # one by one
    del sys.frozen                                                           # from source again
    return {**said, "the log": [str(line) for line in log.lines]}            # what was said there instead


def entered() -> "dict[str, list]":
    """The entry point given each of its lines; its exit code, its standard output, its standard error."""
    from ade import __main__ as entry                                        # `haides`
    ends = {}                                                                # the line → what it did
    for line in ("", "--no-window", "--stop", "--autostart status", "--shell", "commands"):  # every way in
        out, err = io.StringIO(), io.StringIO()                              # both streams
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):  # of this line alone
            code = entry.main(line.split())                                  # as typed
        ends[line] = [code, out.getvalue(), err.getvalue()]                  # for the test
    return ends                                                              # in order


if __name__ == "__main__":                                                   # run by the test, as a module
    forced()                                                                 # before any module of `ade` but one
    names, (backend, classes) = imported(), built()                          # the package, then the backend
    report = {"imported": names, "built": classes, "said": halves(), "entered": entered(),
              "starts": starts(backend.adapters),                            # who starts the programs it runs
              "others": sorted(n for n in sys.modules if n.startswith(OTHERS))}  # the other hosts' modules, loaded
    print(json.dumps(report))                                                # one line
