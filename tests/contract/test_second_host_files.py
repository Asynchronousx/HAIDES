"""The second host's disk: how it spells a folder, asked of the system about an open one. The system's answer is made up
here; the real one is asked on a machine of that kind (`tests/contract/test_git_place_spelled.py`)."""
import asyncio                                                               # the reader's coroutine
import os                                                                    # descriptors, a pipe

import pytest                                                                # the made-up system

from ade.adapters import hosted                                              # who serves that host
from ade.adapters.macos import files                                         # under test
SAID = "/Users/made/Caf\u00e9 One"                                           # as the disk has it


def spelled(path) -> str:
    """The answer of the reader that serves that host."""
    return asyncio.run(hosted.fs("macos").spelled(str(path)))                # one question


@pytest.fixture
def system(monkeypatch):
    """That system's answer, made up: `answer` is what it says, an error it raises; `asked` what it was asked."""
    class System:
        """One made-up call."""
        answer: "bytes | OSError" = SAID.encode() + bytes(1024 - len(SAID.encode()))  # filled up with zeros
        asked: list = []                                                     # (the folder, the question, the room)

    def fcntl(fd, question, room):
        """The call itself."""
        System.asked.append((os.fstat(fd).st_ino, question, len(room)))      # of which folder
        if isinstance(System.answer, OSError):                               # it does not say
            raise System.answer                                              # as it refuses
        return System.answer                                                 # as Python gives it
    monkeypatch.setattr(files.fcntl, "F_GETPATH", 50, raising=False)         # its number there (`sys/fcntl.h`)
    monkeypatch.setattr(files.fcntl, "fcntl", fcntl)                         # nothing of this system is asked
    System.asked = []                                                        # nothing yet
    return System                                                            # for the test to change


def test_a_folder_is_spelled_as_the_system_says_it(tmp_path, system):
    # Catches: the zeros of the answer kept, an accent lost, another folder asked about, a descriptor left open.
    before = len(os.listdir("/dev/fd"))                                      # what is open now
    assert spelled(tmp_path) == SAID                                         # to its end, and no further
    assert system.asked == [(tmp_path.stat().st_ino, 50, 1024)]              # of that folder, with that system's room
    assert len(os.listdir("/dev/fd")) == before                              # closed again


def test_a_folder_that_the_system_does_not_spell_stays_as_it_was_asked_for(tmp_path, system):
    # Catches: a checkout that is gone or refused ending the read of every other one; a pipe opened, which would wait.
    system.answer = PermissionError(1, "Operation not permitted")            # it does not say
    assert spelled(tmp_path) == str(tmp_path) and len(system.asked) == 1     # as given
    os.mkfifo(tmp_path / "pipe"), (tmp_path / "file").touch()                # what is no folder
    for name in ("gone", "pipe", "file"):                                    # none of them is asked about
        assert spelled(tmp_path / name) == str(tmp_path / name)              # as given
    assert len(system.asked) == 1                                            # nothing more was asked
