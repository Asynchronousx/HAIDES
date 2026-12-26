"""What of a kept model and effort an account still offers (`model/start_state`), and what `start-choice` answers with
it. Every expected value is written out here.
"""
import pytest                                                                # one case each

from ade.model.model_list import ModelsState                                 # what an account offers
from ade.model.start_state import offered, start_state                       # under test


def list_of(waiting: bool = False, why: str | None = None, **efforts: list[str]) -> ModelsState:
    """An account's models, each by its word with its own efforts."""
    return ModelsState(source="codex", takes="list", set=None, waiting=waiting, why=why, number=3,
                       models=[{"id": id, "name": id.title(), "efforts": own, "group": ""}
                               for id, own in efforts.items()])


TWO = list_of(small=["low"], large=["low", "high"])                          # each with its own


@pytest.mark.parametrize("known, kept, still", [
    (TWO, ("large", "high"), ("large", "high")), (TWO, ("small", "low"), ("small", "low")),
    (TWO, (None, None), (None, None)), (TWO, ("small", None), ("small", None)),
    (TWO, (None, "high"), (None, "high")),                                   # any model's: the CLI chooses which
    (TWO, ("small", "high"), ("small", None)),                               # not that one's
    (TWO, ("gone", "high"), (None, "high")), (TWO, ("gone", "max"), (None, None)), (TWO, (None, "max"), (None, None)),
    (list_of(True, small=["low"]), ("large", None), (None, None)),           # asked anew: by what it said last
    (list_of(), ("large", "high"), (None, None)),                            # a start there takes neither
    (list_of(waiting=True), ("large", "high"), ("large", "high")),           # not known yet
    (list_of(why="made up"), ("large", "high"), ("large", "high")),          # signed out, or silent
])
def test_what_is_offered_no_more_is_left_to_the_cli(known, kept, still):
    # Catches: a start with a word its CLI refuses, or a choice lost because the network was away for a moment.
    assert offered(known, *kept) == still


def test_the_answer_holds_words_that_a_start_takes_and_says_what_was_dropped():
    # Catches: a panel that shows `auto` where a person chose a model, with no word of why.
    assert start_state("codex", False, "large", "high", TWO, True, ("large",)) == {
        "source": "codex", "ask": False, "model": "large", "effort": "high", "dropped": {},
        "recent": ["large"], "repository": True}
    assert start_state("", True, None, None, TWO, False) == {
        "source": "", "ask": True, "model": "auto", "effort": "auto", "dropped": {}, "recent": [], "repository": False}
    assert start_state("codex", False, "gone", "max", TWO, False) == {
        "source": "codex", "ask": False, "model": "auto", "effort": "auto",
        "dropped": {"model": "gone", "effort": "max"}, "recent": [], "repository": False}
    assert start_state("codex", False, "small", "high", TWO, False)["dropped"] == {"effort": "high"}
