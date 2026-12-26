"""The key map on each system (`model.keymap` over `model.keymap_hosts`): the map of a first start, the chords a kept map
may bind there, and the names the page gives to a key (`tests/fixtures/host_chords.json`, the table `js/keys` is checked
on too). On the first system everything is as it was."""
import json                                                                  # the shared table
import re                                                                    # a listener in the page's sources
from pathlib import Path                                                     # its place

import pytest                                                                # tables of cases

from ade.model.keymap import (DEFAULT_KEYS, WINDOW_COMMANDS, KeymapError, default_keys, reserved_chord,  # under test
                              validate, window_chords)
from ade.model.keymap_hosts import NEEDED, PASTES, SYSTEM                    # the chords left alone, by system
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names

ROOT = Path(__file__).resolve().parents[3]                                   # the repository
PRESSED = json.loads((ROOT / "tests/fixtures/host_chords.json").read_text(encoding="utf-8"))["cases"]  # keys and names
NAMES = ("tab", "fold", "unfold", "stop", "restart", "centre", "zoom-in", "zoom-out", "zoom-reset", "hide", "pin",
         "shell")                                                            # a table's names, written out
HOSTS = (LINUX, MACOS, WINDOWS)                                              # each of them


def refused(keys: dict, host: str) -> str:
    """Why `validate` refuses this map there; "" when it takes it."""
    try:
        validate(keys, NAMES, host)                                          # as `keys.json` is read
    except KeymapError as error:                                             # named
        return str(error)                                                    # its words
    return ""                                                                # kept


def test_the_first_map_takes_the_main_key_of_each_system():
    # Catches: a zoom that needs Ctrl where every other program zooms with Meta; a chord moved onto one the system has
    # for itself (`meta+q` would quit); or today's map changed.
    assert default_keys() == default_keys(LINUX) == default_keys(WINDOWS) == dict(DEFAULT_KEYS)  # one map for two
    assert list(default_keys(LINUX)) == list(DEFAULT_KEYS)                   # in one order: the key menu follows it
    there, here = default_keys(MACOS), dict(DEFAULT_KEYS)                    # the second system's, and today's
    assert {c: there[c] for c in there if c not in here} == {
        "meta++": "zoom-in", "meta+=": "zoom-in", "meta+-": "zoom-out", "meta+0": "zoom-reset", "meta+shift+s": "shell",
        "meta+shift+v": "page:view"}
    assert [c for c in here if c not in there] == ["ctrl++", "ctrl+=", "ctrl+-", "ctrl+0", "ctrl+shift+s",
                                                   "ctrl+shift+v"]           # gone
    assert list(there.values()) == list(here.values())                       # each command keeps its place
    assert window_chords(there) == ["ctrl+`", "ctrl+q", "ctrl+tab", "meta++", "meta+-", "meta+0", "meta+=",
                                    "meta+shift+s"]                          # kept from the session, sorted
    assert reserved_chord(there) == "ctrl+q"                                 # the way back to the list, on all three


@pytest.mark.parametrize("host", HOSTS)
def test_the_first_map_is_one_its_own_system_takes(host):
    # Catches: a default that `validate` would refuse there, so that a person's own map can never keep it; or one the
    # window manager answers before the app hears it.
    keys = default_keys(host)                                                # a first start's
    assert validate(keys, NAMES, host) == keys                               # taken whole
    assert not SYSTEM[host] & set(keys) and not NEEDED[host] & set(window_chords(keys))  # none of the ones left alone


@pytest.mark.parametrize("host", HOSTS)
def test_every_chord_of_the_first_map_can_be_pressed(host):
    # Catches: a default chord that no key gives there (spelled one way in the map and another by the page).
    named = {case[host] for case in PRESSED}                                 # what the page answers for these keys
    held = {chord for chord in default_keys(host) if "+" in chord[:-1]}      # the ones held with a modifier
    assert held and held <= named                                            # each is a key's name


@pytest.mark.parametrize("host", HOSTS)
def test_every_name_the_page_gives_is_one_a_map_may_bind(host):
    # Catches: a key the page names in an order or with a modifier the kept map is refused for.
    for case in PRESSED:                                                     # each key of the table
        chord = case[host]                                                   # its name there, or none
        if chord is not None and chord != "ctrl+q":                          # (the reserved one is bound already)
            why = refused({**default_keys(host), chord: "fold"}, host)       # bound to something of the list
            assert why == "" or chord in SYSTEM[host], (case, why)           # taken, or the system's own


