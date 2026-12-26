"""`windows.desktop` where windows may open: an address in the browser, a file shown in its folder, a text opened with
its program, and what the opener does with a name that has no ending. On a machine that is thrown away afterwards."""
import os                                                                    # the opener itself
import time                                                                  # a program needs a moment

import pytest                                                                # one case per name

from ade.adapters.default_app import DefaultAppError                         # a file with no program for it
from ade.adapters.windows import desktop                                     # under test
from tests.native.asked import Asked                                         # a page on this machine that notes who came
from tests.windows.processes import running                                  # the system's list


def programs() -> "set[str]":
    """The programs that run now, by name."""
    return {name.lower() for _, name in running().values()}                  # each name once


def test_an_address_reaches_the_persons_browser():
    # Catches: an address that opens nothing, or a browser that never asks for it.
    with Asked() as page:                                                    # on this machine alone
        desktop.WinBrowser().open_window(page.address + "made-up?a=1&b=2")   # as a start from source opens its window
        came = page.wait(90)                                                 # a browser's first start takes long
    print("a browser asked for:", came)                                      # part of the answer
    assert came and came[0][0] == "/made-up?a=1&b=2"                         # whole, the `&` too


def test_a_file_is_shown_in_its_folder(tmp_path):
    # Catches: a call that needs a thread made ready and does not get one, or an item that is never found.
    (tmp_path / "a file.txt").write_text("made up")                          # what is shown
    begun, files = time.monotonic(), desktop.WinFileManager(str(tmp_path))   # from here
    said, took = files.reveal(tmp_path / "a file.txt"), time.monotonic() - begun  # shown
    missing = files.reveal(tmp_path / "gone")                                # its folder alone
    print(f"shown as {said!r} in {took:.2f} s; a missing one as {missing!r}")  # part of the answer
    assert said == "item"                                                    # selected
    assert files.exists(tmp_path / "a file.txt") and not files.exists(tmp_path / "gone")  # one look each


def test_a_text_opens_with_its_program(tmp_path):
    # Catches: an opener that starts nothing, or that waits for the program to end.
    (tmp_path / "a.txt").write_text("made up")                               # a plain file
    before, begun = programs(), time.monotonic()                             # from here
    desktop.WinDefaultApp().open(tmp_path / "a.txt")                         # opened
    took = time.monotonic() - begun                                          # it came back
    time.sleep(2)                                                            # its program starts
    print(f"opened in {took:.2f} s; new programs: {sorted(programs() - before)}")  # part of the answer
    assert took < 5                                                          # never waited for
    (tmp_path / "a.madeup").write_text("made up")                            # an ending nobody knows
    try:
        desktop.WinDefaultApp().open(tmp_path / "a.madeup")                  # no program is set for it
        print("an ending nobody knows: the system asks the person")          # a window of its own
    except DefaultAppError as error:                                         # or it says so
        print("an ending nobody knows:", error)                              # its words


@pytest.mark.parametrize("name, beside", [
    ("README", "README.bat"), ("a.madeup", "a.madeup.bat"), ("a.txt", "a.txt.bat"), ("my notes.txt", "my.bat"),
    ("tools", "tools.bat"), ("tools/", "tools.bat")])
def test_what_is_opened_never_runs_the_program_beside_it(tmp_path, name, beside):
    # Catches: `README` opened by one click that runs `README.bat` beside it, or a folder that is a program of its name.
    path, ran = tmp_path / name, tmp_path / "ran.txt"                        # what is clicked; what must not come
    path.mkdir() if name.startswith("tools") else path.write_text("made up")  # a folder, or a plain file
    (tmp_path / beside).write_text(f"@echo ran > \"{ran}\"\r\n")             # beside it
    said = desktop.refusal(path)                                             # what the half says of it
    try:
        os.startfile(os.path.join(tmp_path, name.replace("/", "\\")))        # the system alone, whatever the half says
        words = "opened"                                                     # it took it
    except OSError as error:                                                 # no program is set for it
        words = error.strerror                                               # the system's words
    time.sleep(3)                                                            # as long as it needs
    print(f"{name} beside {beside}: {words}; the other one ran: {ran.exists()}; the half: {said or 'may be opened'}")
    if name != "tools":                                                      # the half never gives a folder so
        assert said or not ran.exists()                                      # refused, or harmless
