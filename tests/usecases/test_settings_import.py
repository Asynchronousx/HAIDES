"""Palette files through the use case: `themes`, `profiles`, `fonts` and `import_palette` of
`SettingsService`. A VS Code theme and a terminal profile each give a palette written to `themes/`; a profile with
no colours is not importable, with its reason; a missing colour is refused by name; a role failing a limit is named
in `failed`; a missing tool is None and a failing one an error. Expected values are written out here, never
produced by the code under test. Every name and colour is made up.
"""
import asyncio                                                               # the use cases' coroutines
import json                                                                  # a palette file offered for import
from pathlib import Path                                                     # the fixtures

import pytest                                                                # refusals

from ade.adapters.font_lister import FontListError                           # a failing fc-list
from ade.adapters.settings_store import StoreError                           # a file that cannot be read
from ade.adapters.terminal_profiles import ProfilesError                     # a failing dconf
from ade.model.palette import PaletteError                                   # a palette refused by name
from tests.usecases.settings_rig import MADE_UP, Settled                     # the service over the fakes

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"                  # made-up files in the real formats
THEME = (FIXTURES / "vscode-theme-open.json").read_text(encoding="utf-8")   # includes ./made-up-base.json
BASE = '{"type": "dark", "colors": {"editor.background": "#202020"}}'        # its include, made up
FIRST = "00000000-0000-4000-8000-000000000001"                               # the fixture's first profile
NO_COLOURS = ("[/]\nlist=['p-own', 'p-theme', 'p-default']\n\n[:p-own]\nvisible-name='Own colours'\n"
              "use-theme-colors=false\nbackground-color='#101010101010'\nforeground-color='#e0e0e0e0e0e0'\n"
              "palette=" + repr(["#202020"] * 8 + ["#e0e0e0"] * 8).replace('"', "'") + "\n\n"
              "[:p-theme]\nvisible-name='Follows the system'\n\n[:p-default]\nvisible-name='Defaults kept'\n"
              "use-theme-colors=false\n")                                    # three made-up profiles
NEAR_ORANGE = dict(MADE_UP, name="near orange", blue="#e8a060", bright_blue="#e8a868")  # its blue reads as orange


def run(coroutine):
    """One coroutine on a fresh loop."""
    return asyncio.run(coroutine)                                            # the result


def test_themes_lists_the_built_in_palettes_with_their_swatches_then_the_imported_ones():
    """Built in first, in their order, then `themes/` sorted; each with kind, note, ground, the six swatch roles
    (purple, blue, green, yellow, orange, red) after the limits, and the roles that failed."""
    # Catches: swatches drawn from underived or unlimited colours, an imported palette left out, a failure hidden.
    s = Settled()                                                            # the store
    s.store.themes["near orange"] = dict(NEAR_ORANGE)                        # imported, its blue fails limit 2
    s.store.themes["made-up night"] = dict(MADE_UP)                          # imported, passes
    themes = s.service.themes()                                              # the `themes` command's answer
    assert [t["name"] for t in themes] == ["haides", "haides-light", "dark", "light", "made-up night", "near orange"]
    assert themes[2] == {"name": "dark", "kind": "dark", "builtin": True, "note": "Monokai",
                         "ground": "#272822", "swatches": ["#b287fe", "#819aff", "#a6e22e", "#e2e22e", "#ee8450",
                                                           "#f9709f"], "failed": [], "problem": None}
    assert (themes[3]["kind"], themes[3]["ground"], themes[3]["swatches"][4]) == ("light", "#fafafa", "#ab4d14")
    assert themes[4]["swatches"] == ["#d090f0", "#70b0f0", "#80d080", "#e8d070", "#eca46c", "#f07868"]
    assert (themes[4]["builtin"], themes[4]["note"]) == (False, "imported")  # what the panel says of it
    assert (themes[5]["failed"], themes[5]["swatches"][1]) == (["blue"], "#e4e8ec")  # named; takes the text colour


def test_themes_lists_a_damaged_imported_palette_with_its_problem():
    """A file of `themes/` that is no palette any more is listed with what is wrong, never left out."""
    s = Settled()                                                            # the store
    s.store.themes["broken"] = {k: v for k, v in MADE_UP.items() if k != "ground"}  # its ground gone
    broken = s.service.themes()[4]                                           # after the four built in
    assert (broken["name"], broken["swatches"], broken["problem"]) == (
        "broken", [], {"kind": "settings", "message": "ground: missing", "raw": None})  # said, not drawn


