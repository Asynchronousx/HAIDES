"""One conversation, one text, a name in each account's folder: the ONE place where the app writes in a folder of Claude
Code's, and only `<config folder>/projects/<a folder's name>/<a conversation's id>.jsonl`, with the files of its helpers
and of its saved results in the folder `<a conversation's id>` beside it, and what Claude Code keeps of it in two more folders
of that id: the copies of files it changed (`file-history`), which a rewind puts back, and its list of tasks (`tasks`).

An account finds a conversation by its id only under that name. So before a conversation goes on with another account
its text gets a second name there: a hard link, one text under both names, so that whatever either account writes the
other one has. Never a symbolic link: Claude Code renames one at a later return and begins an empty conversation in
its place (2.1.358). Where no hard link can be made (another volume, a file system without them) the text is copied,
and at each move the text that holds the other whole takes its place again.

**Nothing that a person said is lost here.** A text goes only when every line of it stands, at its place, in the one
that goes on, and it is replaced in one step, through a temporary name beside it. Two texts that both hold something
of their own are left as they are, both, and `TwoVersions` says so. Every function here blocks: `adapters/claude/same`
takes them off the event loop.
"""
from __future__ import annotations

import json                                                                  # whether a last line is whole
import os                                                                    # the names, the links
import re                                                                    # a conversation's id; a folder's name
import secrets                                                               # a temporary name that nobody has
from pathlib import Path                                                     # the files

from ade.adapters._moved import moved                                        # one name over another, in one step
from ade.model.same_conversation import Goes, goes_on                        # which text goes on

HISTORY, TASKS = "file-history", "tasks"                                     # what else it keeps of one, by its id
HIGHEST = ".highwatermark"                                                   # beside the tasks: the last number given
_TASK = re.compile(r"[0-9]{1,9}\.json|\.highwatermark")                      # a task; the highest number given so far
PROJECTS = "projects"                                                        # below an account's config folder
ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")              # a conversation's: nothing else is written
_PIECE = 1024 * 1024                                                         # compared, and copied, so much at a time
_NAME_MAX = 200                                                              # a longer folder's name ends in a hash


class TwoVersions(ValueError):
    """Each of the two texts holds something that the other one does not."""


def folder_name(cwd: str) -> str:
    """What Claude Code calls the folder `cwd` below `projects`: each sign that is no letter and no digit is a dash,
    and one beyond the first 65,536, such as an emoji, two."""
    return re.sub(r"[^A-Za-z0-9]", lambda sign: "-" * (1 + (sign[0] > "\uffff")), cwd)  # as JavaScript counts signs


def names_of(home: Path, conversation: str) -> tuple[Path, ...]:
    """Every name of the conversation in the account `home`, whichever folder it is under."""
    return tuple(sorted((home / PROJECTS).glob(f"*/{_checked(conversation)}.jsonl")))  # mostly one, or none


def orphans(home: Path, conversation: str) -> frozenset[str]:
    """What Claude Code put aside of the conversation there (`<id>.orphaned-…`), by name."""
    return frozenset(str(one) for one in (home / PROJECTS).glob(f"*/{_checked(conversation)}.orphaned-*"))


def looked(file: Path, home: Path) -> Goes:
    """Which text goes on, of `file` and every one that the account `home` has of it; nothing is written. `THERE` only
    when one text there holds this one. `TwoVersions` when neither does."""
    return _judged(file, home)[0]


def shared(file: Path, home: Path) -> bool:
    """Whether the account `home` has the conversation in `file` too, as one text or as one that holds the other."""
    if not names_of(home, file.stem):
        return False
    try:
        return looked(file, home) is not None
    except TwoVersions:                                                      # each went on by itself
        return False


def held(file: Path, home: Path) -> bool:
    """Whether a text that the account `home` has of the conversation holds every line of `file`."""
    _plain(file)
    return any(_one(file, one) or _holds(one, file) for one in names_of(home, file.stem))


def named(file: Path, home: Path, cwd: str) -> Path:
    """The text that goes on has its name in the account `home`, for a session in the folder `cwd`, and `file` is that
    text too; its name there. No other name of it is left in that account: Claude Code would find either."""
    target = _target(file, home, cwd)                                        # refused before anything is written
    goes, there = _judged(file, home)
    if goes is Goes.THERE:                                                   # it went on there: it holds this one
        _over(there, file)
    if not _one(file, target):
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)         # as Claude Code makes it
        _over(file, target)                                                  # new, or in place of one that `file` holds
    for name in names_of(home, file.stem):                                   # an older folder's, after a `/cd`
        here = os.path.samefile(name.parent, target.parent) or os.path.samefile(name.parent, file.parent)
        if not here and _holds(target, name):                                # one folder may answer to two spellings
            name.unlink()
    return target


