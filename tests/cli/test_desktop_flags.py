"""The three flags of `ade`, dispatched in process: read only as the first argument and with their exact
number of arguments (a wrong one is refused in words and nothing is sent, started or ended); `ade --no-window` and
`ade` alone beside a backend that already runs or that holds the runtime folder. `ade` alone is never run as a child
here: `launcher.build` and `launcher.run` are replaced, so a miss can never start a real backend.
"""
import asyncio                                                               # the in-process server
import functools                                                             # an adapter with its program injected

import pytest                                                                # the cases

from ade import __main__ as entry                                            # `ade` and `python -m ade`
from ade import launcher                                                     # must not be started here
from ade.adapters import boxed, hosted                                       # a sandbox's sign; the test's folders, as this host reads them
from ade.adapters.control_file import ControlFile                            # the real file, in the test's folder
from ade.cli import ade as cli                                               # nothing may be sent
from tests.api.control_served import served_with_control                     # a backend, in process
from tests.desktop_rig import own_folders                                    # the test's own folders


def never(*_args, **_kwargs):
    """A part the case must not reach."""
    raise AssertionError("reached a part this case must not reach")          # a failure, said


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


def no_backend(monkeypatch) -> None:
    """From here no backend is built or served in this process (a case's own served one is built before)."""
    monkeypatch.setattr(launcher, "build", never)                            # no backend is built …
    monkeypatch.setattr(launcher, "run", never)                              # … or served


@pytest.mark.parametrize("argv, words", [
    (["--stop", "x"], "--stop takes no argument"),                           # `ade --stop <session>` ends nothing
    (["--stop", "--no-window"], "--stop takes no argument"),
    (["--no-window", "x"], "--no-window takes no argument"),
    (["--autostart"], "--autostart takes one of on, off, status"),           # none given
    (["--autostart", "maybe"], "--autostart takes one of on, off, status"),  # not one of the three
    (["--autostart", "on", "x"], "--autostart takes one of on, off, status"),  # one too many
])
def test_a_flag_with_a_wrong_number_of_arguments_is_refused_in_words_and_never_sent(argv, words, monkeypatch, capsys):
    # Catches: `ade --stop <session>` sent to the table (it would be read as the command `--stop`, or worse, end the
    # backend when a session was meant), or a flag that does something with arguments it does not take.
    no_backend(monkeypatch)                                                  # nothing built or served
    monkeypatch.setattr(cli, "main", never)                                  # nothing goes to the client
    monkeypatch.setattr(cli, "send", never)                                  # nothing is sent
    monkeypatch.setattr(entry.hosted, "backend_start", never)                # nothing is started
    monkeypatch.setattr(entry.hosted, "backend_end", never)                  # nothing is ended
    monkeypatch.setattr(entry.hosted, "autostart", never)                    # no entry is touched
    assert entry.main(argv) == cli.EXIT_REFUSED == 1                         # refused
    said = capsys.readouterr()                                               # what the person sees
    assert said.out == "" and said.err == f"haides: {words}: nothing was done\n", said.err


def test_a_flag_is_read_only_as_the_first_argument(monkeypatch):
    # Catches: a flag read anywhere in the line (`ade select --stop` must stay a command of the table, refused there).
    no_backend(monkeypatch)                                                  # nothing built or served
    sent = []                                                                # what reached the client
    monkeypatch.setattr(cli, "main", lambda argv: sent.append(list(argv)) or 0)  # the client, recorded
    monkeypatch.setattr(entry.hosted, "backend_end", never)                  # nothing is ended
    assert entry.main(["select", "--stop"]) == 0 and sent == [["select", "--stop"]]  # the client's, unchanged


def test_stop_with_no_backend_running_says_so_and_exits_2(capsys, monkeypatch, tmp_path):
    # Catches: a `--stop` that signals something when no control file names a backend, or exits 0 (a script would
    # take «nothing ran» for «ended»).
    no_backend(monkeypatch)                                                  # nothing built or served
    monkeypatch.setattr(entry.hosted, "backend_end", never)                  # nothing is ended
    monkeypatch.setattr(boxed, "_OWN_PIDS", str(tmp_path / "none"))          # as outside a container, also where the checks run in one
    assert entry.main(["--stop"]) == cli.EXIT_NO_BACKEND == 2                # none ran
    said = capsys.readouterr()                                               # what the person sees
    assert said.out == "" and said.err == ("haides: no backend runs: there is no control file; nothing was "
                                           "stopped\n"), said.err


