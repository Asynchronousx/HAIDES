"""`windows.files` on a drive that is another computer's folder: this machine's own disk, reached as one. Only on a
machine that is thrown away: it makes a drive letter for the person who runs it, and takes it away again."""
import asyncio                                                               # the reader is a coroutine
import subprocess                                                            # the system's own `net`

import pytest                                                                # the drive

from ade.adapters.windows import files                                       # under test
from ade.model.tree import DIR, FILE, LINK, DirEntry                         # what a listing holds

DRIVE = "R:"                                                                 # a letter nobody has there


@pytest.fixture
def drive(tmp_path):
    """The test's folder as `R:`, by this computer's name on the network, for as long as the test runs."""
    away = f"\\\\localhost\\{tmp_path.drive[0]}${str(tmp_path)[2:]}"         # the disk, as another computer sees it
    subprocess.run(["net", "use", DRIVE, away], check=True, capture_output=True, text=True)  # by the system
    yield away                                                               # the folder's other name
    subprocess.run(["net", "use", DRIVE, "/delete", "/y"], check=True, capture_output=True, text=True)  # as before


def test_a_drive_of_another_computer_is_read_by_its_letter(drive, tmp_path):
    # Catches: every file of a checkout on such a drive refused, once the system has said the drive's own place; or that
    # place shown to the person instead of the letter.
    (tmp_path / "Repo" / "sub").mkdir(parents=True), (tmp_path / "Repo" / "a.txt").write_text("è", encoding="utf-8")
    reader = files.WinFsReader()                                             # under test
    assert asyncio.run(reader.resolve("r:/repo/SUB")) == "R:/Repo/sub"       # by its letter, as the disk spells it
    assert asyncio.run(reader.read_text("R:/Repo/a.txt", 9)) == ("è", False)  # and read
    assert asyncio.run(reader.folders_holding("R:/Repo", "x", 9)) == []      # looked in
    subprocess.run(["cmd", "/c", "mklink", "/D", str(tmp_path / "Repo" / "away"), drive], check=True)  # a link there
    listed = {entry.name: entry for entry in asyncio.run(reader.list_dir("R:/Repo", "R:/Repo"))}  # unsorted
    assert listed == {"sub": DirEntry("sub", DIR), "a.txt": DirEntry("a.txt", FILE),
                      "away": DirEntry("away", LINK, outside=True)}          # never followed
    for asked in (drive + "\\Repo\\a.txt", str(tmp_path / "Repo" / "away" / "Repo")):  # by its name; through the link
        with pytest.raises(OSError) as said:                                 # refused
            asyncio.run(reader.resolve(asked))                               # looked at as text
        assert said.value.strerror == files.ELSEWHERE                        # in one sentence
