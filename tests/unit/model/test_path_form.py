"""`model.path_form`: how each of the three systems writes a path, and the one form the app holds it in. Pure; the
expected values are written out here, but for the table both copies of `native` read (`tests/fixtures/path_forms.json`;
the page's copy: `shell/test/unit/page_host.test.js`)."""
import itertools                                                             # every text of a few pieces
import json                                                                  # the shared table
from pathlib import Path                                                     # its place

import pytest                                                                # the cases

from ade.adapters import host as hosts                                       # the systems' names, as the backend has them
from ade.model import path_form                                              # under test, by name
from ade.model.path_form import (LINUX, MACOS, MOST, WINDOWS, extended, folded, inner, is_absolute, is_network,
                                 is_placeless, join, native, rooted, same, settled, split, tidy, unslashed)

SHARED = json.loads((Path(__file__).resolve().parents[2] / "fixtures" / "path_forms.json").read_text(encoding="utf-8"))
LONG = "C:/" + "a" * (259 - 3)                                               # the longest path that needs no mark
PLAIN = ("/home/made/app", "/home/made/app/", "/a//b/../c.py", "//etc/x", "///a", "/.", "/..", "src/./a.py", "../a",
         "~", "~/a", "a b.py", "/a\\b", "a:b", "/a.txt:s", "/\u00e9.py", "https://example.com/a", "/a\x00b")  # the first's
WRITTEN = [                                                                  # as a program there writes it → the one form
    ("C:\\Users\\made\\app", "C:/Users/made/app"),                           # Claude Code's list, seen on a real machine:
    ("D:\\code", "D:/code"),                                                 # always a capital and single backslashes
    ("c:\\Users\\made\\app", "C:/Users/made/app"),                           # the drive's letter in the other case
    ("C:/Users/made/app", "C:/Users/made/app"),                              # git; and the one form itself
    ("c:/Users\\made/app", "C:/Users/made/app"),                             # both slashes in one path
    ("/c/Users/made/app", "C:/Users/made/app"),                              # Git Bash
    ("/D/code", "D:/code"),                                                  # Git Bash, typed with a capital
    ("/c", "C:/"), ("/c/", "C:/"), ("C:\\", "C:/"), ("c:/", "C:/"),          # a drive's root, each way
    ("\\\\?\\C:\\Users\\made\\app", "C:/Users/made/app"),                    # the long form
    ("\\\\?\\c:\\Users\\made\\app", "C:/Users/made/app"),                    # its letter in the other case
    ("//?/C:/Users/made/app", "C:/Users/made/app"),                          # its slashes turned
    ("\\??\\C:\\Users\\made\\app", "C:/Users/made/app"),                     # the form the system's kernel shows
    ("\\\\files\\people\\made\\a.md", "//files/people/made/a.md"),           # a network folder
    ("//files/people/made/a.md", "//files/people/made/a.md"),                # with the other slash
    ("\\\\?\\UNC\\files\\people\\made\\a.md", "//files/people/made/a.md"),   # its long form
    ("\\\\?\\unc\\files\\people", "//files/people"),                         # in small letters
    ("src\\a.py", "src/a.py"), (".\\src\\a.py", "./src/a.py"), ("..\\b.py", "../b.py"),  # under a folder
    ("~\\notes.txt", "~/notes.txt"), ("a.py", "a.py"), ("", ""),             # the home's form; a name; nothing
]
NO_PLACE = [                                                                 # names no one place there, however turned
    "C:", "c:", "C:a.py", "c:src\\a.py", "C:..\\a.py",                       # a drive's current folder
    "\\Users\\made", "/Users/made", "/usr/bin/x", "/", "\\", "/cc/a", "/c:/a",  # the current drive's root
    "\\c", "\\c\\a.py", "\\c/a.py",                                          # the same: never Git Bash's `/c/a.py`
    "//", "\\\\", "//files", "\\\\files", "\\\\files\\", "//files//people",  # a machine, no folder of it
    "\\\\.\\pipe\\x", "//./C:/a", "\\\\.\\C:\\a", "\\\\?\\GLOBALROOT\\x", "\\\\?\\Volume{0}\\a", "\\\\?\\", "\\??\\",
    "\\\\?\\src\\a.py", "src\\a.py", "a.py", "", ".", "..", "~\\a.py", " C:\\a", "1:\\a", "\u00e9:\\a",  # and no root
]


