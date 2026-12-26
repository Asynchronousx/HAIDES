"""The lines of one file's diff. Pure. Split from `model/changes`: parsing a unified diff is a job
apart from sorting files into groups.
"""
from __future__ import annotations

import re                                                                    # a hunk's header
from dataclasses import dataclass                                            # a line, a file's diff

ADDED, REMOVED, CONTEXT = "+", "-", " "                                      # a line's kind


@dataclass(frozen=True)
class Line:
    """One line of a diff, with its numbers on both sides."""
    kind: str                                                                # ADDED, REMOVED or CONTEXT
    old: int | None                                                          # its number before; None for an added line
    new: int | None                                                          # its number after; None for a removed line
    text: str                                                                # without its marker and its line end


@dataclass(frozen=True)
class FileDiff:
    """What is shown for one file: its lines up to the cap, the cut stated, or a note instead of lines."""
    path: str                                                                # relative to the checkout's root
    lines: tuple[Line, ...]                                                  # empty when `note` says why
    cut: bool                                                                # True when the cap cut it
    note: str | None = None                                                  # «binary», «conflict», «submodule», …


_HUNK = re.compile(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")          # `@@ -a[,b] +c[,d] @@`
_MODES = re.compile(rb"^old mode \d{3}(\d{3})\nnew mode \d{3}(\d{3})$", re.M)  # `100644`, `100755`
EMPTY = "an empty file"                                                      # a new one that has no line


def _text(raw: bytes) -> str:
    """A line's text for the screen: UTF-8 (a bad byte shown as �), without the `\\r` of a CRLF line end."""
    text = raw.decode("utf-8", "replace")                                    # never fails
    return text[:-1] if text.endswith("\r") else text                        # the line end is not text


def _hunk_line(raw: bytes, old: int, new: int) -> Line:
    """One line inside a hunk, numbered: ` ` context, `-` removed, `+` added; an empty line is context whose
    leading space was lost. Anything else raises `ValueError`."""
    marker, text = raw[:1], _text(raw[1:])                                   # the marker, then the text
    if marker in (b" ", b""):                                                # on both sides
        return Line(CONTEXT, old, new, text)                                 # both numbers
    if marker == b"-":                                                       # only before
        return Line(REMOVED, old, None, text)                                # the old number
    if marker == b"+":                                                       # only after
        return Line(ADDED, None, new, text)                                  # the new number
    raise ValueError(f"git diff: unexpected line in a hunk {raw[:80]!r}")    # never skipped in silence


def lineless(raw: bytes) -> str:
    """What git's output says of a file of which no line changed: its mode did, or it is new and empty."""
    modes = _MODES.search(raw)
    if modes:                                                                # who may run it
        before, after = (mode.decode() for mode in modes.groups())
        return f"no line changed, only its mode: {before} → {after}"
    return EMPTY if b"\nnew file mode " in raw else "no line changed"


def parse_diff(raw: bytes) -> tuple[Line, ...]:
    """The lines of `git diff HEAD -- <path>` for one file: added, removed and context lines with their numbers;
    a deleted file is a file whose every line is removed.

    A hunk is read by the counts in its header, so a removed line that starts with `--` is never taken for a
    header. `\\ No newline at end of file` is no line. A binary file has no hunk and gives no line."""
    lines = raw.split(b"\n")                                                 # one line each
    if lines and lines[-1] == b"":                                           # the last line end
        lines.pop()                                                          # nothing after it
    out, old, new, left_old, left_new = [], 0, 0, 0, 0                       # lines; numbers; what the hunk still holds
    for line in lines:                                                       # in order
        if line.startswith(b"\\"):                                           # `\ No newline at end of file`
            continue                                                         # a note, not a line
        if left_old > 0 or left_new > 0:                                     # inside a hunk
            item = _hunk_line(line, old, new)                                # numbered
            out.append(item)                                                 # kept
            old, left_old = (old + 1, left_old - 1) if item.kind != ADDED else (old, left_old)  # the old side moves
            new, left_new = (new + 1, left_new - 1) if item.kind != REMOVED else (new, left_new)  # the new side moves
            continue                                                         # the next line
        header = _HUNK.match(line)                                           # a hunk's header, or a file header
        if header:                                                           # `@@ -a,b +c,d @@`
            old, new = int(header[1]), int(header[3])                        # where each side starts
            left_old = int(header[2]) if header[2] is not None else 1        # `-a` alone means one line
            left_new = int(header[4]) if header[4] is not None else 1        # `+c` alone means one line
    return tuple(out)                                                        # every line of every hunk


def untracked_as_added(text: str) -> tuple[Line, ...]:
    """An untracked file, for which git prints nothing: every line of the file as added. Lines end at
    `\\n` (a `\\r` before it is dropped); a last line without a line end is still a line."""
    pieces = text.split("\n") if text else []                                # an empty file has no line
    if pieces and pieces[-1] == "":                                          # the last line end
        pieces.pop()                                                         # nothing after it
    return tuple(Line(ADDED, None, n, p[:-1] if p.endswith("\r") else p) for n, p in enumerate(pieces, 1))


def cap_lines(lines: tuple[Line, ...], max_lines: int, max_bytes: int) -> tuple[tuple[Line, ...], bool]:
    """The lines up to whichever cap is reached first, and whether anything was cut. A line weighs its text in
    UTF-8 plus one byte for its line end; the line that would pass `max_bytes` is the first one cut."""
    kept, weight = [], 0                                                     # what is shown, its bytes
    for line in lines:                                                       # in order
        size = len(line.text.encode("utf-8", "replace")) + 1                 # text and line end
        if len(kept) >= max_lines or weight + size > max_bytes:              # either cap reached
            break                                                            # the rest is cut
        kept.append(line)                                                    # shown
        weight += size                                                       # counted
    return tuple(kept), len(kept) < len(lines)                               # the lines, and whether any were cut
