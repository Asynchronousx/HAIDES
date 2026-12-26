"""The second host's default program for a file: `open <absolute path>`, started apart (`adapters/spawn.start`), its
answer waited for at most the first host's bound; never a shell line.

The first host's refusals hold (a folder, which an application bundle is; a special file; a program that is not
text). Then the second host decides by an ALLOW list, in this order: a Finder alias is refused (`PROGRAM`); a location
file (`LEADING`) is refused (`UNOPENED_TYPE`); a suffix of `OPENED` (documents, media, a page for the browser) is opened
with `open <path>`, and so is a `.key` whose bytes are a presentation's and not a private key's;
any other file that is text (no NUL byte among its first 8000 bytes) is opened with `open -t <path>`, in the default
text editor, whatever its suffix or execute bit; the rest is refused (`UNOPENED_TYPE`). It is an allow list because the
program that LaunchServices picks for a type differs per machine (Python Launcher runs a `.py`, a terminal a `.sh` or
`.command`, an installer a `.pkg`, and anyone may install a handler that runs), so a deny list of suffixes can never be
complete; `open -t` hands a file only to the person's default plain-text editor, never to the handler of its type.

A location file is text and yet no text for `open`: the system looks where it leads before it asks which program is
wanted, `-t` or not, so no line of `open` shows its lines and none is started for it.

A Finder alias is a regular file of any name that `open` resolves to its target, bypassing every check above, so it
is refused. It is known two ways, either one enough: its first bytes are a bookmark file's magic (`book` at offset 0,
`mark` at offset 8), or its `com.apple.FinderInfo` attribute, read in the process with libc's `getxattr`, has the
kIsAlias flag (0x8000 of the big-endian finder flags at byte 8). Only "no such attribute" (ENOATTR) says it is not one;
any other error, or an answer that is not the 32 bytes of FinderInfo, is refused as an alias (fail closed). The program
is named by its full path.
"""
from __future__ import annotations

import ctypes                                                                # libc's `getxattr`
import os                                                                    # the one read
import stat                                                                  # what kind of file it is
from pathlib import Path                                                     # what is opened

from ade.adapters.default_app import (_PROBE, PROGRAM, SPECIAL, DefaultApp, DefaultAppError, _answer,  # the first
                                      refusal)                                # host's rules, words and wait
from ade.adapters.macos.desktop import OPEN                                  # the system's opener
from ade.adapters.spawn import start                                         # started apart, reaped, handed back

FINDER_INFO = b"com.apple.FinderInfo"                                        # the attribute that holds the flags
_INFO_SIZE = 32                                                              # the bytes of FinderInfo
_ENOATTR = 93                                                                # macOS: no such attribute
UNOPENED_TYPE = "is not a type opened from here"                             # neither a document nor text
_IS_ALIAS = 0x8000                                                           # kIsAlias in the finder flags
OPENED = frozenset(f".{n}" for n in (                                        # documents and media: opened as they are
    "pdf png jpg jpeg gif heic heif webp tif tiff bmp ico flac mp4 mov webm "
    "avif mkv avi ogv wmv flv mpg mpeg 3gp wma ogg oga opus psd ttf otf ttc woff woff2 "  # none that a library takes in:
    "docx xlsx pptx odt ods odp rtf pages numbers html htm").split())        # no `mp3`, `m4v`, `epub`; by suffix, any case
LEADING = tuple(f".{n}" for n in (                                           # location files: `open` goes where they lead
    "webloc inetloc fileloc url ftploc afploc atloc mailloc newsloc vncloc").split())  # by the name's end, any case


