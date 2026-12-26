"""`windows.env`: the folders, the shell and the start's two steps of the third host, on any host: the paths are that
system's as text, and a file is «there» when the test says so."""
import asyncio                                                               # the login environment's coroutine
import json                                                                  # the cases shared with the shell
from pathlib import Path, PureWindowsPath                                    # their file; both separators as one

import pytest                                                                # one case per environment

from ade import launcher                                                     # who tells each part
from ade.adapters.env import PTY_TERM, Env                                   # what every pty is given; the first's
from ade.adapters.refusal import Refused                                     # a variable missing
from ade.adapters.windows import env as halves                               # under test
from tests.fakes.app import fake_adapters                                    # an app with no system
from tests.windows.standins import put                                       # a call to the system, replaced

HOME, LOCAL = "C:\\Users\\made", "D:\\Local\\made"                           # a made-up person's two folders
SHIPPED = "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe"   # where the system keeps its own
CMD = "C:\\Windows\\System32\\cmd.exe"                                       # the command processor
SHARED = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "app_folders.json").read_text(encoding="utf-8"))
CASES = [case for case in SHARED["cases"] if case["host"] == "windows"]      # this host's
PLACES = {"SystemRoot": "C:\\Windows", "ComSpec": CMD, "Path": "C:\\Windows;bin;C:\\Tools;C:\\Later"}  # `bin`: relative


def folders(environ):
    """The four folders of that environment, as that system's paths."""
    dirs = halves.WinEnv(environ).app_dirs()                                 # the half's answer
    return {name: PureWindowsPath(str(getattr(dirs, name))) for name in ("config", "data", "runtime", "home")}


def under(base):
    """The app's folders when its base is `base`."""
    return {"config": PureWindowsPath(base, "config"), "data": PureWindowsPath(base), "runtime": PureWindowsPath(base),
            "home": PureWindowsPath(HOME)}                                   # the settings one level down


@pytest.mark.parametrize("environ, base", [
    ({"USERPROFILE": HOME, "LOCALAPPDATA": LOCAL}, LOCAL + "\\haides"),
    ({"UserProfile": HOME, "LocalAppData": LOCAL}, LOCAL + "\\haides"),      # the names as the system writes them
    ({"USERPROFILE": HOME}, HOME + "\\AppData\\Local\\haides"),
    ({"USERPROFILE": HOME, "LOCALAPPDATA": "relative"}, HOME + "\\AppData\\Local\\haides"),
    ({"USERPROFILE": HOME, "HOME": "C:\\msys64\\home\\made", "XDG_CONFIG_HOME": "C:\\x", "APPDATA": "C:\\r"},
     HOME + "\\AppData\\Local\\haides")])                                    # Git's shell, another convention, roaming
def test_the_folders_are_on_this_machine_under_the_persons_profile(environ, base):
    # Catches: the token written in the folder that roams to other machines, a home taken from Git's shell, a folder
    # under the current one, or a variable missed because of its case.
    assert folders(environ) == under(base)                                   # all four


def test_a_folder_whose_files_would_be_too_long_carries_the_mark():
    # Catches: a setting that cannot be saved because the person's folder is a long one, the mark in every path a
    # person reads, or a folder of the network written as a drive's.
    given = {"USERPROFILE": HOME, "LOCALAPPDATA": "C:/" + "a" * 149}         # with the app's folder: 159 characters
    assert str(halves.WinEnv(given).app_dirs().data) == "C:\\" + "a" * 149 + "\\haides"  # its longest name fits
    dirs = halves.WinEnv({**given, "LOCALAPPDATA": "C:/" + "a" * 150}).app_dirs()  # one more
    marked = PureWindowsPath("\\\\?\\C:\\" + "a" * 150 + "\\haides\\config")  # its longest name would not fit
    assert PureWindowsPath(str(dirs.config)) == marked                       # each folder under it too
    assert str(dirs.home) == HOME                                            # programs start there: never marked
    made, below = halves.WinEnv(given), 5 * 256                              # room for whatever a session writes
    assert str(made.extended(Path("c:\\Users\\M\\.claude"), below)) == "\\\\?\\C:\\Users\\M\\.claude"  # one form
    assert str(made.extended(Path("\\\\server\\people\\M"), below)) == "\\\\?\\UNC\\server\\people\\M"  # a share's
    for text in ("relative", "C:here", "C:\\Users\\M"):                      # not whole; short, with no more to come
        assert str(made.extended(Path(text))) == text                        # as given


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_the_folders_are_the_ones_the_shell_reads(case):
    # Catches: this half parting from the shell's copy of the rule (`shell/paths.js`): the window's files, its lock and
    # its logs would land where the backend never looks.
    assert folders(case["environ"]) == {name: PureWindowsPath(path) for name, path in case["want"].items()}  # alike


