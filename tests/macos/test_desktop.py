"""`macos.desktop` on any host: a path shown in its folder. The system's `open` is made up: it says what it was asked,
word by word, and answers what the test wants."""
from pathlib import Path                                                     # what is shown

import pytest                                                                # the expected errors

from ade.adapters.file_manager import FileManager, FileManagerError          # the port, its own error
from ade.adapters.macos import desktop                                       # under test

OPEN = "/usr/bin/open"                                                       # by its whole path, each time


class Opener:
    """A made-up `open`: each line it was started with, and its answer."""

    def __init__(self):
        """It shows everything."""
        self.asked = []                                                      # its lines

    def __call__(self, line, **_how):
        """One start: the process."""
        self.asked.append(list(line))                                        # kept
        return self                                                          # its own process

    def wait(self, timeout=None):
        """Its end."""
        return 0                                                             # its answer


@pytest.fixture
def opener(monkeypatch):
    """The made-up `open`, in the place of every start of a program there."""
    made = Opener()                                                          # to look at
    monkeypatch.setattr(FileManager, "_asked", staticmethod(lambda line: made(line).wait() == 0))  # bounded there
    return made


def test_a_path_is_shown_in_its_folder_and_never_opened(opener, tmp_path):
    # Catches: a file or a folder OPENED by «show in its folder» (a folder named `x.app` is a program: opening it starts
    # it), or its folder shown with nothing said about the item.
    files, path = desktop.MacFileManager(str(tmp_path)), tmp_path / "x.app" / "a file.txt"  # not there: nobody looks
    assert files.reveal(path) == "item" and opener.asked == [[OPEN, "-R", str(path)]]  # shown, selected
    answers = iter([1, 0])                                                   # it is gone; its folder is there
    opener.wait = lambda timeout=None: next(answers)                         # one answer each
    opener.asked.clear()                                                     # from here
    assert files.reveal(path) == "folder"                                    # said as it is
    assert opener.asked == [[OPEN, "-R", str(path)], [OPEN, "-R", str(path.parent)]]  # shown too, not opened
    opener.wait = lambda timeout=None: 1                                     # neither is there
    with pytest.raises(FileManagerError, match="no file manager showed it or its folder"):  # said
        files.reveal(path)
    with pytest.raises(ValueError, match="not an absolute path"):            # it could read as an option
        files.reveal(Path("-a"))
