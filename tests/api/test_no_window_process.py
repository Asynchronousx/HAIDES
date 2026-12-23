"""A backend without a window, in real processes: the fake app with the scene `no_window` serves the
real launcher and opens no window until `ade` alone asks for one; two starts on one runtime folder leave one
backend; a windowless backend whose control file cannot be written ends; a hang-up ends it cleanly; `ade
--no-window` starts it apart, in a session of its own. Every process gets an explicit environment and folders of the
test's own; its whole output is read after it ended.
"""
import asyncio                                                               # the processes
import functools                                                             # the adapter with its program injected
import os                                                                    # the started process's session
import signal                                                                # the end
from pathlib import Path                                                     # the files

import pytest                                                                # the autouse folders

from ade import __main__ as entry                                            # `ade` and `python -m ade`
from ade import launcher                                                     # must not be started here
from ade.adapters.backend_start import BackendStart                          # the detached start
from ade.adapters.control_file import ControlFile                            # the file, as the client reads it
from ade.adapters import hosted                                              # the test's environment, as the host reads it
from tests.fakes.scenes.unwritable_runtime import REASON                     # how the system says a folder cannot be made
from tests.desktop_rig import (ADDRESS, appears, child_env, control_path, ended, fake_app, line, never_left,
                               own_folders, reaped, stdio_targets)

NO_WINDOW = ("no_window", "xdg_runtime")                                     # windowless, in the test's runtime folder


def never(*_args, **_kwargs):
    """A part the case must not reach."""
    raise AssertionError("reached a part this case must not reach")          # a failure, said


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder; no backend built or served in this process."""
    folders = own_folders(monkeypatch, tmp_path)                             # never the person's
    monkeypatch.setattr(launcher, "build", never)                            # `ade` alone may not start one …
    monkeypatch.setattr(launcher, "run", never)                              # … if it misses the fake app's file
    return folders                                                           # read by a case


def windowless(port: str) -> str:
    """The launcher's line without a window, written out."""
    return (f"haides runs on 127.0.0.1, port {port}, without a window; `haides` opens its window, `haides --stop` ends it; "
            "the sessions keep running.")


def test_no_window_until_ade_alone_asks_then_exactly_one(own, capsys):
    # Catches: a windowless backend that still opens its window at start, or a moment after its control
    # file; one that `ade` alone cannot ask for a window; or one ask that opens two.
    path = control_path(own)                                                 # where the backend writes it

    async def body():
        app = await fake_app(child_env(own), *NO_WINDOW)                     # windowless, in the test's folder
        try:
            first = await line(app.stdout)                                   # written once the control file is
            written = path.exists()                                          # before `ade` alone runs
            code = await asyncio.to_thread(entry.main, [])                   # `ade`, as typed
            return first, written, code, *(await ended(app)), app.pid
        finally:
            await never_left(app)                                            # killed if it hangs
    first, written, code, exit_code, rest, _err, pid = asyncio.run(body())  # whole output, after the end
    port = first.split("port ", 1)[1].split(",", 1)[0]                       # from the line itself
    assert first == windowless(port) and written, first                      # no ADDRESS before the ask
    assert code == 0 and exit_code == 0 and not path.exists()                # asked; a clean end; the file gone
    addresses = [x for x in rest.splitlines() if x.startswith(ADDRESS)]      # the browser's calls, one line each
    assert len(addresses) == 1 and addresses[0].startswith(f"{ADDRESS}http://127.0.0.1:{port}/"), rest  # one window
    assert capsys.readouterr().out == f"haides already runs on 127.0.0.1, port {port}; a new window was asked for.\n"


def test_two_starts_on_one_runtime_folder_leave_one_backend_and_the_second_says_so(own):
    # Catches: two backends of one person at once (both would write `seen.json` and `record.json`), or a
    # second one that moves to another port in silence.
    path, lock = control_path(own), control_path(own).with_name("ade.lock")  # the file; the claim

    async def body():
        first = await fake_app(child_env(own), *NO_WINDOW)                   # the first backend
        second = None                                                        # not yet
        try:
            said = await line(first.stdout)                                  # it serves
            second = await fake_app(child_env(own), *NO_WINDOW)              # the same folder
            out, err = await asyncio.wait_for(second.communicate(), 30)      # it ends by itself
            held = ControlFile(hosted.env()).read()                                 # still the first one's
            return said, second.returncode, out.decode(), held.pid, first.pid, *(await ended(first))
        finally:
            await never_left(first)                                          # killed if it hangs
            if second is not None:                                           # started
                await never_left(second)                                     # killed if it hangs
    said, code, out, held_pid, first_pid, first_code, rest, _err = asyncio.run(body())
    assert said.startswith("haides runs on 127.0.0.1, port ") and held_pid == first_pid  # the first one serves
    assert code == launcher.ANOTHER_RUNS == 3                                # the second started nothing
    assert out == ("another haides backend already runs for this account (it holds the runtime folder): this one "
                   "starts nothing.\n"), out
    assert first_code == 0 and ADDRESS not in rest                           # the first ends cleanly, no window
    assert not path.exists() and not lock.exists()                           # the file and the claim gone


