"""The icon files of the systems whose app is built natively, made at each build from the approved set
(`packaging/icons/set`, and `large/` for the one size beyond it) and never drawn again: every picture in them is one of
the set's own, so that the sizes drawn by hand (16, 24 and 32 px) are the ones a person sees.

- `ico(pictures)`: one file with every size, as Microsoft describes the format («ICO», the header `ICONDIR`, an entry a
  picture): up to 128 px as a bitmap of 32 bits with its mask, which every reader takes; 256 px as the PNG it is.
- `iconset(icons, to)`: a folder of PNGs under the names Apple's `iconutil` wants (`icon_<n>x<n>[@2x].png`); that
  program, which comes with the system, makes the `.icns` of it.

Standard library only; the pictures are 8-bit RGBA, not interlaced, as `tests/shots/icons.py` makes them.
"""
from __future__ import annotations

import struct                                                                # the headers
import zlib                                                                  # a picture's data
from pathlib import Path                                                     # the set
from typing import Sequence                                                  # the pictures

ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)                                   # all a program's icon is asked for
WHOLE = 256                                                                  # from this size on, the PNG itself
# A name in the folder `iconutil` reads → the picture's side in pixels: `@2x` is twice the size in its name
ICONSET = {"icon_16x16": 16, "icon_16x16@2x": 32, "icon_32x32": 32, "icon_32x32@2x": 64, "icon_128x128": 128,
           "icon_128x128@2x": 256, "icon_256x256": 256, "icon_256x256@2x": 512, "icon_512x512": 512,
           "icon_512x512@2x": 1024}
SIGNATURE = b"\x89PNG\r\n\x1a\n"                                             # how a PNG begins


def picture(icons: Path, side: int) -> bytes:
    """The PNG of `side` pixels, from the set or from the size beyond it."""
    folder = "large" if side > 512 else "set"                                # the set ends at 512
    return (icons / folder / f"{side}x{side}.png").read_bytes()              # as approved


def chunks(png: bytes) -> "list[tuple[bytes, bytes]]":
    """A PNG's chunks: (type, data), in order."""
    if not png.startswith(SIGNATURE):                                        # another file
        raise ValueError("not a PNG")                                        # said
    found, at = [], len(SIGNATURE)                                           # past the signature
    while at < len(png):                                                     # each chunk
        length, kind = struct.unpack(">I4s", png[at:at + 8])                 # its length, its type
        found.append((kind, png[at + 8:at + 8 + length]))                    # its data
        at += 12 + length                                                    # past its checksum
    return found                                                             # in order


def pixels(png: bytes) -> "tuple[int, list[bytes]]":
    """The side of a square picture and its rows of RGBA, from the top."""
    parts = chunks(png)                                                      # the header, the data
    width, height, depth, colour, _c, _f, interlaced = struct.unpack(">IIBBBBB", parts[0][1])  # its first chunk
    if (depth, colour, interlaced) != (8, 6, 0) or width != height:          # not what the set holds
        raise ValueError("a picture of the set is 8-bit RGBA, square, not interlaced")  # said
    raw = zlib.decompress(b"".join(data for kind, data in parts if kind == b"IDAT"))  # the filtered rows
    rows, above, step = [], bytes(width * 4), width * 4 + 1                  # a row: its filter, then its bytes
    for y in range(height):                                                  # from the top
        above = _unfiltered(raw[y * step], raw[y * step + 1:(y + 1) * step], above)  # by the row above it
        rows.append(above)                                                   # as drawn
    return width, rows                                                       # the picture


def _unfiltered(kind: int, line: bytes, above: bytes) -> bytes:
    """One row with its filter undone (the PNG specification's five, 4 bytes a pixel)."""
    out = bytearray(line)                                                    # changed from the left
    for i in range(len(out)):                                                # each byte
        left, up = out[i - 4] if i >= 4 else 0, above[i]                     # its neighbours
        corner = above[i - 4] if i >= 4 else 0                               # above the left one
        if kind == 4:                                                        # the nearest of the three
            guess = left + up - corner                                       # the plane through them
            near = min((abs(guess - left), 0, left), (abs(guess - up), 1, up), (abs(guess - corner), 2, corner))
            out[i] = (out[i] + near[2]) & 0xFF                               # the first of two as near
        else:                                                                # none, left, up, their mean
            out[i] = (out[i] + (0, left, up, (left + up) // 2)[kind]) & 0xFF  # added back
    return bytes(out)                                                        # as drawn


def bitmap(png: bytes) -> bytes:
    """A picture as an icon file holds a small one: a bitmap header, its rows from the bottom as BGRA, then the mask
    (a bit for each pixel that is not seen, each row filled to four bytes)."""
    side, rows = pixels(png)                                                 # RGBA, from the top
    colours = b"".join(bytes(row[i + j] for i in range(0, len(row), 4) for j in (2, 1, 0, 3)) for row in reversed(rows))
    width = (side + 31) // 32 * 4                                            # a mask's row, in bytes
    mask = b"".join(int("".join("0" if row[i + 3] else "1" for i in range(0, len(row), 4)).ljust(width * 8, "0"), 2)
                    .to_bytes(width, "big") for row in reversed(rows))       # by the alpha alone
    # Its size, twice the height (the colours, the mask), one plane, 32 bits, not compressed
    header = struct.pack("<IiiHHIIiiII", 40, side, side * 2, 1, 32, 0, len(colours) + len(mask), 0, 0, 0, 0)
    return header + colours + mask                                           # one picture of the file


def ico(pictures: "Sequence[bytes]") -> bytes:
    """The icon file that holds `pictures`, PNGs, the smallest first."""
    entries, bodies, at = [], [], 6 + 16 * len(pictures)                     # after the header and the entries
    for png in pictures:                                                     # each size
        side = struct.unpack(">I", png[16:20])[0]                            # from its header
        body = png if side >= WHOLE else bitmap(png)                         # the largest as it is
        entries.append(struct.pack("<BBBBHHII", side % 256, side % 256, 0, 0, 1, 32, len(body), at))  # 256 is 0
        bodies.append(body)                                                  # in the same order
        at += len(body)                                                      # where the next one begins
    return struct.pack("<HHH", 0, 1, len(pictures)) + b"".join(entries) + b"".join(bodies)  # an icon, so many


def program_icon(icons: Path, to: Path) -> Path:
    """`to`, the icon file of a program, from the set under `icons`."""
    to.write_bytes(ico([picture(icons, side) for side in ICO_SIZES]))        # every size
    return to                                                                # for the builder and the freezer


def iconset(icons: Path, to: Path) -> Path:
    """The folder `to` (its name ends in `.iconset`), filled with the set's pictures under the names wanted."""
    to.mkdir(parents=True, exist_ok=True)                                    # the build's own
    for name, side in ICONSET.items():                                       # each name
        (to / f"{name}.png").write_bytes(picture(icons, side))               # the set's own bytes
    return to                                                                # for `iconutil`
