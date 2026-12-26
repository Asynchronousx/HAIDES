"""The shell's mode writes the client's launcher and puts its folder first on the PATH.

In-process, with «packaged» put in `self_exec` (as its checks do): `shell_mode._served` runs up to the adapters, with
the login shell's environment replaced by a made-up one and `launcher.adapters_over` replaced by a recorder that stops
the start there; the check reads the `Env` the adapters would get, the log's one event, and the folder. Then a real
`python -m ade --shell` from source (`tests/shell_rig`, its own folders, a stand-in SHELL whose block puts a stand-in
`claude` first, as `PUTS_FIRST` does): that `claude` appends the PATH it was given to a file and exits 1, and no entry
of it is the app's `bin` folder. Nothing of the person's is read or run.
"""
import asyncio                                                               # the start, in-process and as a process
import json                                                                  # the log's lines
import sys                                                                   # «packaged», as the interpreter says it
from pathlib import Path                                                     # the folders

import pytest                                                                # the autouse folders, the stop

from ade import shell_mode                                                   # under test
from ade.adapters import client_launcher, hosted                             # its outcome; what a session gets of a PATH here
from tests.desktop_rig import app_dirs, appears, never_left, own_folders     # the test's own folders, the bounds
from tests.shell_rig import ended_by_eof, next_address, shell_env, stand_in_shell, started

SYSTEM_PATH = "/usr/bin:/bin"                                                # no `claude`, no `ade` in either
RECORDS_PATH = "#!/bin/sh\nprintf '%s\\n' \"$PATH\" >> {saw}\nexit 1\n"     # the stand-in `claude`: the PATH it got


class Captured(Exception):
    """The adapters were asked for: the in-process start stops there."""


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder; a stand-in SHELL that is never run."""
    monkeypatch.setenv("SHELL", str(tmp_path / "never-run-shell"))           # absolute: taken as given, never run here
    return own_folders(monkeypatch, tmp_path)                                # never the person's


def served(monkeypatch, login_path: str, packaged: bool):
    """`shell_mode._served` up to the adapters, the login shell's environment being the process's own with PATH
    `login_path`; the `Env` the adapters would have been built over."""
    async def login(_shell, own, _log):
        return {**own, "PATH": login_path}                                   # a made-up login environment
    seen = []                                                                # the Env handed on

    def adapters_over(env):
        seen.append(env)                                                     # kept for the check
        raise Captured                                                       # nothing is built or served
    monkeypatch.setattr(shell_mode, "login_environment", login)              # no shell is run
    monkeypatch.setattr(shell_mode.launcher, "adapters_over", adapters_over)  # the start stops here
    if packaged:                                                             # as a frozen interpreter has it
        monkeypatch.setattr(sys, "frozen", True, raising=False)              # read by `self_exec` alone
    with pytest.raises(Captured):                                            # it got that far
        asyncio.run(shell_mode._served())                                    # the shell's mode's start
    return seen[0]                                                           # the merged environment


def events(own) -> "list[dict]":
    """The log's `start.client_launcher` events, each without its instant."""
    log = app_dirs(own).data / "haides.log"                                  # the app's own log
    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    return [{k: v for k, v in e.items() if k != "at"} for e in lines if e["kind"] == "start.client_launcher"]


def bin_of(own) -> Path:
    """The launcher's folder: the run's data folder's `bin`."""
    return app_dirs(own).data / "bin"                                        # `<data>/haides/bin`


def given(own, path: str) -> str:
    """What a session gets of the PATH `path` on this host, which may put the folders of Claude Code's installers after
    it; on the first host `path` itself."""
    return hosted.env({**own, "PATH": path}).pty_environment()["PATH"]       # as `ClaudeCli` runs every `claude`


def test_packaged_the_launchers_folder_comes_first_on_every_claudes_path(own, monkeypatch):
    # Catches: a launcher written and never put on the PATH (the sessions would find no `ade`), or put after
    # the login shell's entries.
    env = served(monkeypatch, SYSTEM_PATH, packaged=True)                    # packaged
    assert env.pty_environment()["PATH"] == given(own, f"{bin_of(own)}:{SYSTEM_PATH}")  # first, once, then the rest
    assert (bin_of(own) / "haides").is_file()                                   # the launcher is there
    assert events(own) == [{"kind": "start.client_launcher", "state": "written"}]  # one event, no path, no value


