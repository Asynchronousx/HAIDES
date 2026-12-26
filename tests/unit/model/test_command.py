"""`model/command.check_args`: arguments checked against a spec, by either way in."""
import pytest                                                                # tables of cases

from ade.model.command import Arg, ArgError, Kind, Spec, check_args, one_of  # under test

SPEC = Spec("demo", Kind.OPEN, (                                             # one argument of every type
    Arg("session", "session"), Arg("path", "path", False), Arg("text", "str", False), Arg("px", "int", False),
    Arg("open", "bool", False), Arg("tab", "choice", False, ("session", "diff")), Arg("keys", "names", False),
), "a made-up command")


def test_complete_arguments_come_back_checked():
    """Every type accepted with a value of its own; left-out optional arguments are absent."""
    given = {"session": "0000", "path": "src/a b.py", "text": "", "px": 14, "open": False, "tab": "diff",
             "keys": ("enter", "esc")}                                       # a tuple of names
    assert check_args(SPEC, given) == {"session": "0000", "path": "src/a b.py", "text": "", "px": 14,
                                       "open": False, "tab": "diff", "keys": ["enter", "esc"]}  # names as a list
    assert check_args(SPEC, {"session": "x"}) == {"session": "x"}            # the optional ones absent
    assert check_args(SPEC, {"session": "x", "tab": None}) == {"session": "x"}  # null counts as left out


@pytest.mark.parametrize("args, named", [
    ({}, "'session' is missing"),                                            # a required one left out
    ({"session": None}, "'session' is missing"),                             # null for a required one
    ({"session": "x", "colour": "red"}, "unknown argument 'colour'"),        # a name the spec does not have
    ({"session": ""}, "'session' must be"),                                  # an empty session names nobody
    ({"session": 7}, "'session' must be"),                                   # not text
    ({"session": "x", "px": "14"}, "'px' must be an integer"),               # text for an integer: strict
    ({"session": "x", "px": True}, "'px' must be an integer"),               # a boolean is not an integer
    ({"session": "x", "px": 1.5}, "'px' must be an integer"),                # nor is a fraction
    ({"session": "x", "open": 1}, "'open' must be true or false"),           # 1 is not a boolean
    ({"session": "x", "open": "false"}, "'open' must be true or false"),     # nor is the word
    ({"session": "x", "tab": "Diff"}, "'tab' must be one of the choices ['session', 'diff']"),  # case matters
    ({"session": "x", "path": ""}, "'path' must be a non-empty path"),       # an empty path
    ({"session": "x", "path": "a\x00b"}, "'path' must be a non-empty path"),  # a NUL in a path
    ({"session": "x", "keys": "enter"}, "'keys' must be a list of key names"),  # one string, not a list
    ({"session": "x", "keys": ["enter", 3]}, "'keys' must be a list of key names"),  # a number among names
    ({"session": "x", "keys": ["enter", ""]}, "'keys' must be a list of key names"),  # an empty name
    ({"session": "x", "text": 3}, "'text' must be a string"),                # a number for text
])
def test_wrong_arguments_refused_by_name(args, named):
    """An unknown or missing name, a wrong type, a value outside the choices: `ArgError` naming it."""
    # Catches: a handler run with an argument it cannot use, or a refusal that does not say which one.
    with pytest.raises(ArgError) as caught:                                  # refused
        check_args(SPEC, args)                                               # checked
    assert named in str(caught.value) and str(caught.value).startswith("demo: ")  # names the command and the arg


def test_a_choice_that_is_open_lets_another_word_through():
    """Any text, for its command to judge, which refuses it in the table's own words; what is no text never."""
    # Catches: a word of another CLI refused by a list that is not that CLI's, or a refusal that reads otherwise.
    demo = Spec("demo", Kind.OPEN, (Arg("tab", "choice", False, ("session", "diff"), open=True),), "a made-up command")
    assert [check_args(demo, {"tab": word}) for word in ("diff", "another")] == [{"tab": "diff"}, {"tab": "another"}]
    with pytest.raises(ArgError, match="demo: argument 'tab' must be one of the choices"):
        check_args(demo, {"tab": 3})
    closed = Spec("demo", Kind.OPEN, (Arg("tab", "choice", False, ("session", "diff")),), "a made-up command")
    said = []
    for refuses in (lambda: check_args(closed, {"tab": "x"}), lambda: one_of("demo", "tab", ("session", "diff"), "x")):
        with pytest.raises(ArgError) as caught:
            refuses()
        said.append(str(caught.value))
    assert said[0] == said[1] and one_of("demo", "tab", ("session", "diff"), "diff") is None


def test_arguments_that_are_not_an_object_refused():
    """A list where the arguments' object should be."""
    with pytest.raises(ArgError):                                            # refused as a whole
        check_args(SPEC, ["session", "x"])                                   # not a mapping


def test_a_long_value_is_cut_in_the_refusal():
    """A pasted file sent as a number is quoted in 60 characters at most."""
    with pytest.raises(ArgError) as caught:                                  # a wrong type
        check_args(SPEC, {"session": "x", "px": "9" * 500})                  # five hundred characters
    assert len(str(caught.value)) < 140 and "..." in str(caught.value)       # cut, and said to be cut
