"""The setting `updates` («a setting turns the check off»): `on` or `off`,
`on` at a first start, a person's only (changed through the generic command `setting`, as `quick_commands` is), declared right
after `quick_commands` and before `notify`, keyword-only, so that `quick_commands` stays right after `poll_hidden_s` and the last
five fields stay where checks of other stages pin them. The page reads it before it calls the check; the shell keeps no
settings file. Expected values are written out here.
"""
import pytest                                                                # parametrised refusals

from ade.model.settings import DEFAULTS, PERSON_ONLY, UPDATES, SettingError, Settings, validate  # under test


def test_the_two_values_and_on_at_a_first_start():
    """`on` and `off`, in that order; a first start (nothing stored) has the check `on`."""
    # Catches: the check off at a first start (a newer release is found and offered), or a
    # third value.
    assert UPDATES == ("on", "off")                                          # the closed list
    assert DEFAULTS.updates == "on" and validate({}).updates == "on"         # nothing stored: on


def test_a_file_written_before_the_field_reads_on():
    """A settings file of an earlier version (other fields, no `updates`) loads with the check `on`."""
    # Catches: an older settings file refused, or read as `off`, after the field was added.
    older = {"palette": "dark", "quick_commands": "always", "notify": "needs", "zoom": 90}  # no `updates` in it
    kept = validate(older)                                                   # loaded
    assert (kept.updates, kept.quick_commands, kept.notify, kept.zoom) == ("on", "always", "needs", 90)  # the rest as kept


@pytest.mark.parametrize("value", ["on", "off"])
def test_each_value_is_kept(value):
    """Each value reads back as given."""
    # Catches: a value silently turned into the other one.
    assert validate({"updates": value}).updates == value                     # as given


@pytest.mark.parametrize("value", ["On", "OFF", "shown", "hidden", "yes", "", None, True, 0])
def test_any_other_value_is_refused_by_its_name(value):
    """Anything but the two words is refused, naming the setting."""
    # Catches: a misspelt or typed value taken (the page would then call the check, or not, on a guess).
    with pytest.raises(SettingError) as caught:                              # refused
        validate({"updates": value})                                         # checked
    assert caught.value.name == "updates"                                    # named


def test_declared_right_after_quick_commands_and_a_persons_only():
    """The field comes right after `quick_commands`, before `notify`; `quick_commands` stays right after `poll_hidden_s`; the last
    five fields and `zoom` last are unmoved; it is a person's only."""
    # Catches: the field declared before `quick_commands` (a check of `quick_commands` pins it right after `poll_hidden_s`),
    # among the last five (other checks pin them), or left to any caller (another session could turn off the
    # person's check, or turn it on where the person turned it off).
    names = list(Settings.__dataclass_fields__)                              # in declaration order
    assert names[names.index("poll_hidden_s") + 1:names.index("poll_hidden_s") + 3] == ["quick_commands", "updates"]
    assert names[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]  # unmoved
    assert "updates" in PERSON_ONLY                                          # a person's only


def test_by_name_only_so_a_construction_by_position_keeps_its_meaning():
    """`updates` is keyword-only: `Settings(...)` by position (a check builds it so, up to `notify`) still
    gives its twelfth value to `notify`."""
    # Catches: a field declared before `notify` that takes `notify`'s place in a construction by position.
    assert Settings.__dataclass_fields__["updates"].kw_only is True          # by name only
    by_place = Settings("dark", "a font", 13, "round", None, 5.0, "as_left", 2.0, 10.0, "off")
    assert (by_place.notify, by_place.updates) == ("off", "on")              # the twelfth is `notify`'s
