"""The first host's answers, frozen before another host gets a half: the class of every adapter the launcher builds, the
folders, shell and environment read for made-up ones, every line the app starts beside Claude Code's and git's, a
session's two shells, the start apart, the shell mode's start, the claim, the signals, the client's probe and the
packaged start's repair; each written out here.

Everything goes in where a start goes in (`launcher.adapters_over`, `launcher.run`, `shell_mode`, `__main__`) and is
read where the system would see it (`subprocess.Popen`, `os.kill`, the disk): which module holds a part is not asked,
so a part may move and must leave every line here as it is. The PATH holds stand-ins alone, every folder is the
test's own, and no signal leaves the test.
"""
import asyncio                                                               # the adapters' coroutines, the signals' loop
import fcntl                                                                 # whether the claim is held
import os                                                                    # the client's probe; an environment
import pwd                                                                   # the account, made up
import signal                                                                # the hang-up
import subprocess                                                            # every start of the app goes through it
import sys                                                                   # this interpreter; «packaged»
import types                                                                 # a made-up account
from pathlib import Path                                                     # folders

import pytest                                                                # the cases

from ade import __main__ as entry                                            # the flags, the packaged start
from ade import launcher, shell_mode                                         # the two starts
from ade.adapters import host                                                # the host, named
from ade.adapters.control_file import ControlFile                            # the file a client finds
from ade.adapters.env import Env                                             # the environment read
from ade.cli import ade as client                                            # the client's probe
from tests.contract.standins import standin                                  # programs that do nothing
from tests.desktop_rig import REPO, own_folders                              # the test's own folders
from tests.fakes.app import fake_adapters                                    # a backend that touches nothing
from tests.usecases import rig as wiring                                     # the use cases' rig, given its adapters
from tests.usecases.tab_shell_rig import KEYS, TabShellRig                   # a session's two shells, shown

ADAPTERS = {                                                                 # field of `Adapters` → its class
    "clock": "clock.Clock", "env": "env.Env", "log": "log.Log", "browser": "browser.Browser", "cli": "claude.cli.ClaudeCli",
    "file_manager": "file_manager.FileManager", "store": "settings_store.SettingsStore", "git": "git_reader.GitReader",
    "transcripts": "claude.transcript_reader.TranscriptReader", "fs": "fs_reader.FsReader", "watch": "fs_watch.FsWatch",
    "highlighter": "highlighter.Highlighter", "fonts": "font_lister.FontLister", "peer": "peer.PeerReader",
    "profiles": "terminal_profiles.TerminalProfiles", "control": "control_file.ControlFile",
    "clients": "attach_clients.AttachClients", "seen": "seen_store.SeenStore", "record": "record_store.RecordStore",
    "dialog": "folder_dialog.FolderDialog", "process_end": "process_end.ProcessEnd", "ready": "ready_store.ReadyStore",
    "diff_seen": "diff_seen_store.DiffSeenStore", "default_app": "default_app.DefaultApp", "forks": "claude.fork_source.ForkSource"}
