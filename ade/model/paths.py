"""Confinement to a checkout for the tree, the diff, the file pane and the one clicked string of a link (and whether
a clicked path that is not there is read once more, one folder down); a folder's name as a row writes it. Pure: path
arithmetic only; `adapters.fs_reader.resolve` follows links on disk before these are asked. `host` is the system whose
paths these are (`model.path_form`), today's when it is left out.
"""
from __future__ import annotations

import re                                                                    # the shapes of a clicked string
from dataclasses import dataclass                                            # what a click names
from pathlib import PurePosixPath                                            # a folder's name, lexically
from typing import Iterable                                                  # the folders that hold a path

from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import (LINUX, folded, inner, is_absolute, is_placeless, join, rooted,  # a path's
                                 settled, split, tidy)                       # written forms

SESSION_FOLDER = "the session's folder"                                      # how a note names it: never `.`
NESTED_MOST = 128                                                            # folders looked in one level down, at most


class OutsideRoot(ValueError):
    """A path that does not lie inside the checkout it was asked for."""


@dataclass(frozen=True)
class Clicked:
    """What a Shift+click on the terminal's screen names."""
    kind: str                                                                # `path` or `url`
    value: str                                                               # the path as written, or the address


_PAIRS = {"(": ")", "[": "]", "{": "}", "<": ">", '"': '"', "'": "'", "`": "`"}  # opener → its closer
_CLOSERS = {closer: opener for opener, closer in _PAIRS.items()}             # closer → its opener
_TRAILING = ".,;:!?"                                                         # punctuation that ends a sentence
_CALL = re.compile(r"[^\W\d_]\w*\(([^()]*(?:\([^()]*\)[^()]*)*)\)?")          # `Update(src/a.py)`: a word, its brackets
_LINE_SUFFIX = re.compile(r"(.+?)(?::\d+(?:-\d+)?){1,2}")                    # `path:12`, `path:12:3` or `path:12-20`
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:(?!\d)")                      # `mailto:`, `file:`: not `a.py:12`
_WEB = re.compile(r"https?://[^/?#\s]+.*", re.IGNORECASE)                    # an address with a host


def _normal(path: object, host: str) -> str | None:
    """The lexical normal form of an absolute path (`..` and `.` folded; one leading slash, or a drive or a network
    folder on the system that has them), or None for anything that is not an absolute path there: empty, relative, with
    a NUL, not text."""
    if not isinstance(path, str) or "\x00" in path or not is_absolute(path, host):  # only absolute paths compare
        return None                                                          # never inside anything
    return settled(path, host)                                               # folded as text, one leading slash


def is_inside(root: str, path: str, host: str = LINUX) -> bool:
    """True when the absolute, already resolved `path` is `root` or lies under it. Compared segment by segment
    after folding `..` (so `/a/b2` is not under `/a/b`), as names compare on `host`; an empty or relative string is
    inside nothing."""
    base, target = _normal(root, host), _normal(path, host)                  # both folded
    if base is None or target is None:                                       # either is not an absolute path
        return False                                                         # inside nothing
    base, target = folded(base, host), folded(target, host)                  # as names compare there
    return target == base or target.startswith(base.rstrip("/") + "/")       # the root, or under it


def relative_to_root(root: str, path: str, host: str = LINUX) -> str:
    """`path` relative to `root`, with forward slashes (`""` for the root itself), in its own spelling. Raises
    `OutsideRoot`."""
    if not is_inside(root, path, host):                                      # outside, relative, empty
        raise OutsideRoot("outside the checkout")                            # never the root, nor a path resolved
    base, target = _normal(root, host), _normal(path, host)                  # both folded, both absolute
    return target[len(base.rstrip("/")) + 1:]                                # after the root and its slash; "" for it


