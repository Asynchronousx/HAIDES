"""`adapters.hosted`: the one place that chooses a half. With the host forced to the first host each answer is
exactly today's class; forced to the second, the second host's; with no host given, the host is read at each call. The
table covers every adapter the launcher builds, and whatever it gives for another host has the first half's contract."""
import dataclasses                                                           # the launcher's fields
import inspect                                                               # names, signatures and kinds

import pytest                                                                # one case per port

from ade import launcher                                                     # what a start is built of
from ade.adapters import host, hosted                                        # under test
from ade.adapters.backend_end import BackendEnd                              # the first host's halves
from ade.adapters.clock import Clock
from ade.adapters.env import Env
from ade.adapters.macos.backend_end import MacBackendEnd                     # the second host's halves
from ade.adapters.macos.env import MacEnv
from ade.adapters.macos.peer import MacPeerReader
from ade.adapters.peer import PeerReader

PORTS = [                                                                    # (build with a host, first, second)
    (lambda name: hosted.env({}, name), Env, MacEnv),
    (lambda name: hosted.peer(name), PeerReader, MacPeerReader),
    (lambda name: hosted.backend_end(Clock(), name), BackendEnd, MacBackendEnd),
]


@pytest.mark.parametrize("build, first, second", PORTS, ids=["env", "peer", "backend_end"])
def test_each_host_gets_its_own_class(build, first, second):
    # Catches: a subclass or a wrapper handed to the first host (today's behaviour would no longer be today's class),
    # or the second host given the first host's half.
    assert type(build(host.LINUX)) is first                                  # exactly today's class
    assert type(build(host.MACOS)) is second                                 # the second host's


@pytest.mark.parametrize("build, first, second", PORTS, ids=["env", "peer", "backend_end"])
def test_no_host_given_reads_the_host_at_each_call(build, first, second, monkeypatch):
    # Catches: a host read once at import (a check could never force it), or a half chosen without asking.
    monkeypatch.setattr(host, "host", lambda: host.MACOS)                    # this process on the second host
    assert type(build(None)) is second                                       # asked now
    monkeypatch.setattr(host, "host", lambda: host.LINUX)                    # and on the first
    assert type(build(None)) is first                                        # asked again


@pytest.mark.parametrize("name", (host.LINUX, host.MACOS, host.WINDOWS))
def test_a_real_start_names_its_system(name, tmp_path, monkeypatch):
    # Catches: the real app reading its system's paths and keys by the first one's rules while every other check is
    # green: the fakes name theirs themselves.
    monkeypatch.setattr(host, "host", lambda: name)                          # this process on that host
    made = launcher.adapters_over(Env({"HOME": str(tmp_path)}))              # what a real start is built of
    assert made.host == name == launcher.build(made).hub.host                # said there, and told to the use cases


@pytest.mark.parametrize("name", (host.LINUX, host.MACOS, host.WINDOWS))
def test_a_real_start_asks_that_system_which_program_is_git(name, tmp_path, monkeypatch):
    # Catches: a row that is right and that nobody uses: on the second host the system's stand-in would be started, which
    # opens a window over the person's work.
    monkeypatch.setattr(host, "host", lambda: name)                          # this process on that host
    made = launcher.adapters_over(Env({"HOME": str(tmp_path)}))              # what a real start is built of
    assert type(made.git._program) is hosted.half("git_program", name)       # that host's own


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


PLAIN = {"port", "window", "claim", "host"}                                  # fields that hold a value, not an adapter
APART = {"clean_library_path", "login_environment", "claim", "alive", "on_stop_signal", "backend_start", "backend_end",
         "leads_its_session", "client_launcher", "autostart", "address_opener",  # rows the entry points and the client ask
         "run", "stream", "installed", "git_program",                        # what the adapters are given
         "outlive"}                                                          # and one the described CLIs ask
OTHER_HALVES = [(name, forced) for name in hosted.PORTS for forced in (host.MACOS, host.WINDOWS)]  # every other cell


def test_every_adapter_of_a_start_has_a_row_or_a_reason():
    # Catches: a new adapter of the launcher that asks something of the system and is built past the table (it would
    # crash on another host, where the table refuses by name), or a row nobody asks for any more.
    fields = {field.name for field in dataclasses.fields(launcher.Adapters)} - PLAIN  # what a start is built of
    listed = [name for names in hosted.EVERYWHERE.values() for name in names.split()]  # the same on every host
    assert sorted([*listed, *(set(hosted.PORTS) - APART)]) == sorted(fields)  # each once: a row, or a reason


@pytest.mark.parametrize("name", hosted.PORTS)
def test_each_row_has_its_function_and_the_first_hosts_half_unwrapped(name):
    # Catches: a row no function of the module gives (it could only be reached by its text), one whose host cannot be
    # forced, or a wrapper round the first host's half.
    assert list(inspect.signature(getattr(hosted, name)).parameters)[-1] == "host"  # the forced host, last
    first = hosted.half(name, host.LINUX)                                    # the first host's cell
    assert first is hosted.PORTS[name].first() and not hasattr(first, "__wrapped__")  # that object itself


def public(half) -> "dict[str, object]":
    """The public calls of a class by name, or a function by its own."""
    return {n: m for n, m in inspect.getmembers(half, callable) if not n.startswith("_")} if inspect.isclass(half) \
        else {half.__name__: half}                                           # one call


@pytest.mark.parametrize("name, forced", OTHER_HALVES, ids=[f"{name}-{forced}" for name, forced in OTHER_HALVES])
def test_every_other_half_has_the_first_halfs_contract(name, forced):
    # Catches: a cell that names no module or no class of it, a method that refuses and is none of the contract's, or a
    # half with a call more, less or different: a caller written for one host would break on the other.
    first, other = hosted.half(name, host.LINUX), hosted.half(name, forced)  # today's; that host's, or the refusal
    row = hosted.PORTS[name]                                                 # its cells
    if {host.MACOS: row.second, host.WINDOWS: row.third}[forced] == hosted.SAME:  # served by the first host's half
        assert other is first                                                # that very one: its own tests are this one's
    theirs, mine = public(first), public(other)                              # both sides' public calls
    assert sorted(mine) == sorted(theirs)                                    # the same names, no more, no less
    for call, method in theirs.items():                                      # each of them
        assert str(inspect.signature(mine[call])) == str(inspect.signature(method)), call  # the same signature
        assert inspect.iscoroutinefunction(mine[call]) == inspect.iscoroutinefunction(method), call  # the same kind
    if inspect.isclass(first):                                               # wherever the first is expected
        assert issubclass(other, first) and str(inspect.signature(other)) == str(inspect.signature(first))