def test_no_window_beside_a_running_backend_says_so_and_starts_nothing(tmp_path, monkeypatch, capsys):
    # Catches: a second backend started beside the running one (two would write the same state files).
    monkeypatch.setattr(entry.hosted.apart, "leads_its_session", lambda: False)  # typed in a terminal
    monkeypatch.setattr(entry.hosted, "backend_start", never)                # nothing is started

    async def body():
        async with served_with_control(tmp_path / "app") as (backend, _client):  # a backend runs
            no_backend(monkeypatch)                                          # from here, no second one
            ControlFile(hosted.env()).write(f"http://127.0.0.1:{backend.access.port}", backend.access.token)  # its file
            return await asyncio.to_thread(entry.main, ["--no-window"]), backend.access.port, backend.adapters.browser.opened
    code, port, opened = asyncio.run(body())                                 # asked while it serves
    assert code == 0 and opened == []                                        # done; no window opened
    assert capsys.readouterr().out == f"haides already runs on 127.0.0.1, port {port}; `haides` opens its window.\n"


def test_no_window_in_its_own_session_serves_here_without_a_window(tmp_path, monkeypatch):
    # Catches: the detached process starting yet another one (a loop of starts), or serving with a window.
    from tests.fakes.app import fake_adapters                                # a fake for every adapter
    served = []                                                              # each backend served
    monkeypatch.setattr(entry.hosted.apart, "leads_its_session", lambda: True)  # the process `--no-window` started
    monkeypatch.setattr(entry.hosted, "backend_start", never)                # nothing more is started
    monkeypatch.setattr(launcher, "real_adapters", lambda: fake_adapters(tmp_path))  # never the real ones
    monkeypatch.setattr(launcher, "build", lambda adapters: adapters)        # the adapters stand for the backend
    monkeypatch.setattr(launcher, "run", lambda backend: served.append(backend.window) or 0)  # served
    assert entry.main(["--no-window"]) == 0 and served == [False]            # served, with no window
    monkeypatch.setattr(launcher, "run", lambda backend: served.append(backend.window) or launcher.ANOTHER_RUNS)
    assert entry.main(["--no-window"]) == 0 and served == [False, False]     # another holds the folder: said, 0


def test_ade_alone_whose_start_finds_another_backend_asks_that_one_for_a_window(tmp_path, monkeypatch, capsys):
    # Catches: `ade` typed while the backend started at login is still starting: two backends, or an
    # `ade` that gives up without a window.
    async def body():
        async with served_with_control(tmp_path / "app") as (backend, _client):  # the first backend
            def lost(_backend):
                """The start that found the folder claimed: the first one's file appears now."""
                ControlFile(hosted.env()).write(f"http://127.0.0.1:{backend.access.port}", backend.access.token)
                return launcher.ANOTHER_RUNS                                 # as `run` ends then
            monkeypatch.setattr(launcher, "build", lambda: "made-up backend")  # built …
            monkeypatch.setattr(launcher, "run", lost)                       # … and refused by the claim
            return await asyncio.to_thread(entry.main, []), backend.access.port, backend.adapters.browser.opened
    code, port, opened = asyncio.run(body())                                 # `ade`, as typed
    assert code == 0 and len(opened) == 1 and opened[0].startswith(f"http://127.0.0.1:{port}/")  # one window
    assert capsys.readouterr().out == f"haides already runs on 127.0.0.1, port {port}; a new window was asked for.\n"


def test_the_backends_line_without_a_window_is_written_out(monkeypatch):
    # Catches: a line that names an address, or that does not say how the window is opened and the backend ended.
    assert launcher.no_window_line(43117) == ("haides runs on 127.0.0.1, port 43117, without a window; `haides` opens "
                                              "its window, `haides --stop` ends it; the sessions keep running.")
    assert launcher.no_window_line(43117, "the control file could not be written (made-up)") == (
        "haides runs on 127.0.0.1, port 43117, without a window, but outside control is off: the control file could "
        "not be written (made-up). Nothing could reach it: it ends now; the sessions keep running.")


def test_no_window_runs_the_injected_program_with_the_test_folders(monkeypatch):
    # Catches: a `BackendStart` that cannot be given another program (a test could then only start the real app).
    from ade.adapters.backend_start import PROGRAM, BackendStart             # the adapter, its default program
    assert PROGRAM == ("-m", "ade", "--no-window")                           # what the real start runs
    made = functools.partial(BackendStart, program=("-c", "pass"), env={"PATH": "/usr/bin"})  # what a test gives
    started = made().start()                                                 # a child that ends at once
    assert started.wait(30) == 0                                             # reaped here