def unreadable(path: str, error: OSError) -> OSError:
    """The same kind of error as `error`, its message in the app's own words naming `path` as it was asked
    (relative to the checkout or to the session's folder; the folder itself, `""`, is «the session's folder»): never
    the system's raw text, its error number and the absolute path it names. A command answers it as written."""
    if isinstance(error, FileNotFoundError):                                 # nothing there
        why = "no such file or folder in the checkout"                       # the common case
    elif isinstance(error, IsADirectoryError):                               # a folder asked as a file
        why = "a folder, not a file"                                         # as the file pane's note says it
    elif isinstance(error, NotADirectoryError):                              # a file asked as a folder
        why = "not a folder"                                                 # said
    elif isinstance(error, PermissionError):                                 # the system refuses the read
        why = "not readable here (permission refused)"                       # said
    else:                                                                    # a loop of links, an I/O error…
        why = f"could not be read ({(error.strerror or type(error).__name__).lower()})"  # the reason, no number
    return type(error)(f"{path or SESSION_FOLDER}: {why}")                   # the same kind, so callers still tell it


def _alone(text: str, mark: str) -> bool:
    """True when the bracket or quote `mark` has no partner in `text`: a quote counted an odd number of times, a
    bracket counted more often than its partner."""
    partner = _PAIRS.get(mark) or _CLOSERS[mark]                             # `(` ↔ `)`, `"` ↔ `"`
    if partner == mark:                                                      # a quote opens and closes alike
        return text.count(mark) % 2 == 1                                     # one is left alone
    return text.count(mark) > text.count(partner)                            # more of it than of its partner


def _trim_once(text: str) -> str:
    """One step of trimming: spaces, a surrounding pair, a trailing punctuation mark, one bracket or quote left alone
    at either end, or the word of a tool's line, `Update(…)`, for what stands between its brackets (its end may be cut
    off by a space: `Read(src/a.py · lines 1-40)`). A balanced `(…)` inside an address or a name stays (`…/Foo_(bar)`,
    `a(b).py`)."""
    text = text.strip()                                                      # spaces around
    if len(text) >= 2 and text[0] in _PAIRS and text[-1] == _PAIRS[text[0]]:  # `"…"`, `(…)`, `<…>`
        return text[1:-1]                                                    # the pair dropped
    if text and text[-1] in _TRAILING:                                       # `…/a.py,` or `…/a.py:`
        return text[:-1]                                                     # the mark dropped
    if text and text[-1] in _CLOSERS and _alone(text, text[-1]):             # `…/a.py)` with no `(`
        return text[:-1]                                                     # the closer dropped
    if text and text[0] in _PAIRS and _alone(text, text[0]):                 # `(…/a.py` with no `)`
        return text[1:]                                                      # the opener dropped
    called = _CALL.fullmatch(text)                                           # a word and one pair, closed at the end
    return called.group(1) if called and called.group(1) else text           # between them; `main()` stays as it is


def _trimmed(text: str) -> str:
    """`text` trimmed until no step changes it."""
    while True:                                                              # each step drops at least one character
        shorter = _trim_once(text)                                           # one step
        if shorter == text:                                                  # stable
            return text                                                      # done
        text = shorter                                                       # again


def clean_clicked(text: str, host: str = LINUX) -> Clicked | None:
    """The one clicked string as a path or an `http`/`https` address: surrounding quotes, brackets and trailing
    punctuation dropped, a tool's line read between its brackets, a line, its column or some lines (`:12`, `:12:3`,
    `:12-20`) cut from a path. None for anything else: nothing else is opened.

    What is left must hold no space or control character. An address of another scheme (`file:`, `mailto:`,
    `javascript:`) is None; `C:\\` is a drive, not a scheme, on the system that has drives. So is a text that must not
    even be looked up on `host` (`hostile_path.barred`). Any other string is returned as a path as written (in the inner
    form): whether it exists and lies inside the session's checkout is decided after resolving it on disk, never here."""
    if not isinstance(text, str):                                            # only text is ever clicked
        return None                                                          # nothing to open
    value = _trimmed(text)                                                   # quotes, brackets, punctuation off
    if not value or not value.isprintable() or any(c.isspace() for c in value):  # empty, a space, a control
        return None                                                          # not one path or one address
    if _WEB.fullmatch(value):                                                # `http://host…` or `https://host…`
        return Clicked("url", value)                                         # opened in the browser
    cut = _LINE_SUFFIX.fullmatch(value)                                      # `a.py:12:3`
    path = inner(cut.group(1) if cut else value, host)                       # the path, its position cut, in one form
    if _SCHEME.match(value) and not is_absolute(path, host):                 # any other scheme, and no drive's letter
        return None                                                          # nothing else is opened
    return None if barred(path, host) else Clicked("path", path)             # never looked up; or whatever it names