def test_the_shared_file_holds_this_hosts_cases():
    # Catches: this host's cases gone from the shared file, so that neither copy checks them any more.
    assert len(CASES) >= 5                                                   # another drive, no variable, no place


@pytest.mark.parametrize("environ", [{}, {"HOME": HOME}, {"USERPROFILE": "made"}, {"USERPROFILE": "\\made"}])
def test_with_no_profile_the_folders_are_refused_by_name(environ):
    # Catches: settings and a token written under whatever folder the app was started in.
    for call in (halves.WinEnv(environ).home, halves.WinEnv(environ).app_dirs, halves.WinEnv(environ).config_dir):
        with pytest.raises(Refused, match="^not available on this system: the person's home: USERPROFILE"):
            call()                                                           # each of the three that need it


def test_claude_codes_folder_is_in_the_profile_or_where_its_variable_says():
    # Catches: the default taken when the person moved it.
    assert PureWindowsPath(str(halves.WinEnv({"USERPROFILE": HOME}).config_dir())) == PureWindowsPath(HOME, ".claude")
    assert str(halves.WinEnv({"claude_config_dir": "E:\\c"}).config_dir()) == "E:\\c"  # as set, whatever the case


@pytest.mark.parametrize("environ, said", [
    ({"Temp": "C:\\Users\\M\\Temp", "TMP": "C:\\Users\\M\\Temp"}, ("C:\\Users\\M\\Temp",)),
    ({"TEMP": "D:\\one", "tmp": "D:\\two"}, ("D:\\one", "D:\\two")), ({"TEMP": "one", "TMP": ""}, ()), ({}, ())])
def test_the_folders_of_scratch_files_are_the_ones_its_environment_names(environ, said):
    # Catches: a session's plan or scratch file offered as a checkout it worked in, or a relative name taken for one.
    assert halves.WinEnv(environ).temp_folders() == said                     # absolute, each once
    assert Env({"TEMP": "/made", "TMPDIR": "/made"}).temp_folders() == ()    # the first host's are known by their path


def test_a_folder_of_scratch_files_is_never_offered_as_a_checkout(tmp_path, monkeypatch):
    # Catches: the folders found, and not told to the part that offers a session's checkouts.
    given, adapters = [], fake_adapters(tmp_path)                            # what it is told; the fakes
    monkeypatch.setattr(launcher.Worktrees, "use_worked", lambda self, worked, ignored: given.extend(ignored()))  # told
    monkeypatch.setattr(adapters.env, "temp_folders", lambda: ("C:\\made\\Temp",), raising=True)  # this host's
    launcher.build(adapters)                                                 # as at a start
    assert "C:\\made\\Temp" in given                                         # beside the CLI's own folders


def test_a_pty_loses_a_session_and_a_terminal_whatever_the_case_of_their_names():
    # Catches: a session's variable passed on because its name came in another case: a session started in the app would
    # believe that it runs inside another.
    given = {"Path": "C:\\Tools", "ClaudeCode": "1", "wt_session": "x", "Vscode_Injection": "1", "SystemRoot": "C:\\W"}
    assert halves.WinEnv(given).pty_environment() == {"PATH": "C:\\Tools", "SYSTEMROOT": "C:\\W", **PTY_TERM}


