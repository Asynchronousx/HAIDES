"""Picture files made here, for the tests and the scene `file_pane`: three small real ones (a JPEG, a GIF of two frames,
a WebP, each 96 × 60, the same made-up drawing), a PNG painted from its size, and headers that say what a test wants said.
Nothing here is anybody's picture.
"""
from __future__ import annotations

import base64                                                                # the three real ones
import struct                                                                # numbers of a header
import zlib                                                                  # a PNG's pixels, its checksums
from typing import Callable                                                  # one pixel's colour

JPEG = base64.b64decode("""
/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABQODxIPDRQSEBIXFRQYHjIhHhwcHj0sLiQySUBMS0dARkVQWnNiUFVtVkVGZIhlbXd7gYKBTmCNl4x9
lnN+gXz/2wBDARUXFx4aHjshITt8U0ZTfHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHz/wAARCAA8AGAD
ASIAAhEBAxEB/8QAGQABAQEBAQEAAAAAAAAAAAAAAAUEBgID/8QAMxAAAQICBQoFBAMAAAAAAAAAAAEDAhEEBRIVohQ0Q1NjgYKxweEGMUGS0SI1
RLITIVH/xAAaAQADAQEBAQAAAAAAAAAAAAAAAgMBBAUG/8QAIhEAAwACAAYDAQAAAAAAAAAAAAECAxEEEhQyM1ETMXFB/9oADAMBAAIRAxEAPwDm
wDVQqHldv67FmXpOczUtiVSlbZlBTujb4O4ujb4O43JRHqcXsmAp3Rt8HcXRt8HcOSg6nF7JgPrRmcofhatWbU/7lP0N10bfB3MUt/Q95Yh6pkwF
O6Nvg7i6Nvg7m8lCdTi9kwGqm0PJLH127U/SUpGUVrRaaVLaBTqbTcPUmFOptNw9Ro7iPE+Jnmm0x9qlRwNuShSUkkn+HwvGla3CnwKyz5zdyQyg
29m48cOE2l9Gq8aVrcKfBWoTkTtFgjcWcSzmu858u1bmLe/mo0NtkOKiZhNL+kyrc+b38lLpzMMUUESRQRLCqeqLI+mUv65z3qZNaQ+bA8lbTOiB
zuUv65z3qMpf1znvUb5ER6OvZurnQ8XQmHqNxxyX8kcUUvK0s5HknT29nZijkhSCnU2m4epMKdTabh6mx3CcT4mZqyz5zdyQynQOUNh2NY3G5xL5
rNTxd1F1WJfkZw2yMcVEyk0yEXatzFvfzUXdRdViX5Pu23C1AkDaShTyQaZaZLPnnJOkSKo+5M8X6qdMczVH3Jni/VTpjyuJ71+H0XDdj/QADmOk
jeIfx+LoRS14h/H4uhFPSweNHm5/IwACxAAAAAAAAAAAAAAAAAD/2Q==""")
GIF = base64.b64decode("""
R0lGODlhYAA8AIEAAPqQPBS4uCAoKgAAACH/C05FVFNDQVBFMi4wAwEAAAAh+QQAPAAAACwAAAAAYAA8AAAI/wAFCBxIsKDBgwgTKlzIsKHDhxAj
SpxIsaLFixgzatzIsaPHjyBDihxJsqTJkyhTqlzJsqXLlyQDyJxJs6bNmzgN4tzJcybGnkCD6gxKVObPokhpDk3a8yhTpEuf5rwoFWrBqjudYm16
datNrUap1ozqNazFr2KVdi3rM23bs2PXsg0Alq5bswPnvq2IFq5agnrxUuzLNy7gwHUTy2Wr2O9emAgJDzYMOTLlyX8rH5Q8kbPmvJc7h/4s0HNE
059RP1RdmXVDzgBiy55Nu7bt2I0LZxZ4u7dv2bkxPxbwu7jt4KJ3EzfOHPddu44FL29uHLlE2NSrP0eeXXt06LqHd0svbv106PG/y0PEjv523cDg
ebd3/xy+wfn0v9sviP94fcT89UfbewASJOCA/+l134HAkebggxBGKOGEFFZo4YUYZqjhhhx26CGEAQEAIfkEATwAAwAsDAAMAEgAJACB+pA8FLi4
ICgqAAAACP8ABwgcSLCgwYMCBShcGKChQ4QQI0qcGHEhQ4cNKWrcyDGhRQEYM3YcSbLgR5AhS6okeTJkgJUwN7ZMGVOiy5s4Hc7EeLKnz4UTcwoN
uVPnz6MWgw5dWrQh0qcClC4V2jQAVKRSp+KsevVoVq0uuXb1+RUsz49hx/Y0eDJm1Zhpk8J8CzMu0Lloaa60q9BtXoxwiX70a9Fl4LNyV9LdKzix
ysUqXQKYTLmy5cuYJ4tV+9dh5s+gKW/mfBFj6NOYR5NGaRq1a82dna4u7fm1a9WkJdtGjZuz7t2he6v9Dfyz8LHEi6eObXW2wuTKLR/vCj26aOZm
tVrPXDX71O3LC3sUzw7+cvfxQstLx44+p/rK59vfDAgAOw==""")
WEBP = base64.b64decode(
    "UklGRkgAAABXRUJQVlA4TDwAAAAvX8AOAAY1kaQwdl4uchCYoUqVWDCRGED+iF0CgcQnhsHH6/8EIK8ou6TETp4+JHxXdd00dMnXJ3s3/Jw=")
