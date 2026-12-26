"""The command `haides` after an update of the rpm: the older package's removal script runs when the newer one is already
in, and takes the command away (0.1.0 and 0.1.1 had it so); the newer one's last script puts it back. The script is run
here with its two paths in `tmp_path`; the whole update, with two real packages, is `packaging/smoke_update.py`'s."""
from __future__ import annotations

import json                                                                  # the package's settings
import os                                                                    # links, the PATH
import subprocess                                                            # the script, run
from pathlib import Path                                                     # the tree

import pytest                                                                # each state it can find

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SCRIPT = "packaging/rpm-after-update.sh"                                     # what rpm runs last


def ran(tmp_path: Path, tools: "dict[str, str]") -> "tuple[Path, Path]":
    """The script run with its command and its program in `tmp_path`, and `tools` (name → text) the only programs of its
    PATH beside `ln`; the command's place and the program's."""
    command, program = tmp_path / "usr/haides", tmp_path / "opt/haides"      # its two places
    text = (REPO / SCRIPT).read_text(encoding="utf-8")                       # as it is shipped
    for ours, here in (("command=/usr/bin/haides", f"command={command}"), ("program=/opt/HAIDES/haides", f"program={program}")):
        assert text.count(ours) == 1                                         # one place each
        text = text.replace(ours, here)                                      # in the test's own folder
    path = tmp_path / "bin"                                                  # its whole PATH
    path.mkdir()                                                             # made here
    (path / "ln").symlink_to("/usr/bin/ln")                                  # the one real program it needs
    for name, body in tools.items():                                         # made-up ones
        (path / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")   # a script
        (path / name).chmod(0o755)                                           # a program
    said = subprocess.run(["/bin/sh", "-c", text], env={"PATH": str(path)}, capture_output=True, text=True, timeout=20)
    assert (said.returncode, said.stdout, said.stderr) == (0, "", "")        # an update never fails for it
    return command, program


@pytest.fixture
def installed(tmp_path):
    """The program as installed, and the folder where its command stands, empty."""
    (tmp_path / "opt").mkdir()                                               # the app's
    (tmp_path / "usr").mkdir()                                               # the commands'
    program = tmp_path / "opt/haides"                                        # the app itself
    program.write_text("#!/bin/sh\n", encoding="utf-8")                      # any program
    program.chmod(0o755)                                                     # it can be run
    return tmp_path


def test_the_package_carries_the_script_under_the_product_s_names():
    # Catches: a script nobody runs; one that links another name than the app has.
    config = json.loads((REPO / "packaging/electron-builder.json").read_text(encoding="utf-8"))
    assert config["rpm"]["fpm"] == ["--rpm-posttrans", f"/src/{SCRIPT}"]     # as the build's container sees the tree
    product = json.loads((REPO / "product.json").read_text(encoding="utf-8"))
    text = (REPO / SCRIPT).read_text(encoding="utf-8")
    assert f"\ncommand=/usr/bin/{product['slug']}\n" in text                 # what a person types
    assert f"\nprogram=/opt/{product['name']}/{product['slug']}\n" in text   # where the package puts the app
    assert f'--install "$command" {product["slug"]} "$program" 100' in text  # the name the removal takes away


def test_a_command_taken_away_is_put_back(installed):
    # Catches: a person who updates and types `haides` in a terminal: «command not found».
    log = installed / "asked"
    command, program = ran(installed, {"update-alternatives": f'printf "%s\\n" "$@" > {log}; ln -s "$4" "$2"'})
    assert log.read_text(encoding="utf-8").split("\n") == ["--install", str(command), "haides", str(program), "100", ""]
    assert os.readlink(command) == str(program)


@pytest.mark.parametrize("tools", [{}, {"update-alternatives": "echo broken >&2; exit 2"}])
def test_without_the_system_s_own_tool_it_is_a_plain_link(installed, tools):
    # Catches: no command where that tool is missing, or refuses.
    command, program = ran(installed, tools)
    assert os.readlink(command) == str(program)


def test_a_command_that_is_there_is_left_alone(installed):
    # Catches: a link of the person's own replaced at a first install.
    (installed / "usr/haides").write_text("the person's own", encoding="utf-8")
    command, _program = ran(installed, {"update-alternatives": "echo it was asked >&2; exit 1"})
    assert command.read_text(encoding="utf-8") == "the person's own"


def test_no_link_to_an_app_that_is_not_there(tmp_path):
    # Catches: a command that leads nowhere.
    (tmp_path / "usr").mkdir()
    command, _program = ran(tmp_path, {})
    assert not os.path.lexists(command)