def helped(file: Path, target: Path) -> int:
    """What the helpers of the conversation wrote, and its saved results (the folder of its id beside `file`), have a
    name beside `target` too: without them the account cannot send a word to a helper that ended before (2.1.358). Each
    file by the rule of a text; two that differ are both left. How many files there are."""
    here, there = file.with_suffix(""), target.with_suffix("")
    return _followed(here, there) + _followed(*_kept(file, target, HISTORY))


def _followed(here: Path, there: Path) -> int:
    """Every file below `here` has a name below `there` too; how many there are."""
    count = 0
    if here == there or here.is_symlink() or there.is_symlink():             # one folder; never through a link
        return 0
    for one in sorted(here.rglob("*")):                                      # `rglob` follows no link to a folder
        if one.is_symlink() or not one.is_file() or one.name.endswith(".tmp"):
            continue
        other, count = there / one.relative_to(here), count + 1
        if not other.is_symlink():
            other.parent.mkdir(parents=True, exist_ok=True, mode=0o700)      # as Claude Code makes it
            _agreed(one, other)
    return count


def listed(file: Path, target: Path) -> int:
    """The list of tasks as it stands in the account of `file`, the one that is left, copied to `target`'s: how many
    files. Before the session begins there, never after: from then on that one is the newer. Copies, for a task's file is
    written over. One that is there alone stays (`ended` says when it goes)."""
    here, there = _kept(file, target, TASKS)
    if here == there or here.is_symlink() or there.is_symlink() or not here.is_dir():
        return 0
    found = [one for one in sorted(here.iterdir())
             if _TASK.fullmatch(one.name) and one.is_file() and not one.is_symlink()]
    for one in found:
        other = there / one.name
        if not other.is_symlink():
            there.mkdir(parents=True, exist_ok=True, mode=0o700)
            _over(one, other, linked=False)
    return len(found)


def ended(file: Path, target: Path, aside: Path) -> int:
    """The tasks of `target`'s account that were all ended in `file`'s, the one that is left, set aside in the app's own
    folder `aside`, never deleted: how many. Claude Code takes a list away once every task of it is ended, and leaves the
    highest number it gave: only when that is so there, and the number is at least the highest one here, are these
    ones of that list. Else they stay."""
    left, here = _kept(file, target, TASKS)
    if left == here or left.is_symlink() or here.is_symlink() or not left.is_dir() or not here.is_dir():
        return 0
    old, highest = _numbered(here), left / HIGHEST
    if not old or _numbered(left) or highest.is_symlink() or not highest.is_file():
        return 0
    given = highest.read_text(encoding="utf-8").strip()
    if not given.isdecimal() or int(given) < max(old):
        return 0
    place = aside / f"{file.stem}-{secrets.token_hex(4)}"                    # never over those of an earlier time
    place.mkdir(parents=True, mode=0o700)
    for number, one in old.items():
        _copied(one, place / one.name)                                       # whole there, on the disk, before it goes
        one.unlink()
    return len(old)


def drop_aside(aside: Path, conversation: str) -> int:
    """What `ended` set aside of that conversation goes for good, by its person's word: how many tasks. Task by task,
    and never through a link: a folder that holds anything else stays, with that in it."""
    count = 0
    for place in sorted(aside.glob(f"{_checked(conversation)}-*")):
        if place.is_symlink() or not place.is_dir():
            continue
        for one in _numbered(place).values():
            one.unlink()
            count += 1
        if not any(place.iterdir()):
            place.rmdir()
    return count


def _numbered(folder: Path) -> dict[int, Path]:
    """The tasks of a list, by their numbers."""
    return {int(one.stem): one for one in folder.iterdir()
            if _TASK.fullmatch(one.name) and one.name != HIGHEST and one.is_file() and not one.is_symlink()}


def _kept(file: Path, target: Path, folder: str) -> tuple[Path, Path]:
    """What the two accounts keep of the conversation in that folder of theirs."""
    return tuple(one.parent.parent.parent / folder / _checked(one.stem) for one in (file, target))


def whole(file: Path, target: Path) -> bool:
    """Whether the two names still lead to one text, or, where the volume has no links, to one that holds the other."""
    try:
        _plain(file), _plain(target)
        return _one(file, target) or (not _linkable(file, target) and (_holds(target, file) or _holds(file, target)))
    except (OSError, ValueError):                                            # one is gone, or is no plain file
        return False


