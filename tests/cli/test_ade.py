"""The client: `ade <command> [args]` finds the running backend by its control file, converts its
strings by the command's `Spec` as the backend lists it, names its caller, prints the answer and exits by it; with no
backend, or a file whose backend is gone, it starts nothing and says so. `ade` alone asks a running backend for a
window instead of starting a second one. The backend is served in process over the fakes; the client runs in a
thread (it blocks on its one request).
"""
import asyncio                                                               # the in-process server
import json                                                                  # what the client prints
import os                                                                    # this process's environment
import socket                                                                # a port nothing listens on
import subprocess                                                            # a process that has ended
import sys                                                                   # this interpreter
import urllib.error                                                          # as the one request fails

import pytest                                                                # the typed errors

from ade import __main__ as entry                                            # `ade` and `python -m ade`
from ade import launcher                                                     # must not be started by the client
from ade.adapters import boxed, hosted                                       # a sandbox's sign; the reader
from ade.adapters.control_file import ControlFile                            # the real file, for `ade` alone
from ade.adapters.env import CALLER_VARIABLE, Env                            # the made-up environment's reader
from ade.cli import ade as cli                                               # under test
from ade.model.command import Arg, Kind, Spec                                # a command only one backend has
from ade.usecases.commands.table import Caller, Via                          # what the table was given
from tests.api.control_served import served_with_control                     # the page and the endpoint, one port
from tests.desktop_rig import REPO                                           # the repository's root
from tests.fakes.control_file import FakeControlFile                         # a control file in memory
from tests.fakes.env import FakeEnv                                          # a made-up caller

TOKEN = "made-up-token"                                                      # never printed


def dead_pid() -> int:
    """The pid of a process that has ended and been reaped."""
    child = subprocess.Popen([sys.executable, "-I", "-c", "pass"])           # runs nothing
    child.wait()                                                             # ended and reaped
    return child.pid                                                         # no process has it now


def closed_port() -> int:
    """A loopback port nothing listens on."""
    with socket.socket() as probe:                                           # bound, then closed
        probe.bind(("127.0.0.1", 0))                                         # a free port
        return probe.getsockname()[1]                                        # free again once closed


def answers(text: str) -> list:
    """Every JSON value printed in `text`, in order."""
    decoder, found, at = json.JSONDecoder(), [], 0                           # the reader; the values; where it is
    while text[at:].strip():                                                 # more to read
        at += len(text[at:]) - len(text[at:].lstrip())                       # past the blank between two answers
        value, at = decoder.raw_decode(text, at)                             # one answer
        found.append(value)                                                  # kept
    return found                                                             # in order


def never(*_args, **_kwargs):
    """A part the case must not reach."""
    raise AssertionError("reached a part this case must not reach")          # a failure, said


def recording(backend) -> list:
    """Every call the table gets from now on, as (name, args, caller)."""
    seen, real = [], backend.table.call                                      # the record; the real method

    async def call(name, args, caller):                                      # the same method, recorded
        seen.append((name, dict(args), caller))                              # what came in
        return await real(name, args, caller)                                # answered as always
    backend.table.call = call                                                # seen by the endpoint at its next request
    return seen                                                              # filled as calls arrive


async def with_backend(tmp_path, run, session_id=None):
    """Serve a backend with its control endpoint and run `run(env, control, backend)` in a thread, the control file
    naming that backend (this process's pid: alive)."""
    async with served_with_control(tmp_path) as (backend, _client):          # the fixture's three sessions
        await backend.sessions.poll_once()                                   # listed
        control = FakeControlFile()                                          # this process's pid
        control.write(f"http://127.0.0.1:{backend.access.port}", backend.access.token)  # as the launcher writes it
        return await asyncio.to_thread(run, FakeEnv(tmp_path, session_id=session_id), control, backend)


