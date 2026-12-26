"""What a picture file is, by its own bytes, never by its name: PNG, JPEG, GIF or WebP, and how many pixels it is wide
and high. Pure, and total: any bytes give a `Picture` or None.

The browser draws the picture from the same bytes, so a header that lies is looked for where the browser would find the
truth: a JPEG's frame by walking its segments (a thumbnail inside one of them has a frame of its own), every frame of a
GIF (each may be larger than its screen), a WebP's canvas and what is drawn on it. `pixels` is the largest of them: what
the browser may have to hold at once.
"""
from __future__ import annotations

from typing import NamedTuple                                                # a picture's facts

PICTURE_MAX_BYTES = 10 * 2 ** 20                                             # a larger file is not shown
PICTURE_MAX_PIXELS = 50_000_000                                              # a larger picture is not shown: 200 MB drawn
HEAD_BYTES = 16                                                              # enough to know which picture a file is
PNG, JPEG, GIF, WEBP = "image/png", "image/jpeg", "image/gif", "image/webp"  # the four kinds, as a browser names them
_SIDEWAYS = range(5, 9)                                                      # EXIF: the picture lies on its side
_ORIENTATION = 0x0112                                                        # its tag
_FRAMES = {*range(0xC0, 0xD0)} - {0xC4, 0xC8, 0xCC}                          # the JPEG markers that open a frame
_ALONE = {0x01, *range(0xD0, 0xD9)}                                          # those with nothing after them


class Picture(NamedTuple):
    """A picture: its kind; its width and height as it is drawn; the pixels of its largest frame."""
    kind: str
    width: int
    height: int
    pixels: int


def kind_of(head: bytes) -> str | None:
    """Which of the four a file is, by its first bytes (`HEAD_BYTES` are enough); None for any other file."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):                                # the signature
        return PNG                                                           # whatever its name
    if head.startswith(b"\xff\xd8\xff"):                                     # its start, then a marker
        return JPEG                                                          # whatever its name
    if head.startswith((b"GIF87a", b"GIF89a")):                              # its two versions
        return GIF                                                           # whatever its name
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":                   # a RIFF file of this kind
        return WEBP                                                          # whatever its name
    return None                                                              # not a picture the pane shows


def picture_of(data: bytes) -> Picture | None:
    """The picture `data` is; None when it is none of the four, or when its size cannot be read."""
    kind = kind_of(data)                                                     # by its first bytes
    if kind is None:                                                         # another file
        return None                                                          # nothing to say
    width, height, pixels = _MEASURES[kind](data)                            # as its header says
    return Picture(kind, width, height, pixels) if width > 0 and height > 0 else None  # a side of 0: not read


def in_words(width: int, height: int, size: int) -> str:
    """What stands under a picture: its two sides, then how much the file holds (`1280 × 800, 245 KB`)."""
    return f"{width} × {height}, {size_in_words(size)}"                     # sides in pixels


def size_in_words(size: int) -> str:
    """A file's size as a person reads it: bytes, then whole KB, then MB with one figure after the point; 1 KB is
    1,024 bytes, as wherever the app says one."""
    if size < 2 ** 10:                                                       # very small
        return f"{size} bytes"                                               # counted
    if size < 1000 * 2 ** 10:                                                # up to three figures
        return f"{round(size / 2 ** 10)} KB"                                 # whole
    return f"{size / 2 ** 20:.1f} MB"                                        # `1.2 MB`


def _png(data: bytes) -> tuple[int, int, int]:
    """The header chunk, the first in the file: every other size in it must be inside this one."""
    if data[12:16] != b"IHDR" or len(data) < 24:                             # another chunk first, or cut
        return 0, 0, 0                                                       # not read
    width, height = int.from_bytes(data[16:20]), int.from_bytes(data[20:24])  # the two sides
    return width, height, width * height                                     # one frame


def _jpeg(data: bytes) -> tuple[int, int, int]:
    """The first frame's header, found from segment to segment as a decoder finds it: bytes between two segments are
    passed over, what stands inside one (an EXIF thumbnail) is not looked at. The sides are swapped when the EXIF says
    that the picture lies on its side."""
    at, sideways = 2, False                                                  # after the start; as it is stored
    while (at := data.find(b"\xff", at)) >= 0:                               # the next marker
        while data[at:at + 1] == b"\xff":                                    # any number of them before it
            at += 1                                                          # the marker's own byte
        marker, body = data[at] if at < len(data) else 0xD9, at + 1          # which one; what follows it
        if marker in (0xD9, 0xDA):                                           # the end, or the pixels, with no frame before
            break                                                            # not read
        if marker == 0 or marker in _ALONE:                                  # no marker, or one with nothing after it
            at = body                                                        # the next one
            continue                                                         # looked for
        if marker in _FRAMES:                                                # the frame: length, depth, height, width
            height, width = int.from_bytes(data[body + 3:body + 5]), int.from_bytes(data[body + 5:body + 7])
            return (height, width, width * height) if sideways else (width, height, width * height)
        if marker == 0xE1 and data[body + 2:body + 8] == b"Exif\0\0":        # the camera's own notes
            sideways = _sideways(data[body + 8:body + int.from_bytes(data[body:body + 2])])  # how it was held
        at = body + max(int.from_bytes(data[body:body + 2]), 2)              # after the segment
    return 0, 0, 0                                                           # no frame


def _sideways(exif: bytes) -> bool:
    """Whether an EXIF block says that the picture lies on its side: its first directory's orientation, 5 to 8."""
    order = {b"II": "little", b"MM": "big"}.get(exif[:2])                    # how its numbers are written
    if order is None:                                                        # not an EXIF block
        return False                                                         # as it is stored
    number = lambda at, size: int.from_bytes(exif[at:at + size], order)      # one number of it
    first = number(4, 4)                                                     # its first directory
    for at in range(first + 2, min(first + 2 + 12 * number(first, 2), len(exif)), 12):  # each tag inside the block
        if number(at, 2) == _ORIENTATION:                                    # the one asked for
            return number(at + 8, 2) in _SIDEWAYS                            # its value
    return False                                                             # not said


