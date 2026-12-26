"""The packages' smokes know what each process of the app runs (`packaging/proc_tree.py`), also of one that they saw a moment
too early.

A child has its parent's command line from its fork until it runs its own program. Would catch: a record kept as first
seen, for which a release run once ended with «no backend/ade --shell among the app's processes» beside a window that the
backend had just drawn.
"""
import os                                                                    # its whole group ended
import runpy                                                                 # packaging/ is no package
import signal                                                                # how
import subprocess                                                            # a process that becomes another
import time                                                                  # a bounded wait
from pathlib import Path                                                     # the script

SCRIPT = Path(__file__).resolve().parents[2] / "packaging" / "proc_tree.py"  # loaded by its path
FIRST, THEN = "sh -c sleep 0.7; exec sleep 5.25", "sleep 5.25"               # one process: its words, and later ones


def pid_of(tree, words: str) -> "str | None":
    """The recorded process with these words, waited for."""
    until = time.monotonic() + 5                                             # bounded
    while time.monotonic() < until:
        for pid, said in dict(tree.commands).items():
            if said == words:
                return pid
        time.sleep(0.05)
    return None                                                              # never seen


def test_a_process_is_recorded_as_what_it_became():
    """The same process, first under the words it began with and then under those of the program it runs."""
    root = subprocess.Popen(["sh", "-c", f"sh -c '{FIRST.removeprefix('sh -c ')}' & wait"], start_new_session=True)
    tree = runpy.run_path(str(SCRIPT))["Tree"](root.pid)                     # read from now on, every 0.2 s
    try:
        early = pid_of(tree, FIRST)
        assert early is not None and pid_of(tree, THEN) == early             # followed to the program it became
    finally:
        os.killpg(root.pid, signal.SIGKILL)
        root.wait(timeout=5)
    time.sleep(0.3)                                                          # read once more, now that it ended
    tree.stop()
    assert tree.commands[early] == THEN and tree.alive() == []               # its last words are kept
