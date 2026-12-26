"""`windows.files` on any host: the reader over this host's own disk, a link's text as that system writes it, and a move
that another program holds up. Its calls to the system are made up; what they answer is the system's."""
import asyncio                                                               # the reader is a coroutine
import errno                                                                 # how a refusal is numbered
import io                                                                    # a file whose read fails
import os                                                                    # links, and the descriptor of an opening

import pytest                                                                # one case per path

from ade.adapters.fs_reader import BinaryFile                                # what is not text
from ade.adapters.windows import files, winapi                               # under test
from ade.model.tree import DIR, FILE, LINK, DirEntry                         # what a listing holds
from tests.windows.standins import Locks, failure, put                       # calls made up

ELSEWHERE = ["//server/share/a.txt", "\\\\server\\share\\a.txt", "/\\server\\share", "//./pipe/x", "\\\\.\\C:\\a",
             "//?/UNC/server/share/a", "\\\\?\\UNC\\server\\share", "\\??\\UNC\\server\\share", "\\\\?\\Volume{0}\\a"]
HERE = ["C:/a/b", "c:\\a", "\\\\?\\C:\\a\\b", "\\??\\C:\\a", "a/b", "/tmp/a"]  # this computer's, however written


def run(call):
    """A coroutine's answer."""
    return asyncio.run(call)                                                 # one loop


@pytest.fixture
def reader(monkeypatch):
    """The reader, each opening made up over this host's disk and kept in `reader.opened`."""
    made = files.WinFsReader()                                               # under test
    made.opened = []                                                         # what the system was asked to open

    def create(path, access, share, security, how, flags, template):
        """`CreateFileW`: a file that is there; a folder is refused, as there."""
        made.opened.append((access, share, how))                             # kept
        if os.path.isdir(path):                                              # one is opened with a flag of its own
            raise failure(winapi.ERROR_ACCESS_DENIED)                        # the system's answer
        return os.open(path, os.O_RDONLY)                                    # a handle: this host's descriptor
    Locks(monkeypatch)                                                       # the module that makes a descriptor of it
    put(monkeypatch, CreateFileW=create)                                     # instead of the system's
    return made                                                              # to ask


@pytest.mark.parametrize("path", ELSEWHERE)
def test_a_path_of_another_computer_is_refused_before_the_disk_is_asked(reader, monkeypatch, path):
    # Catches: a text printed by a session that makes this machine sign in on a server of its choice when it is
    # clicked, listed or only looked up.
    calls = {"list_dir": (path, path), "list_folders": (path,), "folders_holding": (path, "a", 9),
             "read_text": (path, 9), "read_bytes": (path, 9), "resolve": (path,), "away": (path,),
             "kind_of": (path,), "resolve_shared": (path,)}                  # all that take one
    asked, said = [], {}                                                     # each look at the disk; each answer
    for call, given in calls.items():                                        # one by one
        with monkeypatch.context() as patch:                                 # put back before anything is reported
            for name in ("scandir", "stat", "lstat", "open", "readlink"):    # every way to the disk
                patch.setattr(os, name, lambda *_a, name=name, **_k: asked.append((call, name)) or 1 / 0)  # none
            for name in ("islink", "isjunction"):                            # two that ask it by themselves there
                patch.setattr(os.path, name, lambda *_a, name=name: asked.append((call, name)) or 1 / 0)  # nor these
            try:
                run(getattr(reader, call)(*given))                           # asked
            except OSError as error:                                         # an error its callers say in words
                said[call] = (error.errno, error.strerror)                   # kept
            except ZeroDivisionError:                                        # the disk was asked
                pass                                                         # seen below
    assert asked == [] and said == dict.fromkeys(calls, (errno.EACCES, files.ELSEWHERE))  # that sentence, each time


@pytest.mark.parametrize("path", HERE)
def test_a_path_of_this_computer_is_not_taken_for_another_ones(path):
    # Catches: a long path of this machine refused with those of others.
    assert files._here(path) == path                                         # as given


def test_a_path_longer_than_the_system_takes_is_given_with_its_mark():
    # Catches: a file deep in `node_modules` listed as if it were not there: the system takes 259 characters, unless
    # a path says that it may be longer.
    short, long = "C:/" + "a" * 252, "C:/x/../" + "b/" * 130 + "c"           # the longest one; one that is longer
    assert files._here(short) == short and files._here(short + "a").startswith("\\\\?\\")  # a listing adds four to it
    assert files._here("C:/a", 256) == "\\\\?\\C:\\a" and files._here("C:/a", 255) == "C:/a"  # what comes after counts
    assert files._here(long) == "\\\\?\\C:\\" + "b\\" * 130 + "c"            # marked, its slashes turned, `..` folded
    with pytest.raises(OSError, match=files.ELSEWHERE):                      # another computer's stays refused
        files._here("//server/share/" + "b/" * 130)


