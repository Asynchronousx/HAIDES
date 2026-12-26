"""One backend per person: `control_file.claim(env)` takes an exclusive `flock` on
`<runtime>/ade.lock` before the backend binds and holds it for the backend's life. A second claim, in this process or
another, gets None while the first holds it; the release removes the file (the fake app's folder is left empty) and
never another backend's; a child started meanwhile does not inherit it; a folder that cannot be made raises.
"""
import os                                                                    # the file
import stat                                                                  # its mode
import subprocess                                                            # a child while the claim is held
import sys                                                                   # this interpreter
from dataclasses import replace                                              # one folder changed
from pathlib import Path                                                     # the unwritable folder

import pytest                                                                # the autouse folders

from ade.adapters import control_file as module                              # under test
from ade.adapters.env import Env                                             # the test's environment
from tests.desktop_rig import child_env, own_folders                         # the test's own folders
from tests.fakes.env import FakeEnv                                          # a runtime folder under a root

TRY_LOCK = ("import fcntl, os, sys; fd = os.open(sys.argv[1], os.O_RDWR); "
            "fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); print('claimed')")  # another process's attempt


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


def test_a_second_claim_gets_none_while_the_first_holds_it(own):
    # Catches: two backends of one person at once, both writing `seen.json` and `record.json`.
    env = Env()                                                              # the test's XDG_RUNTIME_DIR
    path = env.app_dirs().runtime / module.LOCK_NAME                         # `<runtime>/ade.lock`
    first = module.claim(env)                                                # the folder made, the file claimed
    try:
        assert first is not None and path.exists()                           # claimed
        assert stat.S_IMODE(path.stat().st_mode) == 0o600                     # the person's alone
        assert module.claim(env) is None                                     # a second start, refused
        ran = subprocess.run([sys.executable, "-c", TRY_LOCK, str(path)], env=child_env(own), capture_output=True,
                             text=True, timeout=30)                          # and from another process
        assert ran.returncode != 0 and "BlockingIOError" in ran.stderr, ran  # refused there too
    finally:
        first.release()                                                      # let go
    assert not path.exists()                                                 # the file removed with it
    again = module.claim(env)                                                # a new start after the end
    assert again is not None                                                 # claimed
    again.release()                                                          # let go
    again.release()                                                          # twice is harmless


def test_a_release_never_removes_another_backends_file(own):
    # Catches: a backend ending removes the lock file a newer backend holds, so a third one could claim beside it.
    env = Env()                                                              # the test's folders
    path = env.app_dirs().runtime / module.LOCK_NAME                         # the file
    old = module.claim(env)                                                  # a backend whose file is then removed
    os.unlink(path)                                                          # by hand: as if it were gone
    new = module.claim(env)                                                  # another backend claims a new file
    try:
        assert new is not None                                               # the new file is free
        old.release()                                                        # the old one ends
        assert path.exists() and module.claim(env) is None                   # the new one's file stays, still held
    finally:
        new.release()                                                        # let go
    assert not path.exists()                                                 # removed by its holder


def test_a_child_started_while_the_claim_is_held_does_not_inherit_it(own):
    # Catches: a pty or a helper process keeping the claim after its backend ended (no backend could start again).
    env = Env()                                                              # the test's folders
    path = env.app_dirs().runtime / module.LOCK_NAME                         # the file
    held = module.claim(env)                                                 # held here
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], env=child_env(own),
                               close_fds=False)                              # every inheritable descriptor passed
    try:
        held.release()                                                       # the backend ends; the child lives on
        again = module.claim(env)                                            # a new backend
        assert again is not None                                             # not held by the child
        again.release()                                                      # let go
    finally:
        sleeper.kill()                                                       # this test's own
        sleeper.wait()                                                       # reaped
    assert not path.exists()                                                 # nothing left


def test_a_folder_that_cannot_be_made_raises(tmp_path):
    # Catches: a claim that fails in silence (the backend would believe it holds the folder).
    class Unwritable(FakeEnv):
        """A runtime folder under the null device, where nothing can be made."""
        def app_dirs(self):
            """The fake folders, the runtime one unwritable."""
            return replace(super().app_dirs(), runtime=Path(os.devnull, "ade-made-up", "ade"))
    with pytest.raises(OSError):                                             # the system's words
        module.claim(Unwritable(tmp_path))
