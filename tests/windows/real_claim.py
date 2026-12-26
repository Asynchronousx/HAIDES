"""`windows.claim` and `windows.access_list` on the real system: one claim a folder across processes, and who can read
what is made in it. Everything is under the test's own folder; the lists are read back by the system's own tool too."""
import subprocess                                                            # another start; the system's tool
import sys                                                                   # its interpreter
from pathlib import Path                                                     # the repository

import pytest                                                                # the app's folders

from ade.adapters.windows import access_list, claim, process                 # under test
from ade.adapters.windows.env import WinEnv                                  # where the runtime folder is

ROOT = Path(__file__).resolve().parents[2]                                   # where `ade` is imported from
CLAIMS = ("import sys; from ade.adapters.windows import claim; from ade.adapters.windows.env import WinEnv\n"
          "held = claim.claim(WinEnv({'USERPROFILE': sys.argv[1], 'LOCALAPPDATA': sys.argv[1]}))\n"
          "print('held' if held else 'another', flush=True); sys.stdin.read()\n")  # held until its input ends


@pytest.fixture
def env(tmp_path):
    """The app's folders under the test's own, in a folder with a blank and an accent."""
    (tmp_path / "è mia").mkdir()                                             # as a person's name can be
    return WinEnv({"USERPROFILE": str(tmp_path / "è mia"), "LOCALAPPDATA": str(tmp_path / "è mia")})  # both there


def start(env):
    """Another start of the app, as far as the claim; its answer is its first line."""
    line = [sys.executable, "-c", CLAIMS, str(env.home())]                   # a process of its own
    made = subprocess.Popen(line, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)  # it runs on
    return made, made.stdout.readline().strip()                              # `held` or `another`


def said(path):
    """What the system's own tool says of who may use `path`."""
    return subprocess.run(["icacls", str(path)], capture_output=True, text=True, errors="replace").stdout  # its words


def mine(path):
    """Whether `path` lets in this account and the system's own, and nobody else, by the half's own reading."""
    own = process.own_account()                                              # one number
    return access_list.private(access_list._read(str(path))[1], own.to_bytes((own.bit_length() + 7) // 8, "big"))


def test_one_claim_at_a_time_across_processes(env):
    # Catches: two backends over one set of files, or a claim that outlives a backend that was ended by force.
    held = claim.claim(env)                                                  # this process's
    assert held is not None                                                  # claimed
    other, answer = start(env)                                               # another start
    assert answer == "another"                                               # told so
    other.communicate()                                                      # it ends
    held.release()                                                           # a clean end
    first, answer = start(env)                                               # the next start
    assert answer == "held" and claim.claim(env) is None                     # it has the folder now
    first.kill(), first.communicate()                                        # ended by force
    again = claim.claim(env)                                                 # right after
    assert again is not None                                                 # the system let the lock go
    again.release()                                                          # and so does this


def test_the_folder_and_what_is_made_in_it_are_this_accounts_alone(env):
    # Catches: the control file's token readable by every account of the machine.
    claim.claim(env).release()                                               # the folder is made
    folder = env.app_dirs().runtime                                          # where the token goes
    (folder / "control.json").write_text("made up", encoding="utf-8")        # as the backend writes it
    print(said(folder), said(folder / "control.json"))                       # both, in the system's words
    assert mine(folder) and mine(folder / "control.json")                    # what is made in it takes its list


def test_a_folder_open_to_everybody_is_put_right(env):
    # Catches: a token written in a folder that another program made, or one on a drive where everybody reads.
    folder = env.app_dirs().runtime                                          # not made yet
    folder.mkdir(parents=True), (folder / "old.txt").touch()                 # by another program, with a file in it
    subprocess.run(["icacls", str(folder), "/grant", "*S-1-1-0:(OI)(CI)R"], check=True, capture_output=True)  # all
    assert not mine(folder) and not mine(folder / "old.txt")                 # everybody reads both
    claim.claim(env).release()                                               # a start
    assert mine(folder) and mine(folder / "old.txt")                         # this account's alone, both
    (folder / "new.txt").touch()                                             # and what comes after
    assert mine(folder / "new.txt") and access_list.keep_private(str(folder)) is False  # nothing more to do
