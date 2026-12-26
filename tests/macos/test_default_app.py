"""Contract of the second host's default program (`adapters/macos/default_app`): the system's `open` is a stand-in
written in a folder of the test's own and named in its full path's place, so no window or program can open; each call is
recorded. All of it runs on either POSIX host: only the stand-in is started."""
import errno                                                                 # a failure other than «no attribute»
import os                                                                    # the execute bit
import subprocess                                                            # the real `xattr`, on macOS; a slow answer
import sys                                                                   # which host this is
import threading                                                             # the reapers
from pathlib import Path                                                     # what is opened

import pytest                                                                # fixtures, the typed errors

from ade.adapters import spawn                                               # the reapers' name
from ade.adapters.default_app import FOLDER, PROGRAM, DefaultAppError        # the first host's words, kept
from ade.adapters.macos import default_app                                   # under test
from tests.contract.standins import calls, standin, wait_until               # stand-in programs


def no_reaper_left() -> bool:
    """True when every reaper thread has ended: each process started apart was waited for."""
    return not any(t.name == spawn.REAPER_NAME and t.is_alive() for t in threading.enumerate())


@pytest.fixture
def opener(tmp_path, monkeypatch):
    """`open`'s stand-in, named in the module's place; `make(rules=…, **default)` writes it, its record returned."""
    folder, record = tmp_path / "bin", tmp_path / "open.jsonl"               # the stand-in and its record
    folder.mkdir()                                                           # nothing else in it
    monkeypatch.setattr(default_app, "OPEN", str(folder / "open"))           # the system's opener; restored after
    monkeypatch.setattr(default_app, "_read_finder_info", lambda path: None)  # no FinderInfo by default, on any host

    def make(**spec):
        standin(folder, "open", record=record, **spec)                       # written as the test says
        return record                                                        # its calls
    return make


def argvs(record: Path) -> list[list[str]]:
    """The arguments of every call recorded, in order."""
    return [c["argv"] for c in calls(record)]                                # as received


def test_a_document_opens_in_its_program(opener, tmp_path):
    # Catches: a document handed to the text editor, or its suffix in capitals not recognised.
    record = opener()                                                        # opens everything
    image = tmp_path / "Shot.PNG"                                            # media, binary
    image.write_bytes(b"\x89PNG\0\0")                                       # a NUL among its bytes
    default_app.MacDefaultApp().open(image)                                  # its program
    assert wait_until(lambda: argvs(record) == [[str(image)]]) and wait_until(no_reaper_left)


@pytest.mark.parametrize("name, mode", [("tool.py", 0o644), ("run.sh", 0o755), ("a.term", 0o644),
                                        ("a.terminal", 0o644), ("hook", 0o755), ("notes.md", 0o644)])
def test_text_opens_in_the_text_editor(name, mode, opener, tmp_path):
    # Catches: text handed to the program its suffix names (Python Launcher, a terminal), which would run it.
    record = opener()                                                        # opens everything
    path = tmp_path / name                                                   # text of any name
    path.write_text("#!/bin/sh\necho made-up\n")                            # a script's lines
    os.chmod(path, mode)                                                     # with or without an execute bit
    default_app.MacDefaultApp().open(path)                                   # the text editor
    assert wait_until(lambda: argvs(record) == [["-t", str(path)]]) and wait_until(no_reaper_left)


@pytest.mark.parametrize("name", ["a.zip", "a.dmg", "a.iso", "a.cer", "a.TERMINAL"])
def test_a_binary_of_another_type_is_refused(name, opener, tmp_path):
    # Catches: an archive, image, certificate or launcher that is not text handed to the system's handler.
    record = opener()                                                        # would record anything started
    path = tmp_path / name                                                   # a plain file, no execute bit
    path.write_bytes(b"PK\3\4\0made-up")                                    # a NUL byte: not text
    with pytest.raises(DefaultAppError, match=default_app.UNOPENED_TYPE):    # this host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


def test_a_bookmark_is_refused_whatever_its_name(opener, tmp_path):
    # Catches: a Finder alias (`open` follows it to its target) passed as a text file.
    record = opener()                                                        # would record anything started
    path = tmp_path / "readme.txt"                                           # looks like text
    path.write_bytes(b"book\0\0\0\0mark" + b"\0" * 20)                      # a bookmark file's magic
    with pytest.raises(DefaultAppError, match=PROGRAM):                      # the first host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


