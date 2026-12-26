"""How long a word has to stand before a row says it (`model/held/stands`). Would catch: a person called for a turn that
goes on, or for a sign-in that a CLI does by itself, and a question that is shown late.
"""
import pytest                                                                # the table

from ade.model.held.stands import REST_S, SIGN_IN_S, stands_for              # under test
from ade.model.terminal.program_status import Record                         # what a program says

WORDS = (None, "idle", "working", "done", "blocked", "blocked permission", "blocked question", "blocked auth", "error")
#                                                                              None: nothing is said


def said(word: "str | None") -> "Record | None":
    """What a program says with it."""
    return word and Record("", *word.split())


@pytest.mark.parametrize("told", WORDS)
def test_which_words_have_to_stand(told):
    """Every word after every other: at rest, over and silent wait when the row says «working», a sign-in waits when the
    row says anything else, and nothing else ever does."""
    # Catches: a question or a failure held back; a rest told at once in the middle of a turn.
    waits = {word: seconds for word in WORDS if (seconds := stands_for(said(told), said(word)))}
    rests = dict.fromkeys((None, "idle", "done"), REST_S) if told == "working" else {}
    assert waits == rests | ({} if told == "blocked auth" else {"blocked auth": SIGN_IN_S})


def test_they_stand_longer_than_what_was_seen():
    """The longest rest between two steps was 0.2 s, the longest sign-in of a CLI's own under 2 s; a person who waits
    for the end of a turn, or signs in, does not notice these."""
    # Catches: a bound turned down until it catches nothing, or up until the list is late.
    assert 0.2 < REST_S <= 1.0 and 2.0 < SIGN_IN_S <= 5.0
