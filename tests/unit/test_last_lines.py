"""The end of a file that a CLI writes of its sessions (`adapters/last_lines`), over real files."""
import asyncio                                                               # it is read off the loop
import os                                                                    # a pipe; whose rights count

import pytest                                                                # what root may do

from ade.adapters.last_lines import LONGEST, last_lines                      # under test


def end_of(folder, path: str = "index.jsonl") -> "str | None":
    """What is read of it."""
    return asyncio.run(last_lines(str(folder), path))


def test_a_short_file_is_read_whole(tmp_path):
    """Every line, one that is being written too; bytes that are no text do not stop it."""
    # Catches: the first session of an account, left out as half a line.
    (tmp_path / "index.jsonl").write_bytes(b"one\ntwo \xff\nthr")
    assert end_of(tmp_path) == "one\ntwo \ufffd\nthr"


@pytest.mark.parametrize("last", range(11))
def test_of_a_long_one_only_the_last_whole_lines(tmp_path, last):
    """As many as fit, however many bytes the one has that is being written: 256 KiB at most, as the documents say."""
    # Catches: the rest of a line taken for one; a whole line lost where the bound falls between two.
    line = b"123456789\n"
    (tmp_path / "index.jsonl").write_bytes(line * (LONGEST // 10 + 5) + b"x" * last)
    assert end_of(tmp_path) == "123456789\n" * ((LONGEST - last) // 10) + "x" * last
    assert LONGEST == 256 * 1024


def test_what_is_not_there_and_what_cannot_be_read(tmp_path):
    """None yet: an empty one. A folder, a pipe, one without rights, a folder that is no whole path: nobody can say."""
    # Catches: a reader that waits for ever at a pipe; a new account whose first session is never known.
    assert end_of(tmp_path) == end_of(tmp_path / "gone") == ""
    (tmp_path / "index.jsonl").mkdir()
    assert end_of(tmp_path) is None
    os.mkfifo(tmp_path / "pipe.jsonl")
    assert end_of(tmp_path, "pipe.jsonl") is None
    (tmp_path / "mine.jsonl").write_text("one\n", encoding="utf-8")
    assert end_of(tmp_path, "mine.jsonl") == "one\n" and end_of(".", "mine.jsonl") is None
    if os.geteuid():                                                         # root may read everything
        (tmp_path / "mine.jsonl").chmod(0)
        assert end_of(tmp_path, "mine.jsonl") is None