def test_no_backend_starts_nothing(tmp_path, capsys, monkeypatch):
    # Catches: a client that starts a backend (or anything else) when none runs, or that fails without saying so.
    monkeypatch.setattr(launcher, "build", never)                            # nothing may be built …
    monkeypatch.setattr(launcher, "run", never)                              # … or served
    assert cli.main(["state"], FakeEnv(tmp_path), FakeControlFile()) == cli.EXIT_NO_BACKEND == 2
    said = capsys.readouterr()                                               # what the person sees
    assert said.out == "" and said.err.startswith("haides: no backend runs") and "nothing was started" in said.err
    for name, folder in (("HOME", "home"), ("XDG_RUNTIME_DIR", "run"), ("XDG_DATA_HOME", "data")):
        monkeypatch.setenv(name, str(tmp_path / folder))                     # the console script's own environment
    assert entry.main(["state"]) == 2                                        # `ade state`, as typed
    assert "no backend runs" in capsys.readouterr().err                      # said again
    assert sorted(p.name for p in tmp_path.iterdir()) == []                  # no folder made, no file written
    with pytest.raises(cli.NoBackend):                                       # the typed error, alone
        cli.find_backend(FakeControlFile())
    damaged = FakeControlFile()                                              # a file that does not parse
    damaged.write("http://127.0.0.1:4321", TOKEN)
    damaged.damage()
    with pytest.raises(cli.NoBackend):                                       # read as none
        cli.find_backend(damaged)


def test_stale_control_file_reported(tmp_path, capsys, monkeypatch):
    # Catches: a client that follows a file whose backend is gone (posting its token to whatever holds that port
    # now), that starts a backend instead, or that says the token while reporting it.
    monkeypatch.setattr(cli, "send", never)                                  # nothing may be sent
    monkeypatch.setattr(launcher, "run", never)                              # nor started
    gone = FakeControlFile(pid=dead_pid())                                   # its process has ended
    gone.write("http://127.0.0.1:4321", TOKEN)
    assert cli.main(["state"], FakeEnv(tmp_path), gone) == cli.EXIT_NO_BACKEND
    said = capsys.readouterr().err                                           # reported
    assert f"process {gone.pid} is gone" in said and "not followed" in said and TOKEN not in said
    silent = FakeControlFile()                                               # alive, but nothing answers there
    silent.write(f"http://127.0.0.1:{closed_port()}", TOKEN)
    assert cli.main(["state"], FakeEnv(tmp_path), silent) == cli.EXIT_NO_BACKEND
    said = capsys.readouterr().err                                           # reported
    assert "does not answer" in said and "not followed" in said and TOKEN not in said
    for control in (gone, silent):                                           # the typed error, alone
        with pytest.raises(cli.StaleBackend):
            cli.find_backend(control)


def test_inside_a_sandbox_the_client_says_how_to_reach_the_backend(tmp_path, capsys, monkeypatch):
    # Catches: a session whose CLI runs its commands in a sandbox (its processes hidden, its network forbidden) told
    # that HAIDES is gone, which is not true and leaves it nothing to do.
    def forbidden(*_):                                                       # as Codex 0.180's sandbox does
        raise urllib.error.URLError(PermissionError(1, "Operation not permitted"))
    monkeypatch.setattr(cli, "send", never)                                  # nothing may be sent
    monkeypatch.setattr(cli, "_open", forbidden)
    for pid in (dead_pid(), None):                                           # its process hidden, or seen
        control = FakeControlFile(pid=pid)
        control.write("http://127.0.0.1:4321", TOKEN)
        assert cli.main(["lead"], FakeEnv(tmp_path), control) == cli.EXIT_NO_BACKEND
        said = capsys.readouterr().err                                       # the cause, and what to do
        assert "runs in a sandbox" in said and "(Operation not permitted)" in said and "outside the sandbox" in said
        assert "gone" not in said and "does not answer" not in said and TOKEN not in said


@pytest.mark.parametrize("own", [True, False])
def test_where_a_sandbox_cannot_be_told_from_an_end_both_are_said(tmp_path, monkeypatch, own):
    # Catches: «gone» for sure from inside a box that merely hides it, and a sandbox named where there is none.
    spaces = tmp_path / "pid"                                                # any file: not the first's number
    spaces.touch()
    monkeypatch.setattr(boxed, "_OWN_PIDS", str(spaces if own else tmp_path / "none"))  # no such file: another system
    gone = FakeControlFile(pid=dead_pid())                                   # its process is not seen
    gone.write(f"http://127.0.0.1:{closed_port()}", TOKEN)                   # and its port refuses, as any closed one
    for control, kind in ((gone, cli.StaleBackend), (FakeControlFile(), cli.NoBackend)):  # a file, or none
        with pytest.raises(kind) as told:
            cli.find_backend(control)
        assert ("or this command runs in a sandbox" in str(told.value)) is own


