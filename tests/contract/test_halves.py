"""One contract, two halves: each second-host class has its first-host class's public names, signatures and kinds
(a caller cannot tell them apart), and the same construction; the second host's folders are the shared cases'
(`tests/fixtures/app_folders.json`, which the shell runs too, with the host forced); its refusal reads nothing,
sends nothing, and is said in one sentence (`haides --stop`: one line, exit code 1). The second host's owner of a
connection is `tests/contract/test_mac_peer.py`'s, its openers `tests/contract/test_mac_openers.py`'s."""
import asyncio                                                               # the two ports' coroutines
import inspect                                                               # names and signatures
import json                                                                  # the shared cases
import os                                                                    # `os.kill`, made to fail
import signal                                                                # `pidfd_send_signal`, made to fail
from pathlib import Path                                                     # their file; the folders

import pytest                                                                # one case per pair

from ade import __main__ as entry                                            # `haides --stop`
from ade.adapters import host                                                # the host, forced for `--stop`
from ade.adapters.backend_end import BackendEnd                              # the first host's halves
from ade.adapters.browser import Browser
from ade.adapters.clock import Clock
from ade.adapters.control_file import ControlInfo                            # a backend, made up
from ade.adapters.default_app import DefaultApp
from ade.adapters.env import APP_NAME, AppDirs, Env
from ade.adapters.file_manager import FileManager
from ade.adapters.macos.backend_end import MacBackendEnd                     # the second host's halves
from ade.adapters.macos.browser import MacBrowser
from ade.adapters.macos.default_app import MacDefaultApp
from ade.adapters.macos.env import MacEnv
from ade.adapters.macos.file_manager import MacFileManager
from ade.adapters.macos.peer import MacPeerReader
from ade.adapters.macos.refusal import Refused, refused                      # the one sentence
from ade.adapters.peer import PeerReader
from ade.cli import ade as cli                                               # where `--stop` finds the backend

PAIRS = [(Env, MacEnv), (PeerReader, MacPeerReader), (BackendEnd, MacBackendEnd), (Browser, MacBrowser),
         (FileManager, MacFileManager), (DefaultApp, MacDefaultApp)]       # (first, second)
FIXTURE = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "app_folders.json").read_text(encoding="utf-8"))
SECOND_CASES = [case for case in FIXTURE["cases"] if case["host"] == "macos"]  # the second host's cases


def public_methods(cls) -> "dict[str, object]":
    """The public callables a class defines or inherits, by name (as `tests/test_contracts.py` reads a fake)."""
    return {name: member for name, member in inspect.getmembers(cls, callable) if not name.startswith("_")}


@pytest.mark.parametrize("first, second", PAIRS, ids=[second.__name__ for _, second in PAIRS])
def test_the_second_half_has_the_first_halfs_contract(first, second):
    # Catches: a second half with a method more, less or different (a caller written for one host would break on the
    # other), a coroutine turned into a plain function, or a construction `hosted` could not make alike.
    theirs, mine = public_methods(first), public_methods(second)             # both sides' public names
    assert sorted(mine) == sorted(theirs)                                    # the same names, no more, no less
    for name, method in theirs.items():                                      # each public name of the first half
        assert str(inspect.signature(mine[name])) == str(inspect.signature(method)), name  # the same signature
        assert inspect.iscoroutinefunction(mine[name]) == inspect.iscoroutinefunction(method), name  # the same kind
    assert str(inspect.signature(second)) == str(inspect.signature(first))  # the same construction
    assert issubclass(second, first)                                         # wherever the first is expected


def test_the_shared_file_holds_second_host_cases():
    # Catches: the second host's folder cases gone from the shared file, so that neither copy checks them any more.
    assert len(SECOND_CASES) >= 2 and FIXTURE["slug"] == APP_NAME            # with and without the XDG variables


@pytest.mark.parametrize("case", SECOND_CASES, ids=[case["name"] for case in SECOND_CASES])
def test_the_second_hosts_folders_are_the_shared_cases(case):
    # Catches: the second host's folders parting from the shell's copy, an XDG variable read there, or a file put
    # beside the system's preferences or caches instead of the application support folder.
    want = AppDirs(**{name: Path(value) for name, value in case["want"].items()})  # as the case says
    assert MacEnv(case["environ"]).app_dirs() == want                        # the second host's reading


def fail(*_args, **_kwargs):
    """A call the second host's refusal never makes."""
    raise AssertionError("a signal, a proof or the control file was asked")  # the test fails


def no_signal(monkeypatch) -> None:
    """Both ways the first host's end signals a process, made to fail the test if called (`os.pidfd_open` is
    left alone: the event loop itself probes it on its own process)."""
    monkeypatch.setattr(os, "kill", fail)                                    # by its number
    monkeypatch.setattr(signal, "pidfd_send_signal", fail, raising=False)    # through a pidfd


class Untouched:
    """A control file that fails the test when it is read or removed."""

    def read(self):
        """Never asked."""
        fail()                                                               # the test fails

    def remove(self):
        """Never asked."""
        fail()                                                               # the test fails


def test_the_refusal_is_one_plain_sentence():
    # Catches: a refusal that names the system the person runs, or one with words of its own per part.
    assert refused("stopping the backend") == "not available on this system: stopping the backend"  # the one form
    assert issubclass(Refused, ValueError) and "mac" not in refused("x").lower()  # said as any refusal is


def test_the_second_hosts_end_refuses_before_anything(monkeypatch):
    # Catches: a signal sent, a proof asked or the control file read or removed where no way to end the backend
    # safely is known.
    no_signal(monkeypatch)                                                   # any signal fails the test
    with pytest.raises(Refused) as raised:                                   # refused
        asyncio.run(MacBackendEnd(Clock()).end(4242, fail, Untouched()))     # a made-up backend
    assert str(raised.value) == "not available on this system: stopping the backend"  # its one sentence


def test_stop_on_the_second_host_says_one_line_and_exits_1(tmp_path, monkeypatch, capsys):
    # Catches: `haides --stop` sending a signal on the second host, saying nothing, or ending with code 0 (a script
    # would take the refusal for an end).
    monkeypatch.setenv("HOME", str(tmp_path))                                # never the person's folders
    monkeypatch.setattr(host, "host", lambda: host.MACOS)                    # this process on the second host
    found = ControlInfo(address="http://127.0.0.1:41234", token="made-up-token", pid=4242)  # a backend, made up
    monkeypatch.setattr(cli, "find_backend", lambda control: found)          # the real one probes the pid by os.kill
    monkeypatch.setattr(cli, "send", fail)                                   # no proof asked of it
    no_signal(monkeypatch)                                                   # from here, any signal fails the test
    assert entry.main(["--stop"]) == cli.EXIT_REFUSED == 1                   # refused
    said = capsys.readouterr()                                               # what the person sees
    assert said.out == "" and said.err == "haides: not available on this system: stopping the backend\n", said
    assert list(tmp_path.iterdir()) == []                                    # nothing made in the home
