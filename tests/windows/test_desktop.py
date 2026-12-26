"""`windows.desktop` on any host: an address, a path in its folder, a file with its program, the fonts. The system's
calls are made up; each says what it was asked."""
import asyncio                                                               # the fonts are asked for on a loop
import os                                                                    # the opener, put in its place
from pathlib import Path                                                     # what is shown or opened

import pytest                                                                # one case per ending

from ade.adapters.browser import BrowserError                                # the ports' own errors
from ade.adapters.default_app import FOLDER, PROGRAM, SPECIAL, DefaultAppError
from ade.adapters.file_manager import FileManager, FileManagerError
from ade.adapters.font_lister import FontListError
from ade.adapters.windows import desktop, winapi                             # under test
from ade.adapters.windows.files import ELSEWHERE                             # what is said of another computer
from tests.windows.standins import failure, put                              # the system's own error; its calls


class Desktop:
    """A made-up desktop: what it was asked, in order, and what it answers."""

    def __init__(self):
        """It opens everything, and calls no ending dangerous."""
        self.asked, self.opens, self.parsed, self.ready = [], True, 0, 0     # its answers; how a thread was before
        self.dangerous, self.fonts, self.screen = (), [], True               # endings; (family, pitch); a place to draw
        self.selected = 0                                                    # «S_OK»: it was selected

    def startfile(self, what, *more) -> None:
        """`os.startfile`: one thing, and no line of words."""
        assert more == (), "an opener that is given more than the file"      # nothing a name could add
        self.asked.append(("open", str(what)))                               # kept
        if not self.opens:                                                   # no program is set for it
            raise failure(1155)                                              # the system's number for that

    def parse(self, path, _one, place, _two, _three) -> int:
        """`SHParseDisplayName`: negative when nothing is there."""
        self.asked.append(("find", path))                                    # kept
        if self.parsed >= 0:                                                 # it is there
            place._obj.value = 77                                            # its own name, somewhere
        return self.parsed                                                   # an HRESULT

    def select(self, place, *rest) -> int:
        """`SHOpenFolderAndSelectItems`: negative when no window came."""
        self.asked.append(("select", place.value, *rest))                    # kept
        return self.selected                                                 # an HRESULT

    def canvas(self, like) -> int:
        """`CreateCompatibleDC`: a place to draw, or the system's error."""
        if not self.screen:                                                  # there is none
            raise failure(8)                                                 # «not enough memory»
        return 5                                                             # its number

    def enumerate(self, place, asked, call, given, flags) -> int:
        """`EnumFontFamiliesExW`: the callback once for each font."""
        assert (asked._obj.charset, asked._obj.face[0], given, flags) == (1, 0, 0, 0)  # every family there is
        for name, pitch in self.fonts:                                       # in the system's order
            font = winapi.LogFont(pitch=pitch)                               # as it hands it on
            font.face[:len(name)] = [ord(one) for one in name]               # its family
            assert call(font, None, 4, 0) == 1, "it stopped before the end"  # 0 would end the list
        return 1                                                             # the last answer


@pytest.fixture
def machine(monkeypatch):
    """The made-up desktop, in the place of the real one."""
    made = Desktop()                                                         # to look at
    note = lambda name: lambda *what: made.asked.append((name, *what))       # noqa: E731 a call that says no more
    monkeypatch.setattr(os, "startfile", made.startfile, raising=False)      # only that system's Python has it
    put(monkeypatch, SHParseDisplayName=made.parse, EnumFontFamiliesExW=made.enumerate, CoTaskMemFree=note("free"),
        SHOpenFolderAndSelectItems=made.select, AssocIsDangerous=lambda ending: ending in made.dangerous,
        CoInitializeEx=lambda one, how: made.ready, CoUninitialize=note("back"), CreateCompatibleDC=made.canvas,
        DeleteDC=note("no more drawing"))
    return made


def test_an_address_opens_in_the_browser_and_nothing_else_does(machine):
    # Catches: a file or a program opened as if it were an address (a session prints both), or a failure not said.
    desktop.open_default("https://example.com/a?b=c")                        # an address
    assert machine.asked == [("open", "https://example.com/a?b=c"), ("back",)]  # whole; the thread as it was
    for bad in ("file:///C:/x.exe", "C:\\Windows\\notepad.exe", "ms-settings:", "http://", "https://x/\n"):  # each one
        with pytest.raises(BrowserError, match="not an http or https address"):  # refused by its text
            desktop.open_default(bad)
    assert len(machine.asked) == 2                                           # nothing more was opened
    machine.opens = False                                                    # no browser is set
    with pytest.raises(BrowserError, match="no browser could be started: the system's error 1155"):
        desktop.open_default("http://example.com")


def test_a_path_is_selected_in_its_folder_else_its_folder_opens(machine, tmp_path):
    # Catches: a file OPENED by «show in its folder», a folder opened with nothing said about the item, the name the
    # system gave never given back, or a thread left in another state than it was found.
    files, path = desktop.WinFileManager(str(tmp_path)), tmp_path / "a file.txt"  # not there: nobody looks here
    assert files.reveal(path) == "item"                                      # selected
    assert machine.asked == [("find", str(path)), ("select", 77, 0, None, 0), ("free", machine.asked[2][1]), ("back",)]
    machine.asked.clear()                                                    # from here
    machine.selected = -2147467259                                           # `E_FAIL`: no window came
    assert files.reveal(path) == "folder"                                    # its folder, then
    folder = os.path.join(tmp_path, "")                                      # with its last slash
    assert ("open", folder) in machine.asked and ("open", str(path)) not in machine.asked  # never the file
    machine.parsed, machine.ready = -2147024894, -2147417850                 # nothing is there; ready in another way
    machine.asked.clear()                                                    # from here
    assert files.reveal(path) == "folder"                                    # its folder all the same
    assert machine.asked == [("find", str(path)), ("open", folder)]          # nothing to free, nothing to give back
    machine.opens = False                                                    # not even that
    with pytest.raises(FileManagerError, match="no file manager could be started"):  # said
        files.reveal(path)
    for asked in (files.reveal, files.for_window):                           # who shows it changes nothing
        with pytest.raises(ValueError, match="not an absolute path"):        # as on the first host
            asked(Path("a/b"))


