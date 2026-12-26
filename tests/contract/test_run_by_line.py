"""A list of any length read a line at a time (`_process.run_by_line`): each whole line once, in order, however its bytes
arrive; the head of a longer one; and whether the list came whole. Small real programs, half a second each at most."""
import asyncio                                                               # the run is async

import pytest                                                                # an expected error

from ade.adapters import _process                                            # under test


async def read(seen: list, script: str, timeout_s: float = 10.0) -> _process.Ran:
    """A shell's script run; each line it prints goes to `seen`, of a line over 64 bytes the head; how it ended."""
    return await _process.run_by_line(["sh", "-c", script], seen.append, timeout_s, 64)  # its own process


def lines(script: str, timeout_s: float = 10.0) -> "tuple[list[bytes], _process.Ran]":
    """What a script printed, line by line, and how it ended."""
    seen = []                                                                # in the order they came
    return seen, asyncio.run(read(seen, script, timeout_s))                  # for the test


def test_a_line_that_comes_in_pieces_is_one_and_two_that_come_together_are_two():
    # Catches: a line cut where a read of the pipe ended (a client missed, or half a name read as a whole one), one
    # given twice, or an empty one lost.
    seen, ran = lines(r"printf 'one li'; sleep 0.2; printf 'ne\ntwo\n\nthr'; sleep 0.2; printf 'ee\n'")
    assert seen == [b"one line", b"two", b"", b"three"]                      # each once, without its end
    assert (ran.code, ran.stdout, ran.cut) == (0, b"", False)                # whole; nothing kept


def test_of_a_longer_line_the_head_is_given_and_the_next_one_is_whole():
    # Catches: a program with a very long command line that ends the read, that is held whole in memory, or whose rest
    # is read as another process.
    seen, ran = lines(r"printf '%0100d\nshort\n' 7")                         # over the bound of 64, then a short one
    assert seen == [b"0" * 64, b"short"] and ran.cut is False                # its head; not «the list was cut»


def test_a_line_with_no_end_is_not_given_and_a_stopped_program_is_said():
    # Catches: half a line handed on as a whole one, or a list stopped at the deadline taken for a whole one.
    seen, ran = lines(r"printf 'whole\nhalf'; exec sleep 60", timeout_s=0.5)  # stopped in its second line
    assert seen == [b"whole"] and ran == _process.Ran(None, b"", b"", True)  # the first alone; it did not come whole


def test_an_output_that_something_else_still_holds_is_not_whole(monkeypatch):
    # Catches: a list taken for a whole one because its program ended well, while more of it may still come; or a line
    # that comes after the answer handed to a caller that has gone on.
    monkeypatch.setattr(_process, "PIPE_GRACE_S", 0.1)                       # not the two seconds

    async def body():
        """The run, then the end of what it left behind, in one loop."""
        seen = []                                                            # what the caller was given
        ran = await read(seen, "echo whole; (sleep 0.5; echo late) &")       # a descendant that outlives the program
        assert seen == [b"whole"] and (ran.code, ran.cut) == (0, True)       # ended well, and yet not whole
        for _ in range(1000):                                                # the descendant's line, then its end
            if not _process.HELD:                                            # nobody holds the output any more
                break                                                        # read to its end
            await asyncio.sleep(0.01)                                        # a little more
        assert not _process.HELD and seen == [b"whole"]                      # the late line went nowhere
    asyncio.run(body())


def test_a_program_that_is_not_there_is_an_error_and_a_failure_is_told_with_its_words():
    # Catches: a program that is not installed read as an empty list, or the words of one that failed lost.
    with pytest.raises(FileNotFoundError) as raised:                         # as `run` raises it
        asyncio.run(_process.run_by_line(["/made/up/program"], print, 1.0, 64))  # nothing to start
    assert raised.value.filename == "/made/up/program"                       # named
    seen, ran = lines("echo one; echo made-up words >&2; exit 3")            # a line, then a failure
    assert seen == [b"one"] and (ran.code, ran.stderr, ran.cut) == (3, b"made-up words\n", False)  # its words
