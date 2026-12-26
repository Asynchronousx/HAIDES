"""The shell's mode reads the person's login shell, proven live through `python -m ade --shell` (a read never
handed on changes nothing): the backend's PATH holds neither the failing `claude` nor any other, and a stand-in
shell's block puts the failing one's folder first. Only the merged environment can then make the backend's start say
`claude found` (`launcher._say_start`, read from its log in the test's folders); the same start with a shell that
prints no block says `claude not found`. The stand-in, never the person's shell, is the only shell run.
"""
import asyncio                                                               # the process
import json                                                                  # the log's lines
from pathlib import Path                                                     # the log

import pytest                                                                # the autouse folders

from tests import conftest                                                   # the failing `claude`'s folder
from tests.desktop_rig import app_dirs, never_left, own_folders              # the test's own folders
from tests.shell_rig import NO_BLOCK, ended_by_eof, next_address, shell_env, stand_in_shell, started

SYSTEM_PATH = "/usr/bin:/bin"                                                # no `claude` in either (checked below)
PUTS_FIRST = ("#!/bin/sh\n: > {mark}\nexport PATH=\"" + str(conftest.FAKE_DIR) + ":$PATH\"\n"
              "shift 3\n/bin/sh -c \"$1\"\n")                                # the failing `claude` first, then the script


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


def start_events(own, tmp_path, shell_text: str) -> "tuple[dict, dict, bool]":
    """Serve `ade --shell` with the system's PATH alone and the stand-in shell `shell_text` until its first address,
    then end it; the two start events of its log (the login environment, the start) and whether the stand-in ran."""
    shell, mark = stand_in_shell(tmp_path / "standin", shell_text)           # the person's shell is never run
    env = shell_env(own, shell, PATH=SYSTEM_PATH)                            # no `claude` on it

    async def body():
        app = await started(env, "-m", "ade", "--shell")                     # the shell starts it
        try:
            await next_address(app.stdout)                                   # served: the start was said
            return await ended_by_eof(app)                                   # the window closed
        finally:
            await never_left(app)                                            # killed if it hangs
    code, _out, err = asyncio.run(body())
    assert code == 0, err                                                    # a clean end
    log = app_dirs(own).data / "haides.log"                                  # the app's own log
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]  # one per line
    pick = lambda kind: next(e for e in events if e["kind"] == kind)         # the first of a kind
    return pick("start.login_environment"), pick("start.environment"), mark.exists()


def test_the_login_shells_path_reaches_every_claude_the_backend_runs(own, tmp_path):
    # Catches: a login environment read and then never handed to the adapters, so that a backend started from
    # the desktop's launcher still finds no `claude`.
    assert not (Path("/usr/bin") / "claude").exists() and not (Path("/bin") / "claude").exists()  # the premise
    login, start, ran = start_events(own, tmp_path, PUTS_FIRST)              # a block with the folder first
    assert ran and login["state"] == "read" and start["state"] == "claude found", (login, start)


def test_without_a_block_the_process_environment_is_used_and_said(own, tmp_path):
    # Catches: the check above passing for another reason (the differential: the same start, no block).
    login, start, ran = start_events(own, tmp_path, NO_BLOCK)                # a shell that prints nothing of it
    assert ran and login == {**login, "state": "unread", "reason": "it printed no environment block (exit code 0)"}
    assert start["state"] == "claude not found", start                      # the process's PATH, as it is