class MacDefaultApp(DefaultApp):
    """`DefaultApp`, over the system's `open`: a document or media file in its program, other text in the text editor."""

    def open(self, path: Path) -> None:
        """Open the absolute `path` with `open` (`open -t` for text that is not a document), its answer waited for
        at most the bound. Raises `DefaultAppError` with one reason when the path may not be opened, when `open`
        cannot be started, or when it answers a code other than 0 within the bound."""
        reason = refusal(path)                                               # the first host's
        head = b"" if reason else _head(path)                                # its first bytes, one safe read
        if not reason and _is_alias(path, head):                             # `open` would follow it
            reason = PROGRAM                                                 # a program, not a file
        if not reason and path.name.lower().endswith(LEADING):               # and this one too, `-t` or not
            reason = UNOPENED_TYPE                                           # a type not opened from here
        known = path.suffix.lower() in OPENED or (path.suffix.lower() == ".key" and head[:4] == b"PK\3\4")  # a Keynote
        if not reason and not known and b"\0" in head:                       # not a document, not text
            reason = UNOPENED_TYPE                                           # a type not opened from here
        if reason:                                                           # not a file to open
            raise DefaultAppError(reason)                                    # nothing starts
        editor = [] if known else ["-t"]                                     # its own program, or the text editor
        try:
            proc = start([OPEN, *editor, str(path)])                         # no shell
        except OSError as error:                                             # `open` not runnable
            raise DefaultAppError(f"no default program could be started: {OPEN}: {error.strerror}") from error
        code = _answer(proc)                                                 # its end, or 0 at the bound
        if code:                                                             # it said nothing opened
            raise DefaultAppError(unopened(code))                            # in words carrying the code


def _head(path: Path) -> bytes:
    """The first `_PROBE` bytes of `path`: one open without blocking, looked at again after it (a swap for a FIFO is
    `SPECIAL`, never waited on). A failure raises `DefaultAppError` with the system's words."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)                      # never waits, even on a FIFO
    except OSError as error:                                                 # gone, or not readable
        raise DefaultAppError(error.strerror or str(error)) from error       # said in the system's words
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):                           # swapped since the `stat`
            raise DefaultAppError(SPECIAL)                                   # never read
        return os.read(fd, _PROBE)                                           # its first bytes, once
    except OSError as error:                                                 # unreadable
        raise DefaultAppError(error.strerror or str(error)) from error       # said in the system's words
    finally:
        os.close(fd)                                                         # closed whatever happened


def _read_finder_info(path: Path) -> bytes | None:
    """The `com.apple.FinderInfo` bytes of `path` (symlinks followed), or None when it has no such attribute. Any
    other failure raises `OSError`."""
    libc = ctypes.CDLL(None, use_errno=True)                                 # the process's own libc
    libc.getxattr.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t,
                              ctypes.c_uint32, ctypes.c_int]                 # macOS's signature
    buf = ctypes.create_string_buffer(_INFO_SIZE)                            # room for FinderInfo
    size = libc.getxattr(os.fsencode(path), FINDER_INFO, buf, _INFO_SIZE, 0, 0)  # follows symlinks
    if size >= 0:                                                            # read
        return buf.raw[:size]                                                # as many bytes as given
    code = ctypes.get_errno()                                                # why not
    if code == _ENOATTR:                                                     # none set
        return None                                                          # not flagged
    raise OSError(code, os.strerror(code))                                   # any other: said


def _is_alias(path: Path, head: bytes) -> bool:
    """True when `path` is a Finder alias: a bookmark's magic in `head`, or the alias flag in its FinderInfo. Fails
    closed: an unreadable or unexpected FinderInfo counts as an alias."""
    if head[:4] == b"book" and head[8:12] == b"mark":                        # a bookmark file
        return True                                                          # which `open` follows
    try:
        info = _read_finder_info(path)                                       # none, or its bytes
    except OSError:                                                          # could not be read
        return True                                                          # refused, not guessed
    if info is None:                                                         # no attribute
        return False                                                         # not flagged
    return len(info) != _INFO_SIZE or bool(int.from_bytes(info[8:10], "big") & _IS_ALIAS)  # short: refused


def unopened(code: int) -> str:
    """The words of an `open` that answered `code`."""
    return f"no program opened it: {OPEN} answered {code}"                   # `open` gives no meaning per code
