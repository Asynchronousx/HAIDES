"""The files that a press opens outside the app: films, sounds, documents, fonts, archives, the pictures the pane does not
draw. An ALLOWED list, by the name's last ending AND by what the file's first bytes say it is; whatever is not in it is
never handed on by a press, on any system. So a file the app has never heard of stays in the app, and so does a program
under a film's name. Pure: the caller reads the bytes.

Not in the list on purpose: what runs, installs or leads elsewhere, of any system; the documents that hold programs of
their own (`docm`, `xlsm`, `pptm`) and the older ones that may (`doc`, `xls`, `ppt`); a disk's image; `whl` and `jar`,
which are zip files and programs. An archive that begins as a Java program does is refused by its bytes, under whatever
name: some desktops judge a file by those.

`TEXTS` are the texts that may be opened outside when a person asks for it in the pane: one too long to be shown, a web
page. A press on their name opens the pane as ever. The system's own half refuses what it must beside this
(`adapters.default_app`: a folder, a file that can run and is no text, an ending that starts a program there).
"""
from __future__ import annotations

from typing import Callable, Mapping                                         # what the first bytes are asked

HEAD_BYTES = 1024                                                            # of a file: what its kind is told by
FILM, SOUND, OFFICE, PDF, FONT, ARCHIVE, PICTURE = "film", "sound", "office", "pdf", "font", "archive", "picture"
ODD = "what it holds is not what its name says"                              # a program named `film.mp4`
_BOXES = (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip")              # how a file of the MP4 family begins
_ASF = b"\x30\x26\xb2\x75\x8e\x66\xcf\x11"                                   # Windows Media
_PROGRAM_ZIP = b"META-INF/"                                                  # the first name in a Java program

Says = Callable[[bytes], bool]                                               # whether the first bytes are of a kind


def _starts(*marks: bytes) -> Says:
    """The file begins with one of `marks`."""
    return lambda head: head.startswith(marks)                               # any of them


def _within(outer: bytes, *kinds: bytes) -> Says:
    """The file is a RIFF or an IFF one (`outer`) of one of `kinds`."""
    return lambda head: head[:4] == outer and head[8:12] in kinds            # its size stands between the two


def _boxed(head: bytes) -> bool:
    """MP4, QuickTime, HEIF: a size, then the first box's name."""
    return head[4:8] in _BOXES                                               # the name alone tells


def _zipped(head: bytes) -> bool:
    """A zip file that is no Java program: the first name in it says so."""
    return head[:4] == b"PK\3\4" and not head[30:].startswith(_PROGRAM_ZIP)  # 30: where a zip's first name stands


def _mpeg_sound(head: bytes) -> bool:
    """MP3 or AAC: a tag, or the eleven set bits a frame begins with."""
    return head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)  # no program does


def _tar(head: bytes) -> bool:
    """A tar file: its mark stands in the first member's head."""
    return head[257:262] == b"ustar"                                         # the old ones without it: not opened


_KINDS: Mapping[str, Mapping[str, Says]] = {                                 # kind → its endings, each with its bytes
    FILM: {**dict.fromkeys(("mp4", "m4v", "mov", "3gp"), _boxed), **dict.fromkeys(("mkv", "webm"), _starts(b"\x1a\x45\xdf\xa3")),
           "avi": _within(b"RIFF", b"AVI "), "ogv": _starts(b"OggS"), "wmv": _starts(_ASF), "flv": _starts(b"FLV"),
           **dict.fromkeys(("mpg", "mpeg"), _starts(b"\0\0\1\xba", b"\0\0\1\xb3"))},
    SOUND: {**dict.fromkeys(("mp3", "aac"), _mpeg_sound), "m4a": _boxed, "wav": _within(b"RIFF", b"WAVE"),
            "flac": _starts(b"fLaC"), **dict.fromkeys(("ogg", "oga", "opus"), _starts(b"OggS")), "wma": _starts(_ASF),
            **dict.fromkeys(("aif", "aiff"), _within(b"FORM", b"AIFF", b"AIFC"))},
    OFFICE: {**dict.fromkeys(("docx", "xlsx", "pptx", "odt", "ods", "odp", "pages", "numbers", "key", "epub"), _zipped),
             "rtf": _starts(b"{\\rtf")},
    PDF: {"pdf": _starts(b"%PDF-")},
    FONT: {**dict.fromkeys(("ttf", "otf", "ttc"), _starts(b"\0\1\0\0", b"true", b"OTTO", b"ttcf")),
           "woff": _starts(b"wOFF"), "woff2": _starts(b"wOF2")},
    ARCHIVE: {"zip": _zipped, "tar": _tar, **dict.fromkeys(("gz", "tgz"), _starts(b"\x1f\x8b")), "bz2": _starts(b"BZh"),
              "xz": _starts(b"\xfd7zXZ\0"), "zst": _starts(b"\x28\xb5\x2f\xfd"), "7z": _starts(b"7z\xbc\xaf\x27\x1c"),
              "rar": _starts(b"Rar!\x1a\x07")},
    PICTURE: {**dict.fromkeys(("tif", "tiff"), _starts(b"II*\0", b"MM\0*")), "bmp": _starts(b"BM"),
              "ico": _starts(b"\0\0\1\0"), **dict.fromkeys(("heic", "heif", "avif"), _boxed), "psd": _starts(b"8BPS")},
}
ENDINGS: Mapping[str, str] = {ending: kind for kind, row in _KINDS.items() for ending in row}  # ending → its kind
WEB = frozenset({"html", "htm"})                                             # a page: the browser's
TEXTS = WEB | frozenset("txt text log md markdown rst csv tsv json jsonl yaml yml toml svg".split())  # shown, never run
PROGRAMS = frozenset("exe msi com scr pif jar jnlp desktop appimage".split())  # run by who opens them, on any system
_LAUNCHES = (b"#!", b"[Desktop Entry]")                                      # a text that a desktop may start


def ending(name: str) -> str:
    """The last ending of a name or a path, in small letters: `gz` of `a.tar.GZ`, "" of `README` and of `.pdf`, which is
    a name with no ending, and of a name whose ending holds anything but letters and digits (`a.pdf ` and a line's end)."""
    stem, dot, last = name.rsplit("/", 1)[-1].rpartition(".")                # after the last dot
    return last.lower() if dot and stem and last.isascii() and last.isalnum() else ""  # else none that is known


def kind_outside(name: str) -> str | None:
    """The kind of the file named `name` when a press opens it outside the app, else None."""
    return ENDINGS.get(ending(name))                                         # by the list alone


def offered(name: str) -> bool:
    """Whether the pane may offer to open the file named `name` outside: of the list, or a text of `TEXTS`."""
    return kind_outside(name) is not None or ending(name) in TEXTS           # everything else stays here


def holds(name: str, head: bytes) -> bool:
    """Whether `head`, the first `HEAD_BYTES` of the file named `name`, is what its name says. A text has no NUL byte
    and does not begin as a script or a launcher does."""
    last = ending(name)                                                      # one spelling
    if last in ENDINGS:                                                      # of the list
        return _KINDS[ENDINGS[last]][last](head)                             # its own mark
    return last in TEXTS and b"\0" not in head and not head.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(_LAUNCHES)