@pytest.mark.parametrize("name", ["NUL", "con.txt", "a.txt:stream", "a.txt.", "a ", "COM1"])
def test_a_name_the_system_keeps_is_never_opened(reader, tmp_path, name):
    # Catches: a device opened by a click (a read that never ends), or a hidden stream shown as a file.
    with pytest.raises(BinaryFile, match="not a regular file"):              # named, not drawn
        run(reader.read_text(str(tmp_path / name), 9))                       # whether it is there or not
    assert reader.opened == []                                               # and the system was not asked


def test_a_file_is_read_while_everybody_may_change_it(reader, tmp_path):
    # Catches: a file held shut while it is read: a session's next write to it, or git, would fail at that moment.
    (tmp_path / "a.txt").write_bytes("è una prova".encode())                 # text, the first letter two bytes
    assert run(reader.read_text(str(tmp_path / "a.txt"), 99)) == ("è una prova", False)  # whole
    assert run(reader.read_text(str(tmp_path / "a.txt"), 1)) == ("", True)   # cut inside a letter: it is left out
    assert set(reader.opened) == {(0x80000000, 7, 3)}                        # to read, shared for all, never a new one


def test_a_picture_is_read_as_its_bytes_and_by_the_same_rules(reader, tmp_path):
    # Catches: the bytes of a file read by the first host's own call, which that system does not have (a picture would
    # never be drawn), a NUL taken for «not text», or a device opened because it is asked for as a picture.
    (tmp_path / "a.png").write_bytes(b"\x89PNG\0\r\n")                       # no text
    assert run(reader.read_bytes(str(tmp_path / "a.png"), 99)) == (b"\x89PNG\0\r\n", False)  # as they are
    assert run(reader.read_bytes(str(tmp_path / "a.png"), 4)) == (b"\x89PNG", True)  # cut at the bound
    assert set(reader.opened) == {(0x80000000, 7, 3)}                        # to read, shared for all
    with pytest.raises(BinaryFile):                                          # named, never opened
        run(reader.read_bytes(str(tmp_path / "aux.png"), 9))                 # a device
    with pytest.raises(IsADirectoryError):                                   # as the first host's
        run(reader.read_bytes(str(tmp_path), 9))                             # a folder


def test_what_is_no_text_is_refused_as_on_the_first_host(reader, tmp_path):
    # Catches: a folder read as «access denied», or an error a caller does not know.
    (tmp_path / "binary").write_bytes(b"a\0b")                               # not text
    with pytest.raises(BinaryFile):                                          # named, not drawn
        run(reader.read_text(str(tmp_path / "binary"), 9))                   # read, then refused
    with pytest.raises(IsADirectoryError):                                   # as the first host's
        run(reader.read_text(str(tmp_path), 9))                              # a folder
    assert run(reader.program_of(os.getpid())) is None                       # and no program's version is made up


def test_a_descriptor_that_cannot_be_made_gives_the_handle_back(monkeypatch):
    # Catches: a handle kept for ever when the wrap fails.
    closed = []                                                              # given back
    put(monkeypatch, CreateFileW=lambda *_: 77, CloseHandle=closed.append)   # opened
    Locks(monkeypatch)                                                       # the module, then its failure
    monkeypatch.setattr("msvcrt.open_osfhandle", lambda *_: (_ for _ in ()).throw(OSError(errno.EMFILE, "too many")))
    with pytest.raises(OSError, match="too many"):                           # said
        files._opened("a")                                                   # no descriptor is left
    assert closed == [77]                                                    # nor a handle


