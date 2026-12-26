"""What `models` answers of an account (`model/model_list`). Would catch: a model offered where no start would work, an
empty list with no word about why, a reason beside a list that is there, a CLI said to be silent while it is asked.
"""
from ade.model.cli_models import Model                                       # one of them
from ade.model.model_list import ModelList, models_state                     # under test

TWO = (Model("a-1", "The first", ("low", "high")), Model("b-2", "b-2"))      # as a CLI has listed them
OUT = "Codex is not signed in. To sign in: codex login"                     # the bar's words, from a verdict


def test_the_models_as_they_are_answered():
    """In the CLI's own order: the word a start takes, the name a person reads, the efforts it takes with that word."""
    assert models_state("one", "One", ModelList(TWO), None, 3) == {
        "source": "one", "takes": "list", "set": None, "waiting": False, "why": None, "number": 3,
        "models": [{"id": "a-1", "name": "The first", "efforts": ["low", "high"], "group": ""},
                   {"id": "b-2", "name": "b-2", "efforts": [], "group": ""}]}


def test_where_nothing_would_start_nothing_is_offered():
    """Nobody is signed in: the reason, and no model, though the list is known and its CLI is being asked again."""
    said = models_state("one", "One", ModelList(TWO, waiting=True), OUT, 0)
    assert said == {
        "source": "one", "takes": "list", "set": None, "models": [], "waiting": False, "why": OUT, "number": 0}


def test_an_empty_list_says_why_it_is_empty():
    """Its CLI was asked and listed none: that is said, by its name, and where they are set up; or why it could not be
    asked, also while an older list still stands. Not while it is asked, nor where none can be had."""
    said = [models_state("one", "One (work)", known, None, 0)
            for known in (ModelList(silent=True), ModelList(silent=True, setup="`/login`"), ModelList(waiting=True),
                          ModelList(), ModelList(TWO, failed="no network"))]
    assert [(one["why"], one["waiting"]) for one in said] == [
        ("One (work) lists no model. They are set up in One (work)", False),
        ("One (work) lists no model. They are set up there: `/login`", False), (None, True), (None, False),
        ("no network", False)]
