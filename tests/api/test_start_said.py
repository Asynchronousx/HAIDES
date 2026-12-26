"""What a backend says of itself at its start: one log event with the config folder it reads,
as `~/…` under the home, and whether `claude` was found on its PATH; never the PATH, never a value of a conversation.
A backend started by the desktop has neither the person's `CLAUDE_CONFIG_DIR` nor `~/.local/bin` unless its entry
carries them: this line is what the reboot check reads. Served in process over the fakes with a real `Env` over a
made-up environment; the windowless line is the moment the backend is ended (a SIGTERM raised under `run`'s handler).
"""
import signal                                                                # the end, as Ctrl+C
from pathlib import Path                                                     # the made-up folders

import pytest                                                                # the autouse folders

from ade import launcher                                                     # under test
from ade.adapters.env import Env                                             # over a made-up environment
from ade.model.path_form import WINDOWS                                      # the third system
from tests.desktop_rig import own_folders                                    # the test's own folders
from tests.fakes.app import fake_adapters                                    # a fake for every adapter
from tests.usecases.third_rig import HOME, ThirdEnv, back                    # that system's environment


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


def started(tmp_path, monkeypatch, environ: "dict[str, str]", **over) -> list:
    """`launcher.run` over the fakes and a real `Env` over `environ`, with no window; the log's events. `over` replaces
    adapters by name."""
    adapters = fake_adapters(tmp_path / "app")                               # one fake per adapter
    adapters.env, adapters.window = Env(environ), False                      # the environment under test; no window
    for name, value in over.items():                                         # what the test gives itself
        setattr(adapters, name, value)                                       # in its place
    real_line, lines = launcher.no_window_line, []                           # the line; what was said

    def said(port, control_off=None):
        """In `no_window_line`'s place: the line kept, then the backend ended as Ctrl+C ends it."""
        lines.append(real_line(port, control_off))                           # what it would print
        signal.raise_signal(signal.SIGTERM)                                  # `run`'s handler holds it
        return lines[-1]                                                     # printed as before
    monkeypatch.setattr(launcher, "no_window_line", said)                    # the moment it serves
    assert launcher.run(launcher.build(adapters)) == 0 and len(lines) == 1   # served, then ended cleanly
    return [fields for kind, fields in adapters.log.events if kind == "start.environment"]  # the start's own


def test_the_start_names_the_config_folder_under_the_home_and_claude_found(tmp_path, monkeypatch):
    # Catches: a backend that reads the wrong config folder, or runs without `claude`, in silence.
    home, bin_ = tmp_path / "home", tmp_path / "bin"                         # a made-up home and PATH folder
    bin_.mkdir(parents=True)                                                 # the PATH's folder
    (bin_ / "claude").write_text("#!/bin/sh\nexit 97\n", encoding="utf-8")   # a `claude` there, never run
    (bin_ / "claude").chmod(0o755)                                           # executable
    environ = {"HOME": str(home), "PATH": f"/made-up/none:{bin_}", "CLAUDE_CONFIG_DIR": str(home / "made-up-cfg"),
               "XDG_RUNTIME_DIR": str(tmp_path / "run")}                     # the claim's folder too
    assert started(tmp_path, monkeypatch, environ) == [{"path": "~/made-up-cfg", "state": "claude found"}]


def test_with_no_config_variable_and_no_claude_the_start_says_both(tmp_path, monkeypatch):
    # Catches: the login backend's two gaps unsaid: `~/.claude` read by default, `claude` not found.
    environ = {"HOME": str(tmp_path / "home"), "PATH": str(tmp_path / "empty"),
               "XDG_RUNTIME_DIR": str(tmp_path / "run")}                     # what a desktop session gives
    assert started(tmp_path, monkeypatch, environ) == [{"path": "~/.claude", "state": "claude not found"}]


def test_the_third_systems_folder_is_named_under_its_home_too(tmp_path, monkeypatch):
    # Catches: the folder named whole there, the account's name with it, since that home is written with the other slash.
    env = ThirdEnv(tmp_path / "app", home=Path(back(HOME)))                  # its variables, as that system writes them
    assert [said["path"] for said in started(tmp_path, monkeypatch, {}, env=env, host=WINDOWS)] == ["~/.claude"]


def test_a_config_folder_outside_the_home_is_named_whole(tmp_path, monkeypatch):
    # Catches: a folder outside the home shown as if under it.
    environ = {"HOME": str(tmp_path / "home"), "PATH": "", "CLAUDE_CONFIG_DIR": "/made-up/cfg",
               "XDG_RUNTIME_DIR": str(tmp_path / "run")}                     # elsewhere
    assert started(tmp_path, monkeypatch, environ) == [{"path": "/made-up/cfg", "state": "claude not found"}]
    assert not Path("/made-up").exists()                                     # nothing was made there
