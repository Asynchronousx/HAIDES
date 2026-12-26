"""The app's address is the same from one start to the next: `launcher.run` binds the loopback on the
port its adapters ask for (`Adapters.port`: `model.settings.APP_PORT` for the real app, 0, any free one, for the fakes),
and on a free one when that port is taken, said once in the log; the control file holds the port actually bound. A
browser keeps a notification's permission per address, port included, so a port that moved at every start would ask
again at every start.

`run` is served in this process over the fakes, with the port the test chose: never `APP_PORT` (the person's own app
may hold it, and two test runs may overlap). The window's line is replaced by a recorder that reads what was bound and
then ends the backend as Ctrl+C does (a SIGTERM raised while `run`'s own handler holds it).
"""
import json                                                                  # the control file
import signal                                                                # the end, as Ctrl+C
import socket                                                                # a port the test holds

from ade import launcher                                                     # under test
from ade.adapters import host                                                # the host, named
from ade.adapters.control_file import FILE_NAME                              # the control file's name
from ade.model.settings import APP_PORT                                      # the fixed port, never bound here
from tests.fakes.app import fake_adapters                                    # a fake for every adapter
from tests.fakes.env import FakeEnv                                          # folders under the test's own

REAL = ("Clock", "Log", "ClaudeCli", "SettingsStore", "TranscriptReader", "GitReader", "FsWatch", "Highlighter",
        "TerminalProfiles", "ControlFile", "SeenStore", "FolderDialog")      # every adapter `real_adapters` builds itself
HOSTED = ("Browser", "FileManager", "FsReader", "FontLister", "AttachClients", "ProcessEnd", "DefaultApp")  # by the table


def free_port() -> int:
    """A port of the loopback that was free a moment ago (bound to 0, read, released)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:         # closed at once
        probe.bind(("127.0.0.1", 0))                                         # the system picks one
        return probe.getsockname()[1]                                        # its number


def served(tmp_path, monkeypatch, port: int) -> dict:
    """`launcher.run` over the fakes asking for `port`; what was bound, the control file, whether it listens, the log."""
    adapters = fake_adapters(tmp_path)                                       # one fake per adapter
    adapters.port = port                                                     # the port the test chose
    backend, seen = launcher.build(adapters), {}                             # the real wiring; what was found

    def recorded(b, out=None, control_off=None) -> None:
        """In `open_window_and_say`'s place: read the bind and the control file, then end the backend."""
        seen["port"], seen["control_off"] = b.access.port, control_off       # bound; the file was written
        seen["file"] = json.loads((adapters.env.app_dirs().runtime / FILE_NAME).read_text(encoding="utf-8"))
        with socket.create_connection(("127.0.0.1", b.access.port), timeout=2):  # someone listens there
            seen["listens"] = True                                           # the server, not a stale number
        seen["log"] = [e for e in adapters.log.events if e[0] == "server.port_taken"]  # said, or not
        signal.raise_signal(signal.SIGTERM)                                  # as Ctrl+C: `run`'s handler ends it

    monkeypatch.setattr(launcher, "open_window_and_say", recorded)           # no window, no line
    seen["exit"] = launcher.run(backend)                                     # served until the signal
    return seen                                                              # read by the test


def test_a_free_preferred_port_is_the_address(tmp_path, monkeypatch):
    # Catches: a backend that still binds any free port (the browser's permission lost at every start), or a control
    # file that names another port than the one served.
    port = free_port()                                                       # free, and not the fixed one
    seen = served(tmp_path, monkeypatch, port)                               # one run
    assert seen["port"] == port and seen["listens"] and seen["exit"] == 0    # held, served, ended cleanly
    assert seen["file"]["address"] == f"http://127.0.0.1:{port}" and seen["control_off"] is None
    assert seen["log"] == []                                                 # nothing to say


def test_a_taken_port_gives_another_said_once_in_the_log(tmp_path, monkeypatch):
    # Catches: a start that fails when another program (or a second ade) holds the port, one that says nothing of
    # the move, or a control file that names the taken port (`ade <command>` would reach the other program).
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as holder:        # the test holds a port
        holder.bind(("127.0.0.1", 0))                                        # any free one
        holder.listen()                                                      # taken, as by a server
        taken = holder.getsockname()[1]                                      # its number
        seen = served(tmp_path, monkeypatch, taken)                          # one run asking for it
    assert seen["port"] not in (taken, 0) and seen["listens"] and seen["exit"] == 0  # another, served
    assert seen["file"]["address"] == f"http://127.0.0.1:{seen['port']}"     # the port actually bound
    assert len(seen["log"]) == 1 and seen["log"][0][1]["port"] == taken, seen["log"]  # said once, with the port
    assert "address already in use" in seen["log"][0][1]["error"].lower(), seen["log"]  # and why


def test_a_window_that_cannot_be_opened_ends_the_start_in_words(tmp_path, capfd):
    # Catches: a Python traceback after the sentence that said why (what a person reads last then is «BrowserError»), an
    # end that leaves the control file or the sessions' poll behind, or one that a script takes for a clean one.
    adapters = fake_adapters(tmp_path)                                       # one fake per adapter
    adapters.browser.unavailable = True                                      # no browser on this machine
    backend = launcher.build(adapters)                                       # the real wiring
    code, said = launcher.run(backend), capfd.readouterr()                   # its whole life
    assert code == 1 and "its window could not be opened: no browser could be started" in said.out, (code, said.out)
    assert "Traceback" not in said.err + said.out and "BrowserError" not in said.err + said.out, said.err  # words alone
    assert not (adapters.env.app_dirs().runtime / FILE_NAME).exists()        # nobody is sent to it


def test_the_real_app_asks_for_the_fixed_port_and_the_fakes_for_any(tmp_path, monkeypatch):
    # Catches: the fixed port asked by the fake app (every browser test would bind it), or not asked by the real one.
    monkeypatch.setattr(host, "host", lambda: host.LINUX)                    # whose classes are stood in for below
    for name in REAL:                                                        # nothing real is built or read
        monkeypatch.setattr(launcher, name, lambda *args, **kwargs: None)    # a stand-in for each
    for name in HOSTED:                                                      # nor what the host's table gives
        monkeypatch.setattr(launcher.hosted, name, lambda *args, **kwargs: None)  # a stand-in for each
    monkeypatch.setattr(launcher.hosted, "env", lambda: FakeEnv(tmp_path))   # a made-up home for the file manager
    assert launcher.real_adapters().port == APP_PORT                         # the person's app: one address
    assert fake_adapters(tmp_path).port == 0                                 # the fake app's: any free port


def test_the_fixed_port_is_a_quiet_one():
    # Catches: a port under 1024 (needs privileges), one of the system's ephemeral range (an outgoing connection
    # may hold it), or one of the usual development servers' ports.
    assert APP_PORT == 7841                                                  # the app's fixed port
    assert 1024 < APP_PORT < 32768                                           # unprivileged, under the ephemeral range
    assert APP_PORT not in (3000, 4200, 5000, 5173, 8000, 8008, 8080, 8443, 8888, 9000)  # usual servers'