def test_the_names_are_the_ones_the_backend_gives_each_system():
    # Catches: a system the backend names one way and the rules another: every path would then be read as the first
    # system's, in silence.
    named = {name: value for name, value in vars(hosts).items() if name.isupper() and isinstance(value, str)}  # its own
    assert set(named) >= {"LINUX", "MACOS"}                                  # at least these
    assert {name: getattr(path_form, name, None) for name in named} == named  # each, the same word here
    assert len({LINUX, MACOS, WINDOWS}) == 3                                 # three systems


@pytest.mark.parametrize("text,expected", WRITTEN)
def test_every_way_a_path_is_written_there_is_one_form(text, expected):
    # Catches: two spellings of one path taken for two: a row outside its own checkout, a file of the session listed
    # as «not in the diff», a click that opens nothing.
    assert inner(text, WINDOWS) == expected
    assert inner(expected, WINDOWS) == expected                              # turned once or twice, the same


@pytest.mark.parametrize("text", NO_PLACE)
def test_a_text_that_names_no_one_place_never_becomes_a_path(text):
    # Catches: `C:a.py`, `/usr/x` or `\\Users` read from wherever the process stands at that moment, and a device or a
    # machine's bare name taken for a folder.
    found = inner(text, WINDOWS)                                             # as read
    assert not is_absolute(found, WINDOWS) and is_placeless(found, WINDOWS)  # no place
    assert not is_absolute(tidy(found, WINDOWS), WINDOWS)                    # nor once folded
    assert not is_absolute(settled(found, WINDOWS), WINDOWS)                 # either way


@pytest.mark.parametrize("host", [LINUX, MACOS])
def test_the_first_two_systems_have_one_written_form(host):
    # Catches: a backslash, a drive's letter or a doubled slash of a name there read as the third system's: a file
    # named `a\\b` could no longer be opened, and `C:/a` would leave its folder.
    for text in (*PLAIN, *(t for t, _ in WRITTEN), *NO_PLACE):               # ordinary, foreign and hostile
        assert inner(text, host) == native(text, host) == extended(text, host) == folded(text, host) == text
        assert is_absolute(text, host) == text.startswith("/")               # one root
        assert not is_network(text, host) and not is_placeless(text, host)   # `//a` is `/a` there
        for rule in (tidy, settled, unslashed, split):                       # the rules of one path
            assert rule(text, host) == rule(text)                            # as with no system named
        assert join("/a/b", text, host=host) == join("/a/b", text)           # and under a folder
        assert same(text, "/a/b", host) == (text == "/a/b") and same(text, text, host)  # letter for letter
    assert not same("/a/B.py", "/a/b.py", host) and not same("/a/b/", "/a/b", host)  # never by case, never folded


@pytest.mark.parametrize("case", SHARED["cases"], ids=lambda c: f"{c['host']} {c['inner'] or 'nothing'}")
def test_native_is_the_table_the_page_reads_too(case):
    # Catches: the two copies of the turning apart: the path copied from Files would not be the one another program
    # is given.
    assert native(case["inner"], case["host"]) == case["native"]
    assert inner(case["native"], case["host"]) == case["inner"]              # and back


def test_the_mark_of_a_long_path():
    # Catches: a path past the third system's limit handed to the disk without the mark (the file is «not there»), the
    # mark put on every path (it stops the system folding `..`), or a network folder's written as a drive's.
    assert MOST == 259 and len(LONG) == 259                                  # its limit is 260 with the closing NUL
    assert extended(LONG, WINDOWS) == native(LONG, WINDOWS)                  # at the limit: as it is
    assert extended(LONG + "b", WINDOWS) == "\\\\?\\C:\\" + "a" * 256 + "b"  # past it
    assert extended("//files/people/" + "a" * 260, WINDOWS) == "\\\\?\\UNC\\files\\people\\" + "a" * 260  # a share
    assert extended("C:/x/../" + "a" * 260, WINDOWS) == "\\\\?\\C:\\" + "a" * 260  # `..` folded: the mark keeps it
    assert extended("a" * 300, WINDOWS) == "a" * 300                         # not whole: never marked
    assert extended("C:/a", WINDOWS, 255) == "C:\\a"                         # room for what will come after it
    assert extended("C:/a", WINDOWS, 256) == "\\\\?\\C:\\a"                    # one more: it counts too
    assert extended("/" + "a" * 300, LINUX) == "/" + "a" * 300               # no such limit


