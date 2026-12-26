"""The end of a record that a CLI writes of a session, a JSON object on each line, read as turns (`model/turns`). Read
only, and never whole: one real conversation was 292 MB. Which lines tell what is the caller's (`tells`).

A line without its end is being written: until it is whole the session counts as at work.
"""
from __future__ import annotations

import json                                                                  # a line
import os                                                                    # the size at the open
from dataclasses import dataclass                                            # where a record ended
from pathlib import Path                                                     # the file
from typing import Callable, Iterable, Iterator, Mapping                     # what a line tells

from ade.model.turns import Event, Record, Told, record                      # the turns

WINDOWS = (256 * 1024, 1024 * 1024, 4 * 1024 * 1024, 16 * 1024 * 1024)       # bytes from the end, until the last turn is whole
Tells = Callable[[Mapping[str, object], bool], Iterable[Event]]              # a line, and whether it is after the mark


@dataclass(frozen=True)
class FileMark:
    """Where a record ended when it was read: what stands after it is new to whoever kept this."""
    path: str                                                                # the file, for a session may go on in another one
    size: int                                                                # its last whole line's end


def read_turns(path: Path, tells: Tells, mark: FileMark | None = None) -> Record:
    """The last turns that the file tells, the last one whole when it is no longer than the largest window. A prompt is
    fresh when it stands after `mark`; with none, no prompt is. Raises `OSError`. A plain function: for a thread."""
    after = mark.size if mark is not None and mark.path == str(path) else None  # another file's says nothing here
    with open(path, "rb") as handle:                                         # read only
        size = os.fstat(handle.fileno()).st_size                             # what is written later comes at the next read
        for window in WINDOWS:
            start = max(0, size - window)
            handle.seek(start)
            lines, end = _lines(handle.read(size - start), start)
            told = [event for at, line in lines for event in _told(line, tells, after is not None and at >= after)]
            found = record(told, FileMark(str(path), end))
            covered = after is None or start <= after                        # everything since the mark was seen
            if start == 0 or covered and len(found.turns) > 1:               # so the last turn began in this window
                break
    return found


def newest_lines(path: Path, window: int) -> Iterator[object]:
    """The lines within `window` bytes of the file's end, the newest first, each parsed as it is asked for. None for one
    that is no JSON: the last one while it is being written, the first one where the window cuts it. Raises `OSError`."""
    with open(path, "rb") as handle:                                         # read only
        size = os.fstat(handle.fileno()).st_size                             # what is written later comes at the next read
        start = max(0, size - window)
        handle.seek(start)
        pieces = handle.read(size - start).split(b"\n")
    if pieces and not pieces[-1]:                                            # after the last line's end: nothing
        pieces.pop()
    yield from map(_parsed, reversed(pieces))


def _lines(data: bytes, start: int) -> tuple[list[tuple[int, object]], int]:
    """Each whole line, parsed, with where it begins in the file, and where the last of them ends. None for one that is
    no JSON; the first is left out when the window may have cut it."""
    out, at = [], start
    pieces = data.split(b"\n")
    for number, piece in enumerate(pieces):
        begins, at = at, at + len(piece) + 1
        last = number == len(pieces) - 1                                     # nothing, or a line without its end
        if number == 0 and start > 0 or last and not piece:
            continue
        value = _parsed(piece)
        if last:                                                             # whole all the same, or being written
            return [*out, (begins, value if value is not None else _WRITING)], begins + (len(piece) if value else 0)
        out.append((begins, value))
    return out, start + len(data)


_WRITING = object()                                                          # a line whose end is not there yet


def _told(line: object, tells: Tells, fresh: bool) -> Iterator[Event]:
    """What one line tells."""
    if line is _WRITING:                                                     # nobody knows what it will say
        yield Event(Told.WORK)
    elif isinstance(line, Mapping):                                          # damaged, or no object: nothing
        yield from tells(line, fresh)


def _parsed(piece: bytes) -> object | None:
    """The line's value, or None."""
    try:
        return json.loads(piece)
    except ValueError:                                                       # cut, or no JSON
        return None