@pytest.mark.parametrize("host,chord", [(host, chord) for host in (MACOS, WINDOWS) for chord in sorted(SYSTEM[host])])
def test_a_chord_the_system_answers_itself_is_refused_there_only(host, chord):
    # Catches: a binding that never runs, without a word; or a map of today's system refused for another's chord.
    words = f"chord {chord!r} is the system's own: it never reaches the app"  # names no system
    assert refused({**default_keys(host), chord: "fold"}, host) == words     # even in the list
    if "meta+" not in chord:                                                 # a chord today's maps can hold
        assert refused({**DEFAULT_KEYS, chord: "fold"}, LINUX) == ""         # as it always was


@pytest.mark.parametrize("host,chord", [(host, chord) for host in (MACOS, WINDOWS) for chord in sorted(NEEDED[host])])
def test_a_chord_the_terminal_needs_is_never_the_windows(host, chord):
    # Catches: a map that takes the interrupt or the paste from the session, wherever the focus is; or one that is
    # refused for a chord used in the list alone.
    for command in sorted(WINDOW_COMMANDS - {"unfold"}):                     # what acts wherever the focus is
        assert refused({**default_keys(host), chord: command}, host) == (
            f"the chord {chord!r} of {command!r} is one a terminal or a text field needs")
    assert refused({**default_keys(host), chord: "fold"}, host) == ""        # with the focus in the list: the map's
    if "meta+" not in chord:                                                 # a chord today's maps can hold
        assert refused({**DEFAULT_KEYS, chord: "zoom-in"}, LINUX) == ""      # as it always was


def test_a_key_pastes_in_a_session_on_the_third_system_alone_and_no_map_can_take_it():
    # Catches: Ctrl+V taken from the programs that paste a picture by it; or a paste a person's map can bind to a command.
    assert dict(PASTES) == {LINUX: (), MACOS: (), WINDOWS: ("ctrl+v", "ctrl+shift+v")}
    assert all(NEEDED[host] >= set(PASTES[host]) for host in HOSTS)          # refused to a map, as tested above


def test_the_main_key_is_a_modifier_on_its_own_system_only():
    # Catches: a map with `meta+` taken where Meta never arrives; or the way back to the list bound to a bare key where
    # Meta would do.
    plain = {k: v for k, v in default_keys(MACOS).items() if v != "unfold"}  # no way back yet
    assert refused({**plain, "meta+u": "unfold"}, MACOS) == ""               # Meta is enough there
    assert refused({**plain, "u": "unfold"}, MACOS) == "the reserved chord 'u' must carry meta+ or ctrl+ or alt+"
    assert refused({**plain, "ctrl+q": "unfold", "shift+up": "zoom-in"}, MACOS) == (
        "the chord 'shift+up' of 'zoom-in' must carry meta+ or ctrl+ or alt+")
    for chord in ("ctrl+meta+x", "meta+meta+x", "shift+meta+x", "meta+", "Meta+x", "cmd+x"):  # out of order, twice
        assert refused({**default_keys(MACOS), chord: "fold"}, MACOS) == f"chord {chord!r} is not well formed"
    for host in (LINUX, WINDOWS):                                            # where it is no modifier of a chord
        assert refused({**DEFAULT_KEYS, "meta+x": "fold"}, host) == "chord 'meta+x' is not well formed"


def test_no_part_of_the_page_waits_for_a_release():
    # Catches: something that acts when a key is let go: with Meta held the second system may never tell of it. The
    # folder field's grey rest listens to it and is drawn from the press too (`tests/e2e/test_second_page.py`).
    sources = [*ROOT.glob("ade/web/js/*.js"), *ROOT.glob("shell/*.js")]      # the page's modules, the shell's
    found = [p.name for p in sources if re.search(r"""["'`]key-?[uU]p["'`]|onkeyup""", p.read_text(encoding="utf-8"))]
    assert len(sources) > 60 and found == ["folder_complete.js"]             # the one listener