ACCOUNT = types.SimpleNamespace(pw_dir="/home/account", pw_shell="/usr/bin/account-shell")  # the password database's
SET = {"HOME": "/home/made", "SHELL": "/usr/bin/made-shell", "CLAUDE_CONFIG_DIR": "/made/claude", "PATH": "/made/bin",
       "XDG_CONFIG_HOME": "/made/config", "XDG_DATA_HOME": "/made/data", "XDG_RUNTIME_DIR": "/run/user/4242",
       "TERM": "dumb", "TERM_PROGRAM": "another", "VTE_MADE_UP": "1", "CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "0000000a"}
KEPT = ("HOME", "SHELL", "CLAUDE_CONFIG_DIR", "PATH", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR")
OWN_TERMINAL = "import os; print(*os.get_terminal_size(os.open('/dev/tty', os.O_RDWR)))"  # a shell would take one by itself
WIDGET = {"TERM": "xterm-256color", "COLORTERM": "truecolor"}                # what every pty is told
READ = [                                                                     # (environment, folders, Claude's, shell, pty's)
    (SET, ("/made/config/haides", "/made/data/haides", "/run/user/4242/haides", "/home/made"), "/made/claude",
     "/usr/bin/made-shell", {**{name: SET[name] for name in KEPT}, **WIDGET}),
    ({"HOME": "/home/made", "SHELL": "relative"}, ("/home/made/.config/haides", "/home/made/.local/share/haides",
     "/home/made/.local/share/haides", "/home/made"), "/home/made/.claude", "/usr/bin/account-shell",
     {"HOME": "/home/made", "SHELL": "relative", **WIDGET}),
    ({}, ("/home/account/.config/haides", "/home/account/.local/share/haides", "/home/account/.local/share/haides",
     "/home/account"), "/home/account/.claude", "/usr/bin/account-shell", WIDGET),
]
URL = "http://127.0.0.1:41234/made-up"                                       # an address, opened by nobody
SHOW = ["gdbus", "call", "--session", "--timeout", "2", "--dest", "org.freedesktop.FileManager1", "--object-path",
        "/org/freedesktop/FileManager1", "--method", "org.freedesktop.FileManager1.ShowItems"]
LINES = [                                                                    # (what is asked, the programs there, every line
    (lambda a, f: a.clients.others("0000000a", None, None), ["ps"],          # tried with whether it leads a session)
     [(["ps", "-ww", "-eo", "pid=,args="], True)]),
    (lambda a, f: a.process_end.hang_up(424242, "made-up"), [], [(["ps", "-ww", "-o", "args=", "-p", "424242"], True)]),
    (lambda a, f: a.fonts.monospace_families(), ["fc-list", "fc-match"], [
        (["fc-list", ":spacing=mono", "family"], True), (["fc-match", "-f", "%{{family}}", "monospace"], True)]),
    (lambda a, f: a.profiles.dump_raw(), ["dconf"], [(["dconf", "dump", "/org/gnome/terminal/legacy/profiles:/"], True)]),
    (lambda a, f: a.browser.open_window(URL), ["flatpak"], [(["flatpak", "info", "com.google.Chrome"], False),
     (["flatpak", "run", "com.google.Chrome", f"--app={URL}"], True)]),
    (lambda a, f: a.browser.open_window(URL), ["xdg-open"], [(["flatpak", "info", "com.google.Chrome"], False),
     (["google-chrome", f"--app={URL}"], True), (["chromium", f"--app={URL}"], True),
     (["chromium-browser", f"--app={URL}"], True), (["xdg-open", URL], True)]),
    (lambda a, f: a.file_manager.reveal(f), ["gdbus"], [([*SHOW, "['file://{file}']", ""], False)]),
    (lambda a, f: a.file_manager.reveal(f), ["xdg-open"], [([*SHOW, "['file://{file}']", ""], False),
     (["xdg-open", "{folder}"], True)]),
    (lambda a, f: a.default_app.open(f), ["xdg-open"], [(["xdg-open", "{file}"], True)]),
]


@pytest.fixture(autouse=True)
def the_first_host(monkeypatch):
    """The first host, named: these are its answers, whichever host runs the suite."""
    monkeypatch.setattr(host, "host", lambda: host.LINUX)                    # read by the table at each call


@pytest.fixture
def own(tmp_path, monkeypatch):
    """The test's own folders, and a PATH that holds what the test puts in `bin` alone; the folders' values."""
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))                        # no program of the person's
    return own_folders(monkeypatch, tmp_path)                                # never the person's folders


@pytest.fixture
def starts(monkeypatch):
    """Every line this process tries to start, in order, with whether it leads a session of its own; each still
    starts, or fails to, as it would."""
    tried = []                                                               # (line, a session of its own)

    class Recorded(subprocess.Popen):
        """The library's own, its line kept."""

        def __init__(self, args, **kwargs):
            """Kept, then started."""
            tried.append((list(args), kwargs.get("start_new_session", False)))  # as asked
            super().__init__(args, **kwargs)                                 # and as it would be
    monkeypatch.setattr(subprocess, "Popen", Recorded)                       # the adapters' and the event loop's
    return tried                                                             # read by the test


def test_every_adapter_of_a_start_is_the_class_it_was():
    # Catches: a wrapper, a subclass or another host's half handed to a use case here, a second port asked for, or a
    # window or a parent where there was none.
    made = launcher.adapters_over(Env(SET))                                  # what the real start builds
    found = {name: f"{type(getattr(made, name)).__module__}.{type(getattr(made, name)).__qualname__}" for name in ADAPTERS}
    assert found == {name: f"ade.adapters.{where}" for name, where in ADAPTERS.items()}  # class for class
    assert (made.new_pty.__module__, made.new_pty.__qualname__) == ("ade.adapters.pty_bridge", "Pty")  # the class itself
    assert (made.port, made.window, made.parent, made.file_manager.home) == (7841, True, None, "/home/made")