def test_without_a_window_an_unwritable_runtime_folder_ends_the_backend_and_says_why(own):
    # Catches: a windowless backend that serves on with no control file: nothing could ever reach it
    # (`ade` would start a second one, `ade --stop` would find none).
    async def body():
        app = await fake_app(child_env(own), "unwritable_runtime", "no_window")  # its file cannot be written
        try:
            out, err = await asyncio.wait_for(app.communicate(), 30)         # it ends by itself
            return app.returncode, out.decode()                              # read after the end
        finally:
            await never_left(app)                                            # killed if it hangs
    code, out = asyncio.run(body())
    assert code == 1 and ADDRESS not in out, out                             # ended, not cleanly; no window
    port = out.split("port ", 1)[1].split(",", 1)[0]                         # from the line itself
    assert out == (f"haides runs on 127.0.0.1, port {port}, without a window, but outside control is off: the control "
                   f"file could not be written ({REASON}). Nothing could reach "
                   "it: it ends now; the sessions keep running.\n"), out


def test_a_hang_up_ends_the_backend_cleanly(own):
    # Catches: a backend killed outright by SIGHUP (a closed terminal), leaving its control file stale.
    path = control_path(own)                                                 # where the backend writes it

    async def body():
        app = await fake_app(child_env(own), *NO_WINDOW)                     # windowless
        try:
            await line(app.stdout)                                           # it serves
            assert await appears(path), "no control file while the backend serves"
            return await ended(app, signal.SIGHUP)                           # the terminal's hang-up
        finally:
            await never_left(app)                                            # killed if it hangs
    code, _rest, _err = asyncio.run(body())
    assert code == 0 and not path.exists() and not path.with_name("ade.lock").exists()  # a clean end


def test_no_window_starts_the_backend_apart_and_says_so_once_it_answers(own, monkeypatch, capsys):
    # Catches: a backend that dies with the terminal that typed `ade --no-window` (same session), one
    # that writes to that terminal, or an `ade --no-window` that returns before the backend can be reached.
    program = ("-m", "tests.fakes.app", "--scene", "no_window", "--scene", "xdg_runtime")  # never the real app
    monkeypatch.setattr(entry.backend_start, "leads_its_session", lambda: False)  # typed in a terminal
    monkeypatch.setattr(entry, "BackendStart", functools.partial(BackendStart, program=program, env=child_env(own)))
    code = entry.main(["--no-window"])                                       # `ade --no-window`, as typed
    info = ControlFile(hosted.env()).read()                                         # the backend it started
    assert info is not None, "no control file once `ade --no-window` returned"
    try:
        port = info.address.rsplit(":", 1)[1]                                # its port
        assert code == 0 and capsys.readouterr().out == windowless(port) + "\n"  # one line, then done
        assert os.getsid(info.pid) == info.pid                               # a session of its own
        assert stdio_targets(info.pid) == ["/dev/null"] * 3  # no terminal
    finally:
        os.kill(info.pid, signal.SIGTERM)                                    # this run's own process, by its pid
        assert reaped(info.pid) in (0, None)                                 # a clean end
    assert not control_path(own).exists()                                    # its file removed


def test_ade_alone_never_starts_a_second_backend_beside_a_windowless_one(own):
    # Catches: the `ade` of a terminal starting its own backend while the one started at login serves.
    path = control_path(own)                                                 # where the backend writes it

    async def body():
        app = await fake_app(child_env(own), *NO_WINDOW)                     # windowless
        try:
            await line(app.stdout)                                           # it serves
            first = await asyncio.to_thread(entry.main, [])                  # a window
            second = await asyncio.to_thread(entry.main, [])                 # and another
            return first, second, *(await ended(app))
        finally:
            await never_left(app)                                            # killed if it hangs
    first, second, code, rest, _err = asyncio.run(body())
    assert (first, second, code) == (0, 0, 0) and not path.exists()           # both asked; no `run` reached
    assert len([x for x in rest.splitlines() if x.startswith(ADDRESS)]) == 2  # one window per ask
    assert Path(path).parent.exists() is False or not any(Path(path).parent.iterdir())  # nothing left behind