@pytest.mark.parametrize("path, said", [
    ("C:\\Tools;D:\\x", f"C:\\Tools;D:\\x;{HOME}\\.local\\bin"), (None, HOME + "\\.local\\bin"),
    (f"C:\\Tools;{HOME.lower()}\\.LOCAL\\bin\\", f"C:\\Tools;{HOME.lower()}\\.LOCAL\\bin\\")])
def test_claude_code_is_looked_for_where_its_installer_puts_it(path, said):
    # Catches: «Claude Code is not installed» said right after its installation, or its folder before the person's own.
    given = {"UserProfile": HOME, **({} if path is None else {"Path": path})}  # with a PATH, and without one
    assert halves.WinEnv(given).pty_environment()["PATH"] == said            # last, and once
    assert halves.WinEnv(given).environment().get("PATH") == path            # the process's own is as it was


def test_the_systems_folder_is_in_every_environment(monkeypatch):
    # Catches: a program started from a cleaned environment that cannot load the system's own libraries (a `claude`
    # that ends at once, a backend with no event loop), and a value of the person's replaced.
    monkeypatch.setenv("SYSTEMROOT", "C:\\Own")                              # this process's
    assert halves.complete({"Path": "x"}) == {"PATH": "x", "SYSTEMROOT": "C:\\Own"}  # put in
    assert halves.complete({"systemroot": "D:\\Given"}) == {"SYSTEMROOT": "D:\\Given"}  # as given, whatever the case
    assert halves.WinEnv({}).pty_environment()["SYSTEMROOT"] == "C:\\Own"    # what a session gets


@pytest.mark.parametrize("there, line", [
    ({"C:\\Tools\\pwsh.exe", "C:\\Later\\pwsh.exe", SHIPPED, CMD}, ("C:\\Tools\\pwsh.exe", "-NoLogo")),
    ({"bin\\pwsh.exe", SHIPPED, CMD}, (SHIPPED, "-NoLogo")),                 # a relative folder is passed over
    ({CMD}, (CMD,))])
def test_the_shell_is_the_newest_powershell_that_is_there(monkeypatch, there, line):
    # Catches: a program taken from the current folder, one named without its path (the system would search again), or
    # PowerShell's flag given to the command processor.
    monkeypatch.setattr(halves.os.path, "isfile", lambda path: path in there)  # this machine's programs
    assert halves.WinEnv(PLACES).shell_line() == line                        # the whole line


def test_with_no_shell_there_it_is_refused_by_name(monkeypatch):
    # Catches: a pane that starts an empty line.
    monkeypatch.setattr(halves.os.path, "isfile", lambda path: False)        # nothing there
    with pytest.raises(Refused, match="the person's shell"):                 # by name
        halves.WinEnv(PLACES).shell_line()                                   # asked


def test_the_login_shell_is_not_run_and_that_is_said():
    # Catches: a shell started for nothing at every start, or the person's variables changed on the way.
    said, own = [], {"Path": "C:\\Tools"}                                    # the log's lines; the process's own
    log = type("Log", (), {"event": lambda self, name, **fields: said.append((name, fields))})()  # kept
    assert asyncio.run(halves.login_environment("C:\\none.exe", own, log)) == own  # nothing added
    assert said == [("start.login_environment", {"state": "own", "reason": halves.INHERITED})]  # once


def test_the_bundles_folder_leaves_the_search_for_libraries(monkeypatch):
    # Catches: `git` or `claude` started from the packaged app with the bundle's own libraries.
    asked = []                                                               # what the system was given
    put(monkeypatch, SetDllDirectoryW=asked.append)                          # instead of the system's
    halves.clean_library_path()                                              # as `__main__` does, packaged
    assert asked == [None]                                                   # the system's own order, not an empty text