REAL_READER = default_app._read_finder_info                                  # the system's, kept before any patch
ALIAS = bytes(8) + b"\x80\x00" + bytes(22)                                   # FinderInfo with kIsAlias
PLAIN = bytes(32)                                                            # FinderInfo with flags 00 00


@pytest.mark.parametrize("info, refused", [(ALIAS, True), (PLAIN, False), (None, False), (b"\x80", True),
                                           (bytes(8) + b"\x80\x00", True)],
                         ids=["alias", "flags-zero", "no-attribute", "short-read", "short-with-flag"])
def test_the_finder_flags_decide_an_alias(info, refused, opener, tmp_path, monkeypatch):
    # Catches: an alias with no bookmark magic followed by `open`, or a plain file refused for no attribute.
    record = opener()                                                        # would record anything started
    monkeypatch.setattr(default_app, "_read_finder_info", lambda path: info)  # what the file carries
    path = tmp_path / "plain.txt"                                            # text
    path.write_text("made-up\n")                                             # made
    if refused:                                                              # an alias, or unexpected
        with pytest.raises(DefaultAppError, match=PROGRAM):                  # the first host's word
            default_app.MacDefaultApp().open(path)                           # nothing starts
        assert calls(record) == []                                           # no process at all
    else:                                                                    # not one by this signal
        default_app.MacDefaultApp().open(path)                               # opened as text
        assert wait_until(lambda: argvs(record) == [["-t", str(path)]]) and wait_until(no_reaper_left)


def test_a_finder_info_that_cannot_be_read_is_refused(opener, tmp_path, monkeypatch):
    # Catches: a file opened because its attributes could not be read (fail open), which would run an alias's target.
    record = opener()                                                        # would record anything started

    def fail(path):
        raise OSError(errno.EACCES, "Permission denied")                     # an error other than «no attribute»
    monkeypatch.setattr(default_app, "_read_finder_info", fail)              # every read fails
    path = tmp_path / "plain.png"                                            # a document
    path.write_bytes(b"\x89PNG\0\0")                                       # made
    with pytest.raises(DefaultAppError, match=PROGRAM):                      # the first host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


def test_a_real_alias_flag_is_refused(opener, tmp_path, monkeypatch):
    # Catches: a legacy alias (empty data fork, only the FinderInfo flag) followed by `open`, on a real file.
    record = opener()                                                        # would record anything started
    path = tmp_path / "legacy.png"                                           # looks like an image
    path.write_bytes(b"")                                                    # an empty data fork
    if sys.platform == "darwin":                                             # the system's own attributes
        monkeypatch.setattr(default_app, "_read_finder_info", REAL_READER)   # the real read, not the default
        subprocess.run(["/usr/bin/xattr", "-wx", "com.apple.FinderInfo", ALIAS.hex(), str(path)],
                       check=True)                                           # 64 hex characters, bytes 8-9 = 80 00
    else:                                                                    # no attributes of this kind here
        monkeypatch.setattr(default_app, "_read_finder_info", lambda p: ALIAS)  # what macOS would answer
    with pytest.raises(DefaultAppError, match=PROGRAM):                      # the first host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


@pytest.mark.parametrize("name", ["song.mp3", "memo.M4A", "old.doc", "old.xls", "old.ppt"])
def test_media_and_macro_documents_are_not_opened(name, opener, tmp_path):
    # Catches: a file that a library imports (Music, Books, TV) or a legacy macro document handed to `open`.
    record = opener()                                                        # would record anything started
    path = tmp_path / name                                                   # a type taken out of the list
    path.write_bytes(b"made\0up")                                           # a NUL byte: not text
    with pytest.raises(DefaultAppError, match=default_app.UNOPENED_TYPE):    # this host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


def test_a_text_key_file_goes_to_the_text_editor(opener, tmp_path):
    # Catches: `server.key` handed to Keynote's handler (`key` as a document) instead of the text editor.
    record = opener()                                                        # opens everything
    path = tmp_path / "server.key"                                           # a private key, text
    path.write_text("-----BEGIN PRIVATE KEY-----\nmade-up\n")               # its lines
    default_app.MacDefaultApp().open(path)                                   # the text editor
    assert wait_until(lambda: argvs(record) == [["-t", str(path)]]) and wait_until(no_reaper_left)


def test_an_application_bundle_is_a_folder(opener, tmp_path):
    # Catches: an `.app` bundle handed to `open`, which would start it.
    record = opener()                                                        # would record anything started
    bundle = tmp_path / "Made.app"                                           # a bundle is a folder
    bundle.mkdir()                                                           # made
    with pytest.raises(DefaultAppError, match=FOLDER):                       # the first host's refusal
        default_app.MacDefaultApp().open(bundle)                             # nothing starts
    assert calls(record) == []                                               # no process at all


