"""The setting `sound` (the notice's soft tap): `on` or `off`, `on` at a first start, a person's only (changed through
the generic command `setting`, as `updates` is), declared right after `updates` and before `notify`, keyword-only, so
that `quick_commands` and `updates` stay right after `poll_hidden_s` and the last five fields stay where checks of other stages
pin them. Not a value of `notify`, which says which events show. Expected values are written out here.
"""
import pytest                                                                # parametrised refusals

from ade.model.settings import DEFAULTS, PERSON_ONLY, SOUND, SettingError, Settings, validate  # under test


def test_the_two_values_and_on_at_a_first_start():
    """`on` and `off`, in that order; a first start (nothing stored) has the sound `on`."""
    # Catches: the tap off at a first start (the person never hears it unless he finds the row), or a third value.
    assert SOUND == ("on", "off")                                            # the closed list
    assert DEFAULTS.sound == "on" and validate({}).sound == "on"             # nothing stored: on


def test_a_file_written_before_the_field_reads_on():
    """A settings file of an earlier version (other fields, no `sound`) loads with the sound `on`."""
    # Catches: an older settings file refused, or read as `off`, after the field was added.
    older = {"palette": "dark", "updates": "off", "notify": "needs", "zoom": 90}  # no `sound` in it
    kept = validate(older)                                                   # loaded
    assert (kept.sound, kept.updates, kept.notify, kept.zoom) == ("on", "off", "needs", 90)  # the rest as kept


@pytest.mark.parametrize("value", ["on", "off"])
def test_each_value_is_kept(value):
    """Each value reads back as given."""
    # Catches: a value silently turned into the other one.
    assert validate({"sound": value}).sound == value                         # as given


@pytest.mark.parametrize("value", ["On", "OFF", "shown", "hidden", "yes", "", None, True, 0])
def test_any_other_value_is_refused_by_its_name(value):
    """Anything but the two words is refused, naming the setting."""
    # Catches: a misspelt or typed value taken (the page would then play, or not, on a guess).
    with pytest.raises(SettingError) as caught:                              # refused
        validate({"sound": value})                                           # checked
    assert caught.value.name == "sound"                                      # named


def test_declared_right_after_updates_and_a_persons_only():
    """The field comes right after `updates`, both after `quick_commands`, right after `poll_hidden_s`; the last five
    fields and `zoom` last are unmoved; it is a person's only."""
    # Catches: the field declared before `quick_commands` or `updates` (checks of theirs pin them right after
    # `poll_hidden_s`), among the last five (other checks pin them), or left to any caller (another session could
    # silence the person's notice, or make it sound where the person turned it off).
    names = list(Settings.__dataclass_fields__)                              # in declaration order
    at = names.index("poll_hidden_s")                                        # the field before the three
    assert names[at + 1:at + 4] == ["quick_commands", "updates", "sound"]          # in that order
    assert names[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]  # unmoved
    assert "sound" in PERSON_ONLY                                            # a person's only


def test_by_name_only_so_a_construction_by_position_keeps_its_meaning():
    """`sound` is keyword-only: `Settings(...)` by position (a check builds it so, up to `notify`) still gives its
    twelfth value to `notify`."""
    # Catches: a field declared before `notify` that takes `notify`'s place in a construction by position.
    assert Settings.__dataclass_fields__["sound"].kw_only is True            # by name only
    by_place = Settings("dark", "a font", 13, "round", None, 5.0, "as_left", 2.0, 10.0, "off")
    assert (by_place.notify, by_place.sound) == ("off", "on")                # the twelfth is `notify`'s
