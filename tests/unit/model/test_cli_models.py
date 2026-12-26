"""The models a described CLI lists (`model/cli_models`): what is taken from its answer, and what gives a start one."""
import json                                                                  # an answer of that form

import pytest                                                                # the tables

from ade.model.cli_models import EFFORTS_MAX, MODELS_MAX, NAME_MAX, Model, Models  # under test

PLAIN = Models(("models",), ("--model", "{model}"))                          # a list for people
KEYS = Models(("models",), ("-m", "{model}"), ("--effort={effort}",), "json", "data.models", "slug", "title",
              "levels.effort", (("shown", "true"),))                         # one for programs


def one(slug: object, **more) -> dict:
    """One of them in such an answer: shown, with two efforts."""
    levels = [{"effort": "low"}, {"effort": "high"}]
    return {"slug": slug, "title": f"The {slug}", "shown": True, "levels": levels, **more}


def printed(*models: object) -> str:
    """An answer with these."""
    return json.dumps({"data": {"models": list(models), "other": 1}})


@pytest.mark.parametrize("text, found", [
    ("a-1\tThe first\nb/2:x\tThe second (High)\n", [("a-1", "The first"), ("b/2:x", "The second (High)")]),
    ("a-1\nb/2\n", [("a-1", "a-1"), ("b/2", "b/2")]),                        # an id is a name too
    ("  a-1   The first   more\r\n\n", [("a-1", "The first")]),              # columns of blanks
    ("Available models:\n\n  a-1\n", [("a-1", "a-1")]),                      # a head is no id
    ("--yolo\tX\n-m\tY\n.x\n", []),                                          # an option is none either
    ("a-1\tFirst\na-1\tAgain\n", [("a-1", "First")]),                        # each once
    ("a-1\t\u202eevil\x1b[31m red\n", [("a-1", "evil[31m red")]),            # nothing that turns or colours a text
    ("a-1\t\u200b\n", [("a-1", "a-1")]),                                     # a name nobody can see is none
    ("", []), ("x" * 129, []),
])
def test_a_list_for_people(text, found):
    """Each line's id and name, in the CLI's order."""
    # Catches: a word of the CLI put on a line as an option, a head that can be chosen.
    assert [(each.id, each.name) for each in PLAIN.read(text)] == found


def test_a_list_for_programs():
    """The keys that the file names, and those alone that say what it asks."""
    # Catches: a model offered that its CLI keeps to itself; an answer without a name that ends the reading.
    hidden, unsaid = one("c", shown=False), {"slug": "d"}
    text = printed(one("a"), hidden, unsaid, one("b", title=None, levels=[]), one("a", title="Again"), one(7), "e")
    assert KEYS.read(text) == (Model("a", "The a", ("low", "high")), Model("b", "b"))


@pytest.mark.parametrize("text", ["", "no JSON", "[", "7", "null", '{"data": 3}', '{"data": {"models": "a"}}',
                                  "[" * 100_000, "9" * 5000])
def test_an_answer_of_another_form(text):
    """No models, never an exception."""
    # Catches: a CLI's error text, or an answer cut at its longest, that ends the search with an error of ours.
    assert KEYS.read(text) == ()


def test_the_whole_answer_can_be_the_list():
    """With no way to it named, and efforts that are plain words."""
    # Catches: a list at the top that is taken for nothing.
    models = Models(("models",), ("{model}",), ("{effort}",), "json", "", "id", "", "efforts")
    assert models.read('[{"id": "a", "efforts": ["low", "-x", "low", 3, "max"]}]') == (Model("a", "a", ("low", "max")),)


def test_an_answer_without_end():
    """So many models, so many efforts, so many letters of a name."""
    # Catches: a menu, and the state that is sent to a page, as long as somebody else's answer.
    assert len(PLAIN.read("".join(f"m{n}\n" for n in range(MODELS_MAX + 5)))) == MODELS_MAX
    many = KEYS.read(printed(one("a", title="x" * 500, levels=[{"effort": f"e{n}"} for n in range(EFFORTS_MAX + 5)])))
    assert len(many[0].efforts) == EFFORTS_MAX and len(many[0].name) == NAME_MAX


KNOWN = (Model("a", "A", ("low", "high")), Model("b", "B"))                  # as the CLI said


@pytest.mark.parametrize("known, model, effort, words", [
    (KNOWN, None, None, ()), (KNOWN, "a", None, ("-m", "a")), (KNOWN, "a", "high", ("-m", "a", "--effort=high")),
    (KNOWN, None, "low", ("--effort=low",)),                                 # for the CLI's own model
    ((), "a", "high", ("-m", "a", "--effort=high")),                         # nothing is known yet: the CLI judges
])
def test_what_gives_a_start_one(known, model, effort, words):
    """The arguments, the model's first."""
    # Catches: a start that waits for a list, an effort that is dropped in silence.
    assert KEYS.words(known, model, effort) == words


@pytest.mark.parametrize("models, known, model, effort, said", [
    (KEYS, KNOWN, "c", None, "no model of that name: 'c'"),                  # some CLIs then run another one unsaid
    (KEYS, KNOWN, "b", "low", "no effort of that name: 'low'"),
    (KEYS, KNOWN, "a", "max", "no effort of that name: 'max'"),
    (KEYS, KNOWN, None, "max", "no effort of that name: 'max'"),
    (KEYS, (), "--yolo", None, "no model of that name: '--yolo'"), (KEYS, (), "", None, "no model of that name: ''"),
    (KEYS, (), "a", "-x", "no effort of that name: '-x'"), (KEYS, (), "a b", None, "no model of that name: 'a b'"),
    (PLAIN, (), "a", "low", "it is not asked for an effort"),
])
def test_what_cannot_be_given_is_refused(models, known, model, effort, said):
    """In words, before anything is run."""
    # Catches: a word from a page that a CLI reads as an option.
    with pytest.raises(ValueError) as caught:
        models.words(known, model, effort)
    assert str(caught.value) == said
