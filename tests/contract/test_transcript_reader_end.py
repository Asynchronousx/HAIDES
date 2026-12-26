"""A read of a transcript's end (the cover): the last bytes of a file, at most
`model.claude.transcript.END_READ_BYTES` (one real conversation was 292 MB), and the offset they begin at; the real
reader on a file of the test's own folder, the fake on a large made-up file built from a repeated block. Every expected
value is written out here.
"""
import asyncio                                                               # the reader's methods are coroutines
from pathlib import Path                                                     # files

import pytest                                                                # both sides

from ade.adapters.claude.transcript_reader import TranscriptReader           # the real reader
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.claude.transcript import END_READ_BYTES                       # the bound
from tests.fakes.transcript_reader import FakeTranscriptReader               # the same contract, in memory

S = "00000000-0000-4000-8000-0000000000e1"                                   # a made-up conversation


def test_the_bound_is_256_kilobytes():
    # Catches: a cover that reads a whole large conversation (seconds of disk and memory for a few lines).
    assert END_READ_BYTES == 256 * 1024


@pytest.mark.parametrize("size", [100, END_READ_BYTES, 3 * END_READ_BYTES + 7])
def test_the_real_reader_reads_the_end_and_says_where_it_began(tmp_path, size):
    # Catches: a read from the start (the cover would show the first turns), more than the bound read, or a read that
    # does not say that its first line is cut.
    path = tmp_path / f"{S}.jsonl"
    data = bytes(n % 251 for n in range(size))                               # made-up bytes, no two runs alike
    path.write_bytes(data)
    got, start = asyncio.run(TranscriptReader(Env({"HOME": str(tmp_path)})).read_end(path))
    assert start == max(0, size - END_READ_BYTES) and got == data[start:]    # the end, at most the bound


def test_the_fake_reads_at_most_the_bound_of_a_large_file():
    # Catches: a fake that builds a 300 MB answer (the use case's bound never checked).
    fake = FakeTranscriptReader()                                            # in memory
    block = b'{"type":"assistant"}\n'                                        # one line
    path = fake.write_repeated(S, block, 300 * 1024 * 1024)                  # a conversation of 300 MB
    got, start = asyncio.run(fake.read_end(path))
    assert len(got) == END_READ_BYTES and start == len(fake.files[path]) - END_READ_BYTES  # the end only


def test_a_missing_file_is_refused_as_the_real_one_refuses_it(tmp_path):
    # Catches: a fake that answers for a file that is not there.
    with pytest.raises(FileNotFoundError):                                   # as `open` fails
        asyncio.run(FakeTranscriptReader().read_end(Path("/made-up-config/projects/x/none.jsonl")))
    with pytest.raises(FileNotFoundError):
        asyncio.run(TranscriptReader(Env({"HOME": str(tmp_path)})).read_end(tmp_path / "none.jsonl"))
