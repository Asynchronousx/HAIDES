"""Which file a press opens outside the app, kind by system: the three hosts' own halves (`adapters.default_app`,
`macos.default_app`, `windows.desktop`) over one real folder, each system's opener a stand-in of this file that keeps what
it was asked. `usecases.outside.Outside` reads the real disk through the real reader. Nothing is ever opened here."""
import os                                                                    # the third host's opener, put in its place
import stat                                                                  # an execute bit
from pathlib import Path                                                     # what is opened

import pytest                                                                # a case a system

from ade.adapters import default_app                                         # the first host's half
from ade.adapters.fs_reader import FsReader                                  # the real reads
from ade.adapters.macos import default_app as mac                            # the second's
from ade.adapters.windows import desktop                                     # the third's
from ade.model.outside import ENDINGS, TEXTS                                 # the list
from ade.model.paths import OutsideRoot, is_inside, relative_to_root         # the real confinement
from ade.usecases import outside                                             # under test
from ade.usecases.outside import Kept, Outside                               # its answers
from tests.unit.model.test_outside import HEADS, RUNS                        # how each kind of file begins; what runs
from tests.usecases.tree_rig import make_row, run                            # a session
from tests.windows.standins import put                                       # that system's calls

SYSTEMS = ("linux", "macos", "windows")                                      # the three
LIKE = {"m4v": "mp4", "3gp": "mp4", "webm": "mkv", "ogv": "ogg", "oga": "ogg", "opus": "ogg", "mpeg": "mpg", "wma": "wmv",  # begin
        "aif": "aiff", "xlsx": "docx", "pptx": "docx", "ods": "odt", "odp": "odt", "pages": "zip", "numbers": "zip", "key": "zip",
        "epub": "odt", "ttc": "ttf", "gz": "tgz", "tif": "tiff", "heif": "heic", "avif": "heic"}  # as another one does
WOFF, ICO = b"wOFF\0", b"\0\0\1\0\1"                                         # the two of their own
KEPT_ON = {"macos": set("mp3 m4a aac wav aif aiff m4v epub zip tar gz tgz bz2 xz zst 7z rar".split())}  # there a library takes a
# sound or a book in and an archive is unpacked beside itself: a press shows why instead (`macos.default_app.OPENED`)


class Opener:
    """What each system was asked to open."""

    def __init__(self, monkeypatch, system: str):
        """The three openers in their places; only `system`'s is used."""
        self.asked: list[list[str]] = []                                     # each call's words
        self.system = system                                                 # which one
        ended = type("Ended", (), {"wait": lambda _self, timeout=None: 0})   # it opened
        start = lambda argv: (self.asked.append(argv), ended())[1]           # noqa: E731 nothing starts
        monkeypatch.setattr(default_app, "start", start)                     # `xdg-open`
        monkeypatch.setattr(mac, "start", start)                             # `open`
        monkeypatch.setattr(mac, "_read_finder_info", lambda path: None)     # no alias mark, on any host
        monkeypatch.setattr(os, "startfile", lambda path: self.asked.append(["startfile", str(path)]), raising=False)
        put(monkeypatch, AssocIsDangerous=lambda ending: False, CoInitializeEx=lambda one, how: 0, CoUninitialize=lambda: None)
        self.app = {"linux": default_app.DefaultApp, "macos": mac.MacDefaultApp, "windows": desktop.WinDefaultApp}[system]()

    def handed(self) -> list[str]:
        """The files handed to the system, as they were."""
        return [argv[-1] for argv in self.asked]                             # the last word is the path


@pytest.fixture(params=SYSTEMS)
def opener(request, monkeypatch) -> Opener:
    """One system's half over its stand-in."""
    return Opener(monkeypatch, request.param)                                # for the test


