"""What a start runs with (`model.settings.start_choice`): each value on its own. A named value is used; the word
`AUTO` is no value (Claude Code's own default: no flag on the line); a value left out (None) is the person's last
choice of it, and with none kept, no value. Nothing is refused for a missing choice; a value outside its list is
refused naming it. Expected values are written out here.
"""
import pytest                                                                # parametrised cases, refusals

from ade.model.settings import AUTO, EFFORTS, MODELS, Settings, start_choice  # under test

NONE = Settings()                                                            # no start ever made from the panel
LAST = Settings(last_model="opus", last_effort="high")                       # the person's last choice


def test_the_word_on_the_wire_is_in_neither_list():
    """`AUTO` is the word `auto`, and neither list holds it: it can never be stored nor reach a launch line."""
    # Catches: «auto» added to a list (then kept in the settings file, or written as `--model auto`).
    assert AUTO == "auto" and AUTO not in MODELS and AUTO not in EFFORTS     # the wire's word only


@pytest.mark.parametrize("model, effort, settings, ran", [
    ("haiku", "low", NONE, ("haiku", "low")),                                # both given, none kept
    ("haiku", "low", LAST, ("haiku", "low")),                                # both given win over the last choice
    (None, "low", LAST, ("opus", "low")),                                    # the model left out: the person's
    ("sonnet", None, LAST, ("sonnet", "high")),                              # the effort left out: the person's
    (None, None, LAST, ("opus", "high")),                                    # both left out: the person's both
    (None, "max", Settings(last_model="fable"), ("fable", "max")),           # a file holding one value: that one
])
def test_each_value_given_else_the_last_choice(model, effort, settings, ran):
    """What is left out is taken from the last choice, value by value."""
    # Catches: a caller's value overruled by the person's, or a missing value filled with a made-up default.
    assert start_choice(model, effort, settings, MODELS, EFFORTS) == ran     # what the line will carry


@pytest.mark.parametrize("model, effort, settings, ran", [
    ("auto", "auto", NONE, (None, None)),                                    # both auto, nothing kept
    ("auto", "auto", LAST, (None, None)),                                    # auto over a kept choice
    ("auto", "max", LAST, (None, "max")),                                    # the model auto, the effort named
    ("opus", "auto", LAST, ("opus", None)),                                  # the model named, the effort auto
    ("auto", None, LAST, (None, "high")),                                    # auto, and the effort left out: kept
])
def test_auto_is_no_value_whatever_is_kept(model, effort, settings, ran):
    """`AUTO` gives None for its value, over a last choice too; the other value follows its own rule."""
    # Catches: «auto» handed on as a word (`--model auto`), or the last choice used where the person said auto.
    assert start_choice(model, effort, settings, MODELS, EFFORTS) == ran     # None: no flag


@pytest.mark.parametrize("model, effort, settings, ran", [
    (None, None, NONE, (None, None)),                                        # nothing given, nothing kept
    ("haiku", None, NONE, ("haiku", None)),                                  # the effort missing everywhere
    (None, "low", NONE, (None, "low")),                                      # the model missing everywhere
    ("haiku", None, Settings(last_model="opus"), ("haiku", None)),           # a kept model, no kept effort
    (None, "low", Settings(last_effort="max"), (None, "low")),               # a kept effort, no kept model
])
def test_still_missing_is_no_value_and_no_refusal(model, effort, settings, ran):
    """A value left out with none kept is no value: the start runs with Claude Code's own default for it."""
    # Catches: a start refused for a missing choice (a folder and Enter must start a session).
    assert start_choice(model, effort, settings, MODELS, EFFORTS) == ran     # no error


@pytest.mark.parametrize("model, effort, named", [("claude-haiku", "low", "model"), ("haiku", "LOW", "effort"),
                                                  ("", "low", "model"), ("haiku", "", "effort"),
                                                  ("Auto", "low", "model"), ("haiku", "AUTO", "effort")])
def test_a_value_outside_its_list_is_refused_naming_it(model, effort, named):
    """A value given that is neither `AUTO` nor of its list: refused, the list and the value said."""
    # Catches: a misspelt model handed to the launch line (Claude Code would then start with something else).
    with pytest.raises(ValueError, match=f"^the {named} must be one of "):    # named
        start_choice(model, effort, LAST, MODELS, EFFORTS)                   # even with a last choice


@pytest.mark.parametrize("model, effort, ran", [
    (None, None, (None, None)),                                              # the last choice was made for another CLI
    ("small", None, ("small", None)),                                        # one of its own
    ("auto", "auto", (None, None)),                                          # its own defaults
])
def test_the_last_choice_of_another_cli_is_none_here(model, effort, ran):
    """A source with models of its own and no effort to choose: what the person last chose for another is left out."""
    # Catches: `--model opus` handed to a CLI that has no such model, so that a start with nothing chosen fails.
    assert start_choice(model, effort, LAST, ("small", "large"), ()) == ran  # never another CLI's word


@pytest.mark.parametrize("model, effort, named", [("opus", None, "model"), (None, "high", "effort")])
def test_a_choice_a_cli_does_not_offer_is_refused(model, effort, named):
    """A value of Claude Code's, given for a source that has other models and no efforts."""
    # Catches: a list checked against Claude Code's whatever the source is.
    with pytest.raises(ValueError, match=f"^the {named} must be one of "):    # named
        start_choice(model, effort, LAST, ("small", "large"), ())            # neither is offered there