SIDES = (96, 60)                                                             # of the three


def chunk(name: bytes, data: bytes) -> bytes:
    """One chunk of a PNG: its length, its name, its bytes, their checksum."""
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))  # as written


def png(width: int, height: int, colour: Callable[[int, int], bytes] | None = None, after: bytes = b"") -> bytes:
    """A PNG that says `width` × `height`: painted by `colour(x, y)` (red, green, blue, how much it covers), or with no
    pixels in it; `after`, chunks between its header and them."""
    rows = b"" if colour is None else b"".join(b"\0" + b"".join(colour(x, y) for x in range(width)) for y in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)           # eight bits, four values a pixel
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + after + chunk(b"IDAT", zlib.compress(rows, 9))
            + chunk(b"IEND", b""))                                           # whole


def segment(marker: int, data: bytes) -> bytes:
    """One segment of a JPEG: its marker, its length, its bytes."""
    return bytes([0xFF, marker]) + struct.pack(">H", len(data) + 2) + data   # the length counts itself


def frame(width: int, height: int, marker: int = 0xC0) -> bytes:
    """The header of a JPEG's frame: `width` × `height`."""
    return segment(marker, struct.pack(">BHHB", 8, height, width, 3) + bytes(9))  # eight bits, three colours


def exif(orientation: int, order: str = ">", before: int = 0) -> bytes:
    """A camera's notes: how it was held, after `before` other notes; its numbers in the order given."""
    tags = [(0x0100 + n, 0) for n in range(before)] + [(0x0112, orientation)]  # sorted, as a camera writes them
    notes = b"".join(struct.pack(order + "HHIHH", tag, 3, 1, value, 0) for tag, value in tags)  # each a short number
    head = (b"MM" if order == ">" else b"II") + struct.pack(order + "HI", 42, 8)  # its order; where the notes start
    return segment(0xE1, b"Exif\0\0" + head + struct.pack(order + "H", len(tags)) + notes + bytes(4))


def jpeg(*segments: bytes) -> bytes:
    """A JPEG of those segments, up to where its pixels would start."""
    return b"\xff\xd8" + b"".join(segments) + segment(0xDA, bytes(10))       # no pixels follow


def gif(screen: tuple[int, int], *frames: tuple[int, int, int, int], colours: int = 0) -> bytes:
    """A GIF of one screen and its frames, each `(left, top, width, height)`; a frame has its own table of `colours`
    (a power of two) when given."""
    flags, table = (0x80 | colours.bit_length() - 2, bytes(3 * colours)) if colours else (0, b"")  # its own colours
    note = b"\x21\xf9\x04\0\0\0\0\0"                                         # how long a frame stays
    parts = [note + b"\x2c" + struct.pack("<4H", *place) + bytes([flags]) + table + b"\x02\x02\x4c\x01\0" for place in frames]
    return b"GIF89a" + struct.pack("<HH", *screen) + b"\x80\0\0" + bytes(6) + b"".join(parts) + b"\x3b"  # two colours


def riff(*chunks: tuple[bytes, bytes]) -> bytes:
    """A WebP of those chunks, each with its name and its bytes."""
    body = b"".join(name + struct.pack("<I", len(data)) + data + b"\0" * (len(data) % 2) for name, data in chunks)
    return b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + body       # its length counts the name


def canvas(width: int, height: int) -> tuple[bytes, bytes]:
    """A WebP's canvas."""
    return b"VP8X", bytes(4) + struct.pack("<I", width - 1)[:3] + struct.pack("<I", height - 1)[:3]  # one less each


def lossy(width: int, height: int) -> tuple[bytes, bytes]:
    """A WebP's lossy picture, its header alone."""
    return b"VP8 ", b"\0\0\0\x9d\x01\x2a" + struct.pack("<HH", width, height) + bytes(10)  # after its start code


def lossless(width: int, height: int) -> tuple[bytes, bytes]:
    """A WebP's lossless picture, its header alone."""
    return b"VP8L", b"\x2f" + struct.pack("<I", width - 1 | height - 1 << 14) + bytes(10)  # 14 bits each


def moving(width: int, height: int, held: tuple[bytes, bytes]) -> tuple[bytes, bytes]:
    """One frame of a moving WebP that says `width` × `height`, with the picture `held` in it."""
    name, data = held                                                        # its own chunk
    place = bytes(6) + struct.pack("<I", width - 1)[:3] + struct.pack("<I", height - 1)[:3] + bytes(4)  # at the corner
    return b"ANMF", place + name + struct.pack("<I", len(data)) + data       # the frame's head, then the picture
