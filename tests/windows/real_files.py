"""`windows.files` on the real system: what other programs may do to a file while the app reads it, how a path comes
back, and a move that another program holds up. Everything is under the test's own folder."""
import asyncio                                                               # the reader is a coroutine
import ctypes                                                                # a folder's mark
import os                                                                    # another program's rename and removal
import subprocess                                                            # a junction
import threading                                                             # a program that lets a file go later
import time                                                                  # how long a move waits
from pathlib import Path                                                     # a file by its long name

import pytest                                                                # the errors awaited

from ade.adapters import _moved                                              # a written file over the old one
from ade.adapters.fs_reader import BinaryFile                                # what is not text
from ade.adapters.windows import files, winapi                               # under test; a folder's handle
from ade.model.tree import DIR, FILE, LINK, DirEntry                         # what a listing holds


def run(call):
    """A coroutine's answer."""
    return asyncio.run(call)                                                 # one loop


def form(path):
    """A path of this file in the app's form."""
    return str(path).replace("\\", "/")                                      # its other slash


def test_a_file_that_is_being_read_can_be_renamed_and_removed(tmp_path):
    # Catches: a session's tool, or git, refused because this app was reading the file at that moment.
    one, moved = tmp_path / "è a.txt", tmp_path / "moved.txt"                # a name with a blank and an accent
    one.write_text("before", encoding="utf-8")                               # there
    fd = files._opened(str(one))                                             # as the reader opens it
    try:
        os.replace(one, moved)                                               # renamed by another program
        (tmp_path / "new.txt").write_text("after", encoding="utf-8")         # and a new one moved over it
        try:
            os.replace(tmp_path / "new.txt", moved)                          # as an editor saves
            print("a file that is being read can be replaced")               # said in the report
        except PermissionError as error:                                     # the system keeps this one back
            print(f"a file that is being read cannot be replaced ({error.winerror})")  # which is worth knowing
        assert os.read(fd, 99) == b"before"                                  # the reader has what it opened
        os.remove(moved)                                                     # removed by another program
    finally:
        os.close(fd)                                                         # let go
    assert not moved.exists()                                                # and it is gone


def test_text_and_what_is_not_text(tmp_path):
    # Catches: `\r\n` turned on the way, a device opened by its name, a folder read as «access denied».
    (tmp_path / "a.txt").write_bytes("è\r\nuna riga\n".encode())             # that system's own line's end, and another
    reader = files.WinFsReader()                                             # under test
    assert run(reader.read_text(form(tmp_path / "a.txt"), 99)) == ("è\r\nuna riga\n", False)  # as it is on the disk
    for name in ("NUL", "con", "a.txt:hidden", "CONIN$"):                    # what the system keeps for something else
        with pytest.raises(BinaryFile):                                      # at once: nothing waits
            run(reader.read_text(form(tmp_path / name), 9))                  # never opened
    with pytest.raises(IsADirectoryError):                                   # as on the first host
        run(reader.read_text(form(tmp_path), 9))                             # a folder
    with pytest.raises(FileNotFoundError):                                   # and so is this
        run(reader.read_text(form(tmp_path / "none.txt"), 9))                # nothing there


def test_a_path_comes_back_as_the_disk_spells_it(tmp_path):
    # Catches: two spellings of one file taken for two files, or `\\?\` in the page.
    (tmp_path / "Sub").mkdir(), (tmp_path / "Sub" / "File.TXT").touch()      # as the disk has them
    asked = form(tmp_path / "sub" / "FILE.txt")                              # as a person types it
    said = run(files.WinFsReader().resolve(asked[0].lower() + asked[1:]))    # a small drive letter too
    assert said.endswith("/Sub/File.TXT") and said[1:3] == ":/" and said[0].isupper() and "\\" not in said  # one form
    held = run(files.WinFsReader().folders_holding(form(tmp_path), "file.txt", 9))  # which folder has it
    assert held == [("Sub", said)]                                           # the same spelling


def test_a_path_longer_than_the_system_takes_is_read(tmp_path):
    # Catches: a file deep in `node_modules` that is listed and cannot be opened, or `\\?\` in the page.
    deep = tmp_path.joinpath(*["a folder with quite a long name"] * 10)      # more than 300 characters
    os.makedirs(f"\\\\?\\{deep}")                                            # made with the mark
    Path(f"\\\\?\\{deep}\\file.txt").write_text("made up")                   # in it
    disk, where = files.WinFsReader(), form(deep)                            # under test; as the app writes it
    assert len(where) > 300 and run(disk.list_dir(where, form(tmp_path))) == [DirEntry("file.txt", FILE)]  # there
    assert run(disk.read_text(f"{where}/file.txt", 99)) == ("made up", False)  # read
    assert run(disk.resolve(f"{where}/FILE.txt")) == f"{where}/file.txt"     # and named as any other


