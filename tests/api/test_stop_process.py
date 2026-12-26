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
from ade.adapters import hosted                                              # this host's end, the program injected
from ade.model.start_lines import ended_line                                 # what the person reads
from tests.desktop_rig import child_env, fake_app, line, never_left, own_folders

SCENES = ("xdg_runtime", "control")                                          # in the test's folder; says where its file goes
PROGRAM = ("-m", "tests.fakes.app", *(w for s in SCENES for w in ("--scene", s)))  # the fake app's own command line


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


async def served_fake(own):
    """The fake app in the test's own runtime folder, where `haides` looks for it; its process and its control file."""
    app = await fake_app(child_env(own), *SCENES)                            # says where its file goes
    path = Path((await line(app.stderr)).split(" ", 1)[1])                   # `CONTROL <path>`
    await line(app.stdout)                                                   # `ADDRESS …`: served, the file written
    return app, path                                                         # read by the case


def expecting_the_fake_app(monkeypatch) -> None:
    """This host's end of a backend, as the table gives it, told to expect the fake app's command line."""
    monkeypatch.setattr(entry.hosted, "backend_end", functools.partial(hosted.half("backend_end"), program=PROGRAM))


def test_stop_ends_the_backend_after_both_proofs_and_waits_for_its_end(own, monkeypatch, capsys):
    # Catches: a `--stop` that returns before the backend has ended (`ade --stop && ade --no-window`
    # would then find the old one alive and start nothing), or that leaves its control file behind.
    expecting_the_fake_app(monkeypatch)                                      # its command line is the right one

    async def body():
        app, path = await served_fake(own)                                   # a backend serves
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


def test_stop_names_the_sessions_that_stopped_with_the_backend(own, monkeypatch, capsys):
    # Catches: «the sessions keep running» said of one that has just ended; its name asked of a backend that is gone.
    expecting_the_fake_app(monkeypatch)
    asked, real = [], entry.client.send                                      # each command; the real way to the backend

    def send(info, command, *rest):
        """The backend's own answer, with two sessions that nothing keeps in its state: this scene has none."""
        answer = real(info, command, *rest)                                  # raises from one that has ended
        asked.append(command)
        if command == "state":
            assert answer["ok"] and "closing" not in answer["result"]        # as with Claude Code alone
            answer["result"]["closing"] = [{"name": "fix the tests", "words": "working", "orange": False},
                                           {"name": "write the notes \u2713", "words": "needs you", "orange": True}]
        return answer
    monkeypatch.setattr(entry.client, "send", send)

    async def body():
        app, _ = await served_fake(own)                                      # a backend serves
        try:
            return await asyncio.to_thread(entry.main, ["--stop"]), await asyncio.wait_for(app.wait(), 30)
        finally:
            await never_left(app)                                            # killed if it hangs
    assert asyncio.run(body()) == (0, 0) and asked[0] == "state"             # before the end, and before its proofs
    assert capsys.readouterr().out == ("haides's backend has ended, and 2 sessions with it: fix the tests (working), write the "
                                       "notes \u2713 (needs you). The other sessions keep running.\n")
    assert ended_line([{"name": "mend it", "words": "open", "orange": False}]).startswith(
        "haides's backend has ended, and 1 session with it: mend it (open). ")


def test_stop_refuses_a_process_that_is_not_the_expected_program(own, monkeypatch, capsys):
    # Catches: a SIGTERM sent to whatever holds the control file's pid (an editor, a client, a reused
    # pid), or a check by the first word alone (`python` is not `ade`).
    async def body():
        app, path = await served_fake(own)                                   # a backend serves, under another program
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
    expecting_the_fake_app(monkeypatch)                                      # the program matches

    async def body():
        app, path = await served_fake(own)                                   # a backend serves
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