@pytest.mark.parametrize("environ, folders, claude, shell, given", READ, ids=["set", "relative", "empty"])
def test_the_environment_reads_as_it_did(environ, folders, claude, shell, given, monkeypatch):
    # Catches: a folder, a shell, Claude Code's place or a variable of a pty that moved with the code, or an account
    # no longer asked when the environment does not say.
    monkeypatch.setattr(pwd, "getpwuid", lambda uid: ACCOUNT)                # never the person's record
    env, dirs = Env(environ), Env(environ).app_dirs()                        # the reader; the app's folders
    assert (str(dirs.config), str(dirs.data), str(dirs.runtime), str(dirs.home)) == folders  # the four
    assert (str(env.config_dir()), env.shell_program(), str(env.home())) == (claude, shell, folders[3])  # the rest
    assert env.pty_environment() == given and env.environment() == dict(environ)  # a pty's; the whole, as it is
    assert env.caller_session_id() == environ.get("CLAUDE_CODE_SESSION_ID")  # the session that asks


@pytest.mark.parametrize("asked, there, lines", LINES, ids=["list", "hang-up", "fonts", "profiles", "window", "page",
                                                            "show", "show-folder", "open"])
def test_every_line_the_app_starts_is_written_as_it_was(asked, there, lines, own, starts, tmp_path):
    # Catches: another program, option or order, a fallback gone, or a program started inside this one's session (the
    # terminal's Ctrl+C would reach it).
    file = tmp_path / "notes.txt"                                            # a plain file
    file.write_text("made up\n", encoding="utf-8")                           # it can be shown and opened
    for name in there:                                                       # the programs of this case
        standin(tmp_path / "bin", name)                                      # each answers 0 and prints nothing
    if not there:                                                            # `ps` of no such process
        standin(tmp_path / "bin", "ps", code=1)                              # says so
    said = asked(launcher.adapters_over(Env()), file)                        # as a use case asks
    if asyncio.iscoroutine(said):                                            # most ports
        asyncio.run(said)                                                    # to its end
    want = [([word.format(file=file, folder=tmp_path) for word in line], apart) for line, apart in lines]  # written out
    assert starts == want                                                    # these, in this order, and no other


def test_a_hang_up_is_one_sighup_to_the_process_listed(own, tmp_path, monkeypatch):
    # Catches: another signal, a second one, or a group signalled, when a session of another terminal is ended.
    standin(tmp_path / "bin", "ps", stdout="claude --made-up\n")             # the process is Claude Code's
    sent = []                                                                # (pid, signal)
    monkeypatch.setattr(os, "kill", lambda pid, sig: sent.append((pid, sig)))  # nothing leaves the test
    made = launcher.adapters_over(Env())                                     # what the real start builds
    assert asyncio.run(made.process_end.hang_up(424242, "made-up")) is True  # said as sent
    assert sent == [(424242, signal.SIGHUP)]                                 # one hang-up


def test_the_clients_probe_is_signal_0_to_the_control_files_process(own, monkeypatch):
    # Catches: a probe that sends something, asks another process, or is left out (a dead backend would be followed).
    control, sent = ControlFile(Env()), []                                   # the test's own file; (pid, signal)
    control.write("http://127.0.0.1:1", "made-up")                           # this process, a port nobody answers on
    monkeypatch.setattr(os, "kill", lambda pid, sig: sent.append((pid, sig)))  # nothing leaves the test
    with pytest.raises(client.StaleBackend):                                 # it lives and does not answer
        client.find_backend(control)                                         # as every command of the client starts
    assert sent == [(os.getpid(), 0)]                                        # asked once


def test_a_pty_gives_its_child_a_terminal_of_the_size_asked(own):
    # Catches: a child with no controlling terminal (no Ctrl+C, no resize reaches it), or another size at its start.
    async def body():
        pty, out, ended = launcher.adapters_over(Env()).new_pty(), bytearray(), asyncio.Event()  # one, unopened
        pty.on_output(out.extend)                                            # what the child prints
        pty.on_exit(lambda code: ended.set())                                # its end
        await pty.open([sys.executable, "-I", "-c", OWN_TERMINAL], "/", {"TERM": "dumb"}, 91, 23)  # opens its own terminal
        await asyncio.wait_for(ended.wait(), 20)                             # bounded
        return bytes(out), await pty.close()                                 # what it said, how it ended
    assert asyncio.run(body()) == (b"91 23\r\n", 0)                          # columns, rows: it has one, of that size


