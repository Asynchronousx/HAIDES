"""`model/keymap`: the key map checked against the command table before the page gets it."""
import pytest                                                                # tables of cases

from ade.model.keymap import DEFAULT_KEYS, KeymapError, reserved_chord, validate  # under test

NAMES = ("tab", "fold", "unfold", "stop", "restart", "delete", "select", "centre", "zoom-in", "zoom-out",
         "zoom-reset", "hide", "pin", "shell")                               # a table's names, written out (C; SH)


def test_default_map_is_valid():
    """The map of a first start passes against a table that has its commands."""
    assert validate(DEFAULT_KEYS, NAMES) == dict(DEFAULT_KEYS)               # unchanged, as plain strings
    assert reserved_chord(DEFAULT_KEYS) == "ctrl+q"                          # the one chord kept from the session


def test_unknown_command_name_refused():
    """A chord bound to a name the table does not have is refused, named; so is an unknown page action."""
    # Catches: a key that would send a command the table rejects, or a `page:` action the page cannot run.
    for chord, value in (("x", "explode"), ("x", "page:dance"), ("x", "Stop"), ("x", 3), ("x", "")):
        with pytest.raises(KeymapError) as caught:                           # refused
            validate({**DEFAULT_KEYS, chord: value}, NAMES)                  # one bad binding among good ones
        assert repr(chord) in str(caught.value)                              # the chord is named
    with pytest.raises(KeymapError):                                         # a name the table lost
        validate(DEFAULT_KEYS, tuple(n for n in NAMES if n != "stop"))       # `s` → `stop` is now unknown


@pytest.mark.parametrize("chord", [
    "Ctrl+q", "ctrl+Q", "Q", "ctrl+", "ctrl+shift", "shift+ctrl+q", "ctrl+ctrl+q", "home", "space", " ",
    "ctrl+ ", "ab", "meta+q", "", "\t",
])
def test_malformed_chord_refused(chord):
    """Upper case, an empty key, modifiers out of order or repeated, an unknown named key, a space."""
    # Catches: a chord the page can never match, which would leave a binding dead without a word.
    with pytest.raises(KeymapError):                                         # refused
        validate({**DEFAULT_KEYS, chord: "fold"}, NAMES)                     # checked


@pytest.mark.parametrize("chord", ["+", "ctrl++", "alt+x", "ctrl+alt+shift+enter", "shift+tab", "?", ",", "esc"])
def test_well_formed_chords_accepted(chord):
    """A named key or one character, with modifiers in the order ctrl, alt, shift."""
    assert validate({**DEFAULT_KEYS, chord: "fold"}, NAMES)[chord] == "fold"  # kept


def test_exactly_one_reserved_chord_with_ctrl_or_alt():
    """None or two chords bound to `unfold` are refused, and so is a reserved chord without ctrl or alt."""
    # Catches: a map that would leave the person no way back to the manager, or one that eats a typed key.
    without = {k: v for k, v in DEFAULT_KEYS.items() if v != "unfold"}       # the reserved chord removed
    for bad in (without, {**DEFAULT_KEYS, "alt+u": "unfold"}, {**without, "u": "unfold"},
                {**without, "shift+u": "unfold"}, {**without, "enter": "unfold"}):
        with pytest.raises(KeymapError):                                     # refused
            validate(bad, NAMES)                                             # checked
    assert validate({**without, "alt+u": "unfold"}, NAMES)["alt+u"] == "unfold"  # alt is enough
    with pytest.raises(KeymapError):                                         # an unchecked map with none
        reserved_chord(without)                                              # has no reserved chord


def test_a_map_that_is_not_an_object_refused():
    """A list where the map's object should be."""
    with pytest.raises(KeymapError):                                         # refused as a whole
        validate(["ctrl+q", "unfold"], NAMES)                                # not a mapping