def test_strings_converted_by_the_commands_spec(tmp_path, capsys):
    # Catches: strings sent where the table wants an integer, a boolean or a list of key names (the table is strict:
    # each such call would be refused), a positional argument given to the wrong name, or a value the client
    # cannot convert rewritten instead of sent for the table to refuse.
    def run(env, control, backend):
        """The command lines, as a calling session types them."""
        async def handler(args, caller):                                     # nothing to do
            return None
        backend.table.register(Spec("made-up-keys", Kind.OPEN, (Arg("session", "session"), Arg("text", "str", False),
                                                                Arg("keys", "names", False)), "made up"), handler)
        seen = recording(backend)                                            # what the table gets
        codes = [cli.main(argv, env, control) for argv in (
            ["widths", "300", "--file", "600"], ["wing", "bar", "false"], ["made-up-keys", "00000001", "hi", "up,enter"],
            ["made-up-keys", "00000001", "--keys", "esc", "--keys", "tab enter"], ["start", "relative/x", "--select=true"],
            ["size", "fourteen"])]                                           # each through the endpoint
        return codes, [(name, args) for name, args, _caller in seen if name != "commands"]
    codes, sent = asyncio.run(with_backend(tmp_path, run))                   # served, then asked
    assert sent == [("widths", {"bar": 300, "file": 600}), ("wing", {"wing": "bar", "shown": False}),
                    ("made-up-keys", {"session": "00000001", "text": "hi", "keys": ["up", "enter"]}),
                    ("made-up-keys", {"session": "00000001", "keys": ["esc", "tab", "enter"]}),
                    ("start", {"folder": "relative/x", "select": True}), ("size", {"px": "fourteen"})]
    assert codes == [0, 0, 0, 0, 1, 1]                                       # four ran, two were refused
    printed = answers(capsys.readouterr().out)                               # one JSON answer per call
    assert len(printed) == 6 and [a["ok"] for a in printed] == [True] * 4 + [False] * 2
    assert printed[-1] == {"ok": False, "error": "size: argument 'px' must be an integer, not 'fourteen'"}


def test_usage_problems_are_answered_without_sending_the_command(tmp_path, capsys):
    # Catches: an argument dropped or sent under a wrong name when there are more than the command takes, or a
    # `--name` with no value sent as something else.
    def run(env, control, backend):
        """Two command lines the client cannot place."""
        seen = recording(backend)                                            # what the table gets
        codes = [cli.main(argv, env, control) for argv in (["tab", "diff", "extra"], ["widths", "--bar"])]
        return codes, [name for name, _args, _caller in seen]
    codes, names = asyncio.run(with_backend(tmp_path, run))                  # served, then asked
    assert codes == [cli.EXIT_REFUSED, cli.EXIT_REFUSED] and names == ["commands", "commands"]  # only the listing
    out = capsys.readouterr().out                                            # what was printed
    assert '"error": "tab: too many arguments: \'extra\'"' in out and '"error": "widths: --bar needs a value"' in out


ID = "00000000-0000-4000-8000-000000000002"                                   # a listed session's


def test_the_caller_is_the_calling_session(tmp_path):
    # Catches: a caller sent without its session id (the window would say «a script» for a session), or the
    # environment of the backend read instead of the client's.
    def run(env, control, backend):
        """`ade state` from inside a listed session."""
        seen = recording(backend)                                            # what the table gets
        return cli.main(["state"], env, control), seen
    code, seen = asyncio.run(with_backend(tmp_path, run, ID))
    assert code == 0 and seen == [("state", {}, Caller(Via.CONTROL, ID, "made-up text 2", {CALLER_VARIABLE: ID}, key="00000002"))]  # named by its row
    code, seen = asyncio.run(with_backend(tmp_path, run))                    # no session id: a script
    assert seen == [("state", {}, Caller(Via.CONTROL, None, "a script"))]


def test_commands_listed_as_the_backend_answers_and_used_to_convert(tmp_path, capsys):
    # Catches: a client that holds a list of its own (a command added to the table would be unknown to it, or
    # converted by stale types).
    def run(env, control, backend):
        """A backend whose table has one more command than any other."""
        async def handler(args, caller):                                     # answers what it was given
            return dict(args)                                                # the converted arguments
        backend.table.register(Spec("made-up-command", Kind.OPEN, (Arg("count", "int"),), "made up"), handler)
        listed = cli.main(["commands"], env, control)                        # the table, as listed
        listing = json.loads(capsys.readouterr().out)                        # printed whole
        ran = cli.main(["made-up-command", "5"], env, control)               # converted by its spec
        return listed, listing, ran, json.loads(capsys.readouterr().out), backend.table.listing()
    listed, listing, ran, answer, table = asyncio.run(with_backend(tmp_path, run))
    assert listed == 0 and listing == {"ok": True, "result": table} and len(table) == 116  # 115 and the made-up one
    assert ran == 0 and answer == {"ok": True, "result": {"count": 5}}       # an integer, as its spec says