def _judged(file: Path, home: Path) -> tuple[Goes, Path | None]:
    """`looked`, and the text there that goes on in place of `file`."""
    _plain(file)
    others = [one for one in names_of(home, file.stem) if not _one(file, one)]
    if not others:                                                           # none there, or the same text
        return Goes.ONE, None
    verdicts = {goes_on(False, _holds(file, one), _holds(one, file)) for one in others}
    if verdicts == {Goes.HERE}:                                              # `file` holds each of them
        return Goes.HERE, None
    if len(others) == 1 and verdicts == {Goes.THERE}:                        # it went on there meanwhile
        return Goes.THERE, others[0]
    raise TwoVersions("neither text holds the other")


def _agreed(one: Path, other: Path) -> None:
    """One helper's file under both names, whichever holds the other; two that differ stay as they are."""
    if not other.exists() or (not _one(one, other) and _holds(one, other)):
        _over(one, other)
    elif not _one(one, other) and _holds(other, one):
        _over(other, one)


def _checked(conversation: str) -> str:
    """The id, or `ValueError`: no other name is ever written here."""
    if ID.fullmatch(conversation) is None:
        raise ValueError(f"not a conversation's id: {conversation!r}")
    return conversation


def _target(file: Path, home: Path, cwd: str) -> Path:
    """Its name there: under the folder in which the line is run. A folder's name that Claude Code cuts is taken from
    `file`, which it wrote itself."""
    name = folder_name(cwd)
    if len(name) > _NAME_MAX:                                                # cut, with a hash that is its own
        if not file.parent.name.startswith(name[:_NAME_MAX]):                # the text stands under another folder's
            raise ValueError("the folder's name is too long to find its conversations by")
        name = file.parent.name
    return home / PROJECTS / name / f"{_checked(file.stem)}.jsonl"


def _plain(file: Path) -> None:
    """`ValueError` for a symbolic link, or anything else that is no file: never followed, never replaced."""
    if file.is_symlink() or not file.is_file():
        raise ValueError(f"{file} is not a plain file")


def _one(file: Path, other: Path) -> bool:
    """Whether the two are names of one text."""
    if other.is_symlink():                                                   # it would lead to it, and break later
        raise ValueError(f"{other} is not a plain file")
    try:
        return os.path.samefile(file, other)
    except FileNotFoundError:                                                # no such name yet
        return False


def _holds(text: Path, other: Path) -> bool:
    """Whether every line of `other` stands in `text`, at its place: compared byte by byte, to the end. What `other` has
    after the end of its last line may be a line that was cut while it was written: that alone may be missing, and only
    in a file of lines."""
    with text.open("rb") as mine, other.open("rb") as its:
        while piece := its.read(_PIECE):                                     # the shorter one, piece by piece
            got = mine.read(len(piece))
            if got == piece:
                continue
            same = len(os.path.commonprefix((got, piece)))                   # they part here
            rest = piece[same:] + its.read(_PIECE)
            # a cut line alone
            return other.suffix == ".jsonl" and b"\n" not in rest and len(rest) < _PIECE and _cut(other)
    return True


def _cut(text: Path) -> bool:
    """Whether what stands after the last line's end is no whole line."""
    with text.open("rb") as handle:
        handle.seek(max(0, text.stat().st_size - 2 * _PIECE))
        last = handle.read().rpartition(b"\n")[2]
    try:
        json.loads(last)
    except ValueError:                                                       # half a line
        return True
    return False                                                             # whole, but for its end: it was said


def _linkable(file: Path, target: Path) -> bool:
    """Whether the two stand on one volume that has hard links: told by a link under a temporary name."""
    probe = _beside(target)
    try:
        os.link(file, probe)
    except OSError:
        return False
    probe.unlink()
    return True


def _over(text: Path, name: Path, linked: bool = True) -> None:
    """`name` leads to `text` from now on, in one step: a hard link, or a copy where none can be made, or is wanted."""
    beside = _beside(name)
    try:
        try:
            if not linked:
                raise OSError("a copy is wanted")
            os.link(text, beside)
        except OSError:                                                      # another volume; a system without them
            _copied(text, beside)
        moved(beside, name)                                                  # what it led to before is let go
    except BaseException:
        beside.unlink(missing_ok=True)                                       # nothing half made is left
        raise


def _copied(text: Path, beside: Path) -> None:
    """The text whole, for its person alone, on the disk before anything leads to it."""
    new = os.open(beside, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(new, "wb") as out, text.open("rb") as source:
        while piece := source.read(_PIECE):
            out.write(piece)
        out.flush()
        os.fsync(out.fileno())


def _beside(name: Path) -> Path:
    """A name that nobody has, in the same folder; Claude Code reads none that does not end in `.jsonl`."""
    return name.parent / f".{name.stem}.{secrets.token_hex(8)}.tmp"
