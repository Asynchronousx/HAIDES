"""The control route in real processes: the fake app serves the real launcher; `ade
commands`, a child process of its own, finds the backend by its control file and prints the table; a runtime folder
that cannot be written leaves the backend serving and says so; the file goes even when the stop raises; the fake
app leaves no folder behind. Nothing here runs `claude`: `ade commands` only reads the table.
"""
import asyncio                                                               # the processes
import json                                                                  # the printed table
import os                                                                    # the child's environment
import signal                                                                # the end
import sys                                                                   # this interpreter
import time                                                                  # a bounded wait
from pathlib import Path                                                     # the repository, the file

from tests.desktop_rig import reads_runtime                                  # the child finds the file as the host reads
from tests.fakes.scenes.control import LINE
from tests.fakes.scenes.unwritable_runtime import REASON                     # how the system says a folder cannot be made                                  # the scene's line on standard error

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root


async def fake_app(*scenes: str):
    """The fake app with these scenes; its process, standard output and error piped."""
    args = [arg for scene in scenes for arg in ("--scene", scene)]           # each scene asked for
    return await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", *args, cwd=str(REPO),
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)


async def line(stream) -> str:
    """The next line of a stream, within 20 s."""
    return (await asyncio.wait_for(stream.readline(), 20)).decode().strip()  # bounded: a failure, not a hang


async def appears(path: Path, bound_s: float = 10.0) -> bool:
    """True once `path` exists, within `bound_s`."""
    end = time.monotonic() + bound_s                                         # bounded
    while time.monotonic() < end and not path.exists():                      # not yet
        await asyncio.sleep(0.05)                                            # a pause
    return path.exists()                                                     # seen, or not


async def ended(app) -> int:
    """SIGTERM, then the exit code within 15 s (killed if it hangs)."""
    app.send_signal(signal.SIGTERM)                                          # Ctrl+C's twin
    try:
        return await asyncio.wait_for(app.wait(), 15)                        # the code
    finally:
        if app.returncode is None:                                           # never left behind
            app.kill()                                                       # killed
            await app.wait()                                                 # reaped


def test_ade_commands_in_a_child_process_prints_the_table(tmp_path):
    # Catches: a backend whose control route answers 404 (the client would say «not a command's answer»), a client
    # that cannot find the backend by its file, and a fake app that leaves its folder behind.
    async def body():
        app = await fake_app("control")                                      # says where the file goes
        try:
            path = Path((await line(app.stderr)).split(" ", 1)[1])           # `CONTROL <path>`
            await line(app.stdout)                                           # `ADDRESS …`: served
            assert await appears(path), "no control file while the backend serves"
            env = {**os.environ, "HOME": str(path.parents[2]),               # the host's reader finds the file
                   **reads_runtime(path.parent, tmp_path)}
            env.pop("CLAUDE_CODE_SESSION_ID", None)                          # a script, not a session
            child = await asyncio.create_subprocess_exec(sys.executable, "-m", "ade", "commands", cwd=str(REPO),
                                                         env=env, stdout=asyncio.subprocess.PIPE,
                                                         stderr=asyncio.subprocess.PIPE)  # `ade commands`
            out, err = await asyncio.wait_for(child.communicate(), 30)       # its whole answer
            return child.returncode, out.decode(), err.decode(), await ended(app), path
        finally:
            if app.returncode is None:                                       # never left behind
                app.kill()                                                   # killed
                await app.wait()                                             # reaped
    code, out, err, app_code, path = asyncio.run(body())
    answer = json.loads(out)                                                 # what a calling session reads
    assert code == 0 and err == "" and answer["ok"] is True, (code, err)     # the table answered
    assert len(answer["result"]) == 81 and answer["result"][0]["name"] == "about"  # every command, `about` first
    assert app_code == 0 and not path.exists()                               # a clean end, the file removed
    assert not path.parents[2].exists()                                      # the fake app's folder gone too


def test_an_unwritable_runtime_folder_leaves_the_backend_serving_and_says_so():
    # Catches: a backend that ends (or crashes) because its control file cannot be written, or that goes on in
    # silence (the person would wonder why `ade <command>` finds nothing).
    async def body():
        app = await fake_app("unwritable_runtime")                           # its control file cannot be written
        try:
            address = await line(app.stdout)                                 # `ADDRESS …`: served
            said = await line(app.stdout)                                    # the launcher's own line
            return address, said, await ended(app)
        finally:
            if app.returncode is None:                                       # never left behind
                app.kill()                                                   # killed
                await app.wait()                                             # reaped
    address, said, code = asyncio.run(body())
    assert address.startswith("ADDRESS http://127.0.0.1:")                   # served all the same
    port = address.split(":")[2].split("/")[0]                               # its port
    assert said == (f"haides runs on 127.0.0.1, port {port}; its window was opened; outside control is off: the "
                    f"control file could not be written ({REASON}). Ctrl+C here "
                    "ends haides; the sessions keep running.")
    assert code == 0                                                         # a clean end


def test_the_control_file_is_removed_even_when_the_stop_raises():
    # Catches: a stale control file left by a backend whose stop failed (the next `ade` would follow it).
    async def body():
        app = await fake_app("control", "stop_fails")                        # says where the file goes; stop raises
        try:
            path = Path((await line(app.stderr)).split(" ", 1)[1])           # `CONTROL <path>`
            await line(app.stdout)                                           # `ADDRESS …`: served
            assert await appears(path), "no control file while the backend serves"
            return await ended(app), path
        finally:
            if app.returncode is None:                                       # never left behind
                app.kill()                                                   # killed
                await app.wait()                                             # reaped
    code, path = asyncio.run(body())
    assert code != 0 and not path.exists()                                   # the stop failed; the file went all the same