def test_a_junction_is_a_link(tmp_path):
    # Catches: a junction listed as a folder: the tree would walk out of the checkout through it, or go round for ever.
    root, away = tmp_path / "repo", tmp_path / "away"                        # the checkout; a folder beside it
    (root / "sub").mkdir(parents=True), away.mkdir(), (root / "a.txt").touch()  # what it holds
    for name, to in (("in", root / "sub"), ("out", away)):                   # no administrator is needed for one
        subprocess.run(["cmd", "/c", "mklink", "/J", str(root / name), str(to)], check=True, capture_output=True)
    listed = run(files.WinFsReader().list_dir(form(root), form(root)))       # unsorted
    assert {entry.name: entry for entry in listed} == {
        "sub": DirEntry("sub", DIR), "a.txt": DirEntry("a.txt", FILE), "in": DirEntry("in", LINK),
        "out": DirEntry("out", LINK, outside=True)}                          # each as it is
    assert run(files.WinFsReader().resolve(form(root / "out"))).endswith("/away")  # followed when it is asked
    kinds = {name: run(files.WinFsReader().kind_of(form(root / name))) for name in ("sub", "a.txt", "in", "out", "none")}
    assert kinds == {"sub": DIR, "a.txt": FILE, "in": LINK, "out": LINK, "none": None}  # the name itself, each time


def marked(folder: Path) -> None:
    """Give `folder` a mark of the kind that one kept in the cloud has (a «reparse point»), of no program: its number
    says that it is not Microsoft's, is no link, and that such a folder may hold names
    (https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-point-tags, and «reparse-points», bit `D`)."""
    mark = bytes.fromhex("bc0a0010 0400 0000") + b"made up, no one's"[:16] + b"none"  # the number, a length, an owner
    handle = winapi.CreateFileW(str(folder), 0x40000000, winapi.SHARE_ALL, None, winapi.OPEN_EXISTING, 0x02200000, None)
    try:                                                                     # `FSCTL_SET_REPARSE_POINT`, of the folder
        assert ctypes.WinDLL("kernel32").DeviceIoControl(ctypes.c_void_p(handle), 0x000900A4, mark, len(mark), None, 0,
                                                         ctypes.byref(ctypes.c_uint32()), None)  # it has it now
    finally:
        winapi.CloseHandle(handle)                                           # given back


def test_a_folder_whose_mark_is_no_links_is_an_ordinary_one(tmp_path):
    # Catches: a folder of another file system, or one kept in the cloud where the system shows its mark, refused at
    # every step: the mark is of the same kind as a link's, and is not a link's.
    kept = tmp_path / "kept"                                                 # such a folder
    kept.mkdir(), marked(kept), (kept / "sub").mkdir(), (kept / "sub" / "a.txt").write_text("made up")  # used
    with pytest.raises(ValueError, match="not a symbolic link"):             # what Python says of it, which is
        os.readlink(kept)                                                    # what this check is about
    reader, there = files.WinFsReader(), form(kept)                          # under test; in the app's form
    assert run(reader.list_dir(there, there)) == [DirEntry("sub", DIR)]      # listed
    assert run(reader.list_folders(form(tmp_path))) == ["kept"]              # among the folders
    held = run(reader.folders_holding(form(tmp_path), "sub/A.txt", 9))       # looked in
    assert [name for name, _ in held] == ["kept"] and held[0][1].endswith("/kept/sub/a.txt")  # found there
    assert run(reader.resolve(held[0][1])) == held[0][1]                     # followed
    assert run(reader.read_text(held[0][1], 99)) == ("made up", False)       # read
    assert run(reader.away(held[0][1])) is False                             # and its text is here


def test_a_move_waits_for_a_program_that_lets_go_and_not_for_ever(tmp_path):
    # Catches: a setting lost because another program read the file at that instant, or a window that hangs.
    old, new = tmp_path / "old.json", tmp_path / "new.json"                  # the file, and what replaces it
    old.write_text("old", encoding="utf-8"), new.write_text("new", encoding="utf-8")  # both there
    held = old.open("rb")                                                    # another program, the ordinary way
    threading.Timer(0.15, held.close).start()                                # it lets go in a moment
    begun = time.monotonic()                                                 # from now
    _moved.moved(new, old)                                                   # waits, then moves
    assert old.read_text(encoding="utf-8") == "new"                          # whole
    print(f"a held file was replaced after {time.monotonic() - begun:.2f} s")  # said in the report
    new.write_text("newer", encoding="utf-8")                                # once more
    with old.open("rb"), pytest.raises(PermissionError):                     # one that never lets go
        begun = time.monotonic()                                             # from now
        _moved.moved(new, old)                                               # given up, with the system's words
    assert time.monotonic() - begun < 5 and new.exists()                     # soon, and nothing is lost
