"""`adapters.hosted`: the one place that chooses a half. With the host forced to the first host each answer is
exactly today's class; forced to the second, the second host's; with no host given, the host is read at each call."""
import pytest                                                                # one case per port

from ade.adapters import host, hosted                                        # under test
from ade.adapters import browser as browsers                                 # the first host's default browser
from ade.adapters.autostart import Autostart                                 # the first host's halves
from ade.adapters.backend_end import BackendEnd
from ade.adapters.browser import Browser
from ade.adapters.clock import Clock
from ade.adapters.default_app import DefaultApp
from ade.adapters.env import Env
from ade.adapters.file_manager import FileManager
from ade.adapters.folder_dialog import FolderDialog
from ade.adapters.macos import browser as mac_browsers                       # the second host's default browser
from ade.adapters.macos.autostart import MacAutostart                        # the second host's halves
from ade.adapters.macos.backend_end import MacBackendEnd
from ade.adapters.macos.browser import MacBrowser
from ade.adapters.macos.default_app import MacDefaultApp
from ade.adapters.macos.env import MacEnv
from ade.adapters.macos.file_manager import MacFileManager
from ade.adapters.macos.folder_dialog import MacFolderDialog
from ade.adapters.macos.peer import MacPeerReader
from ade.adapters.peer import PeerReader
from tests.fakes.log import FakeLog                                          # says nothing anywhere

PORTS = [                                                                    # (build with a host, first, second)
    (lambda name: hosted.env({}, name), Env, MacEnv),
    (lambda name: hosted.peer(name), PeerReader, MacPeerReader),
    (lambda name: hosted.backend_end(Clock(), name), BackendEnd, MacBackendEnd),
    (lambda name: hosted.browser(name), Browser, MacBrowser),
    (lambda name: hosted.file_manager("/home/made", name), FileManager, MacFileManager),
    (lambda name: hosted.default_app(name), DefaultApp, MacDefaultApp),
    (lambda name: hosted.autostart(hosted.env({}, name), name), Autostart, MacAutostart),
    (lambda name: hosted.folder_dialog(FakeLog(), name), FolderDialog, MacFolderDialog),
]
IDS = ["env", "peer", "backend_end", "browser", "file_manager", "default_app", "autostart", "folder_dialog"]  # one per port


@pytest.mark.parametrize("build, first, second", PORTS, ids=IDS)
def test_each_host_gets_its_own_class(build, first, second):
    # Catches: a subclass or a wrapper handed to the first host (today's behaviour would no longer be today's class),
    # or the second host given the first host's half.
    assert type(build(host.LINUX)) is first                                  # exactly today's class
    assert type(build(host.MACOS)) is second                                 # the second host's


@pytest.mark.parametrize("build, first, second", PORTS, ids=IDS)
def test_no_host_given_reads_the_host_at_each_call(build, first, second, monkeypatch):
    # Catches: a host read once at import (a check could never force it), or a half chosen without asking.
    monkeypatch.setattr(host, "host", lambda: host.MACOS)                    # this process on the second host
    assert type(build(None)) is second                                       # asked now
    monkeypatch.setattr(host, "host", lambda: host.LINUX)                    # and on the first
    assert type(build(None)) is first                                        # asked again


def test_env_hands_the_mapping_on_unchanged():
    # Catches: an environment copied, filtered or replaced on its way to the reader (the shell's mode merges the
    # login shell's into it, and every claude and pty gets that one).
    merged = {"HOME": "/home/made", "PATH": "/made/bin:/usr/bin", "SHELL": "/bin/zsh"}  # as the shell's mode builds it
    env = hosted.env(merged, host.LINUX)                                     # the first host's reader
    assert type(env) is Env and env.environment() == merged                  # that one, over that mapping


def test_backend_end_reads_its_class_by_name_at_each_call(monkeypatch):
    # Catches: a class kept from import time, so that a check's stand-in (`--stop` against the fake app) is ignored.
    made = []                                                                # what was built
    monkeypatch.setattr(hosted, "BackendEnd", lambda clock: made.append(clock) or "stand-in")  # a check's own
    clock = Clock()                                                          # the bound's clock
    assert hosted.backend_end(clock, host.LINUX) == "stand-in" and made == [clock]  # built with the clock given


def test_the_default_browser_is_the_host_s(monkeypatch):
    # Catches: an outside address of the shell's mode handed to `xdg-open` on the second host, or to `open` on the first.
    opened = []                                                              # (host's module, address)
    monkeypatch.setattr(browsers, "open_default", lambda url: opened.append(("first", url)))  # opens nothing
    monkeypatch.setattr(mac_browsers, "open_default", lambda url: opened.append(("second", url)))  # nor this
    hosted.open_default("https://made.up/", host.LINUX)                      # the first host's
    hosted.open_default("https://made.up/", host.MACOS)                      # the second host's
    assert opened == [("first", "https://made.up/"), ("second", "https://made.up/")]  # each its own
