"""The `set_*` of `SettingsService`: each checks the value, keeps it (`store.save_settings`) and pushes
the settings; a refused value raises the model's `SettingError` and changes nothing. Expected values are written
out here, never produced by the code under test.
"""
import asyncio                                                               # the table's call is a coroutine

import pytest                                                                # refusals

from ade.model.settings import SettingError                                  # the model's refusal
from ade.usecases.commands.table import PAGE_CALLER                          # a person's page
from tests.usecases.rig import Rig                                           # the real wiring over the fakes
from tests.usecases.settings_rig import MADE_UP, Settled                     # the service over the fakes


def loaded(**stored) -> Settled:
    """The service over a store holding `stored` as `settings.json`, loaded."""
    s = Settled()                                                            # fresh fakes
    s.store.settings = dict(stored)                                          # what was kept
    s.service.load()                                                         # at start
    return s                                                                 # ready


def unchanged(s: Settled, call, *args) -> SettingError:
    """Run a refused change: it raises `SettingError`, keeps nothing and pushes nothing; the error is returned."""
    before, saved, count = s.hub.state()["settings"], dict(s.store.settings), len(s.pushed)  # as it was
    with pytest.raises(SettingError) as caught:                              # refused
        call(*args)                                                          # the change
    assert (s.hub.state()["settings"], s.store.settings, len(s.pushed)) == (before, saved, count)  # nothing moved
    return caught.value                                                      # for the name and reason


def test_size_is_kept_and_pushed():
    """`size 15`: the variable, the setting, the file."""
    # Catches: a size pushed and not kept (lost at the next start), or kept and not pushed (no change on screen).
    s = loaded()                                                             # the defaults
    s.service.set_size(15)                                                   # one step up and one more
    assert (s.settings["vars"]["--size"], s.settings["values"]["size"], s.service.get().size) == ("15px", 15, 15)
    assert s.store.settings["size"] == 15 and s.store.settings["palette"] == "haides"  # the whole file, kept


def test_size_out_of_range_changes_nothing():
    """9 to 24 only (`FONT_SIZE_MIN`, `FONT_SIZE_MAX`)."""
    s = loaded()                                                             # the defaults
    assert unchanged(s, s.service.set_size, 25).name == "size"               # one over
    assert unchanged(s, s.service.set_size, 8).name == "size"                # one under


def test_font_is_kept_and_pushed_as_a_css_family():
    """Any family name: the page gets it quoted, with the system monospace after it."""
    s = loaded()                                                             # the defaults
    s.service.set_font("Made-up Mono")                                       # a family the machine has
    assert s.settings["vars"]["--font"] == '"Made-up Mono", monospace' and s.store.settings["font"] == "Made-up Mono"
    assert unchanged(s, s.service.set_font, "  ").name == "font"             # an empty name is refused


def test_corners_square_or_round_only_and_the_radius_follows():
    """`round` gives `--radius: 6px`, `square` gives `0px`; any other word changes nothing."""
    # Catches: a third value accepted, or the radius not following the setting (gate: one radius variable).
    s = loaded()                                                             # square by default
    s.service.set_corners("round")                                           # rounded
    assert (s.settings["vars"]["--radius"], s.store.settings["corners"]) == ("6px", "round")
    s.service.set_corners("square")                                          # back
    assert (s.settings["vars"]["--radius"], s.store.settings["corners"]) == ("0px", "square")
    for bad in ("rounded", "Round", ""):                                     # near misses
        assert unchanged(s, s.service.set_corners, bad).name == "corners"    # refused by name


def test_palette_built_in_is_applied_at_once_with_its_kind():
    """`light`: the variables, the widget's theme and the kind (the launches' `-ansi` theme) all follow."""
    s = loaded()                                                             # haides
    s.service.set_palette("light")                                           # applied
    assert (s.settings["kind"], s.settings["vars"]["--ground"], s.settings["ansi"]["background"]) == (
        "light", "#fafafa", "#fafafa")                                       # page, widget, kind
    assert s.service.palette().kind == "light" and s.store.settings["palette"] == "light"  # launches; kept
    s.service.set_palette("dark")                                            # another
    assert (s.settings["kind"], s.settings["vars"]["--ground"], s.settings["vars"]["--red"]) == (
        "dark", "#272822", "#f9709f")                                        # its stated red


