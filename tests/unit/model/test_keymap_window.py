"""The keys the page keeps from the session: the reserved chord, the three zoom chords, the shell's and the
switch's act wherever the focus is, so each carries `ctrl+` or `alt+` (a bare key there would be lost to the session); the pushed state lists
them, sorted, as `window_keys`. Expected values are written out here.
"""
import pytest                                                                # tables of cases

from ade.model.keymap import DEFAULT_KEYS, WINDOW_COMMANDS, KeymapError, validate, window_chords  # under test

NAMES = ("tab", "fold", "unfold", "stop", "restart", "delete", "select", "centre", "zoom-in", "zoom-out",
         "zoom-reset", "hide", "pin", "shell")                               # a table's names, written out (the
                                                                             # switch is a page action, no command)


def test_the_default_map_zooms_with_ctrl_plus_equals_minus_and_zero():
    # Catches: `+` reachable only with Shift on a US keyboard (no `ctrl+=`), or a zoom key missing from the map.
    assert {c: DEFAULT_KEYS[c] for c in ("ctrl++", "ctrl+=", "ctrl+-", "ctrl+0")} == {
        "ctrl++": "zoom-in", "ctrl+=": "zoom-in", "ctrl+-": "zoom-out", "ctrl+0": "zoom-reset"}
    assert len(DEFAULT_KEYS) == 35 and validate(DEFAULT_KEYS, NAMES) == dict(DEFAULT_KEYS)  # 14 + `e` + 4 + `esc` + `w`
                                                                             # + `m`, `/` + the shell's two
                                                                             # + `h` + the switch's + `p` + the two that
                                                                             # move the selected session + the open
                                                                             # file's other view


def test_window_commands_and_their_chords_sorted():
    # Catches: a zoom chord the page would not keep from the session (typed into it instead), or the list unsorted.
    assert WINDOW_COMMANDS == frozenset({"unfold", "zoom-in", "zoom-out", "zoom-reset", "shell", "page:switch"})  # six
    assert window_chords(DEFAULT_KEYS) == ["ctrl++", "ctrl+-", "ctrl+0", "ctrl+=", "ctrl+`", "ctrl+q", "ctrl+shift+s",
                                           "ctrl+tab"]
    assert window_chords({"a": "fold", "alt+z": "zoom-out", "ctrl+q": "unfold"}) == ["alt+z", "ctrl+q"]


@pytest.mark.parametrize("chord", ["+", "=", "shift+tab", "0"])
def test_a_zoom_chord_without_ctrl_or_alt_is_refused(chord):
    # Catches: a bare `+` that zooms wherever the focus is, so the session never receives it.
    keys = {**DEFAULT_KEYS, chord: "zoom-in"}                                # one more chord for zooming in
    with pytest.raises(KeymapError) as refused:                              # refused, named
        validate(keys, NAMES)                                                # the stored map
    assert str(refused.value) == f"the chord {chord!r} of 'zoom-in' must carry ctrl+ or alt+"
