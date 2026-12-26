"""The written forms of a path on the three systems the app may run on, as text alone. Pure: no disk, no environment;
the system is an argument, never read here (`adapters.host` names it).

A path has one form inside the app, the inner form: names parted by `/`. On the first two systems it is the path as
written, compared letter for letter: where a volume of the second ignores case, two spellings are then two paths, so a
path is at worst not opened, never another one opened. On the third a path is written in many ways, and the inner form
is one of them: `C:/a/b`, the drive's letter a capital, or `//server/share/a` for a network folder.

    C:\\a\\b, c:/a/b, /c/a/b (Git Bash), \\\\?\\C:\\a\\b (the long form), \\??\\C:\\a\\b   ->   C:/a/b
    \\\\server\\share\\a, \\\\?\\UNC\\server\\share\\a                              ->   //server/share/a

There names compare whatever the case of their letters (`folded` says which), and a text that names its folder by what
the system holds at that moment is no path: `C:a` (the drive's current folder), `/usr` and `\\a` (the current drive's
root), `C:`. Such a text is never absolute, and nothing here makes it so.

What comes from outside (a program's lines, a transcript, the person's text, a dialog) is turned by `inner`, once,
where it is read. Every other function takes the inner form and never turns it again: a text that missed its turn is
not absolute, so nothing is opened, and a piece of a path is never read as a drive. What leaves the app (a person's
clipboard, another program) is turned back by `native`, and a call to the disk past `MOST` characters by `extended`.

Sources: Microsoft, «Naming files, paths and namespaces», «File path formats on Windows systems», «Maximum path length
limitation»; MSYS2, «Filesystem paths».
"""
from __future__ import annotations

import functools                                                             # a table made once
import posixpath                                                             # lexical path arithmetic: no disk
import re                                                                    # how a path begins
import unicodedata                                                           # since when a letter is there

LINUX, MACOS, WINDOWS = "linux", "macos", "windows"                          # the systems, as `adapters.host` names them
MOST = 259                                                                   # the third's longest path with no mark
_LONG = re.compile(r"//\?/|/\?\?/")                                          # `\\?\`, `\??\`, their slashes turned
_LONG_SHARE = re.compile(r"UNC/", re.IGNORECASE)                             # after it: a network folder
_DRIVE = re.compile(r"[A-Za-z]:/")                                           # `C:/`: a drive's root, with its slash
_BASH = re.compile(r"/[A-Za-z](/.*)?", re.DOTALL)                            # `/c`, `/c/a`: a drive in Git Bash
_SHARE = re.compile(r"//(?![?.]/)[^/]+/[^/]+")                               # `//server/share`: a network folder's root


def inner(path: str, host: str = LINUX) -> str:
    """`path`, however that system writes it, in the inner form; on the first two systems the text itself. A relative
    path has its slashes turned. A text that is no path there (`C:a`, `/usr`, a device) stays one that is not absolute.
    The inner form of an inner form is itself."""
    if host != WINDOWS:                                                      # one written form
        return path                                                          # as it is
    if path[:1] == "\\" and path[1:2] not in ("\\", "/", "?"):               # `\a`: the current drive's root, no place
        return path                                                          # as it is: never Git Bash's `/a`
    text = path.replace("\\", "/")                                           # both slashes are one
    long = _LONG.match(text)                                                 # the long form's mark
    rest = text[long.end():] if long else ""                                 # what it stands before
    if _LONG_SHARE.match(rest):                                              # `UNC/server/share`
        text = "//" + rest[4:]                                               # a network folder
    elif _DRIVE.match(rest):                                                 # `C:/a`
        text = rest                                                          # the mark dropped
    if _BASH.fullmatch(text):                                                # `/c/a`, `/c`
        text = f"{text[1]}:{text[2:] or '/'}"                                # a drive, said as the system says it
    return text[:1].upper() + text[1:] if text[1:2] == ":" else text         # one case for the drive's letter


def native(path: str, host: str = LINUX) -> str:
    """`path` as the system's own programs write it, for what leaves the app: `C:\\a\\b` on the third system, the text
    itself on the others."""
    return path.replace("/", "\\") if host == WINDOWS else path              # one slash turned


def extended(path: str, host: str = LINUX, room: int = 0) -> str:
    """An absolute `path` as a call to the disk takes it whatever its length: `native`, and past `MOST` characters on
    the third system with the mark that lifts the limit (`\\\\?\\C:\\…`, `\\\\?\\UNC\\server\\…`), which wants every
    `..` folded (`tidy`). `room`: how many characters the caller will put after it (a file's name under a folder),
    which count too. So marked, a name is taken as it is written: `CON` in it is a file's, never the device's."""
    text = native(path, host)                                                # as the system writes it
    if host != WINDOWS or len(text) + room <= MOST or not is_absolute(path, host):  # no limit, under it, or not whole
        return text                                                          # as it is
    text = native(tidy(path, host), host)                                    # the mark stops the system folding `..`
    return "\\\\?\\UNC" + text[1:] if text.startswith("\\\\") else "\\\\?\\" + text  # a share, or a drive


def _root(text: str, host: str) -> str:
    """What an absolute path in the inner form begins with (`/`; `C:/`, `//server/share`); "" for any other text."""
    if host != WINDOWS:                                                      # one root
        return "/" if text.startswith("/") else ""                           # absolute, or not
    found = _DRIVE.match(text) or _SHARE.match(text)                         # a drive's, or a network folder's
    return found.group() if found else ""                                    # neither: not absolute