def test_a_listing_names_links_and_says_which_lead_outside(reader, tmp_path, monkeypatch):
    # Catches: a link followed out of the checkout, one inside it called outside because its case or its slash differ,
    # or a folder that is there taken for a file.
    root = tmp_path / "Repo"                                                 # the checkout
    (root / "sub").mkdir(parents=True), (root / "a.txt").write_text("x")     # a folder, a file
    (root / "in").symlink_to(root / "sub"), (root / "out").symlink_to(tmp_path)  # one inside, one out
    (root / "net").symlink_to("//server/share/x"), (root / "two").symlink_to("net")  # another computer; a link to it
    followed, plain = [], os.path.realpath                                   # each path the system followed
    monkeypatch.setattr(os.path, "realpath", lambda path, **how: followed.append(path) or plain(path, **how))  # kept
    found = {entry.name: entry for entry in run(reader.list_dir(str(root), str(root)))}  # unsorted
    assert sorted(followed) == [str(root), str(root / "in"), str(root / "out")]  # none that leads elsewhere
    assert found == {"sub": DirEntry("sub", DIR), "a.txt": DirEntry("a.txt", FILE), "in": DirEntry("in", LINK),
                     "out": DirEntry("out", LINK, outside=True), "net": DirEntry("net", LINK, outside=True),
                     "two": DirEntry("two", LINK, outside=True)}             # each as it is


def test_no_link_to_another_computer_is_followed_however_it_is_reached(reader, tmp_path, monkeypatch):
    # Catches: a checkout with a link that makes this machine sign in elsewhere: at once, through a second link, or as a
    # folder in the middle of a path.
    (tmp_path / "net").symlink_to("//server/share"), (tmp_path / "two").symlink_to("net")  # one, and one to it
    (tmp_path / "sub").mkdir(), (tmp_path / "sub" / "up").symlink_to("../two")  # from a folder below
    (tmp_path / "ring").symlink_to("ring")                                   # a link to itself
    monkeypatch.setattr(os.path, "realpath", lambda *_a, **_k: pytest.fail("the system followed it"))  # never asked
    for path in ("net", "two", "net/deep/er", "two/a", "sub/up/a", "ring"):  # each way there
        with pytest.raises(OSError) as said:                                 # refused
            run(reader.resolve(str(tmp_path / path)))                        # looked at as text
        assert said.value.strerror == files.ELSEWHERE, path                  # that sentence


def test_no_search_among_folders_follows_a_link_to_another_computer(reader, tmp_path, monkeypatch):
    # Catches: a checkout with such a link that makes this machine sign in elsewhere when the new session's panel lists
    # the folder, or when a path printed by a session is looked for one folder down.
    away = "/" + str(tmp_path / "sub")                                       # two slashes: another computer's there,
    (tmp_path / "net").symlink_to(away), (tmp_path / "ring").symlink_to("ring")  # a folder of this one's if followed
    (tmp_path / "sub").mkdir(), (tmp_path / "near").symlink_to("sub"), (tmp_path / "a.txt").touch()  # here
    (tmp_path / "sub" / "x").touch(), (tmp_path / ".git").mkdir(), (tmp_path / ".git" / "x").touch()  # what they hold
    (tmp_path / "deep").mkdir(), (tmp_path / "deep" / "x").symlink_to(f"{away}/x")  # away, one folder down
    asked, plain = [], os.path.realpath                                      # each path the system followed
    monkeypatch.setattr(os.path, "realpath", lambda path, **how: asked.append(path) or plain(path, **how))  # kept
    assert sorted(run(reader.list_folders(str(tmp_path)))) == [".git", "deep", "near", "sub"]  # none that leads away
    held = run(reader.folders_holding(str(tmp_path), "x", 9))                # in name order, no dot name
    assert held == [("near", str(tmp_path / "sub" / "x")), ("sub", str(tmp_path / "sub" / "x"))]  # where each leads
    assert asked == [str(tmp_path / "near" / "x"), str(tmp_path / "sub" / "x")]  # and nothing out there was asked
    assert run(reader.folders_holding(str(tmp_path), "x", 2)) is None        # past the cap: three to look in


def test_a_folder_whose_mark_is_no_links_is_followed_and_looked_in_as_any_other(reader, tmp_path, monkeypatch):
    # Catches: every path below such a folder refused with an error nobody expects (Python says `ValueError` of a mark
    # that is no link's: one of another file system, or of a folder kept in the cloud where the system shows it), or a
    # link below one that is not looked at.
    docs = tmp_path / "Cloud" / "Docs"                                       # two such folders, one in the other
    docs.mkdir(parents=True), (docs / "a.txt").touch()                       # a file in them
    (docs / "out").symlink_to("//server/share"), (docs / "near").symlink_to("a.txt")  # a link away; one that stays
    plain = os.readlink                                                      # this host's

    def readlink(path, **how):
        """As CPython on that system: a mark of another kind is no `OSError`."""
        if str(path) in (str(docs), str(docs.parent)):                       # such a mark
            raise ValueError("not a symbolic link")                          # its own words
        return plain(path, **how)                                            # a link, or none
    monkeypatch.setattr(os, "readlink", readlink)                            # instead of it
    assert run(reader.resolve(str(docs / "a.txt"))) == (docs / "a.txt").as_posix()  # an ordinary file
    assert run(reader.resolve(str(docs / "near"))) == (docs / "a.txt").as_posix()  # a link in it is followed
    assert run(reader.folders_holding(str(docs.parent), "a.txt", 9)) == [("Docs", str(docs / "a.txt"))]  # found in it
    with pytest.raises(OSError, match=files.ELSEWHERE):                      # and one that leads away is not
        run(reader.resolve(str(docs / "out" / "x")))                         # below both


