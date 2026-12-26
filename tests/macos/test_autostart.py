"""The second host's login entry (`adapters/macos/autostart`), on a home of the test's own: `on` writes the launch
agent (read back with `plistlib`, never with the adapter's own reader), leaves an identical one unchanged and refuses
as the first host's does; `off` removes only its own; `status` in each of its five cases, `launchctl` a stand-in named
in its full path's place; `haides --autostart` reaches it on the second host. Every case runs on either host."""
import asyncio                                                               # `on` is async
import os                                                                    # the account's uid
import plistlib                                                              # the agent, read back
from pathlib import Path                                                     # the agent's file

import pytest                                                                # the cases

from ade import __main__ as entry                                            # `haides --autostart …`
from ade.adapters import autostart as first                                  # the first host's states and refusal
from ade.adapters import host                                                # the host, forced
from ade.adapters.backend_start import FOLDER                                # the folder that holds the package
from ade.adapters.env import Env                                             # over a made-up environment
from ade.adapters.macos import autostart as module                           # under test
from tests.contract.standins import standin                                  # a stand-in `launchctl`
from tests.contract.test_autostart import interpreter_at                     # an interpreter at a path of ours
from tests.desktop_rig import own_folders                                    # the test's own folders

PATH = "/made-up/bin:/usr/bin"                                               # the PATH the agent carries


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME under the test's own folder, and a `launchctl` that lists nothing as disabled."""
    folders = own_folders(monkeypatch, tmp_path)                             # never the person's
    launchctl(tmp_path, monkeypatch, "")                                     # nothing switched off
    return folders                                                           # read by a case


def launchctl(tmp_path: Path, monkeypatch, listed: str) -> None:
    """`launchctl`'s stand-in, printing `listed` for `print-disabled`, named in the module's place."""
    path = standin(tmp_path / "bin", "launchctl", stdout=f"\tdisabled services = {{\n{listed}\t}}\n")  # its answer
    monkeypatch.setattr(module, "LAUNCHCTL", str(path))                      # restored after the test


def adapter(own, interpreter: str, folder: Path = FOLDER, **values) -> module.MacAutostart:
    """The adapter over a made-up environment: the test's home, `PATH`, and `values` (the config variable)."""
    return module.MacAutostart(Env({"HOME": own["HOME"], "PATH": PATH, **values}), interpreter, folder)


def written(own) -> Path:
    """Where the agent is: `<home>/Library/LaunchAgents/haides.backend.plist`."""
    return Path(own["HOME"]) / "Library" / "LaunchAgents" / "haides.backend.plist"  # the person's own agents


def test_on_writes_the_agent_as_decided(own, tmp_path):
    # Catches: an agent launchd would not start at login, or one whose backend could not find `claude` or its config
    # folder (a login session's PATH has neither), or one `off` could not tell from another program's.
    python = interpreter_at(tmp_path / "my venv" / "bin")                    # a path with a space
    said = asyncio.run(adapter(own, python, CLAUDE_CONFIG_DIR="/made/claude").on())  # written
    assert said.startswith("haides starts at login from the next one, without a window (~/Library/LaunchAgents/")
    agent = plistlib.loads(written(own).read_bytes())                        # read back
    assert agent == {"Label": "haides.backend", "ProgramArguments": [python, "-m", "ade", "--no-window"],
                     "WorkingDirectory": str(FOLDER), "RunAtLoad": True, "LimitLoadToSessionType": "Aqua",
                     "EnvironmentVariables": {"CLAUDE_CONFIG_DIR": "/made/claude", "PATH": PATH},
                     "ProcessType": "Interactive", "X-Ade-Managed": "true"}  # exactly these keys: not slowed, not kept alive
    kept = written(own).stat().st_ino                                        # this very file
    assert asyncio.run(adapter(own, python, CLAUDE_CONFIG_DIR="/made/claude").on()).startswith("haides already")
    assert written(own).stat().st_ino == kept                                # left as it is, not written once more


def test_a_value_that_cannot_be_written_and_a_check_that_fails_are_refused(own, tmp_path):
    # Catches: an agent written with a relative interpreter, a control character a property list cannot hold, or one
    # whose `ade` would not import at login.
    python = interpreter_at(tmp_path / "venv" / "bin")                       # a plain path
    for interpreter, values, words in [("python3", {}, "must be absolute"),
                                       (python, {"CLAUDE_CONFIG_DIR": "/a\nb"}, "control character")]:
        with pytest.raises(first.AutostartRefused, match=words):             # before anything
            asyncio.run(adapter(own, interpreter, **values).on())            # refused
    with pytest.raises(first.AutostartRefused, match="is not there: nothing was written"):  # the first host's check
        asyncio.run(adapter(own, python, tmp_path / "made-up").on())         # no such folder
    assert not written(own).exists()                                         # nothing written


