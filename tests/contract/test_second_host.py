"""The second host's halves held to their ports: each case of a port's own tests run again with the second half in the
place of the first, then what is the second's own (the last shell, the packaged start), and the first host's halves that
serve there too, on the text that system's programs print and with an interpreter that lacks what one of them may lack.
A half is run here on the first host's system: this shows its branches, not that system."""
import asyncio                                                               # the ports' coroutines
import gc                                                                    # descriptors nobody holds any more
import inspect                                                               # what a case asks for
import os                                                                    # the descriptors
import pwd                                                                   # the account, made up
import sys                                                                   # «packaged»
import termios                                                               # the request that may be missing
import types                                                                 # a made-up account

import pytest                                                                # one case each

from ade.adapters import _process, host, hosted                              # a run, stood in for; the table
from ade.adapters._process import Ran                                        # what a run returns
from ade.adapters.macos.backend_end import MacBackendEnd                     # the second host's halves
from ade.adapters.macos.env import MacEnv
from tests.contract import test_backend_end, test_env                        # the ports' own cases
from tests.contract.test_backend_end import own                              # noqa: F401 their folders, the test's own
from tests.contract.test_pty_bridge import open_fds                          # this process's descriptors
from tests.fakes.log import FakeLog                                          # in memory
from tests.macos import kernel                                               # what that kernel gives, stood in for

SAID = "not available on this system: a terminal"                            # the one sentence
HALVES = [                                                                   # (the cases, where they find the class, its
    (test_backend_end, hosted, "BackendEnd", MacBackendEnd, ()),             # name, the half, the cases left out)
    (test_env, test_env, "Env", MacEnv, (                                    # its folders are in test_halves, and a
        "test_app_dirs_follow_xdg_with_their_fallbacks",                     # session's PATH in test_second_host_claude
        "test_pty_environment_keeps_the_launchers_and_drops_terminal_and_session_names")),
]


def every_case() -> list:
    """Each case of each port, once for each of its values: what `HALVES` says of the port, the case, its values."""
    found = []                                                               # in the files' order
    for module, *half, aside in HALVES:                                      # one port at a time
        for name, case in list(vars(module).items()):                        # the module's own names
            if not name.startswith("test_") or name in aside:                # a helper, or a case of something else
                continue                                                     # the next
            marks = [mark.args for mark in getattr(case, "pytestmark", ()) if mark.name == "parametrize"]  # its values
            for given in [{marks[0][0]: value} for value in marks[0][1]] if marks else [{}]:  # one run each
                values = [getattr(value, "__name__", value) for value in given.values()]  # not a function's address
                found.append(pytest.param(half, case, given, id=f"{name[5:]}{values or ''}"))
    return found                                                             # for the one test below


@pytest.mark.parametrize("half, case, given", every_case())
def test_the_ports_own_cases_hold_for_the_second_half(half, case, given, request, monkeypatch):
    # Catches: a second half that breaks a promise the first one keeps: a signal before its proofs, «ended» said of a
    # backend that runs on, a variable of another terminal handed on.
    where, name, second = half                                               # the class the cases ask for, by its name
    kernel.stand_in(monkeypatch)                                             # what a half asks of that kernel alone
    monkeypatch.setattr(where, name, second)                                 # the second host's in its place
    asked = [n for n in inspect.signature(case).parameters if n not in given]  # the fixtures it names
    case(**given, **{n: request.getfixturevalue(n) for n in asked})          # as pytest calls it


def test_the_list_of_cases_holds_every_port():
    # Catches: the cases above emptied by a renamed test module, class or case: a half would be held to nothing.
    count = [sum(p.values[0][2] is second for p in every_case()) for _, _, _, second, _ in HALVES]  # per half
    assert count[0] >= 31 and count[1] >= 7, count                           # the end's, the environment's


def test_no_case_has_a_name_that_differs_from_process_to_process():
    # Catches: a value named by its address: processes that run the suite side by side collect different names.
    assert [p.id for p in every_case() if " at 0x" in p.id] == []            # none holds one


