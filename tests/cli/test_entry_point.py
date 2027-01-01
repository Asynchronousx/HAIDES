"""The install's entry point: the script `pyproject.toml` names resolves to `ade.__main__.main`, the
version is this release's, and `python -m ade <a command>` run from the tree with no backend answers with the
client's own refusal and starts nothing. The package is never installed here: the run imports this tree.
"""
import importlib                                                             # the script's module, by name
import os                                                                    # the child's environment
import subprocess                                                            # `python -m ade`, as typed
import sys                                                                   # this interpreter
import tomllib                                                               # pyproject.toml
from pathlib import Path                                                     # files

from ade.adapters import boxed                                               # whether this run stands in a container
from ade.cli import ade as cli                                               # what it says there

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
PROJECT = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]  # the [project] table


def test_the_script_resolves_to_the_entry_point():
    # Catches: a script line that names a module or a function that is not there, so the installed `ade` would
    # fail at its first run.
    assert PROJECT["scripts"] == {"haides": "ade.__main__:main"}                # the one command
    module, _, name = PROJECT["scripts"]["haides"].partition(":")               # `module:function`
    target = getattr(importlib.import_module(module), name)                  # what the installed script calls
    assert callable(target) and target is importlib.import_module("ade.__main__").main  # the entry point itself


def test_the_version_is_this_release():
    # Catches: a release built under the version of the one before (no installed copy would find it as an update), or
    # as 0.0.0, the version of the time before the package was built.
    assert PROJECT["version"] == "1.0.1"                                     # this release's version


def test_an_unknown_command_with_no_backend_is_refused_and_starts_nothing(tmp_path):
    # Catches: a command that starts a backend, writes a folder, or reaches a backend of the person's (every folder
    # variable points into this test's own folder, so no control file of a running backend can be found).
    env = dict(os.environ)                                                   # the PATH keeps the failing `claude`
    env.update({"HOME": str(tmp_path / "home"), "XDG_RUNTIME_DIR": str(tmp_path / "run"),  # none of them exists
                "XDG_DATA_HOME": str(tmp_path / "data"), "XDG_CONFIG_HOME": str(tmp_path / "config")})
    done = subprocess.run([sys.executable, "-m", "ade", "made-up-command"], cwd=REPO, env=env,  # as typed, from the tree
                          capture_output=True, text=True, timeout=30)        # bounded
    assert done.returncode == 2                                              # the client's «no backend» code
    assert done.stdout == ""                                                 # no answer: nothing was sent
    boxed_too = cli._OR_BOXED if boxed.own_pids() else ""                    # said where the checks themselves run in a container
    assert done.stderr == f"haides: no backend runs: there is no control file{boxed_too}; nothing was started\n"  # its own words
    assert sorted(p.name for p in tmp_path.iterdir()) == []                  # no folder made, no file written
