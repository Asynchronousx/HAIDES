"""Whoever runs the suite at a desktop gets no window and no box of it on their screen: `tests/conftest.py` takes the way
to the screen out of what every test, and every program a test starts, is given."""
import os                                                                    # this process's variables
import subprocess                                                            # another one, started at a desktop
import sys                                                                   # its interpreter
from pathlib import Path                                                     # the repository

from tests.contract.made_repos import Trap                                   # a program that says it was started

SCREEN = ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "SSH_ASKPASS")          # the screen; the program that asks there
INNER = f"import os; print([name for name in {SCREEN} if name in os.environ])"  # what a program finds of them
SEEN = f"""import subprocess, sys, tests.conftest as setup
setup.pytest_unconfigure(None)
print(subprocess.run([sys.executable, "-c", {INNER!r}], capture_output=True, text=True).stdout)"""  # started by a test


def test_a_program_that_a_test_starts_knows_no_screen_and_nobody_to_ask():
    # Catches: git, at a server that wants a name, opening a login box on the desktop of whoever runs the tests.
    there = {**os.environ, **dict.fromkeys(SCREEN, "made-up")}               # as a terminal of a desktop has them
    ran = subprocess.run([sys.executable, "-c", SEEN], cwd=Path(__file__).parents[1], env=there, capture_output=True,
                         text=True, timeout=30)
    assert ran.returncode == 0 and ran.stdout.strip() == "[]", (ran.stdout, ran.stderr)


def test_the_tests_with_a_server_that_wants_a_name_never_start_what_asks_for_one(tmp_path):
    # Catches: the same, seen from the program that opens the box: git starts it where `GIT_ASKPASS` is empty.
    trap = Trap(tmp_path); trap.script(tmp_path / "asks")                    # it opens nothing: it says it was started
    ran = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/contract/test_git_idle.py"],
                         cwd=Path(__file__).parents[1], env={**os.environ, "SSH_ASKPASS": str(tmp_path / "asks")},
                         capture_output=True, text=True, timeout=55)
    assert ran.returncode == 0, ran.stdout[-2000:]                           # each of them passed
    assert not trap.sprung()                                                 # and nobody was asked