@pytest.fixture
def press(tmp_path, monkeypatch, opener):
    """`press(name, head, mode)`: a real file in a checkout, pressed; the answer."""
    root = tmp_path / "checkout"                                             # the session's
    root.mkdir()                                                             # empty

    async def place(_changes, _row, path):
        """The checkout's own confinement, over the real disk."""
        full = os.path.realpath(root / path)                                 # every link followed
        if not is_inside(str(root), full):                                   # as `Changes` refuses it
            raise OutsideRoot(path)                                          # never named
        return relative_to_root(str(root), full), full                       # inside
    monkeypatch.setattr(outside, "place", place)                             # git is not asked here
    acts = Outside(FsReader(), None)                                         # the real reads

    def pressed(name: str, head: bytes = b"", mode: int = 0o644, window: bool = False, ask: bool = False):
        path = root / name                                                   # where it lies
        if head:                                                             # a file is wanted
            path.write_bytes(head)                                           # as it begins
            path.chmod(mode)                                                 # it may run
        way = acts.ask if ask else acts.pressed                              # the pane's offer, or a press
        return run(way(opener.app, make_row(cwd=str(root)), name, window))   # one press
    pressed.root = root                                                      # for a link
    return pressed


def head_of(ending: str) -> bytes:
    """How a file with that ending begins."""
    return ({"woff": WOFF, "ico": ICO}.get(ending) or HEADS[LIKE.get(ending, ending)]) + b"\0" * 9  # none is a text


@pytest.mark.parametrize("ending", sorted(ENDINGS))
def test_each_kind_on_each_system(ending, opener, press):
    """The table: opened once, as one word, the file itself; or kept, with why. Would catch: a kind that nothing opens on
    one system, one handed over that its half refuses, a path read as an option."""
    made = press(f"made up.{ending}", head_of(ending))                       # one press
    if ending in KEPT_ON.get(opener.system, ()):                             # kept there
        assert isinstance(made, Kept) and "is not a type opened from here" in made.why  # and says why
        assert opener.asked == []                                            # nothing was asked
        return
    assert made == {"opened": "outside", "said": f"made up.{ending}: opened outside HAIDES"}  # said
    assert opener.handed() == [str(press.root / f"made up.{ending}")] and "-t" not in opener.asked[0]  # its own program


@pytest.mark.parametrize("ending", RUNS)
def test_what_runs_is_never_opened_by_a_press(ending, opener, press):
    """With an execute bit and without, as a program, a script and a harmless text. Would catch: a program started by one
    press on any system."""
    for i, (head, mode) in enumerate([(b"\x7fELF\2\0", 0o755), (b"#!/bin/sh\n", 0o755), (b"made up\n", 0o644), (HEADS["mp4"], 0o644)]):
        assert press(f"{i}.{ending}", head, mode) == Kept()                  # the pane, as ever
        with pytest.raises(ValueError, match="is not of a kind that is opened from here"):  # nor by the pane's offer
            press(f"{i}.{ending}", ask=True)
    assert opener.asked == []                                                # the system was never asked


NAMES = ["caffè 日本.mp4", "it's.mp4", 'say "hi".mp4', "-rf.mp4", "--version.mp4", "a\nb.mp4", "$(touch x).mp4", "a;b&c|d.mp4", "%TEMP%.mp4",
         "x" * 251 + ".mp4", "a.exe.mp4"]                                    # 255 bytes: the longest a disk here takes


@pytest.mark.parametrize("name", NAMES)
def test_an_odd_name_is_one_word_and_nothing_more(name, opener, press):
    """Handed on as it is, absolute, one argument. Would catch: a shell line, an option, a name cut at a space, a quote or a
    line's end. The third system refuses the names its disk could not hold."""
    made = press(name, HEADS["mp4"])                                         # one press
    if opener.system == "windows" and any(c in name for c in '"|\n'):        # no such name there
        assert isinstance(made, Kept) and opener.asked == []                 # refused
        return
    assert made["opened"] == "outside"                                       # opened
    assert opener.handed() == [str(press.root / name)] and len(opener.asked[0]) == 2  # the opener, the file


def test_a_name_too_long_for_any_disk_is_said(opener, press):
    """300 letters. Would catch: the system's raw words, or an error that leaves the press unanswered."""
    made = press("x" * 300 + ".mp4")                                         # never written: it cannot be
    assert isinstance(made, Kept) and made.why.endswith("(file name too long)") and opener.asked == []  # in words


