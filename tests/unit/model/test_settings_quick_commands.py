"""The setting `quick_commands`: `asked` (the line at the foot comes by its key) or `always`, `asked` at a first start,
a person's only (changed through the generic command `setting`, as `notify` is), declared right after `poll_hidden_s`
so that the last five fields and `zoom` last stay where four checks of other stages pin them. Expected values are
written out here.
"""
import pytest                                                                # parametrised refusals

from ade.model.settings import (DEFAULTS, PERSON_ONLY, QUICK_COMMANDS, SettingError, Settings, stored,
                                to_keep, validate)                           # under test


def test_the_two_values_and_asked_at_a_first_start():
    """`asked` and `always`, in that order; a first start (nothing stored) has `asked`."""
    # Catches: a line at the foot that nobody asked for, or a third value.
    assert QUICK_COMMANDS == ("asked", "always")                             # the closed list
    assert DEFAULTS.quick_commands == "asked" and validate({}).quick_commands == "asked"  # nothing stored


@pytest.mark.parametrize("was", ["shown", "hidden"])
def test_a_file_of_0_1_1_reads_asked_whatever_its_key_menu_says(was):
    """That version wrote `key_menu` whole, its default too: a kept one is no choice, and leaves in silence."""
    # Catches: whoever updates keeps the old line at the foot, or has the whole file refused.
    kept = stored({"palette": "dark", "notify": "needs", "edge_peek": "off", "zoom": 90, "key_menu": was})
    assert (kept.quick_commands, kept.edge_peek, kept.zoom) == ("asked", "off", 90)  # the rest as kept
    assert "key_menu" not in to_keep(kept) and "quick_commands" not in to_keep(kept)  # which 0.1.1 would refuse
    chosen = Settings(quick_commands="always")                               # a choice of today
    assert to_keep(chosen)["quick_commands"] == "always" and stored(to_keep(chosen)) == chosen


@pytest.mark.parametrize("value", ["asked", "always"])
def test_each_value_is_kept(value):
    """Each value reads back as given."""
    # Catches: a value silently turned into the other one.
    assert validate({"quick_commands": value}).quick_commands == value       # as given


@pytest.mark.parametrize("value", ["Asked", "ALWAYS", "shown", "on", "off", "", None, True, 0])
def test_any_other_value_is_refused_by_its_name(value):
    """Anything but the two words is refused, naming the setting."""
    # Catches: a misspelt or typed value taken (the page would then show neither choice chosen, and hide nothing).
    with pytest.raises(SettingError) as caught:                              # refused
        validate({"quick_commands": value})                                  # checked
    assert caught.value.name == "quick_commands"                             # named


def test_declared_before_notify_and_a_persons_only():
    """The field comes right after `poll_hidden_s`, before `notify`; the last five fields and `zoom` last are unmoved;
    it is a person's only."""
    # Catches: the field declared among the last five (four checks of other stages pin them, and a caller that builds
    # `Settings` by position shifts), or the setting left to any caller (an outside session could change what the
    # person sees at the foot).
    names = list(Settings.__dataclass_fields__)                              # in declaration order
    assert names[names.index("poll_hidden_s") + 1] == "quick_commands"       # its place
    assert names[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]  # unmoved
    assert "quick_commands" in PERSON_ONLY                                         # a person's only


def test_by_name_only_so_a_construction_by_position_keeps_its_meaning():
    """`quick_commands` is keyword-only: `Settings(...)` by position (a check builds it so, up to `notify`) still
    gives its twelfth value to `notify`."""
    # Catches: a field declared before `notify` that takes `notify`'s place in a construction by position.
    assert Settings.__dataclass_fields__["quick_commands"].kw_only is True   # by name only
    by_place = Settings("dark", "a font", 13, "round", None, 5.0, "as_left", 2.0, 10.0, "off")
    assert (by_place.notify, by_place.quick_commands) == ("off", "asked")    # the twelfth is `notify`'s