def test_a_folder_already_on_the_path_is_not_added_twice(own, monkeypatch):
    # Catches: a PATH that grows a second copy of the folder (a login shell's start files may name it already).
    login_path = f"/usr/bin:{bin_of(own)}:/bin"                              # the folder in the middle
    env = served(monkeypatch, login_path, packaged=True)                     # packaged
    assert env.pty_environment()["PATH"] == given(own, f"{bin_of(own)}:/usr/bin:/bin")  # moved first, once


def test_the_apps_own_folder_comes_first_where_nothing_has_to_be_written(own, monkeypatch, tmp_path):
    # Catches: a host whose packaged program has the client's name, and whose sessions find no `haides`: the folder it
    # was given for a launcher put on the PATH (it is not there), or none.
    place = tmp_path / "resources" / "backend"                               # where such a program lies
    asked = lambda folder, _argv: client_launcher.Outcome(client_launcher.OWN, folder=place)  # as that host answers
    monkeypatch.setattr(shell_mode.hosted, "client_launcher", asked)         # that host's half
    env = served(monkeypatch, SYSTEM_PATH, packaged=True)                    # packaged
    assert env.pty_environment()["PATH"] == given(own, f"{place}:{SYSTEM_PATH}") and not bin_of(own).exists()  # first
    assert events(own) == [{"kind": "start.client_launcher", "state": "own"}]  # one event, no path


def test_a_failed_write_leaves_the_path_as_it_was_and_says_why(own, monkeypatch):
    # Catches: a folder put on the PATH although nothing runnable is there (the search would fall through to the
    # next `ade`), an error raised into the start, or a path or a value in the event.
    bin_of(own).parent.mkdir(parents=True)                                   # the data folder, writable
    bin_of(own).write_text("a file", encoding="utf-8")                       # where the folder should be
    env = served(monkeypatch, SYSTEM_PATH, packaged=True)                    # packaged
    assert env.pty_environment()["PATH"] == given(own, SYSTEM_PATH)          # exactly as it was
    assert events(own) == [{"kind": "start.client_launcher", "state": "failed", "error": "NotADirectoryError"}]


def test_from_source_nothing_is_written_and_the_path_is_as_it_was(own, monkeypatch):
    # Catches: a launcher written from source, where it would put the app's interpreter ahead of the person's `ade`.
    env = served(monkeypatch, SYSTEM_PATH, packaged=False)                   # from source
    assert env.pty_environment()["PATH"] == given(own, SYSTEM_PATH) and not bin_of(own).exists()  # nothing changed
    assert events(own) == [{"kind": "start.client_launcher", "state": "none"}]  # said once


def test_from_source_a_real_start_writes_no_launcher(own, tmp_path):
    # Catches: a launcher written and put first by a real start from source (the in-process check's premise, seen in
    # a process): the stand-in `claude` would record the app's `bin` folder.
    programs, saw = tmp_path / "programs", tmp_path / "claude-saw"           # the stand-in's folder; its record
    programs.mkdir()                                                         # the test's own
    Path(own["HOME"]).mkdir()                                                # a person's home: every `claude` runs in it
    (programs / "claude").write_text(RECORDS_PATH.format(saw=saw), encoding="utf-8")  # the only `claude` run
    (programs / "claude").chmod(0o755)                                       # run by its name
    block = "#!/bin/sh\n: > {mark}\nexport PATH=\"" + str(programs) + ":$PATH\"\nshift 3\n/bin/sh -c \"$1\"\n"
    shell, _mark = stand_in_shell(tmp_path / "standin", block)               # the person's shell is never run
    env = shell_env(own, shell, PATH=SYSTEM_PATH)                            # no `claude` on it

    async def body():
        app = await started(env, "-m", "ade", "--shell")                     # the shell starts it
        try:
            await next_address(app.stdout)                                   # served
            assert await appears(saw)                                        # `claude` ran at the start
            return await ended_by_eof(app)                                   # the window closed
        finally:
            await never_left(app)                                            # killed if it hangs
    code, _out, err = asyncio.run(body())                                    # the whole run
    assert code == 0, err                                                    # a clean end
    recorded = saw.read_text(encoding="utf-8").splitlines()                  # one PATH per run of `claude`
    assert recorded and all(line.split(":")[0] == str(programs) for line in recorded), recorded  # the premise
    assert not any(entry == str(bin_of(own)) or entry.endswith("/ade/bin")  # no folder of the app's
                   for line in recorded for entry in line.split(":")), recorded
    assert not bin_of(own).exists()                                          # no launcher written
    assert events(own) == [{"kind": "start.client_launcher", "state": "none"}]  # said once
