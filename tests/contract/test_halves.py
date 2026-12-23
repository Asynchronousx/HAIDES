"""One contract, two halves: each second-host class has its first-host class's public names, signatures and kinds
(a caller cannot tell them apart), and the same construction; the second host's folders are the shared cases'
(`tests/fixtures/app_folders.json`, which the shell runs too, with the host forced). The second host's owner of a
connection is `tests/contract/test_mac_peer.py`'s, its openers `tests/contract/test_mac_openers.py`'s, its end of the
backend `tests/contract/test_mac_backend_end.py`'s and, live, `tests/contract/test_backend_end.py`'s, its
login entry `tests/contract/test_mac_autostart.py`'s."""
import inspect                                                               # names and signatures
import json                                                                  # the shared cases
from pathlib import Path                                                     # their file; the folders

import pytest                                                                # one case per pair

from ade.adapters.autostart import Autostart                                 # the first host's halves
from ade.adapters.backend_end import BackendEnd
from ade.adapters.browser import Browser
from ade.adapters.default_app import DefaultApp
from ade.adapters.env import APP_NAME, AppDirs, Env
from ade.adapters.file_manager import FileManager
from ade.adapters.folder_dialog import FolderDialog
from ade.adapters.macos.autostart import MacAutostart                        # the second host's halves
from ade.adapters.macos.backend_end import MacBackendEnd
from ade.adapters.macos.browser import MacBrowser
from ade.adapters.macos.default_app import MacDefaultApp
from ade.adapters.macos.env import MacEnv
from ade.adapters.macos.file_manager import MacFileManager
from ade.adapters.macos.folder_dialog import MacFolderDialog
from ade.adapters.macos.peer import MacPeerReader
from ade.adapters.peer import PeerReader

PAIRS = [(Env, MacEnv), (PeerReader, MacPeerReader), (BackendEnd, MacBackendEnd), (Browser, MacBrowser),
         (FileManager, MacFileManager), (DefaultApp, MacDefaultApp), (Autostart, MacAutostart),
         (FolderDialog, MacFolderDialog)]                                     # (first, second)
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