def _gif(data: bytes) -> tuple[int, int, int]:
    """The screen, made larger when the first frame does not fit in it, as a browser does; and the largest frame: each is
    looked at, to its far corner."""
    if len(data) < 13:                                                       # cut
        return 0, 0, 0                                                       # not read
    side = lambda at: int.from_bytes(data[at:at + 2], "little")              # one side, or one place
    table = lambda flags: 3 * 2 ** ((flags & 7) + 1) if flags & 0x80 else 0  # the bytes of its colours
    width, height = side(6), side(8)                                         # the screen
    most, at = 0, 13 + table(data[10])                                       # the largest frame so far; the first block
    while at + 10 < len(data) and data[at] in (0x21, 0x2C):                  # a note, or a frame
        if data[at] == 0x2C:                                                 # a frame: place, size, colours
            right, bottom = side(at + 1) + side(at + 5), side(at + 3) + side(at + 7)  # its far corner
            if not most:                                                     # the first one
                width, height = max(width, right), max(height, bottom)       # the picture holds it whole
            most = max(most, right * bottom)                                 # so far
            at += 11 + table(data[at + 9])                                   # its first piece of pixels
        else:                                                                # a note
            at += 2                                                          # its first piece
        while at < len(data) and data[at]:                                   # each piece says its own length
            at += data[at] + 1                                               # the next one
        at += 1                                                              # after the empty one
    return width, height, max(width * height, most)                          # what is drawn; what is held


def _webp(data: bytes) -> tuple[int, int, int]:
    """The canvas when it has one, else its one frame; and the largest frame, each looked at."""
    canvas, frames, at = None, [], 12                                        # nothing read; the first chunk
    while at + 8 <= len(data):                                               # each chunk: a name, a length, its bytes
        name, body = data[at:at + 4], at + 8                                 # which one; where it starts
        if name == b"VP8X":                                                  # the canvas
            canvas = canvas or (_three(data, body + 4), _three(data, body + 7))  # its two sides
        elif name == b"ANMF":                                                # one frame of a moving picture
            frames += [(_three(data, body + 6), _three(data, body + 9)), _still(data, body + 16)]  # as said, as held
        elif name in (b"VP8 ", b"VP8L"):                                     # the picture
            frames.append(_still(data, at))                                  # its own header
        size = int.from_bytes(data[at + 4:at + 8], "little")                 # its length
        at = body + size + size % 2                                          # chunks start at even places
    width, height = canvas or (frames[0] if frames else (0, 0))              # what is drawn
    return width, height, max([width * height, *(w * h for w, h in frames)])  # what is held


def _three(data: bytes, at: int) -> int:
    """One side of a canvas or a frame: three bytes, one less than it is."""
    return int.from_bytes(data[at:at + 3], "little") + 1                     # from 1


def _still(data: bytes, at: int) -> tuple[int, int]:
    """The two sides a WebP picture's own chunk says, at `at`: lossy (`VP8 `) or lossless (`VP8L`); 0 for any other."""
    name, body = data[at:at + 4], at + 8                                     # which one; where it starts
    if name == b"VP8 " and data[body + 3:body + 6] == b"\x9d\x01\x2a":       # a key frame's start
        return tuple(int.from_bytes(data[n:n + 2], "little") & 0x3FFF for n in (body + 6, body + 8))  # 14 bits each
    if name == b"VP8L" and data[body:body + 1] == b"\x2f":                   # its signature
        bits = int.from_bytes(data[body + 1:body + 5], "little")             # 14 bits, then 14 more
        return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1                # one less than each is
    return 0, 0                                                              # neither


_MEASURES = {PNG: _png, JPEG: _jpeg, GIF: _gif, WEBP: _webp}                 # one a kind
