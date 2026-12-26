"""The frozen backend must not hand its own libraries to the programs it starts.

PyInstaller's bootloader puts the bundle's folder first in `LD_LIBRARY_PATH` (keeping the value it found in
`LD_LIBRARY_PATH_ORIG`, or none when there was none), and every child inherits it: `claude`, the ptys' shells, the
login shell, `git`, `xdg-open`. `env.clean_library_path()` puts the process's own environment back as the backend's
parent gave it, when packaged (`self_exec.is_packaged()`), and `__main__.main` calls it first. The packaged state is
given by putting «packaged» in `self_exec`; the environment is the test's own (monkeypatch restores it); an
assertion compares one value, never the whole environment (no value of the environment is printed).
"""
import os                                                                    # the process's own environment

from ade import __main__ as entry                                            # main, which calls the repair first
from ade.adapters import env, host, self_exec                                # the repair; its host; whether packaged

BUNDLE = "/opt/Orchard/resources/backend/_internal"                          # made up: where a bundle would be


def seen(name: str) -> "str | None":
    """One variable of the process's environment (an assertion on it then shows that value alone)."""
    return os.environ.get(name)                                              # or None


def packaged(monkeypatch, value: bool) -> None:
    """`self_exec.is_packaged()` answers `value` for this test."""
    monkeypatch.setattr(self_exec, "is_packaged", lambda: value)             # restored after the test


def test_the_parents_library_path_comes_back(monkeypatch):
    # Catches a packaged backend whose children start with the bundle's libraries first.
    packaged(monkeypatch, True)                                              # inside the packaged app
    monkeypatch.setenv("LD_LIBRARY_PATH", f"{BUNDLE}:/srv/parent/lib")       # as the bootloader leaves it
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/srv/parent/lib")            # what the parent gave
    env.clean_library_path()                                                 # the repair
    assert seen("LD_LIBRARY_PATH") == "/srv/parent/lib"            # the parent's, written out
    assert seen("LD_LIBRARY_PATH_ORIG") is None                    # the bootloader's note goes too


def test_no_library_path_when_the_parent_gave_none(monkeypatch):
    # Catches a repair that leaves the bundle's folder when the parent set no library path at all.
    packaged(monkeypatch, True)                                              # inside the packaged app
    monkeypatch.setenv("LD_LIBRARY_PATH", BUNDLE)                            # the bootloader's alone
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)                # nothing kept: there was none
    env.clean_library_path()                                                 # the repair
    assert seen("LD_LIBRARY_PATH") is None                         # none, as the parent gave
    assert seen("LD_LIBRARY_PATH_ORIG") is None                    # none


def test_from_source_nothing_changes(monkeypatch):
    # Catches a repair that touches the environment of the run from source (where no bootloader set anything).
    packaged(monkeypatch, False)                                             # from source
    monkeypatch.setenv("LD_LIBRARY_PATH", "/srv/own/lib")                    # the person's own
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/srv/other/lib")             # a name the app does not own here
    env.clean_library_path()                                                 # nothing to do
    assert (seen("LD_LIBRARY_PATH"), seen("LD_LIBRARY_PATH_ORIG")) == (
        "/srv/own/lib", "/srv/other/lib")                                    # both as they were


def test_main_repairs_first(monkeypatch):
    # Catches a repair written but never called: main must clean before any command, flag or helper runs.
    monkeypatch.setattr(host, "host", lambda: host.LINUX)                    # whose repair this is
    packaged(monkeypatch, True)                                              # inside the packaged app
    monkeypatch.setenv("LD_LIBRARY_PATH", BUNDLE)                            # the bootloader's alone
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)                # there was none
    assert entry.main(["--helper", "no-such-helper"]) == entry.EXIT_USAGE    # refused, nothing else run
    assert seen("LD_LIBRARY_PATH") is None                         # cleaned before that