def test_off_removes_its_own_agent_and_leaves_another(own, tmp_path):
    # Catches: an `off` that removes an agent another program wrote under the same name, or that leaves its own.
    python = interpreter_at(tmp_path / "venv" / "bin")                       # a plain path
    asyncio.run(adapter(own, python).on())                                   # written
    assert adapter(own, python).off().startswith("haides no longer starts at login") and not written(own).exists()
    assert adapter(own, python).off() == "haides does not start at login: there was no agent."
    for foreign in (plistlib.dumps({"Label": "haides.backend"}), b"not a property list"):  # unmarked; unreadable
        written(own).write_bytes(foreign)                                    # by another program
        with pytest.raises(first.AutostartRefused, match="was not written by haides: it is left as it is"):
            adapter(own, python).off()                                       # refused
        with pytest.raises(first.AutostartRefused, match="not written by haides is there"):
            asyncio.run(adapter(own, python).on())                           # nor written over
        assert written(own).read_bytes() == foreign                          # left as it is


def test_status_in_each_of_its_five_cases(own, tmp_path, monkeypatch):
    # Catches: an agent switched off in System Settings, or one whose interpreter is gone, reported «on»; another
    # label's switch taken for this one's; another program's agent taken for this app's; `on` switching it on behind
    # the person's back.
    python = interpreter_at(tmp_path / "venv" / "bin")                       # a plain path
    agent = adapter(own, python)                                             # the adapter
    assert agent.status() == first.OFF                                       # no agent
    asyncio.run(agent.on())                                                  # written
    launchctl(tmp_path, monkeypatch, '\t\t"haides.backend.other" => disabled\n\t\t"x" => enabled\n')  # not ours
    assert agent.status() == first.ON                                        # on
    for word in ("disabled", "true"):                                        # macOS 26's word; an older one's
        launchctl(tmp_path, monkeypatch, f'\t\t"haides.backend" => {word}\n')  # switched off by the person
        assert agent.status() == first.SWITCHED_OFF and "switch it on there" in agent.said()
    assert asyncio.run(agent.on()).endswith("It is switched off in System Settings, General, Login Items: switch "
                                            "it on there.")                  # said, nothing switched
    launchctl(tmp_path, monkeypatch, "")                                     # switched on again, by the person
    os.unlink(python)                                                        # the checkout moved
    assert agent.status() == first.GONE                                      # its interpreter is gone
    written(own).write_bytes(plistlib.dumps({"Label": "haides.backend", "ProgramArguments": ["/x"]}))
    assert agent.status() == first.FOREIGN                                   # not this app's


def test_a_launchctl_that_fails_or_hangs_is_not_switched_off(own, tmp_path, monkeypatch):
    # Catches: `status` hanging on launchctl, or a launchctl that cannot answer taken for «switched off».
    monkeypatch.setattr(module, "LAUNCHCTL", str(tmp_path / "absent"))      # no such program
    assert module._disabled(os.getuid()) is False                            # not known to be off
    monkeypatch.setattr(module, "LAUNCHCTL_S", 0.5)                          # a short bound
    path = standin(tmp_path / "slow", "launchctl", sleep=5, stdout='"haides.backend" => disabled\n')  # too late
    monkeypatch.setattr(module, "LAUNCHCTL", str(path))                      # named in its place
    assert module._disabled(os.getuid()) is False                            # killed at the bound


def test_haides_autostart_reaches_the_agent_on_the_second_host(own, monkeypatch, capsys):
    # Catches: `haides --autostart` writing a desktop entry on the second host (launchd never reads it, and `status`
    # would say «on»), or a refusal that exits 0.
    monkeypatch.setattr(host, "host", lambda: host.MACOS)                    # this process on the second host
    assert entry.main(["--autostart", "on"]) == 0 and written(own).exists()  # this interpreter, this folder
    assert "haides starts at login from the next one" in capsys.readouterr().out
    assert entry.main(["--autostart", "status"]) == 0                        # on
    assert capsys.readouterr().out.startswith("on: haides starts at login, without a window (")
    assert entry.main(["--autostart", "off"]) == 0 and not written(own).exists()  # removed
    written(own).write_bytes(plistlib.dumps({"Label": "haides.backend"}))   # another program's
    assert entry.main(["--autostart", "off"]) == 1                           # refused
    assert "was not written by haides: it is left as it is" in capsys.readouterr().err
    assert not (Path(own["XDG_CONFIG_HOME"]) / "autostart").exists()         # no desktop entry anywhere
