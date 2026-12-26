"""The setting `style` («Style» in Settings): how every sign of the window is drawn, `retro` (cells, a first start's) or
`minimal` (thin lines). Any caller's, as `corners` is, and by name only. Expected values are written out here.
"""
import pytest                                                                # one case a value

from ade.model.settings import DEFAULTS, PERSON_ONLY, STYLES, SettingError, Settings, stored, to_keep, told, validate


def test_retro_at_a_first_start_and_with_a_file_that_does_not_name_it():
    """A person who never chose keeps the signs they know; the page is told the word beside every other value."""
    # Catches: a new default for everybody who updates, a page that has to guess.
    assert STYLES == ("retro", "minimal") and DEFAULTS.style == "retro"
    assert stored({}).style == "retro" and stored({"palette": "dark", "corners": "round"}).style == "retro"
    assert told(Settings(style="minimal"))["style"] == "minimal" and told(DEFAULTS)["style"] == "retro"


@pytest.mark.parametrize("value", ("retro", "minimal"))
def test_each_word_is_kept_and_read_back(value):
    # Catches: a choice that is gone at the next start.
    assert validate({"style": value}).style == value and stored(to_keep(Settings(style=value))).style == value


@pytest.mark.parametrize("value", ("Minimal", "retro ", "", None, True, 0, ["retro"]))
def test_another_word_is_refused_by_name(value):
    # Catches: a near miss kept, and a page that then draws neither.
    with pytest.raises(SettingError) as caught:
        validate({"style": value})
    assert caught.value.name == "style"


def test_the_file_names_it_only_once_it_was_changed():
    """0.1.1 refuses a file with a name it does not know: a person who left the signs as they were goes back to it with
    every setting."""
    # Catches: every setting lost to that version for one that nobody touched; a chosen «minimal» that is not written.
    assert "style" not in to_keep(DEFAULTS) and to_keep(Settings(style="minimal"))["style"] == "minimal"
    assert "style" not in to_keep(Settings(style="retro", zoom=140))


def test_any_callers_and_by_name_only():
    """As `corners`, from the window and from a terminal; `Settings(...)` by position keeps its meaning."""
    # Catches: a field put among those that are given by position; a setting a terminal cannot change.
    assert "style" not in PERSON_ONLY and Settings.__dataclass_fields__["style"].kw_only is True
    assert Settings("dark", "a font", 13, "round", None, 5.0, "as_left", 2.0, 10.0, "off").notify == "off"