def test_profiles_lists_each_with_whether_it_can_be_imported():
    """Every listed profile in the list's order; one with no colours of its own is not importable, with why."""
    s = Settled()                                                            # the fixture's seven
    first = run(s.service.profiles())[0]                                     # in the `list` key's order
    assert first == {"id": FIRST, "name": "Profile 1", "importable": True, "reason": None}
    s.profiles.raw = NO_COLOURS                                              # three made-up profiles
    assert run(s.service.profiles()) == [
        {"id": "p-own", "name": "Own colours", "importable": True, "reason": None},
        {"id": "p-theme", "name": "Follows the system", "importable": False,
         "reason": "follows the system theme: no colours of its own"},
        {"id": "p-default", "name": "Defaults kept", "importable": False,
         "reason": "keeps the default colours: background-color, foreground-color, palette not stored"}]


def test_profiles_is_none_without_dconf_and_an_error_when_it_fails():
    """No `dconf` (or nothing stored): None, so the panel says there are none; a failing one raises, raw kept."""
    # Catches: a failing dconf drawn as «no profiles» (a silent empty state).
    s = Settled()                                                            # the fakes
    s.profiles.raw = ""                                                      # prints nothing
    assert run(s.service.profiles()) is None                                 # none to offer
    s.profiles.error = ProfilesError("dconf ended with exit code 1", "error: made-up failure")
    with pytest.raises(ProfilesError) as caught:                             # never an empty list
        run(s.service.profiles())                                            # the command answers the error
    assert caught.value.raw == "error: made-up failure"                      # its raw output kept


def test_fonts_lists_the_families_none_without_fc_list_and_an_error_when_it_fails():
    """The installed monospace families as the lister gives them; None without `fc-list`; a failure raises."""
    s = Settled()                                                            # two made-up families, one twice
    assert run(s.service.fonts()) == {"families": ["Hack Nerd Font Mono", "Source Code Pro"],  # each once,
                                      "terminal": None, "system": None}     # sorted; no terminal's font read
    s.fonts.families, s.fonts.system = None, "Made-Up Mono"                  # no fc-list; what is drawn then
    assert run(s.service.fonts()) == {"families": None, "terminal": None, "system": "Made-Up Mono"}  # the panel offers a free-text field
    s.fonts.error = FontListError("fc-list ended with exit code 1", "made-up output")
    with pytest.raises(FontListError):                                       # never an empty list
        run(s.service.fonts())                                               # the command answers the error


def test_a_vscode_theme_is_imported_with_its_include_and_not_applied():
    """The theme's terminal colours become `themes/<file name>.json`, listed, not applied."""
    # Catches: an import that applies itself, or a theme whose include is never read.
    s = Settled()                                                            # the store
    s.service.load()                                                         # haides applied
    s.store.imports.update({"/made-up/themes/open-dark.json": THEME, "/made-up/themes/made-up-base.json": BASE})
    name = run(s.service.import_palette("vscode", "/made-up/themes/open-dark.json"))  # the theme file
    assert name == "open-dark"                                               # its file's name
    kept = s.store.themes["open-dark"]                                       # written whole
    assert (kept["name"], kept["kind"], kept["ground"], kept["text"], kept["cursor"]) == (
        "open-dark", "dark", "#15171e", "#d0d4dc", "#ffcc66")                # terminal.* over editor.*
    assert (kept["black"], kept["bright_black"], kept["bright_white"]) == ("#22252e", "#5a5f6b", "#f2f4f8")
    assert "roles" not in kept and s.settings["values"]["palette"] == "haides"  # nothing stated; not applied
    assert [t["name"] for t in s.service.themes()][-1] == "open-dark"        # listed


def test_a_vscode_theme_whose_include_leaves_its_folder_is_refused():
    """An include is followed once, within the theme's own folder."""
    s = Settled()                                                            # the store
    s.store.imports["/made-up/themes/t.json"] = THEME.replace("./made-up-base.json", "../elsewhere/base.json")
    with pytest.raises(PaletteError) as caught:                              # refused before any read
        run(s.service.import_palette("vscode", "/made-up/themes/t.json"))
    assert caught.value.colour == "include" and s.store.themes == {}         # nothing written


def test_a_vscode_theme_without_terminal_colours_is_refused():
    """A theme that defines no terminal colours."""
    s = Settled()                                                            # the store
    s.store.imports["/made-up/editor-only.json"] = '{"colors": {"editor.background": "#101010"}}'
    with pytest.raises(PaletteError) as caught:                              # refused
        run(s.service.import_palette("vscode", "/made-up/editor-only.json"))
    assert str(caught.value) == "terminal: the theme defines no terminal colours" and s.store.themes == {}


