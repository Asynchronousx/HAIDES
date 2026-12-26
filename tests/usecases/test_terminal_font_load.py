"""`SettingsService.load_terminal_font` and `fonts`: at start, after `load`, the family and
size of GNOME Terminal's default profile become the settings in use on a first start only, pushed and never written;
`fonts` lists that family first and says which it is; anything that names no font keeps Hack Nerd Font Mono 13 px,
said once in the log. Dumps are written here (made-up ids and fonts). Expected values are written out here."""
import asyncio                                                               # the async calls

from ade.adapters.terminal_profiles import ProfilesError                     # a failing dconf
from tests.usecases.settings_rig import Settled                              # the service over the fakes

B = "00000000-0000-4000-8000-0000000000bb"                                   # a made-up profile id
OWN = f"[/]\nlist=['{B}']\ndefault='{B}'\n\n[:{B}]\nfont='Source Code Pro Medium 10.5'\nuse-system-font=false\n"


def run(coroutine):
    """One coroutine to its end."""
    return asyncio.run(coroutine)                                            # a fresh loop


def started(raw: "str | None", stored: "dict | None" = None) -> Settled:
    """The service over a dump `raw` ("": no dconf) and a kept file `stored`, after `load` and the terminal's font."""
    s = Settled()                                                            # fresh fakes
    if stored is not None:                                                   # a kept file
        s.store.save_settings(stored)                                        # as a person's change wrote it
    s.profiles.raw = raw                                                     # what `dconf dump` prints
    s.service.load()                                                         # at start
    run(s.service.load_terminal_font())                                      # right after it
    return s


def font_events(s: Settled) -> list:
    """The log's lines about the terminal's font."""
    return [e for e in s.log.events if e[0] == "settings.terminal_font"]     # in order


def test_a_first_start_takes_the_terminals_own_font_pushed_and_not_written():
    """No kept file: Source Code Pro 10.5 pt → 14 px, pushed; nothing written; `fonts` lists it first."""
    # Catches: the terminal's font ignored on a first start, written into the person's file, or listed elsewhere.
    s = started(OWN)                                                         # a first start
    assert (s.settings["values"]["font"], s.settings["values"]["size"]) == ("Source Code Pro", 14)
    assert s.settings["vars"]["--font"] == '"Source Code Pro", monospace' and s.store.settings == {}  # nothing written
    s.fonts.families = ["Hack Nerd Font Mono", "Source Code Pro", "Adwaita Mono"]  # the lister's
    assert run(s.service.fonts()) == {"families": ["Source Code Pro", "Adwaita Mono", "Hack Nerd Font Mono"],
                                      "terminal": "Source Code Pro", "system": None}  # first, once; the rest as listed (sorted)
    assert font_events(s) == []                                              # nothing to say


def test_a_kept_font_stays_and_the_list_still_names_the_terminals_first():
    """A kept file with a font (the person's Liberation Mono 12): unchanged; `fonts` still puts the terminal's first."""
    # Catches: a person's chosen font replaced at every start.
    s = started(OWN, {"font": "Liberation Mono", "size": 12})                # not a first start
    assert (s.settings["values"]["font"], s.settings["values"]["size"]) == ("Liberation Mono", 12)
    s.fonts.families = ["Liberation Mono"]                                   # the lister's
    assert run(s.service.fonts()) == {"families": ["Source Code Pro", "Liberation Mono"], "terminal": "Source Code Pro",
                                      "system": None}


def test_no_font_named_keeps_hack_13_and_says_it_once():
    """The shared fixture (no `default=`), no dconf, a failing dconf: Hack Nerd Font Mono 13, one log line each."""
    # Catches: every fake run moved off its 13 px geometry, or a failure that stops the start or says nothing.
    for raw, error in ((None, None), ("", None), (OWN, ProfilesError("dconf ended with exit code 1", "made-up"))):
        s = Settled()                                                        # fresh fakes
        if raw is not None:                                                  # None: the shared fixture, unchanged
            s.profiles.raw = raw                                             # "": no dconf
        s.profiles.error = error                                             # a failing dconf, when given
        s.service.load()                                                     # at start
        run(s.service.load_terminal_font())                                  # never raises
        assert (s.settings["values"]["font"], s.settings["values"]["size"]) == ("Hack Nerd Font Mono", 13)
        assert len(font_events(s)) == 1 and set(font_events(s)[0][1]) == {"error"}  # said once
        assert run(s.service.fonts())["terminal"] is None                    # the page says no note


def test_a_system_with_no_such_terminal_is_no_error():
    """A system that never has a terminal profile: the default font, the reason said once, and nothing is asked."""
    # Catches: a line of the log that speaks of `dconf` as a failure, at every start on a system that has none.
    s = Settled()                                                            # fresh fakes
    s.profiles.absent = "not available on this system: the terminal's own font"  # as its adapter says it
    s.profiles.error = ProfilesError("asked", "made-up")                     # an answer to a question nobody asks
    s.service.load()                                                         # at start
    run(s.service.load_terminal_font())
    assert font_events(s) == [("settings.terminal_font", {"reason": s.profiles.absent})]
    assert (s.settings["values"]["font"], s.settings["values"]["size"]) == ("Hack Nerd Font Mono", 13)
