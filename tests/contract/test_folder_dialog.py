"""`adapters/folder_dialog`, always with a stand-in helper of the test's own: a small Python script
run by this interpreter, which writes its pid, then answers as its mode says (a path, a cancel, a failure, a sleep).
The real helper (`_folder_dialog_gtk.py`) is never run here, not even its `--check`: it would open a window on the
desktop; it is only read, as a file. Every child is checked gone after each case.
"""
import ast                                                                   # the real helper, read as a file
import asyncio                                                               # the adapter is async
import sys                                                                   # this interpreter
from pathlib import Path                                                     # files

import pytest                                                                # an expected refusal

from ade.adapters import folder_dialog                                       # under test
from ade.adapters.folder_dialog import (ALREADY_OPEN, CLOSED_AFTER, COULD_NOT_OPEN, FolderDialog,  # under test
                                        FolderDialogError)
from ade.model.settings import FOLDER_DIALOG_CHECK_S, FOLDER_DIALOG_MAX_S    # the two bounds
from tests.contract.standins import gone as process_gone                     # whether a process is still there
from tests.fakes.log import FakeLog                                          # what was logged

STANDIN = """import os, sys, time
pids, mode, arg = sys.argv[1:4]
with open(pids, "a", encoding="utf-8") as f:
    f.write(f"{os.getpid()}\\n")
if arg == "--check":
    if mode == "check-hangs":
        time.sleep(60)
    print("made-up words of a missing toolkit", file=sys.stderr) if mode == "no-dialog" else None
    sys.exit(1 if mode == "no-dialog" else 0)
if mode == "path":
    print(os.path.join(arg, "made-up-chosen"))
    sys.exit(0)
if mode == "fail":
    print("made-up failure words", file=sys.stderr)
    sys.exit(2)
if mode == "sleep":
    time.sleep(60)
sys.exit(1)
"""                                                                          # mode `cancel` (and any other): exit 1


def helper(tmp_path: Path, mode: str) -> "tuple[tuple[str, ...], Path]":
    """The stand-in's command line in `mode`, and the file its pids land in."""
    script, pids = tmp_path / "standin_dialog.py", tmp_path / f"pids-{mode}"  # the script; its record
    script.write_text(STANDIN, encoding="utf-8")                             # written
    return (sys.executable, "-I", str(script), str(pids), mode), pids        # the adapter adds the folder


def gone(pids: Path) -> bool:
    """Every child recorded in `pids` ended and was reaped (no process entry left)."""
    listed = pids.read_text(encoding="utf-8").split() if pids.exists() else []  # each child's pid
    return bool(listed) and all(process_gone(int(pid)) for pid in listed)    # none left


async def started(pids: Path, count: int = 1) -> None:
    """Wait (bounded) until `count` children wrote their pid."""
    for _ in range(200):                                                     # ten seconds at most
        if pids.exists() and len(pids.read_text(encoding="utf-8").split()) >= count:  # written
            return                                                           # started
        await asyncio.sleep(0.05)                                            # a pause
    raise AssertionError("the stand-in never started")                       # a failure, not a hang


def test_available_true_false_and_bounded_logged_once(tmp_path):
    # Catches: a dialog drawn where its toolkit is missing, a check that can hang the start, or one log line per ask.
    async def body():
        out = {}                                                             # each case's answer
        for mode in ("path", "no-dialog", "check-hangs"):                    # there; missing; hanging
            log = FakeLog()                                                  # its own log
            argv, pids = helper(tmp_path, mode)                              # the stand-in
            dialog = FolderDialog(log, helper=argv, check_s=0.5)             # a small bound
            out[mode] = [await dialog.available(), await dialog.available(), [k for k, _ in log.events], gone(pids)]
        return out
    out = asyncio.run(body())
    assert out["path"] == [True, True, [], True]                             # there, nothing said
    assert out["no-dialog"] == [False, False, ["folder_dialog.none"], True]  # none, said once
    assert out["check-hangs"] == [False, False, ["folder_dialog.none"], True]  # the bound, ended