@pytest.mark.parametrize("name, head, mode, word", [
    ("film.mp4", b"\x7fELF\2\1\1\0", 0o755, "what it holds"), ("film.mp4", b"MZ\x90\0", 0o644, "what it holds"),
    ("film.mp4", b"#!/bin/sh\n", 0o755, "what it holds"), ("a.pdf", b"[Desktop Entry]\nExec=x\n", 0o755, "what it holds"),
    ("a.zip", HEADS["zip"][:30] + b"META-INF/MANIFEST.MF", 0o644, "what it holds"),  # a Java program
    ("film.mp4", HEADS["mp4"] + b"\0", 0o755, "is a program")])              # it can run: the system's half says so
def test_a_program_under_a_harmless_name_is_not_opened(name, head, mode, word, opener, press):
    """Would catch: a file judged by its name alone, on a desktop that judges it by its bytes or by its execute bit."""
    made = press(name, head, mode)                                           # one press
    if opener.system == "windows" and word == "is a program":                # no bit of a file says so there
        assert made["opened"] == "outside"                                   # a film with a bit that means nothing
        return
    assert isinstance(made, Kept) and word in made.why and opener.asked == []  # kept, with why


def test_folders_links_and_pipes(opener, press, tmp_path):
    """A folder and a pipe of a film's name, a link that leads out, one to a program inside, one to a film inside. Would
    catch: an opener given a folder, a press that waits on a pipe for ever, a link that dodges the list or the checkout."""
    root = press.root                                                        # the checkout
    (root / "folder.mp4").mkdir(), os.mkfifo(root / "pipe.mp4")              # two that are no file
    (tmp_path / "secret.mp4").write_bytes(HEADS["mp4"])                      # outside
    (root / "tool.exe").write_bytes(HEADS["mp4"]), (root / "real.mp4").write_bytes(HEADS["mp4"])  # two inside
    (root / "out.mp4").symlink_to(tmp_path / "secret.mp4")                   # leads out
    (root / "run.mp4").symlink_to(root / "tool.exe")                         # to a program, by its own name
    (root / "gone.mp4").symlink_to(root / "nothing.mp4")                     # to nothing
    for name in ("folder.mp4", "pipe.mp4", "out.mp4", "run.mp4", "gone.mp4", "../secret.mp4"):  # each
        made = press(name)                                                   # one press
        assert isinstance(made, Kept) and made.why, name                     # said
        assert "secret" not in made.why or name.startswith(".."), made.why   # never where it leads
    assert "is not a regular file" in press("pipe.mp4").why                  # and what it is
    assert opener.asked == []                                                # nobody was asked
    (root / "film.mp4").symlink_to(root / "real.mp4")                        # and one that may
    assert press("film.mp4")["opened"] == "outside" and opener.handed() == [str(root / "real.mp4")]  # the file itself


def test_the_window_opens_it_where_only_it_can(opener, press):
    """Would catch: a path handed to the window on a system whose opener comes forward by itself; two programs for one press;
    a program's path handed over."""
    made = press("a.pdf", HEADS["pdf"], window=True)                         # the app's own window asks
    if opener.system == "windows":                                           # there it stays behind
        assert made == {"opened": "window", "said": "a.pdf: opened outside HAIDES", "path": str(press.root / "a.pdf")}
        assert opener.asked == []                                            # the window's
    else:                                                                    # opened here
        assert made["opened"] == "outside" and "path" not in made and len(opener.asked) == 1  # once


@pytest.mark.parametrize("ending", sorted(TEXTS))
def test_a_text_is_opened_by_the_panes_offer_alone(ending, opener, press):
    """Would catch: a press on a note that leaves the app; an offer that does nothing; a page handed to a text editor."""
    assert press(f"a.{ending}", b"made up\n") == Kept() and opener.asked == []  # the pane shows it
    assert press(f"a.{ending}", ask=True)["opened"] == "outside"             # asked for
    editor = opener.system == "macos" and ending not in ("html", "htm")      # there a text goes to the text editor
    assert len(opener.asked) == 1 and ("-t" in opener.asked[0]) is editor    # once
