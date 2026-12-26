"""The second host's folder dialog (`adapters/macos/folder_dialog` and its helper `_folder_dialog_osascript`): the helper's
line for `osascript` and its reading of `osascript`'s answers, on WRITTEN values; the helper as a process of its own over
a stand-in for `osascript`; the adapter over it. No dialog is opened: every case runs on any host with a shell. The real
dialog is opened by `lab_dialog`."""
import asyncio                                                               # the adapter is async
import os                                                                    # which process is still there
import subprocess                                                            # the helper, as a process
import sys                                                                   # this interpreter
import time                                                                  # the bounds
from pathlib import Path                                                     # files

import pytest                                                                # the cases

from ade.adapters import self_exec                                           # how a helper is started
from ade.adapters.folder_dialog import CLOSED_AFTER, COULD_NOT_OPEN, FolderDialogError  # the refusals' words
from ade.adapters.macos import _folder_dialog_osascript as helper            # under test
from ade.adapters.macos import folder_dialog as module                       # under test
from ade.adapters.macos.folder_dialog import MacFolderDialog                 # the adapter
from tests.contract.standins import gone                                     # whether a process is still there
from tests.fakes.log import FakeLog                                          # what was logged

OVER = ("import sys; from ade.adapters.macos import _folder_dialog_osascript as helper; helper.OSASCRIPT = sys.argv[1]; "
        "sys.exit(helper.main(sys.argv[2:]))")                               # the helper, over a stand-in
STANDIN = """#!/bin/sh
echo $$ > '{pid}'
for last; do :; done
case "$last" in
*/chosen) printf '%s/\\n' "$last";;
*/two?lines) printf '%s/\\n' "$last";;
*/cancelled) echo;;
*/failed) echo 'execution error: Error: made-up failure (-2700)' >&2; exit 1;;
*/open) exec sleep 60;;
esac
"""                                                                          # it answers as the folder's name says


@pytest.mark.parametrize("start", ['/Users/made/a "quoted" folder', "/Users/made/end run\nbeep", "/x/$(id)`id`\\"])
def test_the_folder_is_an_argument_never_part_of_the_script(start):
    # Catches: a folder's quote, newline or backslash ending the script's string and running a script of its own.
    line = helper.argv(start)                                                # `osascript`'s line
    assert line[0] == "/usr/bin/osascript" and line[-1] == start             # the system's; the folder last, whole
    assert line[1:-1] == ["-l", "JavaScript", "-e", helper.SCRIPT]           # the script, unchanged
    assert all(start not in word for word in line[:-1])                      # nowhere else


def test_the_panel_s_answer_is_made_a_number_before_it_is_compared():
    # Catches: every chosen folder read as a cancel, as `lab_dialog` once saw it: the panel answers with a C `long`, and that
    # language hands a `long` over as text (the module's docstring has Apple's word on it), so `runModal === 1` is never true.
    assert "return Number(panel.runModal) === 1 ? " in helper.SCRIPT and helper.SCRIPT.count("runModal") == 1  # asked once


@pytest.mark.parametrize("code, stdout, stderr, want", [
    (0, "/Users/made/Projects/\n", "", (helper.CHOSEN, "/Users/made/Projects")),  # a folder: no trailing slash
    (0, "/\n", "", (helper.CHOSEN, "/")),                                    # the root stays the root
    (0, "\n", "", (helper.CANCELLED, "")),                                   # Cancel pressed
    (0, "\n", "a word of the system's own\n", (helper.CANCELLED, "")),       # and what it says beside it
    (1, "", "execution error: made-up failure (-2700)\n", (helper.FAILED, "execution error: made-up failure (-2700)")),
    (1, "\n", "", (helper.FAILED, "osascript answered 1")),                  # an empty line that is no answer
    (0, "not a path\n", "", (helper.FAILED, "osascript answered 0")),        # an answer that is no folder
    (-15, "", "", (helper.FAILED, "osascript answered -15")),                # ended by a signal
    (0, "/Users/made/two\nlines/\n", "", (helper.FAILED, "the chosen folder's path cannot be given on one line")),
    (0, "/Users/made/ends so\n/\n", "", (helper.FAILED, "the chosen folder's path cannot be given on one line")),
], ids=["chosen", "root", "cancelled", "cancelled-and-said", "failed", "failed-unsaid", "no-path", "signalled", "two-lines",
        "ends-in-a-line"])
def test_osascript_s_answers_read_as_the_protocol_s(code, stdout, stderr, want):
    # Catches: a cancel said as a failure (the page would show an error), a failure taken for a cancel (said nowhere),
    # a path with its trailing slash (another spelling than the disk's), or half of a path that holds a line end, which
    # is another folder.
    assert helper.answer(code, stdout, stderr) == want                       # the protocol's code, what is printed


@pytest.mark.parametrize("args", [[], ["relative/folder"], ["/a", "/b"], ["--check"]])
def test_anything_but_one_absolute_folder_is_a_failure(args):
    # Catches: a relative folder read from the helper's own folder, or extra words handed to `osascript`.
    done = subprocess.run([*self_exec.helper_argv("folder-dialog"), *args], stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=30, check=False)                           # as the adapter runs it; no dialog
    assert done.returncode == helper.FAILED and done.stdout == b"" and b"usage" in done.stderr


# ---- the helper, a process of its own ---------------------------------------------------------------------------------
def over(folder: Path) -> "tuple[tuple[str, ...], Path]":
    """The helper's line over a stand-in for `osascript`, and the file its process number lands in."""
    standin, pid = folder / "osascript", folder / "pid"                      # the program; its record
    standin.write_text(STANDIN.format(pid=pid), encoding="utf-8"), standin.chmod(0o755)  # it can be run
    return (sys.executable, "-c", OVER, str(standin)), pid                   # the adapter adds the folder


