"""`ade --stop` against a backend in its own process: the fake app serves the real launcher, `ade --stop`
runs in this process with the program it expects injected (`-m tests.fakes.app --scene control`), and
ends it only after both proofs: the token answered, the command line its own. A control file naming a process that
is not the expected program, or a token that is not answered, is refused before any signal; no backend is 2.
"""
import asyncio                                                               # the fake app's process
import functools                                                             # the adapter with its program injected
import json                                                                  # a control file written by hand
from pathlib import Path                                                     # the file

import pytest                                                                # the autouse folders

from ade import __main__ as entry                                            # `ade --stop`
from ade import launcher                                                     # must not be started here
from tests.desktop_rig import (child_env, fake_app, host_backend_end, line, never_left, own_folders,
                               reads_runtime, replace_backend_end)

PROGRAM = ("-m", "tests.fakes.app", "--scene", "control")                    # the fake app's own command line


def never(*_args, **_kwargs):
    """A part the case must not reach."""
    raise AssertionError("reached a part this case must not reach")          # a failure, said


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder; no backend built or served in this process."""
    folders = own_folders(monkeypatch, tmp_path)                             # never the person's
    monkeypatch.setattr(launcher, "build", never)                            # nothing built …
    monkeypatch.setattr(launcher, "run", never)                              # … or served here
    return folders                                                           # read by a case


async def served_fake(own, monkeypatch):
    """The fake app with the scene `control`; its process and its control file, the runtime folder pointed at it."""
    app = await fake_app(child_env(own), "control")                          # says where its file goes
    path = Path((await line(app.stderr)).split(" ", 1)[1])                   # `CONTROL <path>`
    await line(app.stdout)                                                   # `ADDRESS …`: served, the file written
    for name, value in reads_runtime(path.parent, Path(own["HOME"]).parent).items():  # `ade` reads that folder, as the host does
        monkeypatch.setenv(name, value)                                      # restored after the test
    return app, path                                                         # read by the case


def test_stop_ends_the_backend_after_both_proofs_and_waits_for_its_end(own, monkeypatch, capsys):
    # Catches: a `--stop` that returns before the backend has ended (`ade --stop && ade --no-window`
    # would then find the old one alive and start nothing), or that leaves its control file behind.
    replace_backend_end(monkeypatch, functools.partial(host_backend_end(), program=PROGRAM))  # the fake app's line

    async def body():
        app, path = await served_fake(own, monkeypatch)                      # a backend serves
        try:
            code = await asyncio.to_thread(entry.main, ["--stop"])           # `ade --stop`, as typed
            left = path.exists()                                             # read the moment `--stop` returned
            return code, left, await asyncio.wait_for(app.wait(), 30)        # its exit code, once reaped
        finally:
            await never_left(app)                                            # killed if it hangs
    code, left, app_code = asyncio.run(body())
    assert code == 0 and not left and app_code == 0                          # ended cleanly, file removed first
    said = capsys.readouterr()                                               # what the person sees
    assert said.out == "haides's backend has ended; the sessions keep running.\n" and said.err == "", said


def test_stop_refuses_a_process_that_is_not_the_expected_program(own, monkeypatch, capsys):
    # Catches: a SIGTERM sent to whatever holds the control file's pid (an editor, a client, a reused
    # pid), or a check by the first word alone (`python` is not `ade`).
    async def body():
        app, path = await served_fake(own, monkeypatch)                      # a backend serves, under another program
        try:
            code = await asyncio.to_thread(entry.main, ["--stop"])           # the real program expected: `-m ade`
            await asyncio.sleep(0.5)                                         # a SIGTERM would have ended it by now
            return code, app.returncode, path.exists(), app.pid
        finally:
            await never_left(app)                                            # this test's own process
    code, returncode, left, pid = asyncio.run(body())
    assert code == 1 and returncode is None and left                         # refused; still serving
    said = capsys.readouterr()                                               # what the person sees
    assert said.out == "" and said.err == f"haides: process {pid} is not haides's backend: nothing was sent\n", said.err


def test_stop_refuses_a_backend_that_does_not_answer_the_files_token(own, monkeypatch, capsys):
    # Catches: a pid taken on the file's word alone (a file that is not the backend's, or a pid reused).
    replace_backend_end(monkeypatch, functools.partial(host_backend_end(), program=PROGRAM))  # the program matches

    async def body():
        app, path = await served_fake(own, monkeypatch)                      # a backend serves
        try:
            held = json.loads(path.read_text(encoding="utf-8"))              # its file
            path.write_text(json.dumps({**held, "token": "made-up-token"}), encoding="utf-8")  # another token
            code = await asyncio.to_thread(entry.main, ["--stop"])           # `ade --stop`
            await asyncio.sleep(0.5)                                         # a SIGTERM would have ended it by now
            return code, app.returncode
        finally:
            await never_left(app)                                            # this test's own process
    code, returncode = asyncio.run(body())
    assert code == 1 and returncode is None                                  # refused; still serving
    said = capsys.readouterr()                                               # what the person sees
    assert said.out == "" and said.err == ("haides: the backend did not answer its control file's token: nothing was "
                                           "sent\n"), said.err
