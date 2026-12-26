"""The person of a run on a machine of the lab: a made-up Claude Code where its installer puts the real one, another
made-up coding CLI beside it, and a checkout with one change in it. In the account's own home: a packaged app is opened by
the system, which gives it the account's folders and no others. The machine is thrown away afterwards."""
from __future__ import annotations

import os                                                                    # which system this is
import shlex                                                                 # a path in a line of the shell
import shutil                                                                # the script, copied
import subprocess                                                            # git
import sys                                                                   # this interpreter
from dataclasses import dataclass                                            # what was made
from pathlib import Path                                                     # folders

from tests.native.announced import Feed                                      # where a newer version is announced

TESTS = Path(__file__).resolve().parents[1]                                  # where the made-up programs are
MADE = TESTS / "windows" / "fake_claude.py"                                  # Claude Code's, for every system
PROFILES = (".zprofile", ".bash_profile")                                    # what a login shell of the second host reads
GIT = ("git", "-c", "user.name=made up", "-c", "user.email=made-up@invalid")  # nobody's name


@dataclass(frozen=True)
class World:
    """Where the person's things are."""
    home: Path                                                               # their home
    claude: Path                                                             # the made-up program
    other: Path                                                              # the other made-up coding CLI
    folder: Path                                                             # their checkout
    settings: Path                                                           # where the app keeps theirs: not made here
    feed: "Feed | None"                                                      # the test's own that the app was built to ask
    release: bool = False                                                    # built to ask the real one


def prepared(home: Path, settings: Path, feed: "Feed | None", release: bool = False) -> World:
    """The two made-up programs under `home` and the checkout `code/app` with one file changed. `settings` is the app's
    folder of settings for this person: a first start finds none. `feed`, `release`: what the app was built to ask."""
    programs = home / ".local" / "bin"                                       # a person's own
    mine, theirs = claude(programs), other(programs)                         # the two CLIs
    made = World(home, mine, theirs, checkout(home / "code" / "app"), settings, feed, release)  # made here
    if sys.platform == "darwin":                                             # an app opened there gets no PATH but the shell's
        for name in PROFILES:                                                # of both shells a person may have
            with open(home / name, "a", encoding="utf-8") as profile:        # after what is there
                profile.write('\nexport PATH="$HOME/.local/bin:$PATH"\n')    # as an installer writes it
    return made                                                              # to be worked with


def claude(folder: Path) -> Path:
    """`claude` in `folder`, which runs the made-up one with this interpreter; its sessions are kept beside it."""
    folder.mkdir(parents=True, exist_ok=True)                                # where the installer puts the real one
    script = folder / "made.py"                                              # the made-up one
    shutil.copyfile(MADE, script)                                            # a copy: nothing is written in the repository
    if os.name == "nt":                                                      # started by its name, there only a program is
        from tests.windows.programs import program                           # its maker, which loads on that system alone
        return program(folder, "claude", script)                             # `claude.exe`
    made = folder / "claude"                                                 # a line of the shell elsewhere
    made.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(script))} "$@"\n', encoding="utf-8")
    made.chmod(0o755)                                                        # run by its name
    return made                                                              # its path


def other(folder: Path) -> Path:
    """`madeup` in `folder`, the CLI of `docs/your-cli.md`; on the third host the one that runs there."""
    third = TESTS / "windows" / "fake_cli.py"                                # needs no Unix
    return put(folder, "madeup", third if os.name == "nt" else TESTS / "programs" / "made_up_cli.py")


def talker(folder: Path) -> Path:
    """`talker` in `folder`: the made-up CLI that can lead others, the same on every host."""
    return put(folder, "talker", TESTS / "programs" / "made_up_talker.py")


def put(folder: Path, name: str, script: Path) -> Path:
    """A command `name` in `folder` that runs `script` with this interpreter."""
    if os.name == "nt":                                                      # its Python cannot be named in a first line
        from tests.windows.programs import program                           # that system's
        return program(folder, name, script)                                 # `<name>.exe`, over the file as it lies
    made = folder / name                                                     # a file of the person's own
    made.write_text(f"#!{sys.executable} -I\n{script.read_text(encoding='utf-8')}", encoding="utf-8")
    made.chmod(0o755)                                                        # a command
    return made


def checkout(folder: Path) -> Path:
    """A repository with one commit and one change after it."""
    folder.mkdir(parents=True, exist_ok=True)                                # the person's own
    (folder / "notes.txt").write_text("one\ntwo\n", encoding="utf-8")        # a file
    for words in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "made up")):  # one commit
        subprocess.run([*GIT, *words], cwd=folder, check=True, capture_output=True)  # said nowhere
    (folder / "notes.txt").write_text("one\nTWO\n", encoding="utf-8")        # the change
    return folder                                                            # its path
