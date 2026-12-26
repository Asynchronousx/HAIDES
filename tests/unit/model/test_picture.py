"""`model.picture`: what a picture file is by its own bytes, and how large, read where a browser reads it. Hostile files
are half of it: a header that says less than the file holds, a size no memory has, a file cut anywhere, a megabyte
written against the reader."""
import random                                                                # bytes of no kind

import pytest                                                                # cases

from ade.model.picture import (GIF, HEAD_BYTES, JPEG, PNG, WEBP, Picture, in_words, kind_of,  # under test
                               picture_of)
from tests.unit.model import picture_rig as rig                              # files made for it


@pytest.mark.parametrize("data, kind", [(rig.JPEG, JPEG), (rig.GIF, GIF), (rig.WEBP, WEBP), (rig.png(96, 60), PNG)])
def test_the_four_kinds_and_their_sides(data, kind):
    """Three files a real program wrote, and one painted here. Would catch: a kind missed, its sides swapped."""
    assert kind_of(data[:HEAD_BYTES]) == kind                                # the first bytes are enough
    assert picture_of(data) == Picture(kind, 96, 60, 96 * 60)                # as they were made


@pytest.mark.parametrize("data", [
    b"", b"\x89PNG", b"<svg xmlns='http://www.w3.org/2000/svg' onload='x()'/>", b"RIFF\0\0\0\0WAVE", b"BM", b"\0\0\x01\0",
    b"II*\0", b"\0\0\0\x20ftypavif", b"\0\0\0\x18ftypheic", b"%PDF-1.7", b"\x7fELF", b"GIF88a\1\0\1\0", b"\xff\xd8", b"text"])
def test_any_other_file_is_no_picture(data):
    """SVG, which can hold a script, first. Would catch: a kind by a name, or a file a browser would not draw."""
    assert kind_of(data) is None and picture_of(data) is None                # said as today


@pytest.mark.parametrize("data, sides, pixels", [
    (rig.jpeg(rig.segment(0xE1, b"Exif\0\0" + rig.jpeg(rig.frame(8, 8))), rig.frame(4000, 3000)), (4000, 3000), 12e6),
    (rig.jpeg(rig.segment(0xFE, b"\xff\xc0\0\x11\x08\0\x01\0\x01"), rig.frame(700, 500)), (700, 500), 35e4),
    (rig.jpeg(rig.segment(0xFE, b"a"), b"\0\1\2", b"\xff\xff\xff", rig.frame(700, 500)), (700, 500), 35e4),
    (rig.jpeg(b"\xff\x01", b"\xff\xd3", b"\xff\0", rig.frame(700, 500)), (700, 500), 35e4),
    (rig.jpeg(rig.segment(0xC4, b"\0" * 20), rig.segment(0xC8, b"\0" * 20), rig.frame(700, 500, 0xC2)), (700, 500), 35e4),
    (rig.jpeg(rig.frame(700, 500), rig.frame(8, 8)), (700, 500), 35e4),
    (rig.gif((10, 10), (0, 0, 9000, 9000)), (9000, 9000), 81e6), (rig.gif((50, 50), (40, 40, 120, 20)), (160, 60), 9600),
    (rig.gif((0, 0), (0, 0, 120, 40)), (120, 40), 4800), (rig.gif((10, 10), (0, 0, 10, 10), (8000, 7000, 1000, 1000)), (10, 10), 72e6),
    (rig.gif((10, 10), (0, 0, 10, 10), (0, 0, 9000, 9000), colours=256), (10, 10), 81e6),
    (rig.riff(rig.canvas(10, 10), rig.lossy(9000, 9000)), (10, 10), 81e6), (rig.riff(rig.canvas(9000, 9000), rig.lossy(10, 10)), (9000, 9000), 81e6),
    (rig.riff(rig.canvas(10, 10), (b"ICCP", b"odd"), rig.lossless(9000, 9000)), (10, 10), 81e6),
    (rig.riff(rig.canvas(10, 10), rig.moving(10, 10, rig.lossy(9000, 9000))), (10, 10), 81e6),
    (rig.riff(rig.canvas(10, 10), rig.moving(9000, 9000, rig.lossy(10, 10))), (10, 10), 81e6),
    (rig.riff(rig.canvas(10, 10), rig.canvas(9000, 9000), rig.lossy(10, 10)), (10, 10), 100),
    (rig.riff(rig.lossy(0x4000 | 700, 0x8000 | 500)), (700, 500), 35e4),     # the two bits above a side: how it is scaled
    (rig.png(50_000, 50_000), (50_000, 50_000), 25e8), (rig.png(20, 10, after=rig.chunk(b"IHDR", bytes(13))), (20, 10), 200)])