def test_each_shell_of_a_session_is_the_persons_own_as_a_login_shell(tmp_path, monkeypatch):
    # Catches: a shell of the drawer or of its tab started without its login flag (the person's profile would not be
    # read), by another program than the environment's, or with other variables than every pty's.
    def with_the_real_reader(root):
        """A fake for every adapter but the environment, read for real from made-up variables."""
        adapters = fake_adapters(root)                                       # they touch nothing
        adapters.env = Env(SET)                                              # the reader a start gets
        return adapters                                                      # what the rig is wired over
    monkeypatch.setattr(wiring, "fake_adapters", with_the_real_reader)       # the rig's own start

    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows, no shell
        await rig.tab_shown(KEYS[0])                                         # the page's click on «Shell»
        await rig.shown(KEYS[0])                                             # then the drawer
        return [(p.opened.argv, p.opened.env) for p in rig.ptys if p.opened.argv[0] == SET["SHELL"]]  # both shells
    asked = (("/usr/bin/made-shell", "-l"), {**{name: SET[name] for name in KEPT}, **WIDGET})  # the line, the variables
    assert asyncio.run(body()) == [asked, asked]                             # the tab's, the drawer's


def test_a_backend_apart_leads_its_session_with_no_terminal(own, monkeypatch, capsys):
    # Catches: a detached start in this terminal's session, one that writes to it, from another folder or interpreter.
    asked = []                                                               # (line, how)

    class NotStarted:
        """A start that is recorded and never made: a process that failed at once."""
        pid = 424242                                                         # no process of anyone's

        def __init__(self, args, **kwargs):
            """Kept."""
            asked.append((list(args), kwargs))                               # as asked

        def poll(self) -> int:
            """It ended, failed: the wait for it ends too."""
            return 1                                                         # not a clean end
    monkeypatch.setattr(subprocess, "Popen", NotStarted)                     # no process at all
    monkeypatch.setattr(os, "getsid", lambda pid: 0)                         # typed in a terminal of another session
    assert entry.main(["--no-window"]) == 1 and "exit code 1" in capsys.readouterr().err  # said as failed
    none = subprocess.DEVNULL                                                # the null device
    assert asked == [([sys.executable, "-m", "ade", "--no-window"], {"cwd": str(REPO), "env": None, "stdin": none,
                      "stdout": none, "stderr": none, "start_new_session": True})]  # one start, apart


class Built(Exception):
    """The shell mode asked for its adapters: its start stops there."""


def test_the_shell_mode_reads_the_login_shell_and_writes_the_clients_launcher(own, starts, tmp_path, monkeypatch):
    # Catches: other login flags or another script (the person's PATH would be lost), or a launcher with other text or
    # another mode (a session would find no `haides`).
    shell, seen = tmp_path / "shell", []                                     # the person's, stood in for; the adapters'
    shell.write_text("#!/bin/sh\nPATH=/login/bin:/usr/bin:/bin exec /bin/sh -c \"$4\"\n", encoding="utf-8")  # a login PATH
    shell.chmod(0o755)                                                       # run by its path

    def adapters_over(env):
        """The environment kept; nothing is built or served."""
        seen.append(env)                                                     # for the check
        raise Built                                                          # the start stops here
    monkeypatch.setenv("SHELL", str(shell))                                  # the person's shell
    monkeypatch.setattr(sys, "frozen", True, raising=False)                  # the packaged app
    monkeypatch.setattr(launcher, "adapters_over", adapters_over)            # what the mode asks next
    with pytest.raises(Built):                                               # it got that far
        asyncio.run(shell_mode._served())                                    # the mode's start
    folder = Path(own["XDG_DATA_HOME"]) / "haides" / "bin"                   # the launcher's folder
    script = ("printf '%s\\n' ade-login-environment-7f3a2c-begin; env -0; "
              "printf '\\n%s\\n' ade-login-environment-7f3a2c-end")          # the block, between its markers
    assert starts == [([str(shell), "-l", "-i", "-c", script], True)]        # one interactive login shell
    assert seen[0].pty_environment()["PATH"] == f"{folder}:/login/bin:/usr/bin:/bin:{tmp_path / 'bin'}"  # in this order
    gone = ("haides: the app that wrote this command is not running, or was moved or removed: start the app, then run "
            "the command again")                                             # the one line
    assert (folder / "haides").read_text(encoding="utf-8") == (              # the whole file
        f"#!/bin/sh\n[ -e {sys.executable} ] || {{ printf '%s\\n' '{gone}' >&2; exit 2; }}\nexec {sys.executable} \"$@\"\n")
    assert ((folder / "haides").stat().st_mode & 0o777, folder.stat().st_mode & 0o777) == (0o755, 0o700)  # both modes