def is_absolute(path: str, host: str = LINUX) -> bool:
    """Whether `path` names one place whatever folder it is read from."""
    return bool(_root(path, host))                                           # it begins with a root


def is_placeless(path: str, host: str = LINUX) -> bool:
    """Whether `path`, already joined to its folder, still names no one place (`/usr`, `\\a`, `C:a`): the third system
    would read it from wherever it stands at that moment. Never on the other two."""
    return host == WINDOWS and not is_absolute(path, host)                   # no drive, no network folder


def is_network(path: str, host: str = LINUX) -> bool:
    """Whether `path` is one the third system would ask another machine about, or a device (`//server/share`, `//x`,
    `//./pipe`): merely looking there is a connection. Never on the other two, where `//a` is `/a`."""
    return host == WINDOWS and path.startswith("//")                         # two slashes, a drive's long mark off


def rooted(start: str, path: str, host: str = LINUX) -> str:
    """`start`, a beginning of `path`, never cut shorter than its root (`/`, `C:/`, `//server/share`)."""
    if host != WINDOWS:                                                      # one root
        return start or "/"                                                  # nothing left: the root
    root = _root(path, host)                                                 # `path`'s own
    return root if len(start) < len(root) else start                         # whole


def unslashed(path: str, host: str = LINUX) -> str:
    """`path` with no last slash, a root kept whole: the one spelling of a folder."""
    return rooted(path.rstrip("/"), path, host)                              # `C:/a/` → `C:/a`; `C:/` stays


def tidy(path: str, host: str = LINUX) -> str:
    """`path` with `.`, `..`, doubled and last slashes folded as text (`posixpath.normpath`), its root kept: `..` never
    climbs above a drive or a network folder. Never through a link: nothing is read. A text that is not absolute there
    stays so (`./C:/a` and a device keep their words)."""
    root = _root(path, host) if host == WINDOWS else ""                      # what the folding must not touch
    if not root:                                                             # relative, or the first two systems
        plain = posixpath.normpath(path)                                     # as text
        return path if host == WINDOWS and is_absolute(plain, host) else plain  # never made a place by the folding
    rest = posixpath.normpath("/" + path[len(root):]).lstrip("/")            # folded under it
    return root + rest if root.endswith("/") or not rest else f"{root}/{rest}"  # `C:/a`, `//server/share/a`


def settled(path: str, host: str = LINUX) -> str:
    """`tidy`, a leading `//` read as one slash where it names no network folder (POSIX keeps it, no kernel does)."""
    text = tidy(path, host)                                                  # folded as text
    return "/" + text.lstrip("/") if host != WINDOWS and text.startswith("//") else text  # one spelling


def join(folder: str, *names: str, host: str = LINUX) -> str:
    """`names` under `folder`, one after the other, an absolute one standing alone (as `posixpath.join`, on every
    system). A name that begins with a slash and is no place there stands alone too: what comes out is no place."""
    for name in names:                                                       # each, in order
        alone = is_absolute(name, host) or (host == WINDOWS and name[:1] in ("/", "\\"))  # a root; `/usr`, `\a`
        folder = name if alone else posixpath.join(folder, name)             # never `/usr` under the folder
    return folder                                                            # not folded: `tidy` does


def split(path: str, host: str = LINUX) -> tuple[str, str]:
    """(the folder, the last name) of `path`, as `posixpath.split`, a root kept whole (`C:/a` → `C:/`, `a`)."""
    root = _root(path, host) if host == WINDOWS else ""                      # what the cut must not touch
    if root and unslashed(path, host) == root:                               # the root itself
        return root, ""                                                      # no name
    head, name = posixpath.split(path)                                       # at the last slash
    return (rooted(head, path, host) if root else head), name                # `C:` is no folder: `C:/`


@functools.cache
def _capitals() -> dict[int, str]:
    """Letter → capital, for each letter the third system's disks take for its capital, and for no other: two names are
    never taken for one. A disk compares by a table of its own, older than this Python's: measured on a real one, 477
    letters are not their capitals there, all of them past its first 65,536 characters or younger than 2008. Kept here
    are the letters Unicode had in 2002 (`ucd_3_2_0`), a list that no later Python makes longer. A letter left out
    equals only itself, as one with an unusual capital does (`ß`, `ı`)."""
    old, out = unicodedata.ucd_3_2_0, {}                                     # what was there then; the letters kept
    for letter in map(chr, range(0x10000)):                                  # each its table has a place for
        capital = letter.upper()                                             # one character, or more (`ß`)
        pair = capital != letter and capital.lower() == letter               # each the other's only form
        if pair and "Cn" not in (old.category(letter), old.category(capital)):  # both there: neither «not assigned»
            out[ord(letter)] = capital                                       # one for one
    return out                                                               # made where it is first asked


def folded(text: str, host: str = LINUX) -> str:
    """`text` as names compare on that system: itself on the first two (letter for letter), each letter's capital on
    the third (`_capitals`). As long as `text`, so a place found in one is the same place in the other."""
    return text if host != WINDOWS else text.translate(_capitals())          # one letter for one


def same(one: str, other: str, host: str = LINUX) -> bool:
    """Whether two paths are one path: the same text on the first two systems; on the third, folded (`tidy`) and
    whatever the case."""
    if host != WINDOWS or one == other:                                      # letter for letter, or alike already
        return one == other                                                  # as written
    return folded(tidy(one, host), host) == folded(tidy(other, host), host)  # one spelling of each
