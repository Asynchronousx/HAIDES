"""`model/settings.validate`: the settings a stored file gives, each within its limits."""
import pytest                                                                # tables of cases

from ade.model.settings import DEFAULTS, PERSON_ONLY, SettingError, Settings, validate  # under test


def test_corners_square_or_round_only():
    """Corners: `square` or `round`, nothing else; left out, `square`."""
    # Catches: a third value (or a misspelling) reaching the page, where it would pick no radius at all.
    assert validate({"corners": "square"}).corners == "square"               # the default, stated
    assert validate({"corners": "round"}).corners == "round"                 # the other one, kept as saved
    assert validate({}).corners == "square"                                  # left out: the default
    for bad in ("rounded", "Round", "", None, 6, True):                      # near misses and other types
        with pytest.raises(SettingError) as caught:                          # refused
            validate({"corners": bad})                                       # checked
        assert caught.value.name == "corners"                                # named


def test_empty_file_gives_the_defaults():
    """Every key left out takes its default."""
    assert validate({}) == DEFAULTS == Settings()                            # the first start's settings


def test_every_setting_within_its_limits_is_kept():
    """One value of each setting, away from its default."""
    data = {"palette": "dark", "font": "DejaVu Sans Mono", "size": 24, "corners": "round",
            "cap": 1, "quiet_seconds": 0, "start": "session_alone",
            "poll_visible_s": 1, "poll_hidden_s": 30.5, "notify": "needs"}   # every field but the zoom
    assert validate(data) == Settings("dark", "DejaVu Sans Mono", 24, "round", 1, 0.0,
                                      "session_alone", 1.0, 30.5, "needs")   # seconds as floats
    assert validate({"cap": None}).cap is None and validate({"size": 9}).size == 9  # no cap; the size's floor


@pytest.mark.parametrize("name, value", [
    ("size", 8), ("size", 25), ("size", "13"), ("size", 13.0), ("size", True),  # the range, the type
    ("cap", 0), ("cap", -1), ("cap", "2"), ("cap", False),                   # a cap below 1, or not a number
    ("quiet_seconds", -0.1), ("quiet_seconds", float("nan")), ("quiet_seconds", float("inf")), ("quiet_seconds", "5"),
    ("poll_visible_s", 0), ("poll_hidden_s", -2), ("poll_visible_s", True),  # a poll above zero
    ("start", "as left"), ("palette", ""), ("font", "  "), ("font", None),
    ("colour", "red"),                                                       # an unknown setting
])
def test_out_of_limits_refused_by_name(name, value):
    """A wrong type, a value outside its limits or an unknown key: `SettingError` naming the setting."""
    # Catches: a setting that would make the app misbehave (no poll, a negative quiet period) taken silently.
    with pytest.raises(SettingError) as caught:                              # refused
        validate({name: value})                                              # checked
    assert caught.value.name == name                                         # named


def test_a_file_that_is_not_an_object_refused():
    """A list where the settings' object should be."""
    with pytest.raises(SettingError):                                        # refused as a whole
        validate(["size", 12])                                               # not a mapping


@pytest.mark.parametrize("value", ["off", "needs", "all"])
def test_notify_takes_its_three_values(value):
    """Desktop notifications: none, «needs you» only, or both kinds."""
    # Catches: one of the three choices of the settings line refused when the person clicks it.
    assert validate({"notify": value}).notify == value                       # kept as given


@pytest.mark.parametrize("value", ["loud", "All", "", None, True, 1])
def test_notify_refuses_a_fourth_value_by_name(value):
    """A value outside the three, or of another type, is refused naming the setting."""
    # Catches: a misspelt or made-up value taken silently (the rule would then let through what nobody chose).
    with pytest.raises(SettingError) as caught:                              # refused
        validate({"notify": value})                                          # checked
    assert caught.value.name == "notify"                                     # named
    assert caught.value.reason == f"must be one of ['off', 'needs', 'all'], not {value!r}"  # with the three


def test_a_file_written_before_notify_loads_all():
    """A `settings.json` with no `notify` (an older file) loads with `all`, a first start's."""
    # Catches: an old file refused whole, or notifications off for someone who never chose so.
    assert validate({"size": 12, "zoom": 90}).notify == "all" and DEFAULTS.notify == "all"


def test_notify_is_declared_before_zoom_and_is_the_persons():
    """`notify` comes before `zoom` (which stays the last field), right before `edge_peek`, and is one of
    `PERSON_ONLY`."""
    # Catches: zoom no longer last (a test or a caller that builds `Settings` by position shifts), or an outside
    # caller allowed to switch the person's notifications off.
    assert list(Settings.__dataclass_fields__)[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]
    assert "notify" in PERSON_ONLY