def test_a_terminal_profile_is_imported_by_its_id():
    """The profile whose id is given: its visible name, its ground, text and 16; the cursor is the text."""
    s = Settled()                                                            # the fixture's seven
    assert run(s.service.import_palette("profile", FIRST)) == "Profile 1"    # its visible name
    kept = s.store.themes["Profile 1"]                                       # written
    assert (kept["ground"], kept["text"], kept["cursor"], kept["black"]) == ("#3779b1", "#156075", "#156075", "#4cda26")
    failed = next(t for t in s.service.themes() if t["name"] == "Profile 1")["failed"]  # its limits, as listed
    assert failed == ["text", "dim", "purple", "blue", "green", "red", "yellow", "orange"]  # every role named


def test_a_profile_without_colours_or_unknown_is_refused_with_its_reason():
    """Not importable: refused with the reason the list gives; an id the dump does not list: said."""
    s = Settled()                                                            # the store
    s.profiles.raw = NO_COLOURS                                              # three made-up profiles
    with pytest.raises(PaletteError) as caught:                              # its reason
        run(s.service.import_palette("profile", "p-theme"))
    assert str(caught.value) == "profile: follows the system theme: no colours of its own"
    with pytest.raises(LookupError) as unknown:                              # not listed
        run(s.service.import_palette("profile", "p-none"))
    assert str(unknown.value) == "no terminal profile has the id 'p-none'" and s.store.themes == {}


def test_a_palette_file_is_imported_and_a_missing_colour_is_refused_by_name():
    """The app's own format: written under its own name; one lacking a colour is refused naming it."""
    # Catches: a palette file missing a colour accepted and derived from nothing.
    s = Settled()                                                            # the store
    s.store.imports["/made-up/night.json"] = json.dumps(MADE_UP)             # whole
    assert run(s.service.import_palette("file", "/made-up/night.json")) == "made-up night"  # its `name`
    assert s.store.themes["made-up night"]["bright_cyan"] == "#60d0d0"       # the 16 kept
    s.store.imports["/made-up/half.json"] = json.dumps({k: v for k, v in MADE_UP.items() if k != "bright_cyan"})
    with pytest.raises(PaletteError) as caught:                              # refused
        run(s.service.import_palette("file", "/made-up/half.json"))
    assert (caught.value.colour, caught.value.reason) == ("bright_cyan", "missing")  # named
    assert list(s.store.themes) == ["made-up night"]                         # nothing more written


def test_an_import_named_like_a_built_in_palette_keeps_both():
    """An imported palette never replaces a built-in one: its name is marked."""
    s = Settled()                                                            # the store
    s.store.imports["/made-up/dark.json"] = json.dumps(dict(MADE_UP, name="dark"))  # the same name
    assert run(s.service.import_palette("file", "/made-up/dark.json")) == "dark (imported)"
    assert [t["name"] for t in s.service.themes()] == ["haides", "haides-light", "dark", "light", "dark (imported)"]


def test_an_import_path_must_be_absolute_and_readable():
    """A relative path is refused; a file the store cannot read is refused with the store's words."""
    s = Settled()                                                            # the store
    with pytest.raises(ValueError) as relative:                              # no folder to read it from
        run(s.service.import_palette("file", "night.json"))
    assert str(relative.value) == "night.json: give the file's absolute path"
    with pytest.raises(StoreError) as missing:                               # as the store says it
        run(s.service.import_palette("vscode", "/made-up/none.json"))
    assert str(missing.value) == "/made-up/none.json: no such file"
    s.store.imports["/made-up/not.json"] = "{ not json"                      # damaged
    with pytest.raises(PaletteError) as damaged:                             # said as a palette refusal
        run(s.service.import_palette("file", "/made-up/not.json"))
    assert damaged.value.colour == "palette" and s.store.themes == {}        # nothing written


def test_imported_palettes_are_listed_as_a_person_reads_them():
    """Case aside, then exactly: a profile's capitalised name does not jump before every lower-case one."""
    s = Settled()                                                            # the store
    for name in ("Profile 1", "made-up night", "Zeta", "alpha"):             # mixed case
        s.store.themes[name] = dict(MADE_UP, name=name)                      # imported
    assert [t["name"] for t in s.service.themes()][4:] == ["alpha", "made-up night", "Profile 1", "Zeta"]