def outside_path(folder: str, path: str, home: str, host: str = LINUX) -> str | None:
    """`path` as the screen wrote it, made absolute without the disk: a leading `~/` read from `home`, an absolute
    path as it stands, anything else joined to `folder` (the session's shown folder). `..` is folded as text
    (`path_form.settled`), never through a link, and a leading `//` becomes `/` where it is no network folder, so the
    result names what the screen wrote, not where a link leads. `~` alone is not read (the page never sends it).

    None for the root and for a path directly under it (`/`, `/run`, `/tmp`): on a terminal's screen a lone slash is
    a separator and `/name` a slash command, never a path to show. None for `/name` too where a root is a drive's."""
    if path.startswith("~/"):                                                # the home's form
        full = join(home, path[2:], host=host)                               # under the home folder
    else:                                                                    # absolute, or the folder's
        full = join(folder, path, host=host)                                 # an absolute path stands
    full = settled(full, host)                                               # `.`, `..` and doubled slashes folded
    if is_placeless(full, host):                                             # `/usr/x`: on which drive is not said
        return None                                                          # never read from the current one
    return None if split(full, host)[0] == rooted("", full, host) else full  # the root or a name under it: none


def nested_path(path: str, host: str = LINUX) -> str | None:
    """The text a clicked path is read with once more, inside each folder directly under the session's shown folder,
    when it is not there from that folder: the path folded as text (`path_form.tidy`: a leading `./`, a doubled
    slash, a trailing slash and `a/..` gone), which is what is joined to each folder.

    None for a path that takes no second reading: empty, absolute, in the home's form (any leading `~`), the folder
    itself (`.`), or one that climbs (its folded text starts with `..`, so a name that begins with `..` is read once
    only too)."""
    if not path or path.startswith(("/", "~")) or is_absolute(path, host):   # nothing, absolute, or the home's form
        return None                                                          # read once only
    plain = tidy(path, host)                                                 # as text, never through a link
    if plain == "." or plain.startswith(".."):                               # the folder itself, or a climb
        return None                                                          # read once only
    return plain                                                             # joined to each folder


def one_holder(found: Iterable[tuple[str, str]]) -> str | None:
    """The one folder that holds a path, from `(folder's name, real path of <name>/<path>)` pairs: names that lead to
    the same real file count once (the first in name order stands for them). Exactly one file: its folder's name;
    none, or two different files or more: None (the first refusal stands)."""
    first: dict[str, str] = {}                                               # real file → the first name holding it
    for name, real in sorted(found):                                         # in name order (names are unique)
        first.setdefault(real, name)                                         # a second name of the same file: once
    return next(iter(first.values())) if len(first) == 1 else None          # exactly one, else none


def folder_name(cwd: str) -> str:
    """The last segment of a folder, for a row's second line; the root, or a path that ends in nothing, as written. A
    worktree that a CLI keeps in a hidden folder of the repository itself (`books/.<its own>/worktrees/note`) is called
    `books/…/note`: its own name alone would not say where it is."""
    parts = PurePosixPath(cwd).parts                                         # `/a/b/` → `/`, `a`, `b`
    if len(parts) > 4 and parts[-2] == "worktrees" and parts[-3].startswith("."):  # below a folder with a name
        return f"{parts[-4]}/…/{parts[-1]}"                                  # the repository, and which worktree
    return PurePosixPath(cwd).name or cwd                                    # `/a/b/` → `b`; `/` stays `/`


def program_name(program: str, host: str = LINUX) -> str:
    """A program's name without its folder, from its path as the environment gives it (`/usr/bin/zsh` → `zsh`)."""
    return PurePosixPath(inner(program, host)).name                          # the last name, whichever slash precedes it