@pytest.mark.parametrize("path,folded_once,head,name", [
    ("C:/a/./b/../c.py", "C:/a/c.py", "C:/a", "c.py"),                       # as everywhere
    ("C:/a//b/", "C:/a/b", "C:/a", "b"),                                     # doubled and last slashes
    ("C:/..", "C:/", "C:/", ""), ("C:/../../a", "C:/a", "C:/", "a"),         # never above the drive
    ("C:/", "C:/", "C:/", ""), ("C:/a", "C:/a", "C:/", "a"),                 # the drive keeps its slash
    ("//files/people", "//files/people", "//files/people", ""),              # a network folder is a root
    ("//files/people/", "//files/people", "//files/people", ""),             # with its slash too
    ("//files/people/../../a", "//files/people/a", "//files/people", "a"),   # and is never climbed out of
    ("//files/people/a/", "//files/people/a", "//files/people", "a"),        # a folder of it
    ("src/../a.py", "a.py", "", "a.py"), ("../a.py", "../a.py", "..", "a.py")])  # relative: as text
def test_folding_never_climbs_above_a_drive_or_a_network_folder(path, folded_once, head, name):
    # Catches: `C:/..` folded to nothing or to the current folder, a share's name eaten by `..` (another folder of
    # another machine), or a drive with no slash, which names its current folder.
    assert tidy(path, WINDOWS) == settled(path, WINDOWS) == folded_once
    assert split(folded_once, WINDOWS) == (head, name)                       # its folder and its name


def test_a_folding_never_makes_a_place():
    # Catches: `./C:/a` or `x/../C:/a`, which name a stream or nothing there, folded into a drive's path.
    for text in ("./C:/a", "x/../C:/a", "./C:a", ".//files/people/a"):       # not absolute as written
        assert not is_absolute(tidy(text, WINDOWS), WINDOWS), text           # nor folded


def test_a_folder_with_no_last_slash_and_a_root_kept_whole():
    # Catches: `C:/` cut to `C:`, the drive's current folder; or the root of the first systems cut to nothing.
    assert [unslashed(p, WINDOWS) for p in ("C:/a/", "C:/a", "C:/", "//files/people/", "src/")] == [
        "C:/a", "C:/a", "C:/", "//files/people", "src"]                      # the third system
    assert [unslashed(p) for p in ("/a/", "/", "//", "src/")] == ["/a", "/", "/", "src"]  # the first
    assert rooted("C:", "C:/a", WINDOWS) == rooted("", "C:/a", WINDOWS) == "C:/"  # a cut never eats a root
    assert rooted("C:/a", "C:/a/b", WINDOWS) == "C:/a" and rooted("", "/a") == "/"  # and a longer one stays


def test_a_name_joined_to_a_folder():
    # Catches: a drive's path joined under the folder; or `/usr/x` and `\\a` taken as a piece of it, which would open a
    # file the text never named.
    under = "C:/Users/made/app"                                              # the folder
    assert join(under, "src/a.py", host=WINDOWS) == f"{under}/src/a.py"      # a piece
    assert join(under, "src", "a.py", host=WINDOWS) == f"{under}/src/a.py"   # two
    assert join(under, "D:/a.py", host=WINDOWS) == "D:/a.py"                 # another drive's
    assert join(under, "//files/people/a", host=WINDOWS) == "//files/people/a"  # another machine's
    for text in ("/usr/x", "\\a"):                                           # no place
        assert is_placeless(join(under, text, host=WINDOWS), WINDOWS), text  # and never one of the folder's
    assert join("/a", "/b", "c") == "/b/c" and join("/a", "C:/b") == "/a/C:/b"  # the first system: a name like any


def test_what_is_a_network_folder_there():
    # Catches: a text whose mere lookup opens a connection to another machine not told apart from a drive's path.
    for text in ("\\\\files\\people", "//files/people/a", "//files", "\\\\.\\pipe\\x", "\\\\?\\UNC\\files\\people"):
        assert is_network(inner(text, WINDOWS), WINDOWS), text               # another machine, or a device
    for text in ("C:\\a", "/c/a", "\\\\?\\C:\\a", "src\\a.py", "/usr/x", ""):  # never one of these
        assert not is_network(inner(text, WINDOWS), WINDOWS), text


def test_names_compare_whatever_their_case_there_and_no_two_names_are_one():
    # Catches: `README.md` and `readme.md` taken for two files on a disk that holds one; or two different names taken
    # for one because a letter has an unusual capital (`ß`, `ı`, the Kelvin sign).
    assert same("C:/Users/Made/README.md", "C:/users/made/readme.MD", WINDOWS)  # one file
    assert same("C:/a/\u00c9.py", "C:/a/\u00e9.py", WINDOWS)                 # a letter with an accent too
    assert same("C:/a/", "C:/a/./b/..", WINDOWS)                             # folded first
    assert not same("C:/a/b", "C:/a/b2", WINDOWS) and not same("C:/a", "D:/a", WINDOWS)  # two names; two drives
    for one, other in (("\u00df", "ss"), ("\u0131", "i"), ("\u212a", "k"), ("\u017f", "s"), ("\ufb01", "fi")):
        assert not same(f"C:/{one}.py", f"C:/{other}.py", WINDOWS), one      # two names, two files
    assert folded("Stra\u00dfe\u0131.py", WINDOWS) == "STRA\u00dfE\u0131.PY"  # as long as it was, letter by letter