def test_print_answer_and_exit_codes(capsys):
    # Catches: a refusal that exits 0 (a calling script would take it for done), or an answer not printed as JSON.
    assert (cli.EXIT_OK, cli.EXIT_REFUSED, cli.EXIT_NO_BACKEND) == (0, 1, 2)  # the three codes
    assert cli.print_answer({"ok": True, "result": {"n": 1}}) == 0           # done
    assert json.loads(capsys.readouterr().out) == {"ok": True, "result": {"n": 1}}  # as JSON
    assert cli.print_answer({"ok": False, "error": "made-up refusal"}) == 1  # refused
    assert json.loads(capsys.readouterr().out) == {"ok": False, "error": "made-up refusal"}


def test_an_answer_is_utf_8_whatever_code_the_system_gives_a_pipe():
    # Catches: a client that answers «refused: 'charmap' codec can't encode …» to every session of a system whose pipes
    # have an older code, as soon as an answer holds a `↵`, an emoji or a name in other letters.
    code = "import sys; from ade.cli import ade; sys.exit(ade.print_answer({'ok': True, 'result': '\\u21b5 \\u00e8'}))"
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}                       # as Python opens a pipe there
    ran = subprocess.run([sys.executable, "-c", code], cwd=REPO, env=env, capture_output=True, timeout=30)  # its bytes
    assert (ran.returncode, ran.stderr) == (0, b"")                          # printed
    assert json.loads(ran.stdout.decode("utf-8")) == {"ok": True, "result": "\u21b5 \u00e8"}  # read as JSON is read


def made_up_home(tmp_path, monkeypatch) -> Env:
    """The console script's environment under the test's folder; no calling session."""
    for name, folder in (("HOME", "home"), ("XDG_RUNTIME_DIR", "run"), ("XDG_DATA_HOME", "data")):
        monkeypatch.setenv(name, str(tmp_path / folder))                     # nothing of the person's
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)              # a script
    return hosted.env()                                                      # reads them, as this host's app does


def test_ade_alone_asks_a_running_backend_for_a_window(tmp_path, monkeypatch, capsys):
    # Catches: a second backend started beside the running one (two control files, two windows' worth of state),
    # or a running backend that is not asked for the window.
    env = made_up_home(tmp_path, monkeypatch)                                # the console script's environment

    async def body():
        async with served_with_control(tmp_path / "app") as (backend, _client):  # a backend runs
            monkeypatch.setattr(launcher, "build", never)                    # from here, no second backend
            monkeypatch.setattr(launcher, "run", never)                      # is built or served
            ControlFile(env).write(f"http://127.0.0.1:{backend.access.port}", backend.access.token)  # its file
            code = await asyncio.to_thread(entry.main, [])                   # `ade`, as typed
            return code, backend.adapters.browser.opened, backend.access.port
    code, opened, port = asyncio.run(body())                                 # served, then asked
    assert code == 0 and len(opened) == 1 and opened[0].startswith(f"http://127.0.0.1:{port}/")  # one window
    assert capsys.readouterr().out == f"haides already runs on 127.0.0.1, port {port}; a new window was asked for.\n"


def test_ade_alone_starts_the_backend_when_none_runs_or_its_file_is_stale(tmp_path, monkeypatch, capsys):
    # Catches: `ade` alone refusing to start because of a stale file (the person could never start it again), or
    # following that file.
    env = made_up_home(tmp_path, monkeypatch)                                # the console script's environment
    started = []                                                             # each backend served
    monkeypatch.setattr(launcher, "build", lambda: "made-up backend")        # built …
    monkeypatch.setattr(launcher, "run", lambda backend: started.append(backend) or 0)  # … and served
    assert entry.main([]) == 0 and started == ["made-up backend"]            # none runs: started
    ControlFile(env).write("http://127.0.0.1:4321", TOKEN)                   # a file of this process …
    path = env.app_dirs().runtime / "control.json"                           # … made stale by hand
    held = json.loads(path.read_text(encoding="utf-8"))                      # as written
    path.write_text(json.dumps({**held, "pid": dead_pid()}), encoding="utf-8")  # its process gone
    assert entry.main([]) == 0 and started == ["made-up backend"] * 2        # started again
    said = capsys.readouterr().err                                           # reported, not followed
    assert "is gone" in said and "a new backend starts" in said and TOKEN not in said
