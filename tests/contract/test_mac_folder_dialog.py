"""The second host's folder dialog (`adapters/macos/folder_dialog` and its helper `_folder_dialog_osascript`): the
helper's line for `osascript` and its reading of `osascript`'s answers, on WRITTEN values; the helper run as a file
for what needs no window; the adapter's default helper. No dialog is opened: every case runs on either host."""
import os                                                                    # whether osascript can run here
import subprocess                                                            # the helper, run as a file
import sys                                                                   # this interpreter

import pytest                                                                # the cases

from ade.adapters.macos import _folder_dialog_osascript as helper            # under test
from ade.adapters.macos.folder_dialog import HELPER, MacFolderDialog         # the adapter
from tests.fakes.log import FakeLog                                          # says nothing anywhere


@pytest.mark.parametrize("start", ['/Users/made/a "quoted" folder', "/Users/made/end run\nbeep", "/x/$(id)`id`\\"])
def test_the_folder_is_an_argument_never_part_of_the_script(start):
    # Catches: a folder's quote, newline or backslash ending the script's string and running AppleScript of its own.
    line = helper.argv(start)                                                # `osascript`'s line
    assert line[0] == "/usr/bin/osascript" and line[-1] == start             # the system's; the folder last, whole
    assert line[1:-1] == [word for text in helper.SCRIPT for word in ("-e", text)]  # the script, unchanged
    assert all(start not in word for word in line[:-1])                      # nowhere else


@pytest.mark.parametrize("code, stdout, stderr, want", [
    (0, "/Users/made/Projects/\n", "", (helper.CHOSEN, "/Users/made/Projects")),  # a folder: no trailing slash
    (0, "/\n", "", (helper.CHOSEN, "/")),                                    # the root stays the root
    (1, "", "execution error: User canceled. (-128)\n", (helper.CANCELLED, "")),  # Cancel pressed
    (1, "", "execution error: made-up failure (-1700)\n", (helper.FAILED, "execution error: made-up failure (-1700)")),
    (0, "not a path\n", "", (helper.FAILED, "osascript answered 0")),        # an answer that is no folder
    (-15, "", "", (helper.FAILED, "osascript answered -15")),                # ended by a signal
], ids=["chosen", "root", "cancelled", "failed", "no-path", "signalled"])
def test_osascript_s_answers_read_as_the_protocol_s(code, stdout, stderr, want):
    # Catches: a cancel said as a failure (the page would show an error), a failure taken for a cancel (said nowhere),
    # or a path with its trailing slash (another spelling than the disk's).
    assert helper.answer(code, stdout, stderr) == want                       # the protocol's code, what is printed


def run(*args: str) -> subprocess.CompletedProcess:
    """The helper run as the adapter runs it: this interpreter, isolated, by its path."""
    return subprocess.run([sys.executable, "-I", str(HELPER), *args], stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=30, check=False)                           # bounded


def test_the_check_opens_nothing_and_says_whether_osascript_can_run():
    # Catches: a check that opens a window, or one that says «available» where `osascript` is missing (Linux).
    assert run("--check").returncode == (0 if os.access(helper.OSASCRIPT, os.X_OK) else 1)  # no window, no output


@pytest.mark.parametrize("args", [[], ["relative/folder"], ["/a", "/b"], ["--other"]])
def test_anything_but_one_absolute_folder_is_a_failure(args):
    # Catches: a relative folder read from the helper's own folder, or extra words handed to `osascript`.
    done = run(*args)                                                        # no dialog
    assert done.returncode == helper.FAILED and done.stdout == b"" and b"usage" in done.stderr


def test_the_adapter_runs_the_second_host_s_helper_by_default():
    # Catches: the GTK helper run on the second host (it needs `gi`, which macOS has not), or a helper given by a
    # check not taken.
    assert MacFolderDialog(FakeLog())._helper == (getattr(sys, "_base_executable", sys.executable), "-I", str(HELPER))
    assert MacFolderDialog(FakeLog(), ("made", "up"))._helper == ("made", "up")  # a check's own
