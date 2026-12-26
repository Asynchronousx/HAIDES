"""`ade`'s arguments in the packaged app, and `ade --helper <name> …`, dispatched in process with
«packaged» put in `adapters.self_exec` (nothing is built or frozen); the helper's real line run once as a child, on a
temporary folder of the test's. No backend is built or served here: `launcher.build` and `launcher.run` are replaced.
"""
import subprocess                                                            # the helper, as a child
import sys                                                                   # this interpreter

import pytest                                                                # the cases

from ade import __main__ as entry                                            # `ade` and `python -m ade`
from ade import launcher, shell_mode                                         # must not be started here; the mode
from ade.adapters import self_exec                                           # where «packaged» is put
from ade.cli import ade as cli                                               # the client
from tests.desktop_rig import REPO, child_env, own_folders                   # the test's own folders

USAGE = ("usage: haides --shell | haides --helper <name> [<argument>…] | haides --check-cli <cli> [<argument>…] | "
         "haides <command> [<argument>…] | haides --help (the packaged app starts its backend from its own window)\n")  # in full


def never(*_args, **_kwargs):
    """A part the case must not reach."""
    raise AssertionError("reached a part this case must not reach")          # a failure, said


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder; no backend built or served in this process."""
    monkeypatch.setattr(launcher, "build", never)                            # no backend is built …
    monkeypatch.setattr(launcher, "run", never)                              # … or served
    return own_folders(monkeypatch, tmp_path)                                # never the person's


@pytest.fixture
def packaged(monkeypatch):
    """The app as the packaged one; every part a refusal must not reach replaced by `never`."""
    monkeypatch.setattr(self_exec, "is_packaged", lambda: True)              # the one answer, put where it is read
    for name in ("_stop", "_no_window", "_autostart", "_running", "_window_of_another"):  # the source-only parts
        monkeypatch.setattr(entry, name, never)                              # never reached


@pytest.mark.parametrize("argv", [["--no-window"], ["--stop"], ["--autostart", "on"], ["--autostart", "off"],
                                  ["--autostart", "status"], ["--stop", "x"]])
def test_packaged_the_source_only_flags_are_refused_in_one_line(argv, packaged, capsys):
    # Catches: a packaged app that starts a detached backend, ends the window's own, or writes an autostart entry
    # whose interpreter line cannot run (the shell owns its child).
    assert entry.main(argv) == cli.EXIT_REFUSED == 1                         # refused, nothing done
    said = capsys.readouterr()                                               # what the person sees
    assert said.out == "" and said.err == f"haides: not in the packaged app: {argv[0]} (it serves the run from source " \
                                          "only): nothing was done\n", said.err


def test_packaged_no_argument_prints_the_usage_line_and_ends_non_zero(packaged, capsys):
    # Catches: a packaged binary run with no argument starting a backend that opens a browser window of its own.
    assert entry.main([]) == 2                                               # not a clean end
    assert capsys.readouterr().err == USAGE                                  # one line


def test_packaged_shell_and_commands_work_as_from_source(packaged, monkeypatch):
    # Catches: the packaged rules refusing the two lines the app needs (its shell's child, `ade <command>`).
    calls = []                                                               # what was reached
    monkeypatch.setattr(shell_mode, "run", lambda: calls.append("shell") or 0)  # the mode, recorded
    monkeypatch.setattr(cli, "main", lambda args: calls.append(args) or 0)   # the client, recorded
    assert entry.main(["--shell"]) == 0 and entry.main(["state"]) == 0       # both served
    assert calls == ["shell", ["state"]]                                     # each reached once


def test_from_source_the_flags_reach_their_parts_as_before(monkeypatch):
    # Catches: a packaged rule that leaks into the run from source.
    calls = []                                                               # what was reached
    monkeypatch.setattr(self_exec, "is_packaged", lambda: False)             # from source, said
    monkeypatch.setattr(entry, "_stop", lambda: calls.append("stop") or 0)   # recorded
    monkeypatch.setattr(entry, "_no_window", lambda: calls.append("no-window") or 0)
    assert entry.main(["--stop"]) == 0 and entry.main(["--no-window"]) == 0  # as before
    assert calls == ["stop", "no-window"]                                    # each reached


def test_an_unknown_helper_is_refused_in_one_line_with_code_two(capsys):
    # Catches: a name from the command line reaching `importlib` (any module of the app run as a helper).
    assert entry.main(["--helper", "launcher"]) == 2                         # refused
    assert capsys.readouterr().err == "haides: --helper: no helper 'launcher': the helpers are watch, folder-dialog\n"
    assert entry.main(["--helper"]) == 2                                     # no name at all


def test_a_helper_that_meets_a_broken_pipe_ends_with_zero(monkeypatch):
    # Catches: the backend's end (it stops reading) turned into a helper failure, against what the helper's own entry
    # does (`_watch_helper.py`'s `__main__`).
    def gone(argv):
        """A helper whose reader went away."""
        raise BrokenPipeError(32, "Broken pipe")                             # as the system says
    monkeypatch.setattr(self_exec, "helper_main", lambda name: gone)         # the helper, stood in for
    assert entry.main(["--helper", "watch", "x"]) == 0                       # a clean end


def test_the_watch_helper_runs_through_the_app_and_says_it_is_ready(own, tmp_path):
    # Catches: `ade --helper watch …` (the packaged app's line) not reaching the helper's own `main`, or its
    # arguments not handed over whole.
    folder = tmp_path / "watched"                                            # a small tree of the test's
    (folder / "a").mkdir(parents=True)                                       # one folder in it
    done = subprocess.run([sys.executable, "-m", "ade", "--helper", "watch", "--max-dirs", "10", str(folder)],
                          cwd=REPO, env=child_env(own), input=b"", capture_output=True, timeout=30)  # input closed
    assert done.returncode == 0 and done.stdout == b'{"ready": true}\n', done.stderr  # ready, then its input's end