def test_an_open_that_answers_a_failure_is_said(opener, tmp_path):
    # Catches: a failure of `open` taken for «opened», or said without its code.
    opener(code=1)                                                           # no program for it
    path = tmp_path / "data.bin"                                             # a plain file
    path.write_text("made-up\n")                                             # made
    with pytest.raises(DefaultAppError, match="answered 1"):                 # in words carrying the code
        default_app.MacDefaultApp().open(path)                               # said


@pytest.mark.parametrize("name", [
    "x.command", "X.COMMAND", ".command", "a.txt.tool", "x.terminal", "x.pkg", "x.mpkg", "x.jar", "x.pyc",
    "x.mobileconfig", "x.app", "url", "webloc", "x.url.txt"])
def test_a_file_that_the_system_would_run_never_reaches_its_handler(name, opener, tmp_path):
    # Catches: a file of a checkout that runs or installs on one click, with no bit that says so; an ending in capitals,
    # or a name that is an ending alone, taken for a document; a name without that ending taken for a location file.
    record = opener()                                                        # would record anything started
    path = tmp_path / name                                                   # a plain file
    path.write_text("made up\n")                                             # its text is all that is shown
    default_app.MacDefaultApp().open(path)                                   # in the text editor
    assert wait_until(lambda: argvs(record) == [["-t", str(path)]])          # and by no other line
    path.write_bytes(b"made\0up")                                            # what an installer or a program holds
    with pytest.raises(DefaultAppError, match=default_app.UNOPENED_TYPE):    # nobody shows it
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert len(argvs(record)) == 1                                           # the first line alone


@pytest.mark.parametrize("name", ["x.webloc", "X.WEBLOC", ".webloc", "x.inetloc", "x.fileloc", "x.url", "a.txt.url",
                                  "x.ftploc", "x.afploc", "x.atloc", "x.mailloc", "x.newsloc", "x.vncloc"])
def test_a_file_that_leads_elsewhere_is_refused_though_it_is_text(name, opener, tmp_path):
    # Catches: a file of a checkout that opens an address, or a program of this disk, on one click: the system follows it
    # also when the text editor is asked for.
    record = opener()                                                        # would record anything started
    path = tmp_path / name                                                   # a plain file
    path.write_text("[InternetShortcut]\nURL=http://127.0.0.1/made-up\n")    # text, whatever its name
    with pytest.raises(DefaultAppError, match=default_app.UNOPENED_TYPE):    # this host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


def test_what_the_first_host_refuses_is_refused_here_too(opener, tmp_path):
    # Catches: a folder, a program that can run or a file that is gone handed to `open`, or refused in other words.
    record = opener()                                                        # would record anything started
    (tmp_path / "tool").write_bytes(b"\xcf\xfa\xed\xfe\0\0")                 # a program
    (tmp_path / "tool").chmod(0o755)                                         # that can run
    os.mkfifo(tmp_path / "pipe.pdf")                                         # a document by its name alone
    for name, words in ((".", FOLDER), ("tool", PROGRAM), ("pipe.pdf", "is not a regular file"), ("gone", "No such file")):
        with pytest.raises(DefaultAppError, match=words):                    # each its own
            default_app.MacDefaultApp().open(tmp_path / name)                # nothing starts
    assert calls(record) == []                                               # no process at all


def test_an_open_still_there_at_the_bound_counts_as_opened_and_a_missing_one_is_said(opener, tmp_path, monkeypatch):
    # Catches: a click that waits for as long as the program is open, or one that does nothing and says nothing.
    path = tmp_path / "a.txt"                                                # text
    path.write_text("made up\n")                                             # made
    monkeypatch.setattr("ade.adapters.default_app.WAIT_S", 0.05)             # the first host's bound, short here
    opener(sleep=0.6)                                                        # it stays in the foreground
    default_app.MacDefaultApp().open(path)                                   # opened: nothing raised
    assert wait_until(no_reaper_left)                                        # and waited for by its reaper
    monkeypatch.setattr(default_app, "OPEN", str(tmp_path / "absent"))       # no such program
    with pytest.raises(DefaultAppError, match="no default program could be started: .*absent: No such file"):  # named
        default_app.MacDefaultApp().open(path)                               # said
