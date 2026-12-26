"""Several sources' histories as one (`model/merge.past`): the last hidden first whoever holds it, each entry under its
conversation's name across the sources. The lists' own merge is checked through the backend
(`tests/usecases/test_two_sources.py`)."""
from ade.model.merge import past                                             # under test
from ade.model.record import HIDDEN, Entry                                   # a hidden one


def gone(conversation: str, at: "float | None", name: str) -> Entry:
    """A hidden conversation."""
    return Entry(conversation, "0000000a", None, "background", name, None, "/home/user/x", 1, 2.0, HIDDEN, at)


def test_the_last_hidden_comes_first_whichever_source_holds_it():
    # Catches: one account's history listed after another's, an entry that names no source (its `restore` would go to
    # the default one), or the default source's entries renamed.
    ours = (gone("s1", 30.0, "ours, late"), gone("s2", 10.0, "ours, early"))
    theirs = (gone("s1", 20.0, "theirs, between"), gone("s0", None, "theirs, no instant"))
    both = past([("", ours), ("work", theirs)])
    assert [(e.session_id, e.name) for e in both] == [
        ("s1", "ours, late"), ("work/s1", "theirs, between"), ("s2", "ours, early"), ("work/s0", "theirs, no instant")]
    assert both[0] is ours[0] and both[1].hidden_at == 20.0                  # as kept; only its name changed
    assert past([("", ours)]) == ours and past([]) == ()                     # one source: as it always was
