"""`ade --shell` in real processes: the check plays the shell, the parent of the backend, through a
pipe on the backend's standard input. Each backend runs over the test's own folders with
the failing `claude` first on its PATH and a stand-in `SHELL` (never the person's); its output is read whole after it
ended. One case per test: each starts a real backend (a few seconds), under the 60 s bound of every test.
"""
import asyncio                                                               # the processes
import signal                                                                # the terminate signal
import socket                                                                # the port, released

import pytest                                                                # the autouse folders

from ade import launcher                                                     # its «another runs» line
from ade.shell_mode import REFUSED                                           # the refusal's line
from tests.desktop_rig import ADDRESS, BOUND_S, app_dirs, control_path, never_left, own_folders
from tests.shell_rig import ended_by_eof, fetched, next_address, shell_env, stand_in_shell, started

SHELL_MODE = ("-m", "ade", "--shell")                                        # the backend as a shell starts it


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


@pytest.fixture
def env(own, tmp_path):
    """The child's whole environment, with a stand-in shell that prints no block (it touches `standin/shell-ran`)."""
    shell, _mark = stand_in_shell(tmp_path / "standin")                      # the person's shell is never run
    return shell_env(own, shell)                                             # explicit


def released(port: int) -> bool:
    """True when nothing listens on the loopback port any more."""
    with socket.socket() as probe:                                           # a client of the test's
        return probe.connect_ex(("127.0.0.1", port)) != 0                    # refused: released


def test_the_first_address_line_comes_first_and_answers(env, tmp_path):
    # Catches: a backend that prints its address among words for a person (the parent reads lines of one kind), or
    # one whose first address is not the page's one-time code (a 302 to the page, then the page).
    async def body():
        app = await started(env, *SHELL_MODE)                                # the shell starts it
        try:
            first = (await asyncio.wait_for(app.stdout.readline(), BOUND_S)).decode()  # its very first line
            status, location, page = await asyncio.to_thread(fetched, first.rstrip("\n")[len(ADDRESS):])
            return first, status, location, page, *(await ended_by_eof(app))
        finally:
            await never_left(app)                                            # killed if it hangs
    first, status, location, page, code, _rest, _err = asyncio.run(body())
    assert first.startswith(f"{ADDRESS}http://127.0.0.1:") and first.endswith("\n"), first
    assert status == 302 and location.startswith("/") and location.endswith("/") and page == 200
    assert code == 0 and (tmp_path / "standin" / "shell-ran").exists()       # a clean end; the stand-in ran


def test_an_address_request_gives_another_line_with_another_code(env):
    # Catches: a request on standard input ignored, or answered with the first (already used) code.
    async def body():
        app = await started(env, *SHELL_MODE)                                # the shell starts it
        try:
            first = await next_address(app.stdout)                           # the window's load
            app.stdin.write(b"address\n")                                    # the shell asks again
            await app.stdin.drain()                                          # sent
            second = await next_address(app.stdout)                          # a fresh one
            return first, second, *(await ended_by_eof(app))
        finally:
            await never_left(app)                                            # killed if it hangs
    first, second, code, rest, _err = asyncio.run(body())
    base = first.rsplit("/", 1)[0]                                           # `http://127.0.0.1:<port>`
    assert second.startswith(base + "/") and second != first                 # the same backend, another code
    assert code == 0 and ADDRESS not in rest                                 # nothing asked, nothing said


def test_the_end_of_standard_input_ends_it_cleanly(env, own):
    # Catches: a backend that outlives the window that started it (the shell's «It quits»), or one that ends
    # without its clean stop (the control file left, the port held).
    path = control_path(own)                                                 # where the backend writes it

    async def body():
        app = await started(env, *SHELL_MODE)                                # the shell starts it
        try:
            url = await next_address(app.stdout)                             # served
            written = path.exists()                                          # its control file, while it serves
            return url, written, *(await ended_by_eof(app))                  # the window closed
        finally:
            await never_left(app)                                            # killed if it hangs
    url, written, code, _rest, err = asyncio.run(body())
    port = int(url.split(":")[2].split("/")[0])                              # from the line itself
    assert written and code == 0 and not path.exists() and released(port), err  # a clean stop


def test_a_second_shell_backend_prints_no_address_and_ends_with_three(env, own):
    # Catches: a second backend of the same person serving beside the first, or one that prints an address the
    # shell would load (it must show its own error instead).
    async def body():
        first = await started(env, *SHELL_MODE)                              # the first one serves
        second = None                                                        # not yet
        try:
            await next_address(first.stdout)                                 # served
            second = await started(env, *SHELL_MODE)                         # the same folders
            out, err = await asyncio.wait_for(second.communicate(), BOUND_S)  # it ends by itself
            return second.returncode, out.decode(), err.decode(), *(await ended_by_eof(first))
        finally:
            await never_left(first)                                          # killed if it hangs
            if second is not None:                                           # started
                await never_left(second)                                     # killed if it hangs
    code, out, _err, first_code, _rest, _first_err = asyncio.run(body())
    assert code == launcher.ANOTHER_RUNS == 3 and ADDRESS not in out         # started nothing, no address
    assert out == launcher.ANOTHER + "\n" and first_code == 0, out           # said as the launcher says it


def test_a_terminate_signal_ends_it_as_cleanly(env, own):
    # Catches: a backend killed outright by the shell's terminate, leaving its control file stale.
    path = control_path(own)                                                 # where the backend writes it

    async def body():
        app = await started(env, *SHELL_MODE)                                # the shell starts it
        try:
            await next_address(app.stdout)                                   # served
            app.send_signal(signal.SIGTERM)                                  # this run's own process
            await asyncio.wait_for(app.communicate(), BOUND_S)               # after the end
            return app.returncode                                            # its code
        finally:
            await never_left(app)                                            # killed if it hangs
    assert asyncio.run(body()) == 0 and not path.exists()                    # the clean stop


def test_a_standard_input_the_loop_cannot_read_is_refused_before_anything(env, own, tmp_path):
    # Catches: `ade --shell < /dev/null` serving forever with a traceback, since the null device
    # never reaches its end for the event loop.
    async def body():
        app = await started(env, *SHELL_MODE, stdin=asyncio.subprocess.DEVNULL)  # a background job's input
        try:
            out, err = await asyncio.wait_for(app.communicate(), BOUND_S)    # it ends by itself
            return app.returncode, out.decode(), err.decode()                # read after the end
        finally:
            await never_left(app)                                            # killed if it hangs
    code, out, err = asyncio.run(body())
    assert code == 2 and out == "" and err == REFUSED + "\n", err            # one line, nothing bound
    assert not control_path(own).exists() and not app_dirs(own).data.exists()  # nothing written
    assert not (tmp_path / "standin" / "shell-ran").exists()                 # no shell was run either