def test_a_picture_that_lies_about_its_size(data, sides, pixels):
    """A thumbnail's frame before the picture's, one inside a comment; bytes and markers between two segments; two frames; a
    GIF whose first frame is larger than its screen, or stands half out of it (a browser makes the picture larger), one
    whose later frame does; a WebP whose canvas, frame and picture say three sizes; a PNG of 50,000 × 50,000 in a hundred
    bytes. `pixels` is the largest of them. Would catch: a picture let through because the first size found was a small
    one."""
    picture = picture_of(data)                                               # read as a browser reads it
    assert (picture.width, picture.height) == sides and picture.pixels == pixels  # what is drawn; what is held


@pytest.mark.parametrize("orientation, order, before, sides", [
    (1, ">", 0, (400, 300)), (3, ">", 0, (400, 300)), (4, "<", 0, (400, 300)), (5, ">", 0, (300, 400)), (6, "<", 3, (300, 400)),
    (8, ">", 9, (300, 400)), (9, ">", 0, (400, 300)), (0x0600, "<", 0, (400, 300))])
def test_a_photograph_taken_sideways_has_its_sides_as_it_is_drawn(orientation, order, before, sides):
    """In both orders of its numbers, among other notes. Would catch: `4032 × 3024` under a picture that stands upright."""
    picture = picture_of(rig.jpeg(rig.exif(orientation, order, before), rig.frame(400, 300)))  # a camera's file
    assert (picture.width, picture.height) == sides and picture.pixels == 120_000  # the same pixels


@pytest.mark.parametrize("data", [
    rig.png(0, 10), rig.png(10, 0), rig.png(10, 2560)[:23], b"\x89PNG\r\n\x1a\n" + rig.chunk(b"CgBI", b"\0\0\0\x09" * 2) + rig.png(9, 9)[8:],
    rig.jpeg(), rig.jpeg(rig.frame(10, 0)), rig.jpeg(rig.frame(10, 10))[:8], rig.jpeg(rig.segment(0xD9, b""), rig.frame(9, 9)),
    b"\xff\xd8" + rig.segment(0xDA, bytes(10)) + rig.frame(9, 9), rig.gif((0, 10)), rig.gif((9, 9))[:12], rig.riff(),
    rig.riff((b"ICCP", b"ab")), rig.riff((b"VP8 ", b"\0\0\0\0\0\0\x09\0\x09\0")), rig.riff((b"VP8L", b"\x30" + bytes(8)))])
def test_a_header_that_says_no_size_is_not_read(data):
    """A side of 0, a header that is cut, not the first, or not there. Would catch: a picture drawn with no size known."""
    assert kind_of(data) is not None and picture_of(data) is None            # a picture, of no size


def test_any_bytes_give_an_answer():
    """Each sample cut at every length, then with any of its bytes another: a picture or None. Would catch: a file that
    raises, or one read for ever."""
    dice = random.Random(20261222)                                           # the same bytes at every run
    samples = [rig.JPEG, rig.GIF, rig.WEBP, rig.png(9, 9), rig.jpeg(rig.exif(6, "<", 3), rig.frame(9, 9)),
               rig.riff(rig.canvas(9, 9), rig.moving(9, 9, rig.lossy(9, 9)))]  # one of each shape
    for data in samples:                                                     # each
        for end in range(len(data)):                                         # cut anywhere
            picture_of(data[:end])                                           # no error
        for _ in range(2_000):                                               # a few bytes changed
            broken = bytearray(data)                                         # its own copy
            for _ in range(dice.randint(1, 6)):                              # up to six
                broken[dice.randrange(len(broken))] = dice.randrange(256)    # any other
            picture_of(bytes(broken))                                        # no error


@pytest.mark.parametrize("sides, size, words", [
    ((1280, 800), 250_900, "1280 × 800, 245 KB"), ((16, 16), 1023, "16 × 16, 1023 bytes"), ((9, 9), 1024, "9 × 9, 1 KB"),
    ((9, 9), 1_023_999, "9 × 9, 1000 KB"), ((9, 9), 1_024_000, "9 × 9, 1.0 MB"), ((9, 9), 10 * 2 ** 20, "9 × 9, 10.0 MB")])
def test_what_stands_under_a_picture(sides, size, words):
    """Would catch: a size in another unit than the app's MB (1,048,576 bytes), four figures of KB."""
    assert in_words(*sides, size) == words                                   # as drawn