def test_a_served_backend_holds_its_folder_and_ends_on_three_signals(tmp_path, monkeypatch):
    # Catches: a signal no longer heard (a closed terminal would kill the backend and leave its files), a claim that
    # locks nothing, a file others may read, or one left behind.
    heard, there, added = [], {}, asyncio.SelectorEventLoop.add_signal_handler  # signals; files; the loop's own

    def recorded(loop, sig, callback, *args):
        """Kept, then added as it would be."""
        heard.append((signal.Signals(sig).name, callback))                   # in order
        added(loop, sig, callback, *args)                                    # the real handler

    def look(_url):
        """The window opens: the files there, whether the lock is held; then the hang-up's own end."""
        runtime = adapters.env.app_dirs().runtime                            # the backend's folder
        there.update({p.name: oct(p.stat().st_mode & 0o777) for p in runtime.iterdir()})  # each with its mode
        with open(runtime / "ade.lock", "rb") as handle, pytest.raises(BlockingIOError):  # another start's look
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)               # it is held
        asyncio.get_running_loop().call_soon(heard[-1][1])                   # as the signal would
    monkeypatch.setattr(asyncio.SelectorEventLoop, "add_signal_handler", recorded)  # the backend's loop
    adapters = fake_adapters(tmp_path, on_open=look)                         # a backend that touches nothing
    assert launcher.run(launcher.build(adapters)) == 0                       # served, then a clean end
    assert [name for name, _ in heard] == ["SIGINT", "SIGTERM", "SIGHUP"]    # the three
    assert there == {"ade.lock": "0o600", "control.json": "0o600"}           # the person's alone
    assert list(adapters.env.app_dirs().runtime.iterdir()) == []             # nothing left behind


def test_a_packaged_start_puts_its_parents_environment_back(monkeypatch, capsys):
    # Catches: a program started by the packaged app that gets the bundle's libraries, or the app's own folders first.
    given = {"LD_LIBRARY_PATH": "/bundle:/parent/lib", "LD_LIBRARY_PATH_ORIG": "/mount/app/lib:/parent/lib",
             "APPDIR": "/mount/app", "PATH": "/mount/app/bin:/usr/bin", "XDG_DATA_DIRS": "/mount/app/share",
             "GSETTINGS_SCHEMA_DIR": "/mount/apple:/mount/app"}              # as the bootloader and the image leave it
    for name, value in given.items():                                        # each variable
        monkeypatch.setenv(name, value)                                      # restored after the test
    monkeypatch.setattr(sys, "frozen", True, raising=False)                  # the packaged app
    assert entry.main([]) == 2 and capsys.readouterr().err.startswith("usage: haides --shell")  # no argument: its usage
    assert {name: os.environ.get(name) for name in given} == {
        "LD_LIBRARY_PATH": "/parent/lib", "LD_LIBRARY_PATH_ORIG": None, "APPDIR": "/mount/app", "PATH": "/usr/bin",
        "XDG_DATA_DIRS": None, "GSETTINGS_SCHEMA_DIR": "/mount/apple"}       # the parent's, the image's folder gone


def test_the_autostart_entry_is_looked_for_where_it_was(own, capsys):
    # Catches: an entry written or read in another folder or by another name (the desktop would not start the app).
    assert entry.main(["--autostart", "status"]) == 0                        # nothing there
    assert capsys.readouterr().out == "off: haides does not start with the desktop.\n"  # said
    path = Path(own["XDG_CONFIG_HOME"]) / "autostart" / "haides.desktop"     # its one place
    path.parent.mkdir(parents=True)                                          # the desktop's folder
    path.write_text("[Desktop Entry]\nExec=/usr/bin/made-up\n", encoding="utf-8")  # somebody else's
    assert entry.main(["--autostart", "status"]) == 0                        # found there
    assert capsys.readouterr().out.startswith("an entry not written by haides is there (")  # and left alone
