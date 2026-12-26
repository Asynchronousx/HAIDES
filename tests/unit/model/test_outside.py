"""`model.outside`: which files a press opens outside the app, by an allowed list of endings and by what their first bytes
say. Expected values are written out here."""
import json                                                                  # the list the shell is held to
from pathlib import Path                                                     # where it lies

import pytest                                                                # a case a name

from ade.model.hostile_path import _STARTED                                  # what the third host starts by its ending
from ade.model.outside import ENDINGS, HEAD_BYTES, TEXTS, holds, kind_outside, offered  # under test

RUNS = ("exe msi bat cmd ps1 vbs js jse wsf scr com hta reg lnk url pif cpl jar jnlp whl app command workflow pkg dmg iso img "
        "desktop appimage deb rpm sh py webloc inetloc terminal docm xlsm pptm doc xls ppt").split()  # on one system or more
HEADS = {                                                                    # as each kind of file begins, made up after it
    "mp4": b"\0\0\0\x20ftypisom", "mov": b"\0\0\0\x08wide\0\0\0\0mdat", "mkv": b"\x1a\x45\xdf\xa3\x01", "avi": b"RIFF\1\2\3\4AVI LIST",
    "wmv": b"\x30\x26\xb2\x75\x8e\x66\xcf\x11\xa6", "mpg": b"\0\0\1\xba\x44", "flv": b"FLV\1", "mp3": b"ID3\4", "aac": b"\xff\xf1\x50",
    "m4a": b"\0\0\0\x20ftypM4A ", "wav": b"RIFF\1\2\3\4WAVEfmt ", "flac": b"fLaC\0", "ogg": b"OggS\0", "aiff": b"FORM\1\2\3\4AIFFCOMM",
    "docx": b"PK\3\4" + b"\0" * 26 + b"[Content_Types].xml", "odt": b"PK\3\4" + b"\0" * 26 + b"mimetype", "rtf": b"{\\rtf1\\ansi",
    "pdf": b"%PDF-1.7", "ttf": b"\0\1\0\0\0\x0c", "otf": b"OTTO\0", "woff2": b"wOF2\0", "zip": b"PK\3\4" + b"\0" * 26 + b"src/a.txt",
    "tar": b"a.txt".ljust(257, b"\0") + b"ustar\00000", "tgz": b"\x1f\x8b\x08", "7z": b"7z\xbc\xaf\x27\x1c", "rar": b"Rar!\x1a\x07\1",
    "tiff": b"II*\0", "bmp": b"BM", "heic": b"\0\0\0\x18ftypheic", "psd": b"8BPS\0\1", "xz": b"\xfd7zXZ\0", "bz2": b"BZh9",
    "zst": b"\x28\xb5\x2f\xfd"}
PROGRAMS = {"ELF": b"\x7fELF\2\1\1\0", "PE": b"MZ\x90\0", "Mach-O": b"\xcf\xfa\xed\xfe", "a fat Mach-O": b"\xca\xfe\xba\xbe\0",
            "a script": b"#!/bin/sh\nexit\n", "a launcher": b"[Desktop Entry]\nExec=made-up\n", "a shortcut": b"L\0\0\0\1\x14\2\0",
            "a Java program": b"PK\3\4" + b"\0" * 26 + b"META-INF/MANIFEST.MF", "a bookmark": b"book\0\0\0\0mark", "nothing": b""}


@pytest.mark.parametrize("ending", RUNS)
def test_what_runs_is_not_in_the_list(ending):
    # Catches: an ending that starts, installs or leads elsewhere on any system, in any spelling, let out by a press.
    for name in (f"a.{ending}", f"A.{ending.upper()}", f"film.mp4.{ending}", f"a/b.pdf/c.{ending}"):  # each spelling
        assert kind_outside(name) is None and not offered(name), name        # never handed on


def test_the_list_holds_nothing_the_third_host_starts_and_is_the_shells():
    # Catches: an ending added here that a Windows runs (its maker's whole list), or that the window's own list lacks.
    assert (set(ENDINGS) | TEXTS) & _STARTED == set() and not set(ENDINGS) & TEXTS  # none of them; one list each
    told = json.loads((Path(__file__).parents[2] / "fixtures" / "opened-outside.json").read_text(encoding="utf-8"))
    assert told == sorted([*ENDINGS, *TEXTS])                                # `shell/open_item.js` is held to the same file


@pytest.mark.parametrize("name", ["README", ".pdf", ".mp4", "mp4", "a.", "a.pdf ", "a.pdf.", "a.pdf\n", "a.pd\nf", "a.mp4:b", "a.рdf",
                                  "a.mp4\u202e", "a.mp4\0", "a.p df", "a.pdf/", "", "a.", "a.mp4 .exe", "a.exe\u202e4pm.", "a.ｐｄｆ", "a.m\u212av"])
def test_a_name_with_no_plain_ending_stays_in_the_app(name):
    # Catches: a tail that a system drops (`a.pdf.`), a stream, a letter of another alphabet that looks the same, a name
    # turned round on the screen, a hidden file taken for one of the list, a sign that
    # becomes a plain letter once it is made small.
    assert kind_outside(name) is None and not offered(name)                  # not of the list


@pytest.mark.parametrize("name", ["a.mp4", "A.MP4", "caffè è.mp4", "-rf.mp4", "it's \"x\".mp4", "a\nb.mp4", "x" * 300 + ".mp4", "a.exe.mp4",
                                  ".hidden/a.mp4", "$(x).mp4"])
def test_an_odd_name_is_of_its_last_ending(name):
    # Catches: a name refused, or read otherwise, for what stands before its ending.
    assert kind_outside(name) == "film" and holds(name, HEADS["mp4"])        # as any film


@pytest.mark.parametrize("ending", sorted(HEADS))
def test_a_file_is_what_its_first_bytes_say(ending):
    # Catches: a kind whose files are never opened; a program, a script or a launcher under its name handed on.
    assert holds(f"a.{ending}", HEADS[ending])                               # as such a file begins
    for what, head in PROGRAMS.items():                                      # under a harmless name
        assert not holds(f"a.{ending}", head), what                          # refused


def test_every_kind_of_the_list_asks_the_bytes():
    # Catches: an ending added with no look at what the file holds.
    for ending in ENDINGS:                                                   # each
        for what, head in PROGRAMS.items():                                  # none of them is one
            assert not holds(f"a.{ending}", head[:HEAD_BYTES]), (ending, what)  # refused


def test_a_text_is_offered_and_never_pressed_open():
    # Catches: a press on a note that starts an editor; an offered text that is a program, a script or a launcher.
    for name in ("a.html", "a.md", "a.csv", "a.LOG"):                        # shown in the pane
        assert kind_outside(name) is None and offered(name) and holds(name, b"made up\n")  # by «open outside» alone
        for what in ("ELF", "PE", "a script", "a launcher", "a shortcut", "a Java program"):  # each
            assert not holds(name, PROGRAMS[what]) and not holds(name, b"\xef\xbb\xbf\n " + PROGRAMS[what]), (name, what)
    assert not offered("a.py") and not offered("a.js") and not offered("Makefile")  # what a system may run
