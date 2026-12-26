"""What a host with no half of the desktop's parts refuses by name, as each caller says it: an address, a file shown in
its folder, a file opened with its program, the list of the fonts, a start with the desktop. A refusal is one sentence,
in the words and in the place where the first host's failure of the same part is read: no caller has a case of its own
for it, and nothing of the app stops. The second host's cells are emptied for it (its halves have their own checks,
`tests/macos/`). No program is started here, whatever a half does: every way to start one fails the test."""
import asyncio                                                               # the use cases are coroutines; a start
import dataclasses                                                           # a row of the table, its cell emptied
import io                                                                    # what a start prints
import subprocess                                                            # the other way to start a program

import pytest                                                                # expected refusals

from ade import __main__ as entry                                            # `haides --autostart`
from ade import launcher                                                     # the window at the start
from ade.adapters import host, hosted                                        # the host, forced; the table
from ade.adapters.autostart import ON, AutostartRefused                      # the entry's words
from ade.adapters.browser import BrowserError                                # what ends a start without a window
from ade.adapters.font_lister import FontListError                           # what the page reads
from ade.adapters.shell_window import ShellWindow                            # the packaged app's window
from ade.usecases.file_acts import FileActs                                  # a row of Files: shown, opened
from ade.usecases.links import Links                                         # a click on the terminal
from tests.desktop_rig import own_folders                                    # the test's own folders
from tests.fakes.app import fake_adapters                                    # a whole backend over fakes
from tests.fakes.autostart import FakeAutostart                              # an entry in memory
from tests.fakes.parent_link import FakeParentLink                           # the window's process, played
from tests.usecases.settings_rig import Settled                              # the settings over fakes
from tests.usecases.test_links import Listed                                 # the rows of the last poll
from tests.usecases.tree_rig import TreeRig, make_row, run                   # a checkout in memory

NOT_HERE = "not available on this system: "                                  # how every refusal begins
ADDRESS = "https://example.com/made-up"                                      # never opened
DESKTOP = ("autostart", "browser", "address_opener", "file_manager", "default_app", "fonts")  # the rows emptied


@pytest.fixture(autouse=True)
def no_half(monkeypatch):
    """The second host as one that has no half for the desktop's parts: each cell of the table emptied."""
    for name in DESKTOP:                                                     # each row
        monkeypatch.setitem(hosted.PORTS, name, dataclasses.replace(hosted.PORTS[name], second=None))  # as before one


@pytest.fixture(autouse=True)
def no_program(monkeypatch):
    """Both ways a program is started, made to fail the test: a half that started one would open windows on the machine
    that runs the suite."""
    def fail(*argv, **_kwargs):
        """The start itself."""
        raise AssertionError(f"a program was started: {argv}")               # named
    monkeypatch.setattr(subprocess, "Popen", fail)                           # `adapters/spawn`, `subprocess.run`
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fail)             # `adapters/_process`


def clicked(tmp_path):
    """A checkout on the disk and in memory with one file, its session selected, and what a click and a row of Files are
    given on the second host: the links, the file's acts."""
    rig, row = TreeRig(root=str(tmp_path)), make_row(cwd=str(tmp_path))      # the checkout; the session
    (tmp_path / "a.md").write_text("a\n", encoding="utf-8")                  # there: the real `lstat` finds it
    rig.fs.add_file("a.md", "a\n")                                           # and in memory
    rig.select(row)                                                          # its session selected
    files, listed = hosted.file_manager(str(tmp_path), host.MACOS), Listed(row)  # the second host's; the rows
    links = Links(rig.hub, listed, rig.changes, hosted.browser(host.MACOS), files)  # as `register` builds it
    return links, FileActs(rig.hub, listed, rig.changes, files, hosted.default_app(host.MACOS))  # and this one


def test_a_click_on_an_address_says_that_nothing_opened_it(tmp_path):
    # Catches: a click that does nothing and says nothing, or one that ends in an error of Python's.
    links, _ = clicked(tmp_path)                                             # as on that host
    assert run(links.open_clicked(ADDRESS)) == {"opened": None, "target": ADDRESS, "problem": {
        "kind": "browser", "message": f"{NOT_HERE}opening an address", "raw": None}}  # beside the terminal


def test_a_file_is_not_shown_in_its_folder_and_its_row_says_so(tmp_path):
    # Catches: the first host's desktop call made there, or a file on the disk said to be missing.
    links, acts = clicked(tmp_path)                                          # as on that host
    why = f"{NOT_HERE}showing a file in its folder"                          # the one sentence
    said = run(links.reveal_clicked("a.md"))                                 # from the terminal
    assert (said["shown"], said["problem"]["kind"], said["problem"]["message"]) == (None, "file-manager", why)
    said = run(acts.reveal("a.md"))                                          # from Files
    assert (said["shown"], said["problem"]["message"]) == (None, f"not shown: a.md: {why}")


