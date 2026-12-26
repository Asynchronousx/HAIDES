"""A terminal gives its bytes in whatever pieces it likes: every reader must make the same of them. Would catch: a
state, a mode, a command or an answer that is lost, doubled or changed because a read ended in the middle of it.
"""
import random                                                                # made-up places, the same at every run

import pytest                                                                # the tables

from ade.model.palette import BUILTIN, derive, from_file                     # the terminal's colours
from ade.model.terminal import modes, program_resume, program_status         # the readers that hold something
from ade.model.terminal.answers import answers                               # what goes back
from ade.model.terminal.stream import read                                   # the bytes, cut into sequences
from tests.unit.model.test_terminal_cuts import CUTS, SEQUENCE, TOKEN        # what real programs sent
from tests.unit.model.test_terminal_speed import screen                      # what stands around it: a whole screen

PALETTE = derive(from_file(BUILTIN["haides"]))                               # any would do
NEW = (modes.Modes(), program_status.Records(), program_resume.Resumes())    # what a new terminal holds
SENT = {**{name: sent.encode() for name, sent in CUTS.items()},              # the bytes of each
        "a made-up screen": screen(), "all, the last first": "".join(reversed(CUTS.values())).encode()}  # two long ones
NOW = 1797891394                                                             # within a minute of every signed report


def after(state: tuple, found: list) -> tuple:
    """What every reader holds after one read that gave `found`."""
    mode, told, resumes = state                                              # before it
    return (modes.apply(mode, found), program_status.apply(told, found),     # each in its turn
            program_resume.apply(resumes, found, TOKEN, NOW))


def one_by_one(data: bytes) -> "tuple[list, bytes, list[tuple]]":
    """The sequences in `data`, what is left of it, and what every reader holds after each of them in turn."""
    seen, left = read(b"", data)                                             # in one piece
    states = [NEW]                                                           # before the first
    for one in seen:
        states.append(after(states[-1], [one]))                              # by itself
    return seen, left, states


@pytest.mark.parametrize("name", SENT)
def test_every_reader_makes_the_same_of_the_same_bytes(name):
    # Catches: a reader that forgets between two reads, or does something once for a read. Only the status may go out
    # earlier than in one piece: it waits for no question that comes after it.
    data, chance = SENT[name], random.Random(name)
    seen, left, states = one_by_one(data)                                    # what must come out
    said = SEQUENCE.findall(answers(seen, PALETTE).decode())                 # the answers, one by one
    places = [[at] for at in range(1, len(data))] if len(data) < 1500 else []  # a short one in two, at every byte
    for many in (3, 30, 300, len(data) - 1):                                 # and all in many, down to one byte each
        places.append(sorted(chance.sample(range(1, len(data)), min(many, len(data) - 1))))
    for cut in places:
        held, state, count, sent = b"", NEW, 0, ""                           # a new terminal
        for start, end in zip([0, *cut], [*cut, len(data)]):                 # read by read
            found, held = read(held, data[start:end])
            state, count = after(state, found), count + len(found)
            assert state == states[count] and found == seen[count - len(found):count]  # after each read, not at the end
            sent += answers(found, PALETTE).decode()                         # written at once, before the next one
        assert (count, held) == (len(seen), left)                            # none is missing
        sent = SEQUENCE.findall(sent)                                        # nothing more, nothing less, in order
        assert sorted(sent) == sorted(said)
        assert [one for one in sent if "7501" not in one] == [one for one in said if "7501" not in one]


def test_the_cuts_give_every_reader_something_to_lose():
    # Catches: the test above passing because there was nothing.
    states = [state for data in SENT.values() for state in one_by_one(data)[2]]  # at every moment of every cut
    assert max(len(told.kept) for _, told, _ in states) == 2                 # OpenCode's own state and its session's
    assert max(len(resumes.kept) for *_, resumes in states) == 2             # two processes to be brought back
    assert len({mode for mode, *_ in states}) > 50                           # and that many different sets of modes
    given = [len(SEQUENCE.findall(answers(read(b"", data)[0], PALETTE).decode())) for data in SENT.values()]
    assert {0, 1, 2, 4, 8} <= set(given)                                     # answers: 2 to `agy`, 4 to Codex, 8 to
    #                                                                          OpenCode as they start