# The small letters of the first 65,536 characters whose capital was another file on the third system's own disk, as
# measured there (Windows Server 2025: a file made under one name, looked for under the other).
APART = ("19b 23f-240 252 25c 261 264-266 26a-26c/2 282 287 29d-29e 3f3 525-52f/2 10d0-10fa 10fd-10ff 13f8-13fd "
         "1c8a 1d8e 2c5f 2cec-2cee/2 2cf3 2d27 2d2d a661 a699-a69b/2 a791-a793/2 a794 a797-a7a9/2 a7b5-a7c3/2 "
         "a7c8-a7ca/2 a7cd a7d1 a7d7-a7db/2 a7f6 ab53 ab70-abbf")


def _letters(ranges: str) -> list[str]:
    """The letters `19b 23f-240 525-52f/2` names: one, a run, every second one of a run."""
    out: list[str] = []                                                      # in order
    for piece in ranges.split():                                             # each run
        ends, _slash, step = piece.partition("/")                            # its ends; how far apart
        first, _dash, last = ends.partition("-")                             # one letter is its own end
        out += map(chr, range(int(first, 16), int(last or first, 16) + 1, int(step or 1)))  # the run
    return out                                                               # every one


def test_a_letter_the_disk_there_holds_apart_from_its_capital_is_not_folded():
    # Catches: two folders side by side taken for one, so that a file of the other is judged inside the checkout,
    # because this Python knows a capital that the disk's older table does not.
    apart = _letters(APART)                                                  # as measured
    assert len(apart) == 195 and all(letter.upper() != letter for letter in apart)  # really letters with a capital
    for letter in apart:                                                     # each
        assert not same(f"C:/{letter}/a.py", f"C:/{letter.upper()}/a.py", WINDOWS), f"{ord(letter):x}"  # two files
    past = "".join(map(chr, range(0x10000, 0x110000)))                       # the characters the table has no place for
    assert folded(past, WINDOWS) == past                                     # each itself
    for letter in "azàñøłşžőưπωяжєաếａ":  # what people name files with
        assert same(f"C:/{letter}", f"C:/{letter.upper()}", WINDOWS), letter  # one file, as the disk answered
    first = "".join(map(chr, range(0x10000)))                                # the characters it has a place for
    assert sum(a != b for a, b in zip(first, folded(first, WINDOWS), strict=True)) == 675  # no Python makes it longer


def test_the_rules_hold_for_every_text_of_four_pieces():
    # Catches: a shape no table names: one that is turned into another path the second time, whose folder and name do
    # not give it back, or that becomes a place by being folded or joined.
    pieces = ("/", "\\", "C:", "c", "ab", "..", ".", "?", "UNC", " ", "//", "\\\\", ":")  # what a path is made of
    texts = {"".join(some) for size in range(5) for some in itertools.product(pieces, repeat=size)}  # each once
    assert len(texts) > 25000                                                # a real walk
    for text in texts:                                                       # each
        path = inner(text, WINDOWS)                                          # in the one form
        whole, plain = is_absolute(path, WINDOWS), tidy(path, WINDOWS)       # a place, or not; folded
        assert inner(path, WINDOWS) == path, text                            # turned once and for all
        assert "\\" not in path or path[0] == "\\", text                     # one slash, but in a text of no place
        assert is_absolute(plain, WINDOWS) == whole, text                    # the folding makes no place and loses none
        assert len(folded(path, WINDOWS)) == len(path), text                 # a place found in one is the other's
        under = join("C:/p", path, host=WINDOWS)                             # beneath a folder
        assert under == path if whole or path[:1] in ("/", "\\") else is_absolute(under, WINDOWS), text  # or alone
        if whole:                                                            # a place
            assert inner(native(path, WINDOWS), WINDOWS) == path, text       # there and back
            assert tidy(plain, WINDOWS) == plain and same(path, plain, WINDOWS), text  # folded once and for all
            head, name = split(plain, WINDOWS)                               # its folder and its name
            assert is_absolute(head, WINDOWS), text                          # a folder is a place too
            assert not name or ":" in name or join(head, name, host=WINDOWS) == plain, text  # they give it back