def test_a_file_is_not_opened_with_its_program_and_its_row_says_so(tmp_path):
    # Catches: the first host's opener looked for there, whose absence would be said in its own name.
    _, acts = clicked(tmp_path)                                              # as on that host
    said = run(acts.open_default("a.md"))                                    # from Files
    assert (said["opened"], said["problem"]["kind"], said["problem"]["message"]) == (
        None, "default-app", f"not opened: a.md: {NOT_HERE}opening a file with its program")


def test_the_list_of_the_fonts_fails_as_a_list_that_cannot_be_read(monkeypatch):
    # Catches: an empty list («no font is installed»), or an error the page has no words for: Settings then keeps the
    # font by its name, typed.
    rig = Settled()                                                          # the settings over fakes
    monkeypatch.setattr(rig.service, "_fonts", hosted.fonts(host.MACOS))     # but the second host's list
    with pytest.raises(FontListError, match=f"^{NOT_HERE}the list of the installed fonts$"):  # its own error
        run(rig.service.fonts())


def test_a_start_with_a_window_of_its_own_says_why_there_is_none(tmp_path):
    # Catches: a start from source that ends with nothing said, or that tells its one-time address.
    adapters = fake_adapters(tmp_path)                                       # nothing real
    adapters.browser = hosted.browser(host.MACOS)                            # but this
    backend, out = launcher.build(adapters), io.StringIO()                   # the real wiring; what is printed
    with pytest.raises(BrowserError):                                        # the start ends, as with no browser
        launcher.open_window_and_say(backend, out=out)
    assert f"its window could not be opened: {NOT_HERE}opening an address" in out.getvalue(), out.getvalue()
    assert backend.access.secret not in out.getvalue()                       # said without it


def test_the_packaged_apps_own_window_still_opens_there():
    # Catches: the refusal of an outside address taking the app's own window with it: the packaged app would never show.
    parent = FakeParentLink()                                                # the process that has the window
    window = ShellWindow(parent, lambda: 41234, hosted.address_opener(host.MACOS))  # as the shell's mode builds it
    window.open_window("http://127.0.0.1:41234/made-up-code")                # the app's own address
    assert parent.lines == ["ADDRESS http://127.0.0.1:41234/made-up-code"]   # the window's process loads it
    with pytest.raises(BrowserError, match=f"^{NOT_HERE}opening an address$"):  # another one
        window.open_window(ADDRESS)


@pytest.mark.parametrize("word", ["on", "off", "status"])
def test_a_start_with_the_desktop_is_refused_in_one_line_and_writes_nothing(word, tmp_path, monkeypatch, capsys):
    # Catches: the first host's entry written there, where nothing reads it («haides starts with the desktop» said of a
    # start that never comes), or a refusal that ends with code 0.
    own_folders(monkeypatch, tmp_path)                                       # never the person's
    before = sorted(tmp_path.rglob("*"))                                     # the test's own folders
    monkeypatch.setattr(host, "host", lambda: host.MACOS)                    # this process, on the second host
    assert entry.main(["--autostart", word]) == 1                            # refused
    said = capsys.readouterr()                                               # what the person sees
    assert (said.out, said.err) == ("", f"haides: {NOT_HERE}starting with the desktop\n")  # one line
    assert sorted(tmp_path.rglob("*")) == before                             # nothing made


def test_the_entry_point_prints_what_any_half_says_and_exits_by_it(monkeypatch, capsys):
    # Catches: words of the entry point's own for one host's entry, or the exit code of a refusal lost: every half is
    # given to it by the table and says for itself how it went.
    half = FakeAutostart()                                                   # an entry in memory
    monkeypatch.setattr(hosted, "autostart", lambda env: half)               # as the table gives one
    assert [entry.main(["--autostart", word]) for word in ("status", "on", "status", "off")] == [0] * 4  # done
    assert half.state != ON and capsys.readouterr().out.splitlines() == [    # one line each
        "made-up entry: off", "made-up entry: written", "made-up entry: on", "made-up entry: removed"]
    half.error = AutostartRefused("made-up reason")                          # refused from now on
    assert entry.main(["--autostart", "on"]) == 1 and half.state != ON       # nothing changed
    assert capsys.readouterr().err == "haides: made-up reason\n"             # its words
