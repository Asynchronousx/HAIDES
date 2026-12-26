"""The setting `sessions` («Sessions» in Settings): how the session list looks, one of four: each row with its CLI's sign,
the CLIs' headings, each row with its number, or the names alone. A person's only, by name only. It took the place of
`cli_icon` and `by_cli`: a kept file that has them is read as one of the four, a command may still use them, and a page
is told both beside it. Expected values are written out here.
"""
import pytest                                                                # one case a value

from ade.model.settings import (DEFAULTS, PERSON_ONLY, SESSIONS, SettingError, Settings, named_now, stored, to_keep, told,
                                validate)                                    # under test

OF_010 = {"palette": "haides", "font": "Hack Nerd Font Mono", "size": 13, "corners": "square", "colours": "quiet",
          "cap": None, "keys_minutes": 10, "quiet_seconds": 5.0, "start": "start_screen", "poll_visible_s": 2.0,
          "poll_hidden_s": 10.0, "key_menu": "shown", "updates": "on", "sound": "on", "notify": "all",
          "edge_peek": "on", "last_model": "opus", "last_effort": None, "zoom": 110}  # whole, as 0.1.0 writes it
OF_011 = {**OF_010, "keys_minutes": 60, "last_model": None, "zoom": 100}     # as its own code writes it at its start
TODAY = {**{name: value for name, value in OF_010.items() if name not in ("colours", "keys_minutes")},
         "markdown": "text", "cli_icon": "several", "by_cli": "off"}         # as the last trial version writes it


@pytest.mark.parametrize("kept, look", [
    ({}, "logo"),                                                            # a new person
    (OF_010, "logo"), (OF_011, "logo"), ({**OF_011, "key_menu": "hidden"}, "logo"),  # 0.1.0, 0.1.1
    (TODAY, "logo"),                                                         # the last trial version, nothing chosen
    ({**TODAY, "by_cli": "on"}, "by_cli"),                                   # signs and headings
    ({**TODAY, "cli_icon": "off", "by_cli": "on"}, "by_cli"),                # the headings before the signs
    ({**TODAY, "cli_icon": "off"}, "off"),                                   # neither
    ({"by_cli": "on"}, "by_cli"), ({"by_cli": "off"}, "logo"),               # one name alone
    *(({"cli_icon": one}, "logo") for one in ("several", "dot", "number", "always")),  # the trials' own words
    *(({**OF_010, "sessions": one}, one) for one in ("logo", "by_cli", "numbers", "off")),  # by its own name
    ({"sessions": "numbers", "cli_icon": "off", "by_cli": "on"}, "numbers"),  # which wins
])
def test_every_kept_file_is_read_as_one_of_the_four(kept, look):
    """And the rest of the file as it is."""
    # Catches: a file of an earlier version refused whole, a person's headings or bare rows lost, two answers from one file.
    now = stored(kept)
    assert now.sessions == look and now.zoom == kept.get("zoom", 100) and now.last_model == kept.get("last_model")
    assert now.quick_commands == "asked" and now.corners == kept.get("corners", "square")  # the new line at the foot
    assert now.markdown == kept.get("markdown", "formatted")


@pytest.mark.parametrize("look, signs, headed", [("logo", "several", "off"), ("by_cli", "several", "on"),
                                                 ("numbers", "off", "off"), ("off", "off", "off")])
def test_a_page_is_told_the_choice_and_its_two_earlier_names(look, signs, headed):
    # Catches: what reads one of the earlier names left with nothing, or with an answer of its own.
    values = told(Settings(sessions=look))
    assert (values["sessions"], values["cli_icon"], values["by_cli"]) == (look, signs, headed) and values["zoom"] == 100


def test_the_file_names_what_0_1_1_does_not_know_only_once_it_was_changed():
    """That version refuses a file with any name it does not know, and starts with its defaults."""
    # Catches: a person who went back to 0.1.1 and lost every setting for one they never touched; a choice not kept.
    known = set(OF_011) - {"colours", "keys_minutes", "key_menu"}            # those that are settings still
    assert set(to_keep(DEFAULTS)) == known and set(to_keep(Settings(sessions="off"))) == known | {"sessions"}
    for one in (DEFAULTS, Settings(sessions="numbers", zoom=90), Settings(sessions="by_cli", markdown="text")):
        assert stored(to_keep(one)) == one                                   # read back the same


@pytest.mark.parametrize("now, name, value, then", [
    ("logo", "by_cli", "on", "by_cli"), ("by_cli", "by_cli", "off", "numbers"), ("off", "by_cli", "off", "off"),
    ("logo", "cli_icon", "off", "off"), ("numbers", "cli_icon", "several", "logo"), ("by_cli", "cli_icon", "several", "by_cli"),
])
def test_an_earlier_name_changes_the_one_choice(now, name, value, then):
    """`numbers`: how the list looked before its headings."""
    # Catches: a heading's «one list» that forgets how the list looked, or that changes a list with no headings.
    assert named_now(name, value, Settings(sessions=now), "numbers") == ("sessions", then)
    assert named_now("sound", "off", Settings(), "logo") == ("sound", "off")  # any other name: as given


def test_a_wrong_value_is_refused_by_the_name_that_was_given():
    # Catches: a page given a word it does not know, a file with a slip read as something its person did not ask for.
    for value in ("Logo", "always", "", None, True, 0, ["logo"]):
        with pytest.raises(SettingError) as caught:
            validate({"sessions": value})
        assert caught.value.name == "sessions"
    for name, value in (("cli_icon", "always"), ("cli_icon", "logo"), ("by_cli", "yes"), ("by_cli", None)):
        with pytest.raises(SettingError) as caught:                          # from a command: today's words alone
            named_now(name, value, DEFAULTS, "logo")
        assert caught.value.name == name
    for data in ({"cli_icon": "under"}, {"cli_icon": ["dot"]}, {"by_cli": 1}, {"cli_icon": "dot", "colour": "red"}, ["cli_icon"]):
        with pytest.raises(SettingError):                                    # from a file
            stored(data)


def test_a_persons_only_and_by_name_only():
    """Another session cannot change the list; `Settings(...)` by position keeps its meaning."""
    # Catches: a field declared among those that checks of other settings build by position.
    assert SESSIONS == ("logo", "by_cli", "numbers", "off") and {"sessions", "cli_icon", "by_cli"} <= PERSON_ONLY
    assert Settings.__dataclass_fields__["sessions"].kw_only is True
    assert Settings("dark", "a font", 13, "round", None, 5.0, "as_left", 2.0, 10.0, "off").notify == "off"