def started(pid: Path) -> int:
    """The stand-in's process number, once it runs."""
    end = time.monotonic() + 10                                              # bounded
    while time.monotonic() < end:                                            # until it wrote it
        if pid.exists() and pid.read_text().strip():                         # whole
            return int(pid.read_text())                                      # its number
        time.sleep(0.02)                                                     # a pause
    raise AssertionError("the stand-in never started")                       # a failure, not a hang


def test_the_folder_chosen_a_cancel_and_a_failure_reach_the_app(tmp_path):
    # Catches: the start folder lost on its way through the two processes, a slash or a line end kept, a cancel shown as
    # an error, or the system's raw words shown to the person.
    line, _pid = over(tmp_path)                                              # the stand-in
    log = FakeLog()                                                          # what is said
    dialog = MacFolderDialog(log, line)                                      # under test
    assert asyncio.run(dialog.choose("/made up/Città \"x\"/chosen")) == "/made up/Città \"x\"/chosen"  # whole
    assert asyncio.run(dialog.choose("/made/cancelled")) is None and log.events == []  # nothing chosen, nothing said
    for start, words in (("/made/failed", "made-up failure (-2700)"), ("/made/two\nlines", "on one line")):  # neither
        with pytest.raises(FolderDialogError) as told:                       # refused
            asyncio.run(dialog.choose(start))                                # asked
        assert str(told.value) == COULD_NOT_OPEN and words in told.value.raw  # the app's words; the system's, logged


def test_the_dialog_goes_when_the_backend_closes_it_or_its_bound_is_reached(tmp_path):
    # Catches: `osascript` left behind with its window on the screen while the app says the dialog was closed: the
    # backend closes the helper's input and signals it at the same moment.
    line, pid = over(tmp_path)                                               # the stand-in, open for a minute
    dialog = MacFolderDialog(FakeLog(), line)                                # under test

    async def closed() -> "tuple[str | None, int]":
        """A dialog the backend's stop ends."""
        choosing = asyncio.create_task(dialog.choose("/made/open"))          # open
        number = await asyncio.to_thread(started, pid)                       # it runs
        await dialog.close()                                                 # the backend stops
        return await choosing, number                                        # its answer
    answer, number = asyncio.run(closed())
    assert answer is None and gone(number)                                   # nothing chosen, nothing left
    pid.unlink()                                                             # another dialog
    with pytest.raises(FolderDialogError, match=CLOSED_AFTER):               # said
        asyncio.run(MacFolderDialog(FakeLog(), line, max_s=1.5).choose("/made/open"))  # past its bound
    assert gone(started(pid))                                                # nothing left


def test_the_dialog_goes_with_a_backend_that_was_killed(tmp_path):
    # Catches: a dialog that nobody waits for any more, left on the screen: a killed backend signals nothing, only the
    # helper's input ends.
    line, pid = over(tmp_path)                                               # the stand-in, open for a minute
    child = subprocess.Popen([*line, "/made/open"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    number = started(pid)                                                    # it runs
    out, err = child.communicate(timeout=10)                                 # the input closes: all a dead backend does
    assert (child.returncode, out, err) == (helper.CANCELLED, b"", b"")      # a cancel, with nothing said
    assert gone(number)                                                      # and the stand-in ended with it


# ---- the adapter ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("packaged", [False, True], ids=["from source", "packaged"])
def test_the_adapter_runs_the_app_s_own_helper_in_both_forms(monkeypatch, packaged):
    # Catches: the GTK helper run on the second host (it needs `gi`, which macOS has not), an interpreter looked for in
    # the packaged app, which has none, or a helper given by a check not taken.
    monkeypatch.setattr(self_exec, "is_packaged", lambda: packaged)          # the answer, where it is read
    words = ["--helper", "folder-dialog"] if packaged else ["-m", helper.__name__]  # the app itself; its interpreter
    assert MacFolderDialog(FakeLog())._helper == (sys.executable, *words)    # as the watcher's
    assert MacFolderDialog(FakeLog(), ("made", "up"))._helper == ("made", "up")  # a check's own


@pytest.mark.parametrize("packaged", [False, True], ids=["from source", "packaged"])
def test_it_is_there_where_osascript_can_be_run_and_nothing_is_started_to_know(monkeypatch, tmp_path, packaged):
    # Catches: a start of the app that waits for one more start of the packaged program, a control drawn where the
    # dialog can never open, or none drawn in the packaged app.
    monkeypatch.setattr(self_exec, "is_packaged", lambda: packaged)          # both forms
    monkeypatch.setattr(asyncio, "create_subprocess_exec", None), monkeypatch.setattr(subprocess, "Popen", None)
    monkeypatch.setattr(asyncio.BaseEventLoop, "subprocess_exec", None)      # nothing can be started
    there, log = tmp_path / "osascript", FakeLog()                           # the system's program; what is said
    there.write_text("#!/bin/sh\n"), there.chmod(0o755)                      # it can be run
    monkeypatch.setattr(module, "OSASCRIPT", str(there))                     # in the system's place
    assert asyncio.run(MacFolderDialog(log).available()) is True and log.events == []  # offered
    there.chmod(0o644)                                                       # it cannot
    dialog = MacFolderDialog(log)                                            # another start
    assert [asyncio.run(dialog.available()) for _ in range(2)] == [False, False]  # not offered
    assert log.events == [("folder_dialog.none", {"reason": f"{there} cannot be run"})]  # said once


def test_the_system_s_program_is_the_one_asked_for():
    # Catches: another program of that name taken from the PATH.
    assert helper.OSASCRIPT == module.OSASCRIPT == "/usr/bin/osascript"      # by its full path
    assert os.path.isabs(helper.argv("/x")[0])                               # and so started