def test_a_chosen_folder_a_cancel_and_a_failure(tmp_path):
    # Catches: the start folder not given to the helper, a cancel read as a failure (or the reverse), the helper's raw
    # words shown instead of the app's, or a child left after the answer.
    async def body():
        out, log = {}, FakeLog()                                             # each answer; the log
        for mode in ("path", "cancel", "fail"):                              # the three ends
            argv, pids = helper(tmp_path, mode)                              # the stand-in
            try:
                out[mode] = await FolderDialog(log, helper=argv).choose(str(tmp_path))
            except FolderDialogError as error:                               # refused
                out[mode] = [str(error), "made-up failure words" in error.raw]
            out[mode] = [out[mode], gone(pids)]                              # and no child left
        return out, [k for k, _ in log.events]
    out, events = asyncio.run(body())
    assert out["path"] == [str(tmp_path / "made-up-chosen"), True]           # the folder, absolute
    assert out["cancel"] == [None, True]                                     # nothing chosen, nothing said
    assert out["fail"] == [[COULD_NOT_OPEN, True], True] and events == ["folder_dialog.failed"]


def test_a_helper_that_cannot_start(tmp_path):
    # Catches: the system's raw error (with a path) shown, or an exception of another kind (logged as a bug).
    dialog = FolderDialog(FakeLog(), helper=(str(tmp_path / "made-up-missing-python"),))  # nothing there
    with pytest.raises(FolderDialogError, match=f"^{COULD_NOT_OPEN}$"):      # the app's words only
        asyncio.run(dialog.choose(str(tmp_path)))


def test_one_at_a_time_and_close_ends_it(tmp_path):
    # Catches: two dialogs open at once, the second press waiting instead of being said, or `close` leaving a child.
    argv, pids = helper(tmp_path, "sleep")                                   # stays open

    async def body():
        dialog = FolderDialog(FakeLog(), helper=argv)                        # the default bound (`FOLDER_DIALOG_MAX_S`)
        first = asyncio.create_task(dialog.choose(str(tmp_path)))            # open
        await started(pids)                                                  # its child runs
        try:
            await dialog.choose(str(tmp_path))                               # a second press meanwhile
            second = "opened"                                                # wrong
        except FolderDialogError as error:                                   # refused
            second = str(error)                                              # its words
        await dialog.close()                                                 # the backend stops
        return second, await asyncio.wait_for(first, 10), gone(pids)
    assert asyncio.run(body()) == (ALREADY_OPEN, None, True)                 # said; ended, nothing chosen


def test_the_bound_ends_the_helper_and_says_its_words(tmp_path):
    # Catches: a dialog left open for ever, the helper left running at the bound, or the bound said in raw words.
    argv, pids = helper(tmp_path, "sleep")                                   # never answers
    log = FakeLog()                                                          # what is said

    async def body():
        try:
            await FolderDialog(log, helper=argv, max_s=0.5).choose(str(tmp_path))  # a small bound
            return "answered", gone(pids)                                    # wrong
        except FolderDialogError as error:                                   # the bound
            return str(error), gone(pids)
    assert asyncio.run(body()) == (CLOSED_AFTER, True) and [k for k, _ in log.events] == ["folder_dialog.closed"]


def test_the_bounds_and_the_words():
    # Catches: words that say another bound than the one applied, or a check bound that would hold a start long.
    assert FOLDER_DIALOG_MAX_S == 300 and CLOSED_AFTER == "the folder dialog was closed after five minutes"
    assert FOLDER_DIALOG_CHECK_S == 2 and ALREADY_OPEN == "the folder dialog is already open"
    assert COULD_NOT_OPEN == "the folder dialog could not open"


def test_the_default_helper_is_the_base_interpreter_isolated_on_the_file_and_never_imports_the_app():
    # Catches: the dialog run by the app's own environment (no GTK there), not isolated, or a helper that imports the
    # app or a third-party module beside `gi` (the base interpreter has neither), or `gi` imported at its top.
    argv = folder_dialog.default_helper()                                    # read, never run
    assert argv == (sys._base_executable, "-I", str(Path(folder_dialog.__file__).resolve().with_name("_folder_dialog_gtk.py")))
    tree = ast.parse(Path(argv[2]).read_text(encoding="utf-8"))              # the helper, as a file
    imported = {alias.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for alias in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert imported <= set(sys.stdlib_module_names) | {"gi", "__future__"} and "ade" not in imported
    top = {alias.name for n in tree.body if isinstance(n, ast.Import) for alias in n.names}  # its top-level imports
    assert "gi" not in top                                                   # read anywhere without `gi`