def test_the_window_in_front_is_handed_the_path_and_nothing_is_shown_here(machine, tmp_path):
    # Catches: a file manager that opens behind the app, since this process has no window to bring it forward from.
    files, path = desktop.WinFileManager(str(tmp_path)), tmp_path / "a file.txt"
    assert files.for_window(path) == str(path) and machine.asked == []       # the app's own window shows it
    assert FileManager(str(tmp_path)).for_window(path) is None               # the first host's desktop needs none


def test_a_path_on_another_computer_is_never_asked_for(machine, tmp_path, monkeypatch):
    # Catches: a click on a path that a session printed, which would sign in to a stranger's computer with the person's
    # own name and password's mark.
    monkeypatch.setattr(os, "lstat", lambda path: pytest.fail(f"looked at {path}"))  # not even a look
    files, there = desktop.WinFileManager(str(tmp_path)), Path("//server/share/x.txt")  # as it is printed
    if not str(there).startswith(("//", "\\\\")):                            # this host folds the two slashes
        pytest.fail("not a path on another computer")                        # it does not: they are kept
    assert files.exists(there) is False                                      # «not there»
    for asked in (files.reveal, files.for_window):                           # nor is the window sent there
        with pytest.raises(FileManagerError, match=ELSEWHERE):               # by name
            asked(there)
    with pytest.raises(DefaultAppError, match=ELSEWHERE):                    # the same
        desktop.WinDefaultApp().open(there)
    assert machine.asked == []                                               # nobody was asked


@pytest.mark.parametrize("name, runs", [
    ("notes.txt", None), ("a.PNG", None), ("setup.EXE", PROGRAM), ("x.py", PROGRAM), ("x.Js", PROGRAM),
    ("x.lnk", PROGRAM), ("x.url", PROGRAM), ("x.Made", PROGRAM), ("x.odd", PROGRAM), ("two.txt.bat", PROGRAM),
    ("README", desktop.BARE), (".bat", desktop.BARE)])
def test_a_file_that_would_be_run_is_refused_by_its_ending(machine, tmp_path, monkeypatch, name, runs):
    # Catches: a script, a shortcut or an installer in a checkout that runs on one click: there no bit of a file says
    # that it is a program; or `README` handed to a system that then runs the `README.bat` beside it.
    monkeypatch.setenv("PATHEXT", ".COM;.EXE;.MADE;")                        # one a language added; a last `;`
    machine.dangerous = (".odd",)                                            # only the system knows this one
    path = tmp_path / name                                                   # in a checkout
    path.write_text("made up")                                               # a plain file, whatever its name says
    if runs:                                                                 # opening it would run it
        with pytest.raises(DefaultAppError, match=runs):                     # and says why
            desktop.WinDefaultApp().open(path)
        assert machine.asked == []                                           # nothing was opened
    else:                                                                    # shown by its program
        desktop.WinDefaultApp().open(path)                                   # opened
        assert machine.asked == [("open", str(path)), ("back",)]             # as it is, once


def test_what_is_no_file_is_refused_and_a_failure_is_said(machine, tmp_path):
    # Catches: a folder, a stream or a name whose real one is another («x.exe.» runs `x.exe`) handed to the opener; or a
    # file with no program for it that says nothing.
    app = desktop.WinDefaultApp()                                            # under test
    (tmp_path / "x.exe.").write_text("made up"), (tmp_path / "a.txt").write_text("made up")  # one with a tail
    gone = "No such file|cannot find the file"                               # each system's own words
    for path, words in ((tmp_path, FOLDER), (tmp_path / "x.exe.", SPECIAL), (tmp_path / "gone", gone)):
        with pytest.raises(DefaultAppError, match=words):                    # each its own
            app.open(path)
    assert machine.asked == []                                               # nothing was opened
    machine.opens = False                                                    # no program is set for it
    with pytest.raises(DefaultAppError, match="no program opened it: the system's error 1155"):  # the system's words
        app.open(tmp_path / "a.txt")


def test_the_fonts_of_one_width_are_listed_once_and_sorted(machine):
    # Catches: a proportional font offered for the terminal, a family once per character set, or one turned on its side.
    one, other = 0x31, 0x22                                                  # one width, and a family; the usual
    machine.fonts = [("Consolas", one), ("Arial", other), ("cascadia mono", one), ("Consolas", one), ("@NSimSun", one)]
    families = asyncio.run(desktop.WinFontLister().monospace_families())     # asked as the settings ask
    assert families == ["cascadia mono", "Consolas"]                         # as a person reads a list
    assert machine.asked == [("no more drawing", 5)]                         # its place was given back
    machine.screen = False                                                   # no place to draw
    with pytest.raises(FontListError, match="the system gave no list of its fonts: the system's error 8"):  # said
        asyncio.run(desktop.WinFontLister().monospace_families())
