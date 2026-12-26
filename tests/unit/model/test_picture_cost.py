"""What ten megabytes written against the picture reader cost it: each file repeats the smallest thing it steps over. The
read runs in a worker thread, but it holds the interpreter's lock most of the time. Marked `timing`, out of the fast suite:

    .venv/bin/python -m pytest -q -m timing tests/unit/model/test_picture_cost.py -s

The slowest took 1.4 s on the machine it was written on.
"""
import time                                                                  # the measure

import pytest                                                                # one case a file; the marker

from ade.model.picture import PICTURE_MAX_BYTES, picture_of                  # under measure
from tests.unit.model import picture_rig as rig                              # the starts of the files

MOST_S = 10.0                                                                # far from a second a megabyte
START = rig.gif((9, 9))[:-1]                                                 # a GIF, its end left out
NOTES = rig.segment(0xE1, b"Exif\0\0MM\0*\0\0\0\x08\xff\xff" + bytes(12))    # a camera's notes that say they are 65,535
FILES = {                                                                    # its start, then what is repeated to the bound
    "a GIF's note in pieces of one byte": (START + b"\x21\xf9", b"\1\0"), "a GIF of the smallest frames": (START, b"\x2c" + bytes(9) + b"\2\0"),
    "a GIF of empty notes": (START, b"\x21\xf9\0"), "a JPEG of nothing but marks": (b"\xff\xd8\xff", b"\xff"),
    "a JPEG of markers with nothing after": (b"\xff\xd8", b"\xff\xd0"), "a JPEG of empty segments": (b"\xff\xd8", b"\xff\xe0\0\2"),
    "a JPEG of a camera's notes": (b"\xff\xd8", NOTES), "a WebP of empty frames": (rig.riff(rig.canvas(9, 9)), b"ANMF\0\0\0\0"),
}


@pytest.mark.timing
@pytest.mark.parametrize("name", FILES)
def test_ten_megabytes_written_against_the_reader(name):
    """Would catch: a count the file gives believed, each block of it then read as many times."""
    start, piece = FILES[name]                                               # how it is made
    data = start + piece * ((PICTURE_MAX_BYTES - len(start)) // len(piece))  # as long as is read
    began = time.perf_counter()                                              # one read
    picture_of(data)                                                         # to its end
    took = time.perf_counter() - began                                       # its time
    print(f"{took:6.2f} s  {name}")                                          # for the record
    assert took < MOST_S                                                     # one pass