@pytest.mark.parametrize("account, shell", [("/bin/bash", "/bin/bash"), ("", "/bin/zsh")])
def test_the_shell_is_the_persons_else_the_accounts_else_the_systems_own(account, shell, monkeypatch):
    # Catches: the first host's last resort taken there, a relative `$SHELL` run from the app's folder, or a shell
    # started without its login flag.
    monkeypatch.setattr(pwd, "getpwuid", lambda uid: types.SimpleNamespace(pw_shell=account, pw_dir="/made"))  # the account
    assert MacEnv({"SHELL": "/usr/local/bin/fish"}).shell_line() == ("/usr/local/bin/fish", "-l")  # the person's
    assert MacEnv({"SHELL": "fish"}).shell_line() == MacEnv({}).shell_line() == (shell, "-l")  # the account's, or the last


def test_a_packaged_start_changes_nothing_there(monkeypatch):
    # Catches: the first host's repair run where no bootloader changed anything: the person's own library path, or a
    # variable that happens to be called as the first host's are, would be gone from every session.
    given = {"LD_LIBRARY_PATH": "/made/lib", "APPDIR": "/made", "PATH": "/made/bin:/usr/bin"}  # the person's own
    for name, value in given.items():                                        # each of them
        monkeypatch.setenv(name, value)                                      # restored after the test
    monkeypatch.setattr(sys, "frozen", True, raising=False)                  # the packaged app
    before = dict(os.environ)                                                # all of it
    hosted.clean_library_path(host.MACOS)                                    # as the entry point asks it
    assert dict(os.environ) == before                                        # as it was


def test_a_pty_without_its_controlling_terminal_is_refused_before_anything_opens(monkeypatch):
    # Catches: a session started with no controlling terminal (its Ctrl+C and its size would reach nobody), a crash in
    # the child where the parent could still say why, or a descriptor left open by the refusal.
    monkeypatch.delattr(termios, "TIOCSCTTY")                                # an interpreter built without it
    gc.collect()                                                             # what an earlier test left is closed first
    before, pty = open_fds(), hosted.new_pty(host.MACOS)()                   # the table before; one, as a use case makes it
    with pytest.raises(ValueError, match=SAID):                              # as its callers read a refusal
        asyncio.run(pty.open(["cat"], "/", {}, 80, 24))                      # harmless, never started
    assert pty.pid is None and open_fds() == before                          # nothing started, nothing open


def test_the_process_list_there_is_read_by_the_first_hosts_half(monkeypatch):
    # Catches: another client missed there: a number set to the right of its column, a program named by its path, a
    # name with spaces, a process that has ended and is still listed.
    text = (b"    1 /sbin/launchd\n  700 claude attach 0000000a\n83211 /Users/made/.local/bin/claude attach 0000000a\n"
            b"83212 claude attach made-up name\n83213 <defunct>\n83214 /bin/zsh -l\n")  # as that `ps` prints it
    lines = []                                                               # what was run

    async def run_by_line(argv, each, *_bounds):
        """The list, as printed there, a line at a time."""
        lines.append(tuple(argv))                                            # kept
        for line in text.splitlines():                                       # each process
            each(line)                                                       # as it comes
        return Ran(0, b"", b"", False)                                       # whole
    monkeypatch.setattr(_process, "run_by_line", run_by_line)                # no `ps` runs
    log = FakeLog()                                                          # nothing to say
    assert asyncio.run(hosted.clients(log, host.MACOS).others("0000000a", "Made-Up Name", 700)) == [83211, 83212]
    assert lines == [("ps", "-ww", "-eo", "pid=,args=")] and log.events == []       # one read: two columns, no header


def test_a_hang_up_there_goes_through_the_first_hosts_half(monkeypatch):
    # Catches: a session that has ended by itself read as a failure there, or an ended one, still listed, hung up.
    answers = [Ran(1, b"", b"", False), Ran(0, b"<defunct>\n", b"", False)]  # no such process; one not reaped yet

    async def run(argv, *_bounds):
        """One process's line, as printed there."""
        return answers.pop(0)                                                # in order
    monkeypatch.setattr(_process, "run", run)                                # no `ps` runs
    monkeypatch.setattr(os, "kill", lambda *_: pytest.fail("a signal was sent"))  # nothing leaves the test
    end = hosted.process_end(FakeLog(), host.MACOS)                          # as a use case gets it
    assert asyncio.run(end.hang_up(424242, "made-up")) is False              # gone: what was wanted
    with pytest.raises(ValueError, match="nothing was sent"):                # not the session's any more
        asyncio.run(end.hang_up(424242, "made-up"))