def test_palette_imported_is_applied():
    """A palette of `themes/` is read, derived, its limits applied, and pushed."""
    s = loaded()                                                             # haides
    s.store.themes["made-up night"] = dict(MADE_UP)                          # imported before
    s.service.set_palette("made-up night")                                   # applied
    assert (s.settings["vars"]["--ground"], s.settings["values"]["palette"]) == ("#101418", "made-up night")


def test_palette_unknown_or_broken_changes_nothing_and_names_why():
    """No such palette, or one missing a colour: `SettingError` on `palette`, with the reason; nothing moves."""
    # Catches: a broken file applied half, or the setting kept although the palette could not be read.
    s = loaded()                                                             # haides
    assert unchanged(s, s.service.set_palette, "none such").reason == "themes/none such.json: no such palette"
    s.store.themes["broken"] = {k: v for k, v in MADE_UP.items() if k != "text"}  # its text gone
    error = unchanged(s, s.service.set_palette, "broken")                    # refused
    assert (error.name, error.reason) == ("palette", "text: missing")        # the colour named


def test_person_only_settings_take_text_and_numbers():
    """The cap and the quiet period: from the `setting` command's text or a number."""
    s = loaded()                                                             # the defaults
    s.service.set_person_only("quiet_seconds", "2.5")                        # text, as the command sends it
    s.service.set_person_only("cap", "3")                                    # a whole number in text
    assert (s.service.get().quiet_seconds, s.service.get().cap) == (2.5, 3)
    s.service.set_person_only("cap", 4)                                      # a number
    assert s.service.get().cap == 4
    s.service.set_person_only("cap", 3)                                      # as before
    assert (s.store.settings["quiet_seconds"], s.store.settings["cap"]) == (2.5, 3)  # kept
    s.service.set_person_only("cap", "")                                     # empty: no cap
    assert s.service.get().cap is None and s.settings["values"]["cap"] is None  # pushed


def test_person_only_refuses_other_settings_and_bad_values():
    """Only the eight of `PERSON_ONLY`; a value outside its limits changes nothing."""
    s = loaded()                                                             # the defaults
    assert unchanged(s, s.service.set_person_only, "size", "15").name == "size"  # not a person-only setting
    assert unchanged(s, s.service.set_person_only, "cap", "0").name == "cap"  # a cap below 1
    assert unchanged(s, s.service.set_person_only, "cap", "1.5").name == "cap"  # not whole
    assert unchanged(s, s.service.set_person_only, "quiet_seconds", "soon").name == "quiet_seconds"  # not a number


def test_the_table_reaches_each_setting(tmp_path):
    """Through the table, as the page sends them: each answers ok and the state follows; a refusal is an answer."""
    rig = Rig(tmp_path)                                                      # the real wiring

    async def body():
        rig.settings.load()                                                  # as at start
        calls = [("palette", {"name": "light"}), ("font", {"family": "Made-up Mono"}), ("size", {"px": 14}),
                 ("corners", {"value": "round"})]                            # one of each
        answers = [await rig.table.call(name, args, PAGE_CALLER) for name, args in calls]  # in order
        refused = await rig.table.call("size", {"px": 40}, PAGE_CALLER)      # out of range
        return answers, refused
    answers, refused = asyncio.run(body())                                   # one loop
    assert answers == [{"ok": True, "result": None}] * 4                     # each applied
    vars_ = rig.hub.state()["settings"]["vars"]                              # as pushed
    assert (vars_["--ground"], vars_["--font"], vars_["--size"], vars_["--radius"]) == (
        "#fafafa", '"Made-up Mono", monospace', "14px", "6px")
    assert refused == {"ok": False, "error": "size: must be from 9 to 24, not 40"}  # the model's words