@pytest.mark.parametrize("marks, away", [
    (0x401620, True), (0x420, False), (0x410, False), (0x20, False),         # there by name; fetched; a folder; own
    (0x1020, True), (0x80420, False)])                                       # an older program's; kept here on purpose
def test_a_file_whose_text_is_not_on_the_disk_is_told_by_its_marks(reader, monkeypatch, marks, away):
    # Catches: a file that would be fetched taken for one that is here, or every file of such a folder taken for away
    # (its lines would never be counted). The first four were read on a real system (`lab_cloud.py`).
    monkeypatch.setattr(files, "_marks", lambda path: marks)                 # as the system says them
    assert run(reader.away("C:/a/b.txt")) is away                            # and nothing else is asked


def test_a_file_that_cannot_be_fetched_says_so_in_words(reader, tmp_path, monkeypatch):
    # Catches: «invalid argument» for a person who opens a file of their cloud folder without a network, or those words
    # for a file that is here and cannot be read for another reason.
    class Broken(io.BufferedReader):
        """An open file that can be looked at and closed, and whose text does not come."""

        def read(self, *_):
            """As that system's descriptors say every error they do not know."""
            raise OSError(errno.EINVAL, "Invalid argument")                  # its number and words
    (tmp_path / "later.txt").write_text("made up")                           # a file
    monkeypatch.setattr(os, "fdopen", lambda fd, mode: Broken(io.FileIO(fd, mode)))  # each opening
    for marks, words in ((0x401620, files.ONLINE), (0x20, "Invalid argument")):  # away; here
        monkeypatch.setattr(files, "_marks", lambda path, marks=marks: marks)  # as the system says
        with pytest.raises(OSError) as said:                                 # an error either way
            run(reader.read_text(str(tmp_path / "later.txt"), 9))            # read
        assert said.value.strerror == words                                  # its own words


def test_a_file_that_is_gone_is_not_away(reader, tmp_path):
    # Catches: an error where only its reader has something to say of it.
    assert run(reader.away(str(tmp_path / "none.txt"))) is False             # nothing to fetch


def test_a_path_is_resolved_as_the_disk_has_it_in_the_apps_form(reader, tmp_path, monkeypatch):
    # Catches: `\\` or a small drive letter in an answer: the page would take one file for two.
    (tmp_path / "sub").mkdir(), (tmp_path / "in").symlink_to("sub")          # a link that stays here
    assert run(reader.resolve(str(tmp_path / "in"))) == (tmp_path / "sub").as_posix()  # followed
    with pytest.raises(FileNotFoundError):                                   # as the first host's
        run(reader.resolve(str(tmp_path / "none")))                          # nothing there
    assert files._turned("c:\\Users\\è\\a.txt") == "C:/Users/è/a.txt"        # as that system answers
    (tmp_path / "sub" / "x").touch()                                         # one folder holds it
    monkeypatch.setattr(files, "_turned", lambda path: "turned " + path)     # seen in the answer
    assert ("sub", f"turned {tmp_path / 'sub' / 'x'}") in run(reader.folders_holding(str(tmp_path), "x", 9))  # here too


@pytest.mark.parametrize("real, said", [
    ("\\\\server\\share\\app\\a.txt", "Z:\\a.txt"), ("\\\\SERVER\\Share\\app", "Z:"),  # under the drive's own folder
    ("\\\\server\\share\\apples", "\\\\server\\share\\apples"), ("C:\\a", "C:\\a")])  # beside it; of this computer
def test_a_drive_that_is_another_computers_folder_keeps_its_letter(monkeypatch, real, said):
    # Catches: every file of a checkout on such a drive refused, once the system has said the drive's own place.
    monkeypatch.setattr(os.path, "realpath", lambda path, **_: "\\\\server\\share\\app\\")  # what `Z:\` is
    monkeypatch.setattr(os, "sep", "\\")                                     # as it is there
    assert files._lettered(real, "Z:") == said                               # the person's own drive
